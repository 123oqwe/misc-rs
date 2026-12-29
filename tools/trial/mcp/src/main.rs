use rmcp::model::{CallToolRequestParams, ErrorData, ListRootsRequestMethod, ListRootsResult, ProtocolVersion};
use rmcp::service::{RequestContext, RoleClient, ServiceError};
use rmcp::transport::async_rw::AsyncRwTransport;
use rmcp::{ClientHandler, ClientLifecycleMode, ClientServiceExt, ServiceExt};
use std::pin::Pin;
use std::process::Stdio;
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicUsize, Ordering};
use std::sync::Arc;
use std::task::{Context, Poll};
use std::time::{Duration, Instant};
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf};
use serde_json;
use tokio::process::{ChildStdin, ChildStdout};

struct SharedIn(Arc<std::sync::Mutex<ChildStdin>>);
struct SharedOut {
    inner: Arc<std::sync::Mutex<ChildStdout>>,
    buf: Arc<std::sync::Mutex<Vec<u8>>>,
    filter_probe: Arc<AtomicBool>,
    probe_event: Arc<AtomicI32>,
    pass: Vec<u8>,
}
impl AsyncWrite for SharedIn {
    fn poll_write(self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        let mut g = self.0.lock().unwrap();
        Pin::new(&mut *g).poll_write(cx, buf)
    }
    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        let mut g = self.0.lock().unwrap();
        Pin::new(&mut *g).poll_flush(cx)
    }
    fn poll_shutdown(self: Pin<&mut Self>, _cx: &mut Context<'_>) -> Poll<std::io::Result<()>> { Poll::Ready(Ok(())) }
}
fn parse_probe_line(line: &[u8]) -> Option<i32> {
    let text = std::str::from_utf8(line).ok()?;
    let v: serde_json::Value = serde_json::from_str(text.trim()).ok()?;
    if v.get("id")? != &serde_json::Value::String("oa-probe".into()) { return None; }
    if let Some(vers) = v.pointer("/result/supportedVersions") {
        if vers.as_array().map(|a| a.iter().any(|x| x.as_str() == Some("2026-07-28"))).unwrap_or(false) {
            return Some(1);
        }
        return Some(3);
    }
    if let Some(code) = v.pointer("/error/code").and_then(|c| c.as_i64()) {
        if code == -32020 || code == -32021 || code == -32022 { return Some(2); }
        return Some(3);
    }
    Some(3)
}
impl AsyncRead for SharedOut {
    fn poll_read(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &mut ReadBuf<'_>) -> Poll<std::io::Result<()>> {
        if !self.pass.is_empty() {
            let n = self.pass.len().min(buf.remaining());
            buf.put_slice(&self.pass[..n]);
            self.pass.drain(..n);
            return Poll::Ready(Ok(()));
        }
        loop {
            if self.filter_probe.load(Ordering::Relaxed) {
                let mut line_opt = None;
                {
                    let mut g = self.buf.lock().unwrap();
                    if g.len() > 1024 * 1024 {
                        return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "probe line too long")));
                    }
                    if let Some(pos) = g.iter().position(|b| *b == b'\n') {
                        line_opt = Some(g.drain(..=pos).collect::<Vec<u8>>());
                    }
                }
                if let Some(line) = line_opt {
                    if let Some(ev) = parse_probe_line(&line) {
                        if ev == 1 { self.probe_event.store(1, Ordering::Relaxed); return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "late-probe-modern"))); }
                        if ev == 2 { self.probe_event.store(2, Ordering::Relaxed); return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::Other, "late-probe-modern-error"))); }
                        continue;
                    }
                    let n = line.len().min(buf.remaining());
                    buf.put_slice(&line[..n]);
                    if n < line.len() { self.pass = line[n..].to_vec(); }
                    return Poll::Ready(Ok(()));
                }
                let mut tmp = [0u8; 4096];
                let (res, n) = {
                    let this = &mut *self;
                    let mut inner = this.inner.lock().unwrap();
                    let mut rb = ReadBuf::new(&mut tmp);
                    let res = Pin::new(&mut *inner).poll_read(cx, &mut rb);
                    (res, rb.filled().len())
                };
                match res {
                    Poll::Ready(Ok(())) => {
                        if n == 0 { return Poll::Ready(Ok(())); }
                        self.buf.lock().unwrap().extend_from_slice(&tmp[..n]);
                    }
                    Poll::Ready(Err(e)) => return Poll::Ready(Err(e)),
                    Poll::Pending => return Poll::Pending,
                }
                continue;
            }
            {
                let mut g = self.buf.lock().unwrap();
                if !g.is_empty() {
                    let n = g.len().min(buf.remaining());
                    buf.put_slice(&g[..n]);
                    g.drain(..n);
                    return Poll::Ready(Ok(()));
                }
            }
            let this = &mut *self;
            let mut inner = this.inner.lock().unwrap();
            return Pin::new(&mut *inner).poll_read(cx, buf);
        }
    }
}
async fn read_probe_line(out: &mut SharedOut) -> std::io::Result<Vec<u8>> {
    let mut acc = Vec::new();
    read_probe_line_acc(out, &mut acc).await
}
async fn read_probe_line_acc(out: &mut SharedOut, acc: &mut Vec<u8>) -> std::io::Result<Vec<u8>> {
    use tokio::io::AsyncReadExt;
    loop {
        let b = out.read_u8().await?;
        acc.push(b);
        if b == b'\n' { return Ok(std::mem::take(acc)); }
    }
}

