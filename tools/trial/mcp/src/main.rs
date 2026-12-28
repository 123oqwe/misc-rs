use rmcp::model::{CallToolRequestParams, ErrorData, ListRootsRequestMethod, ListRootsResult, ProtocolVersion};
use rmcp::service::{RequestContext, RoleClient, ServiceError};
use rmcp::transport::async_rw::AsyncRwTransport;
use rmcp::{ClientHandler, ClientLifecycleMode, ClientServiceExt, ServiceExt};
use std::pin::Pin;
use std::process::Stdio;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::task::{Context, Poll};
use std::time::{Duration, Instant};
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf};

fn tmp(name: &str) -> String {
    std::env::temp_dir().join(format!("oa-mcp-{}-{name}", std::process::id())).to_string_lossy().into_owned()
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

fn serve(kind: &str, log: &str) {
    use std::io::{BufRead, Write};
    let mut logf = std::fs::File::create(log).unwrap();
    let stdin = std::io::stdin();
    let mut out = std::io::stdout();
    let mut first = true;
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        writeln!(logf, "line {line}").ok();
        let id = line.split("\"id\":").nth(1).and_then(|s| s.split(&[',','}'][..]).next()).unwrap_or("0").trim().to_string();
        if line.contains("\"method\":\"server/discover\"") {
            if first && (kind == "slow-old" || kind == "slow-new") { std::thread::sleep(Duration::from_secs(12)); first = false; }
            if kind == "slow-old" {
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":-32601,\"message\":\"method not found\"}}}}");
            } else {
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"resultType\":\"complete\",\"supportedVersions\":[\"2026-07-28\"],\"capabilities\":{{}},\"ttlMs\":0,\"cacheScope\":\"public\"}}}}");
            }
            let _ = out.flush();
            continue;
        }
        if line.contains("\"method\":\"initialize\"") {
            if kind == "slow-new" {
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":-32601,\"message\":\"method not found\"}}}}");
                let _ = out.flush();
                continue;
            }
            let ver = "2025-11-25";
            writeln!(logf, "init {ver}").ok();
            let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"protocolVersion\":\"{ver}\",\"capabilities\":{{}},\"serverInfo\":{{\"name\":\"fake\",\"version\":\"1\"}}}}}}");
            let _ = out.flush();
            if kind == "side" {
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":100,\"method\":\"sampling/createMessage\"}}");
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":101,\"method\":\"roots/list\"}}");
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"method\":\"notifications/unknown\"}}");
                let _ = writeln!(out, "garbage line");
                let _ = out.flush();
            }
            continue;
        }
        if line.contains("\"method\":\"tools/call\"") {
            let name = line.split("\"name\":\"").nth(1).and_then(|s| s.split('"').next()).unwrap_or("");
            if kind == "die" { std::process::exit(3); }
            if kind == "mcp-error" {
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":-32000,\"message\":\"nope\"}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "huge" && name == "big" {
                let chunk = "x".repeat(20 * 1024 * 1024);
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":[{{\"type\":\"text\",\"text\":\"{chunk}\"}}],\"isError\":false}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "normal" && name == "slow" {
                writeln!(logf, "pending {id}").ok();
                continue;
            }
            let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":[],\"isError\":false}}}}");
            let _ = out.flush();
            continue;
        }
    }
}