const MEM_LIMIT: usize = 32 * 1024 * 1024;
fn tmp(name: &str) -> String {
    std::env::temp_dir().join(format!("oa-mcp-{}-{name}", std::process::id())).to_string_lossy().into_owned()
}
fn rss_now() -> usize {
    #[cfg(target_os = "linux")]
    {
        if let Ok(s) = std::fs::read_to_string("/proc/self/status") {
            for l in s.lines() {
                if let Some(v) = l.strip_prefix("VmRSS:") {
                    return v.split_whitespace().next().and_then(|x| x.parse::<usize>().ok()).unwrap_or(0) * 1024;
                }
            }
        }
        0
    }
    #[cfg(target_os = "macos")]
    {
        std::process::Command::new("ps").args(["-o", "rss=", "-p", &std::process::id().to_string()])
            .output().ok().and_then(|o| String::from_utf8_lossy(&o.stdout).trim().parse::<usize>().ok()).map(|k| k * 1024).unwrap_or(0)
    }
    #[cfg(target_os = "windows")]
    {
        let cmd = format!("(Get-Process -Id {}).PeakWorkingSet64", std::process::id());
        std::process::Command::new("powershell").args(["-NoProfile", "-Command", &cmd]).output().ok()
            .and_then(|o| String::from_utf8_lossy(&o.stdout).trim().parse::<usize>().ok()).unwrap_or(0)
    }
    #[cfg(not(any(target_os = "linux", target_os = "macos", target_os = "windows")))]
    { 0 }
}
fn peak_mem() -> usize {
    #[cfg(target_os = "linux")]
    {
        if let Ok(s) = std::fs::read_to_string("/proc/self/status") {
            for l in s.lines() {
                if let Some(v) = l.strip_prefix("VmHWM:") {
                    return v.split_whitespace().next().and_then(|x| x.parse::<usize>().ok()).unwrap_or(0) * 1024;
                }
            }
        }
        0
    }
    #[cfg(not(target_os = "linux"))]
    { rss_now() }
}

fn serve(kind: &str, log: &str) {
    use std::io::{BufRead, Write};
    let mut logf = std::fs::File::create(log).unwrap();
    let stdin = std::io::stdin();
    let mut out = std::io::stdout();
    let mut first = true;
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        let skip_log = (kind == "no-cancel-record" && line.contains("notifications/cancelled"))
            || (kind == "side-silent" && line.contains("-32601"));
        if !skip_log { writeln!(logf, "line {line}").ok(); }
        let v: serde_json::Value = match serde_json::from_str(&line) { Ok(v) => v, Err(_) => continue };
        let method = v.get("method").and_then(|m| m.as_str()).unwrap_or("");
        let id = serde_json::to_string(v.get("id").unwrap_or(&serde_json::Value::Null)).unwrap_or("0".into());
        let name = v.pointer("/params/name").and_then(|x| x.as_str()).unwrap_or("");
        if method == "server/discover" {
            let meta = v.get("params").and_then(|x| x.get("_meta"));
            let meta_ok = meta.and_then(|m| m.get("io.modelcontextprotocol/protocolVersion")).is_some()
                && meta.and_then(|m| m.get("io.modelcontextprotocol/clientCapabilities")).is_some();
            if !meta_ok {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": -32602, \"message\": \"missing meta\"}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "silent-old" { continue; }
            if let Some(code) = match kind { "modern-32020" => Some(-32020), "modern-32021" => Some(-32021), "modern-32022" => Some(-32022), _ => None } {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": {code}, \"message\": \"modern error\"}}}}");
                let _ = out.flush();
                continue;
            }
            if first && kind == "late-new" { std::thread::sleep(Duration::from_secs(35)); first = false; }
            if kind == "late-old" {
                std::thread::sleep(Duration::from_secs(35));
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": -32601, \"message\": \"method not found\"}}}}");
                let _ = out.flush();
                continue;
            }
            if first && (kind == "slow-old" || kind == "slow-new") { std::thread::sleep(Duration::from_secs(12)); first = false; }
            if kind == "slow-old" {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": -32601, \"message\": \"method not found\"}}}}");
            } else {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"result\": {{\"resultType\": \"complete\", \"supportedVersions\": [\"2026-07-28\"], \"capabilities\": {{}}, \"ttlMs\": 0, \"cacheScope\": \"public\"}}}}");
            }
            let _ = out.flush();
            continue;
        }
        if method == "initialize" {
            if kind == "slow-new" || kind == "fast-new" {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": -32601, \"message\": \"method not found\"}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "late-new" { continue; }
            let ver = "2025-11-25";
            writeln!(logf, "init {ver}").ok();
            let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"result\": {{\"protocolVersion\": \"{ver}\", \"capabilities\": {{}}, \"serverInfo\": {{\"name\": \"fake\", \"version\": \"1\"}}}}}}");
            let _ = out.flush();
            if kind == "side" || kind == "side-silent" {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": 100, \"method\": \"sampling/createMessage\"}}");
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": 101, \"method\": \"roots/list\"}}");
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"method\": \"notifications/unknown\"}}");
                let _ = writeln!(out, "garbage line");
                let _ = out.flush();
            }
            continue;
        }
        if method == "tools/call" {
            if kind == "die" { std::process::exit(3); }
            if kind == "mcp-error" {
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"error\": {{\"code\": -32000, \"message\": \"nope\"}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "huge" && name == "big" {
                let chunk = "x".repeat(20 * 1024 * 1024);
                let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"result\": {{\"content\": [{{\"type\": \"text\", \"text\": \"{chunk}\"}}], \"isError\": false}}}}");
                let _ = out.flush();
                continue;
            }
            if (kind == "normal" || kind == "no-cancel-record") && name == "slow" {
                writeln!(logf, "pending {id}").ok();
                continue;
            }
            let _ = writeln!(out, "{{\"jsonrpc\": \"2.0\", \"id\": {id}, \"result\": {{\"content\": [], \"isError\": false}}}}");
            let _ = out.flush();
            continue;
        }
    }
}

const CUT_NONE: usize = 0;
const CUT_BEFORE: usize = 1;
const CUT_FULL: usize = 2;
const CUT_HALF: usize = 3;
const CUT_HALF10: usize = 4;
struct CountingWriter<W> {
    inner: W,
    count: Arc<AtomicUsize>,
    kind: Arc<AtomicUsize>,
    counted: bool,
    wrote: Arc<AtomicBool>,
    raw: usize,
}
impl<W: AsyncWrite + Unpin> AsyncWrite for CountingWriter<W> {
    fn poll_write(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        let kind = self.kind.load(Ordering::Relaxed);
        let used = if kind == CUT_HALF10 { self.raw } else { self.count.load(Ordering::Relaxed) };
        let cut = (kind == CUT_BEFORE) || (kind == CUT_FULL && self.wrote.load(Ordering::Relaxed))
            || (kind == CUT_HALF && used >= 8) || (kind == CUT_HALF10 && self.raw >= 10);
        if cut { return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "cut"))); }
        let take = if kind == CUT_HALF { buf.len().min(8usize.saturating_sub(used)) }
            else if kind == CUT_HALF10 { buf.len().min(10usize.saturating_sub(self.raw)) }
            else { buf.len() };
        let r = Pin::new(&mut self.inner).poll_write(cx, &buf[..take]);
        if let Poll::Ready(Ok(k)) = &r {
            if self.counted { self.count.fetch_add(*k, Ordering::Relaxed); }
            if kind == CUT_HALF10 { self.raw += *k; }
            if kind != CUT_NONE { self.wrote.store(true, Ordering::Relaxed); }
        }
        r
    }
    fn poll_flush(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        if self.kind.load(Ordering::Relaxed) == CUT_FULL && self.wrote.load(Ordering::Relaxed) {
            return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "cut after full write")));
        }
        Pin::new(&mut self.inner).poll_flush(cx)
    }
    fn poll_shutdown(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> { Pin::new(&mut self.inner).poll_shutdown(cx) }
}
impl<W: AsyncRead + Unpin> AsyncRead for CountingWriter<W> {
    fn poll_read(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &mut ReadBuf<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.inner).poll_read(cx, buf)
    }
}

struct NoRoots;
impl ClientHandler for NoRoots {
    fn list_roots(&self, _context: RequestContext<RoleClient>) -> impl std::future::Future<Output = Result<ListRootsResult, ErrorData>> + Send + '_ {
        std::future::ready(Err(ErrorData::method_not_found::<ListRootsRequestMethod>()))
    }
}