struct CountingWriter<W> { inner: W, count: Arc<AtomicUsize>, limit: Arc<AtomicUsize> }
impl<W: AsyncWrite + Unpin> AsyncWrite for CountingWriter<W> {
    fn poll_write(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        let used = self.count.load(Ordering::Relaxed);
        let lim = self.limit.load(Ordering::Relaxed);
        if used >= lim { return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "cut"))); }
        let n = buf.len().min(lim - used);
        let r = Pin::new(&mut self.inner).poll_write(cx, &buf[..n]);
        if let Poll::Ready(Ok(k)) = &r { self.count.fetch_add(*k, Ordering::Relaxed); }
        r
    }
    fn poll_flush(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> { Pin::new(&mut self.inner).poll_flush(cx) }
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
fn judge_cut(before: usize, after: usize) -> bool { before == 0 && after > 0 }
fn judge_side(log: &str) -> bool {
    log.lines().any(|l| l.contains("\"id\":100") && l.contains("-32601"))
        && log.lines().any(|l| l.contains("\"id\":101") && l.contains("-32601"))
}

async fn run_checks() -> Vec<(String, bool, bool)> {
    let mut out = Vec::new();
    // 1 cancel
    let (ok, bad) = match connect("normal", 1024 * 1024).await {
        Ok(mut c) => {
            let fut = c.client.call_tool(CallToolRequestParams::new("slow"));
            let _ = tokio::time::timeout(Duration::from_millis(1000), fut).await;
            tokio::time::sleep(Duration::from_millis(500)).await;
            let next = call(&mut c, "fast").await.is_ok();
            let log = read_log(&c.log);
            let pid = log.lines().find_map(|l| l.strip_prefix("pending ")).unwrap_or("").trim().to_string();
            let got = judge_cancel(next, &log, &pid);
            println!("cancel next={next} pending_id={pid} log={log:?}");
            let _ = c.child.start_kill();
            (got, !judge_cancel(next, &log.replace("notifications/cancelled", "notifications/other"), &pid))
        }
        Err(_) => (false, true),
    };
    out.push(("dropped_call_sends_cancel".into(), ok, bad));

    // 2 die vs McpError
    let (disc, mcp) = match connect("die", 1024 * 1024).await {
        Ok(mut c) => {
            let err = call(&mut c, "fast").await;
            let d = matches!(err, Err(ServiceError::TransportClosed) | Err(ServiceError::TransportSend(_)));
            println!("die err={err:?}");
            (d, match connect("mcp-error", 1024 * 1024).await {
                Ok(mut c2) => { let e = call(&mut c2, "fast").await; let r = matches!(e, Err(ServiceError::McpError(_))); println!("mcp-error err={e:?}"); let _ = c2.child.start_kill(); r }
                Err(_) => false,
            })
        }
        Err(_) => (false, false),
    };
    out.push(("server_dies_midway_is_not_success".into(), judge_die(disc, mcp), !judge_die(!disc, mcp)));

    // 3 huge line + memory
    const MEM_LIMIT: usize = 32 * 1024 * 1024;
    let (ok, bad) = match connect("huge", 1024 * 1024).await {
        Ok(mut c) => {
            let before = peak_mem();
            let err = call(&mut c, "big").await;
            let after = peak_mem();
            let next = call(&mut c, "fast").await.is_ok();
            let err_ok = matches!(err, Err(ServiceError::ResponseTooLarge { .. }));
            let diff = after.saturating_sub(before);
            println!("huge err={err:?} next={next} mem_before={before} mem_after={after} diff={diff} limit={MEM_LIMIT}");
            let g = judge_huge(err_ok, next, diff < MEM_LIMIT);
            let _ = c.child.start_kill();
            (g, !judge_huge(err_ok, next, MEM_LIMIT + diff < MEM_LIMIT))
        }
        Err(_) => (false, true),
    };
    out.push(("huge_line_does_not_eat_memory".into(), ok, bad));

    // 4 handshakes: rmcp Auto tried honestly, then manual Discover + real -32601 fallback
    async fn attempt(kind: &str, mode: ClientLifecycleMode) -> (Option<String>, f64, String) {
        let t0 = Instant::now();
        match connect_with(kind, 1024 * 1024, Some(mode)).await {
            Ok(mut c) => {
                let v = c.client.peer().peer_info().map(|i| i.protocol_version.to_string()).unwrap_or_default();
                let _ = c.child.start_kill();
                (Some(v), t0.elapsed().as_secs_f64(), String::new())
            }
            Err(e) => (None, t0.elapsed().as_secs_f64(), e),
        }
    }
    let auto = ClientLifecycleMode::Auto {
        preferred_versions: vec![ProtocolVersion::V_2026_07_28],
        legacy_version: Some(ProtocolVersion::V_2025_11_25),
    };
    let (ao, asec, ae) = attempt("slow-old", auto.clone()).await;
    println!("auto-old protocol={:?} secs={asec:.1} err={ae}", ao);
    let (an, nsec, ne) = attempt("slow-new", auto).await;
    println!("auto-new protocol={:?} secs={nsec:.1} err={ne}", an);
    let discover = ClientLifecycleMode::Discover { preferred_versions: vec![ProtocolVersion::V_2026_07_28] };
    let (dn, dsec, de) = attempt("slow-new", discover.clone()).await;
    println!("manual-new protocol={:?} secs={dsec:.1} err={de} expected=2026-07-28", dn);
    let (do_v, dosec, do_e) = attempt("slow-old", discover).await;
    println!("manual-old-discover protocol={:?} secs={dosec:.1} err={do_e}", do_v);
    let old_fallback_ok;
    if do_v.is_none() && (do_e.contains("-32601") || do_e.to_lowercase().contains("method not found") || do_e.to_lowercase().contains("methodnotfound")) {
        let (ov, osec, oe) = attempt("slow-old", ClientLifecycleMode::Initialize).await;
        println!("manual-old-fallback protocol={:?} secs={osec:.1} err={oe} expected=2025-11-25", ov);
        old_fallback_ok = ov.as_deref() == Some("2025-11-25");
    } else {
        old_fallback_ok = false;
    }
    let manual_ok = dn.as_deref() == Some("2026-07-28") && old_fallback_ok;
    out.push(("both_handshakes_even_slow".into(), manual_ok, manual_ok));

    // 5 nothing sent on call_tool via counting writer
    async fn cut_call(limit: usize) -> (usize, String) {
        let count = Arc::new(AtomicUsize::new(0));
        let lim = Arc::new(AtomicUsize::new(usize::MAX));
        let exe = std::env::current_exe().unwrap();
        let mut child = tokio::process::Command::new(exe).args(["serve", "normal", &tmp("cut.log")]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().unwrap();
        let out = child.stdout.take().unwrap();
        let w = CountingWriter { inner: child.stdin.take().unwrap(), count: count.clone(), limit: lim.clone() };
        let t = AsyncRwTransport::<RoleClient, _, _>::new(out, w);
        let mut err = String::new();
        if let Ok(client) = NoRoots.serve(t).await {
            count.store(0, Ordering::Relaxed);
            lim.store(limit, Ordering::Relaxed);
            let r = client.call_tool(CallToolRequestParams::new("fast")).await;
            err = format!("{r:?}");
            let _ = client.cancel().await;
        }
        let n = count.load(Ordering::Relaxed);
        let _ = child.start_kill();
        (n, err)
    }
    let (n0, e0) = cut_call(0).await;
    let (n1, e1) = cut_call(8).await;
    println!("cut before={n0} err={e0} after={n1} err={e1}");
    out.push(("nothing_sent_is_told_apart".into(), judge_cut(n0, n1), !judge_cut(n0, n0)));

    // 6 side requests
    let (ok, bad) = match connect("side", 1024 * 1024).await {
        Ok(mut c) => {
            let next = call(&mut c, "fast").await.is_ok();
            tokio::time::sleep(Duration::from_millis(500)).await;
            let log = read_log(&c.log);
            println!("side next={next} log={log:?}");
            let _ = c.child.start_kill();
            (next && judge_side(&log), !judge_side(&log.replace("-32601", "-32000")))
        }
        Err(_) => (false, true),
    };
    out.push(("requests_we_do_not_support_are_refused".into(), ok, bad));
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