struct Conn { child: tokio::process::Child, client: rmcp::service::RunningService<RoleClient, NoRoots>, log: String }
async fn connect_with(kind: &str, max_line: usize, lifecycle: Option<ClientLifecycleMode>) -> Result<Conn, String> {
    let log = tmp(&format!("{kind}.log"));
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let mut child = tokio::process::Command::new(exe).args(["serve", kind, &log])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).kill_on_drop(true).spawn().map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let stdin = child.stdin.take().unwrap();
    let transport = AsyncRwTransport::<RoleClient, _, _>::new(stdout, stdin).with_max_line_length(max_line);
    let client = match lifecycle {
        None => NoRoots.serve(transport).await.map_err(|e| format!("init: {e}"))?,
        Some(m) => NoRoots.serve_with_lifecycle(transport, m).await.map_err(|e| format!("init: {e}"))?,
    };
    Ok(Conn { child, client, log })
}
async fn connect(kind: &str, max_line: usize) -> Result<Conn, String> { connect_with(kind, max_line, None).await }
fn read_log(path: &str) -> String { std::fs::read_to_string(path).unwrap_or_default() }
async fn call(conn: &mut Conn, name: &str) -> Result<(), ServiceError> {
    conn.client.call_tool(CallToolRequestParams::new(name.to_string())).await.map(|_| ())
}
fn judge_cancel(next_ok: bool, log: &str, pid: &str) -> bool {
    !pid.is_empty() && next_ok && log.lines().any(|l| l.contains("notifications/cancelled") && (l.contains(&format!("\"requestId\":{pid}")) || l.contains(&format!("\"requestId\": \"{pid}\""))))
}
fn judge_die(is_disc: bool, is_mcp: bool) -> bool { is_disc && is_mcp }
fn judge_huge(err_ok: bool, next_ok: bool, mem_ok: bool) -> bool { err_ok && next_ok && mem_ok }
fn judge_hand(old: Option<&str>, new_v: Option<&str>, fast: Option<&str>, silent: Option<&str>, late: Option<&str>, late_new: Option<&str>) -> bool {
    old == Some("2025-11-25") && new_v == Some("2026-07-28") && fast == Some("2026-07-28") && silent == Some("2025-11-25") && late == Some("2025-11-25") && late_new == Some("2026-07-28")
}
fn judge_cut(before: usize, full: usize, half: usize) -> bool { before == 0 && full > 8 && half == 8 }
fn judge_side(log: &str) -> bool {
    log.lines().any(|l| l.contains("\"id\":100") && l.contains("-32601"))
        && log.lines().any(|l| l.contains("\"id\":101") && l.contains("-32601"))
}
fn is_disc(r: &Result<(), ServiceError>) -> bool {
    matches!(r, Err(ServiceError::TransportClosed) | Err(ServiceError::TransportSend(_)))
}
fn is_mcp(r: &Result<(), ServiceError>) -> bool { matches!(r, Err(ServiceError::McpError(_))) }

async fn cancel_run(kind: &str, tag: &str) -> Option<bool> {
    match connect(kind, 1024 * 1024).await {
        Ok(mut c) => {
            let fut = c.client.call_tool(CallToolRequestParams::new("slow"));
            let _ = tokio::time::timeout(Duration::from_millis(1000), fut).await;
            tokio::time::sleep(Duration::from_millis(500)).await;
            let next = call(&mut c, "fast").await.is_ok();
            let log = read_log(&c.log);
            let pid = log.lines().find_map(|l| l.strip_prefix("pending ")).unwrap_or("").trim().to_string();
            let got = judge_cancel(next, &log, &pid);
            println!("cancel[{tag}] got={got} next={next} pending_id={pid} log={log:?}");
            let _ = c.child.start_kill();
            Some(got)
        }
        Err(e) => { println!("cancel[{tag}] connect err={e}"); None }
    }
}
async fn die_run(kind: &str, tag: &str) -> Option<Result<(), ServiceError>> {
    match connect(kind, 1024 * 1024).await {
        Ok(mut c) => {
            let err = call(&mut c, "fast").await;
            println!("die[{tag}] err={err:?}");
            let _ = c.child.start_kill();
            Some(err)
        }
        Err(e) => { println!("die[{tag}] connect err={e} distinct=connect_failed"); None }
    }
}

async fn run_checks() -> Vec<(String, bool, bool)> {
    let mut out = Vec::new();
    // 1 cancel: normal vs bad server that does not record cancellation
    let ok = cancel_run("normal", "good").await == Some(true);
    let bad_res = cancel_run("no-cancel-record", "bad").await;
    let bad_got = bad_res == Some(true);
    let bad = bad_res == Some(false);
    println!("cancel good={ok} bad_judged={bad_got} expected_bad=false");
    out.push(("dropped_call_sends_cancel".into(), ok, bad));

    // 2 die vs McpError: same judge applied to real die and real McpError
    let e_die = die_run("die", "die").await;
    let e_mcp = die_run("mcp-error", "mcp").await;
    let good_die = e_die.as_ref().is_some_and(|r| is_disc(r));
    let good_mcp = e_mcp.as_ref().is_some_and(|r| is_mcp(r));
    let ok = judge_die(good_die, good_mcp);
    let mcp_is_disc = e_mcp.as_ref().is_some_and(|r| is_disc(r));
    let bad_got = judge_die(mcp_is_disc, good_mcp);
    let bad = e_mcp.is_some() && !bad_got;
    println!("die good={ok} bad_judged={bad_got} expected_bad=false");
    out.push(("server_dies_midway_is_not_success".into(), ok, bad));

    // 3 huge line: 1 MiB limit good vs 64 MiB limit bad, with real peak sampling on macOS
    async fn huge_run(kind: &str, max_line: usize, tag: &str, hog: bool) -> (bool, bool, bool, usize, usize) {
        match connect(kind, max_line).await {
            Ok(mut c) => {
                let before = peak_mem();
                let mut hog_buf = Vec::new();
                if hog {
                    hog_buf = vec![0u8; 40 * 1024 * 1024];
                    for i in (0..hog_buf.len()).step_by(4096) { hog_buf[i] = 1; }
                }
                let stop = Arc::new(AtomicBool::new(false));
                let max_rss = Arc::new(AtomicUsize::new(0));
                let sampler: Option<std::thread::JoinHandle<()>> = {
                    #[cfg(target_os = "macos")]
                    {
                        let stop = stop.clone();
                        let max_rss = max_rss.clone();
                        Some(std::thread::spawn(move || {
                            while !stop.load(Ordering::Relaxed) {
                                let v = rss_now();
                                max_rss.fetch_max(v, Ordering::Relaxed);
                                std::thread::sleep(Duration::from_millis(5));
                            }
                        }))
                    }
                    #[cfg(not(target_os = "macos"))]
                    { let _ = (&stop, &max_rss); None }
                };
                let err = call(&mut c, "big").await;
                let after_raw = peak_mem();
                stop.store(true, Ordering::Relaxed);
                if let Some(t) = sampler { let _ = t.join(); }
                let after = after_raw.max(max_rss.load(Ordering::Relaxed));
                let next = call(&mut c, "fast").await.is_ok();
                let err_ok = matches!(err, Err(ServiceError::ResponseTooLarge { .. }));
                println!("huge[{tag}] err={err:?} next={next} mem_before={before} mem_after={after} diff={} limit={max_line} mem_ok={}", after.saturating_sub(before), before > 0 && after > 0 && after.saturating_sub(before) < MEM_LIMIT);
                drop(hog_buf);
                let _ = c.child.start_kill();
                (true, err_ok, next, before, after)
            }
            Err(e) => { println!("huge[{tag}] connect err={e}"); (false, false, false, 0, 0) }
        }
    }
    let (c1, e1, n1, b1, a1) = huge_run("huge", 1024 * 1024, "good", false).await;
    let mem_ok = b1 > 0 && a1 > 0 && a1.saturating_sub(b1) < MEM_LIMIT;
    let ok = c1 && judge_huge(e1, n1, mem_ok);
    let (c2, e2, n2, b2, a2) = huge_run("huge", 1024 * 1024, "bad-40MiB", true).await;
    let bad_mem_ok = b2 > 0 && a2 > 0 && a2.saturating_sub(b2) < MEM_LIMIT;
    let bad_got = judge_huge(e2, n2, bad_mem_ok);
    let bad = c2 && !bad_got;
    println!("huge good={ok} bad_judged={bad_got} expected_bad=false mem_before={b1} mem_after={a1}");
    out.push(("huge_line_does_not_eat_memory".into(), ok, bad));

    // 4 handshakes: one child process; Discover with 30s timeout, then same pipes Initialize on error/timeout
    async fn one_proc(kind: &str, tag: &str) -> (Option<String>, f64, String, bool) {
        let t0 = Instant::now();
        let log = tmp(&format!("one-{kind}.log"));
        let exe = std::env::current_exe().unwrap();
        let mut child = tokio::process::Command::new(exe).args(["serve", kind, &log]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).kill_on_drop(true).spawn().unwrap();
        let out_arc = Arc::new(std::sync::Mutex::new(child.stdout.take().unwrap()));
        let in_arc = Arc::new(std::sync::Mutex::new(child.stdin.take().unwrap()));
        let shared_buf = Arc::new(std::sync::Mutex::new(Vec::<u8>::new()));
        let probe_event = Arc::new(AtomicI32::new(0));
        let mk = |filter_probe: Arc<AtomicBool>| AsyncRwTransport::<RoleClient, _, _>::new(
            SharedOut { inner: out_arc.clone(), buf: shared_buf.clone(), filter_probe, probe_event: probe_event.clone(), pass: Vec::new() },
            SharedIn(in_arc.clone()),
        ).with_max_line_length(1024 * 1024);
        let remaining = |t: Instant| Duration::from_secs_f64((120.0 - t.elapsed().as_secs_f64()).max(0.1));
        let discover = ClientLifecycleMode::Discover { preferred_versions: vec![ProtocolVersion::V_2026_07_28] };
        let probe_line = "{\"jsonrpc\": \"2.0\",\"id\":\"oa-probe\",\"method\": \"server/discover\",\"params\": {\"_meta\": {\"io.modelcontextprotocol/protocolVersion\": \"2026-07-28\",\"io.modelcontextprotocol/clientInfo\": {\"name\": \"open-agent\",\"version\": \"0.0.0\"},\"io.modelcontextprotocol/clientCapabilities\": {}}}}\n";
        {
            use tokio::io::AsyncWriteExt;
            let mut g = in_arc.lock().unwrap();
            let _ = g.write_all(probe_line.as_bytes()).await;
            let _ = g.flush().await;
        }
        let mut probe_out = SharedOut { inner: out_arc.clone(), buf: shared_buf.clone(), filter_probe: Arc::new(AtomicBool::new(false)), probe_event: probe_event.clone(), pass: Vec::new() };
        let mut probe_acc = Vec::new();
        let probe_res = tokio::time::timeout(Duration::from_secs(30), async {
            loop {
                let line = read_probe_line_acc(&mut probe_out, &mut probe_acc).await.map_err(|e| e.to_string())?;
                if let Some(ev) = parse_probe_line(&line) { return Ok::<i32, String>(ev); }
            }
        }).await;
        let mut err = String::new();
        let mut v: Option<String> = None;
        let mut call_ok = false;
        let probe_kind = match probe_res {
            Ok(Ok(ev)) => { probe_event.store(ev, Ordering::Relaxed); ev }
            Ok(Err(e)) => { err = format!("probe read err={e}"); probe_event.store(3, Ordering::Relaxed); 3 }
            Err(_) => {
                if !probe_acc.is_empty() {
                    let mut g = shared_buf.lock().unwrap();
                    let mut restored = probe_acc;
                    restored.extend_from_slice(&g);
                    *g = restored;
                }
                err = "probe timeout".into(); 3
            }
        };
        if probe_kind == 2 {
            err = format!("{err}; probe modern error (no fallback)");
        } else if probe_kind == 1 {
            match tokio::time::timeout(remaining(t0), NoRoots.serve_with_lifecycle(mk(Arc::new(AtomicBool::new(false))), discover.clone())).await {
                Ok(Ok(c)) => { v = c.peer().peer_info().map(|i| i.protocol_version.to_string()); call_ok = c.call_tool(CallToolRequestParams::new("fast")).await.is_ok(); let _ = c.cancel().await; }
                Ok(Err(e)) => err = format!("{err}; discover err={e}"),
                Err(_) => err = format!("{err}; discover timeout"),
            }
        } else {
            let init_filter = Arc::new(AtomicBool::new(true));
            let init_res = tokio::time::timeout(remaining(t0), NoRoots.serve_with_lifecycle(mk(init_filter.clone()), ClientLifecycleMode::Initialize)).await;
            match init_res {
                Ok(Ok(c)) => { init_filter.store(false, Ordering::Relaxed); v = c.peer().peer_info().map(|i| i.protocol_version.to_string()); call_ok = c.call_tool(CallToolRequestParams::new("fast")).await.is_ok(); let _ = c.cancel().await; }
                Ok(Err(e)) => { err = format!("{err}; init err={e}"); }
                Err(_) => { err = format!("{err}; init timeout"); }
            }
            if v.is_none() {
                let pe = probe_event.load(Ordering::Relaxed);
                if pe == 2 {
                    err = format!("{err}; late probe modern error");
                } else {
                    if pe == 0 {
                        let mut raw = SharedOut { inner: out_arc.clone(), buf: shared_buf.clone(), filter_probe: Arc::new(AtomicBool::new(false)), probe_event: probe_event.clone(), pass: Vec::new() };
                        let wait_probe = tokio::time::timeout(remaining(t0), async {
                            loop {
                                let line = read_probe_line(&mut raw).await.map_err(|e| e.to_string())?;
                                if let Some(ev) = parse_probe_line(&line) { return Ok::<i32, String>(ev); }
                            }
                        }).await;
                        match wait_probe { Ok(Ok(ev)) => probe_event.store(ev, Ordering::Relaxed), Ok(Err(e)) => err = format!("{err}; wait probe err={e}"), Err(_) => err = format!("{err}; wait probe timeout") }
                    }
                    if probe_event.load(Ordering::Relaxed) == 1 {
                        let mut raw = SharedOut { inner: out_arc.clone(), buf: shared_buf.clone(), filter_probe: Arc::new(AtomicBool::new(false)), probe_event: probe_event.clone(), pass: Vec::new() };
                        let _ = tokio::time::timeout(Duration::from_secs(5), async {
                            loop {
                                match read_probe_line(&mut raw).await {
                                    Ok(line) => {
                                        if String::from_utf8_lossy(&line).contains("protocolVersion") { break; }
                                    }
                                    Err(_) => break,
                                }
                            }
                        }).await;
                        match tokio::time::timeout(remaining(t0), NoRoots.serve_with_lifecycle(mk(Arc::new(AtomicBool::new(false))), discover)).await {
                            Ok(Ok(c)) => { v = c.peer().peer_info().map(|i| i.protocol_version.to_string()); call_ok = c.call_tool(CallToolRequestParams::new("fast")).await.is_ok(); let _ = c.cancel().await; }
                            Ok(Err(e)) => err = format!("{err}; second discover err={e}"),
                            Err(_) => err = format!("{err}; second discover timeout"),
                        }
                    }
                }
            }
        }
        if kind.starts_with("modern-") {
            let l = read_log(&log);
            if l.contains("initialize") { err.push_str("; initialize was sent"); } else { err.push_str("; no initialize"); }
        }
        let _ = child.start_kill();
        let secs = t0.elapsed().as_secs_f64();
        println!("one[{tag}] protocol={:?} secs={secs:.1} procs=1 call_ok={call_ok} err={err}", v);
        (v, secs, err, call_ok)
    }
    let (old_v, _, old_e, old_c) = one_proc("slow-old", "old-slow12").await;
    let (new_v, _, new_e, new_c) = one_proc("slow-new", "new-slow12").await;
    let (fast_v, _, fast_e, fast_c) = one_proc("fast-new", "new-fast").await;
    let (silent_v, _, silent_e, silent_c) = one_proc("silent-old", "old-silent30").await;
    let (late_v, _, late_e, late_c) = one_proc("late-old", "old-late35").await;
    let (latenew_v, _, latenew_e, latenew_c) = one_proc("late-new", "new-late35").await;
    let (m20_v, _, m20_e, _) = one_proc("modern-32020", "modern-32020").await;
    let (m21_v, _, m21_e, _) = one_proc("modern-32021", "modern-32021").await;
    let (m22_v, _, m22_e, _) = one_proc("modern-32022", "modern-32022").await;
    println!("one expected old=2025-11-25 new=2026-07-28 fast=2026-07-28 silent=2025-11-25 late=2025-11-25 late-new=2026-07-28 calls=({old_c},{new_c},{fast_c},{silent_c},{late_c},{latenew_c}) errs=({old_e}|{new_e}|{fast_e}|{silent_e}|{late_e}|{latenew_e})");
    async fn attempt_auto(kind: &str, mode: ClientLifecycleMode) -> (Option<String>, f64, String) {
        let t0 = Instant::now();
        match connect_with(kind, 1024 * 1024, Some(mode)).await {
            Ok(mut c) => { let v = c.client.peer().peer_info().map(|i| i.protocol_version.to_string()).unwrap_or_default(); let _ = c.child.start_kill(); (Some(v), t0.elapsed().as_secs_f64(), String::new()) }
            Err(e) => (None, t0.elapsed().as_secs_f64(), e),
        }
    }
    let auto = ClientLifecycleMode::Auto { preferred_versions: vec![ProtocolVersion::V_2026_07_28], legacy_version: Some(ProtocolVersion::V_2025_11_25) };
    let (an, nsec, ne) = attempt_auto("slow-new", auto).await;
    println!("auto-bad protocol={:?} secs={nsec:.1} procs=1 expected_fail err={ne}", an);
    let ok = judge_hand(old_v.as_deref(), new_v.as_deref(), fast_v.as_deref(), silent_v.as_deref(), late_v.as_deref(), latenew_v.as_deref()) && old_c && new_c && fast_c && silent_c && late_c && latenew_c && m20_v.is_none() && m21_v.is_none() && m22_v.is_none() && m20_e.contains("no initialize") && m21_e.contains("no initialize") && m22_e.contains("no initialize");
    let bad_got = judge_hand(Some("2025-11-25"), an.as_deref(), Some("2026-07-28"), Some("2025-11-25"), Some("2025-11-25"), Some("2026-07-28"));
    println!("handshake good={ok} bad_judged={bad_got} (bad sample: Auto slow new) expected_bad=false");
    out.push(("both_handshakes_even_slow".into(), ok, !bad_got));

    // 5 counting writer: before write (0), full-written-then-cut (>0), half-written (8), and a bad layer that does not count
    async fn cut_call(kind: usize, counted: bool) -> (usize, String) {
        let count = Arc::new(AtomicUsize::new(0));
        let k = Arc::new(AtomicUsize::new(CUT_NONE));
        let wrote = Arc::new(AtomicBool::new(false));
        let exe = std::env::current_exe().unwrap();
        let mut child = tokio::process::Command::new(exe).args(["serve", "normal", &tmp("cut.log")]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().unwrap();
        let out = child.stdout.take().unwrap();
        let w = CountingWriter { inner: child.stdin.take().unwrap(), count: count.clone(), kind: k.clone(), counted, wrote: wrote.clone(), raw: 0 };
        let t = AsyncRwTransport::<RoleClient, _, _>::new(out, w);
        let mut err = String::new();
        if let Ok(client) = NoRoots.serve(t).await {
            count.store(0, Ordering::Relaxed);
            wrote.store(false, Ordering::Relaxed);
            k.store(kind, Ordering::Relaxed);
            let r = client.call_tool(CallToolRequestParams::new("fast")).await;
            err = format!("{r:?}");
            let _ = client.cancel().await;
        }
        let n = count.load(Ordering::Relaxed);
        let _ = child.start_kill();
        (n, err)
    }
    let (nb, eb) = cut_call(CUT_BEFORE, true).await;
    let (nf, ef) = cut_call(CUT_FULL, true).await;
    let (nh, eh) = cut_call(CUT_HALF, true).await;
    println!("cut before={nb} err={eb}");
    println!("cut full={nf} err={ef}");
    println!("cut half={nh} err={eh}");
    let ok = judge_cut(nb, nf, nh) && eb.contains("TransportSend") && ef.contains("TransportSend") && eh.contains("TransportSend");
    let (nn, en) = cut_call(CUT_FULL, false).await;
    let bad_got = judge_cut(nb, nn, nh);
    let bad = en.contains("TransportSend") && !bad_got;
    println!("cut nocount={nn} err={en} bad_judged={bad_got} expected_bad=false");
    out.push(("nothing_sent_is_told_apart".into(), ok, bad));

    // 6 side requests: good side vs bad server that does not record unsupported replies
    async fn side_run(kind: &str, tag: &str) -> Option<bool> {
        match connect(kind, 1024 * 1024).await {
            Ok(mut c) => {
                let next = call(&mut c, "fast").await.is_ok();
                tokio::time::sleep(Duration::from_millis(500)).await;
                let log = read_log(&c.log);
                let got = next && judge_side(&log);
                println!("side[{tag}] got={got} next={next} log={log:?}");
                let _ = c.child.start_kill();
                Some(got)
            }
            Err(e) => { println!("side[{tag}] connect err={e}"); None }
        }
    }
    let ok = side_run("side", "good").await == Some(true);
    let bad_res = side_run("side-silent", "bad").await;
    let bad_got = bad_res == Some(true);
    let bad = bad_res == Some(false);
    println!("side good={ok} bad_judged={bad_got} expected_bad=false");
    out.push(("requests_we_do_not_support_are_refused".into(), ok, bad));

    // D27 fault challenge: cut after exactly 10 bytes; classification must say "unknown", not "nothing sent"
    fn classify_write_cut(n: usize, err: &str) -> &'static str {
        if err.contains("TransportSend") || err.contains("TransportClosed") {
            if n == 0 { "nothing_sent" } else { "unknown" }
        } else { "other" }
    }
    let (n10, e10) = cut_call(CUT_HALF10, true).await;
    let c10_class = classify_write_cut(n10, &e10);
    let c10_ok = n10 == 10 && c10_class == "unknown";
    let (n_bad, e_bad) = cut_call(CUT_HALF10, false).await;
    let c10_bad_class = classify_write_cut(n_bad, &e_bad);
    let c10_bad_judge = c10_bad_class == "unknown";
    let c10_bad = e_bad.contains("TransportSend") && !c10_bad_judge;
    println!("challenge_cut10 n={n10} class={c10_class} err={e10} bad_n={n_bad} bad_class={c10_bad_class} bad_err={e_bad} bad_judged={c10_bad_judge}");
    out.push(("challenge_write_cut_10".into(), c10_ok, c10_bad));
    out
}

#[tokio::main]
async fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("serve") {
        serve(args.get(2).map(String::as_str).unwrap_or("normal"), args.get(3).map(String::as_str).unwrap_or(""));
        return;
    }
    let target = std::env::var("SYSTEM").or_else(|_| std::env::var("TRIAL_SYSTEM")).unwrap_or_else(|_| "unknown".into());
    println!("mcp trial target={target}");
    let results = run_checks().await;
    let mut fails = 0usize;
    for (name, ok, bad) in &results {
        let all = *ok && *bad;
        if !all { fails += 1; }
        println!("RESULT {name} {}", if all { "ok" } else { "fail" });
        println!("SELFTEST {name} bad={}", if *bad { "caught" } else { "missed" });
    }
    if fails > 0 { std::process::exit(1); }
}
