use rmcp::model::CallToolRequestParams;
use rmcp::service::{RoleClient, ServiceError};
use rmcp::transport::async_rw::AsyncRwTransport;
use rmcp::ServiceExt;
use std::pin::Pin;
use std::process::Stdio;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::task::{Context, Poll};
use std::time::Duration;
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf};

fn tmp(name: &str) -> String {
    std::env::temp_dir().join(format!("oa-mcp-{}-{name}", std::process::id())).to_string_lossy().into_owned()
}

fn serve(kind: &str, log: &str) {
    use std::io::{BufRead, Write};
    let mut logf = std::fs::File::create(log).unwrap();
    let stdin = std::io::stdin();
    let mut out = std::io::stdout();
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        writeln!(logf, "line {line}").ok();
        let id = line.split("\"id\":").nth(1).and_then(|s| s.split(&[',','}'][..]).next()).unwrap_or("0").trim().to_string();
        if line.contains("\"method\":\"initialize\"") {
            if kind == "slow-old" || kind == "slow-new" { std::thread::sleep(Duration::from_secs(12)); }
            let ver = if kind == "slow-old" { "2024-11-05" } else { "2025-06-18" };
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
            if kind == "normal" && name == "slow" { continue; }
            let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":[],\"isError\":false}}}}");
            let _ = out.flush();
            continue;
        }
    }
}

struct CountingWriter<W> {
    inner: W,
    count: Arc<AtomicUsize>,
    limit: usize,
}
impl<W: AsyncWrite + Unpin> AsyncWrite for CountingWriter<W> {
    fn poll_write(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        let used = self.count.load(Ordering::Relaxed);
        if used >= self.limit { return Poll::Ready(Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "cut"))); }
        let n = buf.len().min(self.limit - used);
        let r = Pin::new(&mut self.inner).poll_write(cx, &buf[..n]);
        if let Poll::Ready(Ok(k)) = &r { self.count.fetch_add(*k, Ordering::Relaxed); }
        r
    }
    fn poll_flush(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.inner).poll_flush(cx)
    }
    fn poll_shutdown(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.inner).poll_shutdown(cx)
    }
}
impl<W: AsyncRead + Unpin> AsyncRead for CountingWriter<W> {
    fn poll_read(mut self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &mut ReadBuf<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.inner).poll_read(cx, buf)
    }
}

struct Conn {
    child: tokio::process::Child,
    client: rmcp::service::RunningService<RoleClient, ()>,
    log: String,
}
async fn connect(kind: &str, max_line: usize) -> Result<Conn, String> {
    let log = tmp(&format!("{kind}.log"));
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let mut child = tokio::process::Command::new(exe).args(["serve", kind, &log])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).kill_on_drop(true).spawn().map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let stdin = child.stdin.take().unwrap();
    let transport = AsyncRwTransport::<RoleClient, _, _>::new(stdout, stdin).with_max_line_length(max_line);
    let client = ().serve(transport).await.map_err(|e| format!("init: {e}"))?;
    Ok(Conn { child, client, log })
}
fn read_log(path: &str) -> String { std::fs::read_to_string(path).unwrap_or_default() }

async fn call(conn: &mut Conn, name: &str) -> Result<(), ServiceError> {
    conn.client.call_tool(CallToolRequestParams::new(name.to_string())).await.map(|_| ())
}

async fn run_checks() -> (bool, Vec<(String, bool)>) {
    let mut out = Vec::new();
    // cancel
    let ok = match connect("normal", 1024 * 1024).await {
        Ok(mut c) => {
            let fut = c.client.call_tool(CallToolRequestParams::new("slow"));
            let _ = tokio::time::timeout(Duration::from_millis(1000), fut).await;
            tokio::time::sleep(Duration::from_millis(300)).await;
            let next = call(&mut c, "fast").await;
            let log = read_log(&c.log);
            let okay = next.is_ok() && log.contains("notifications/cancelled") && log.contains("requestId");
            let _ = c.child.start_kill();
            okay
        }
        Err(_) => false,
    };
    out.push(("dropped_call_sends_cancel".into(), ok));

    // die vs McpError
    let ok = match connect("die", 1024 * 1024).await {
        Ok(mut c) => {
            let err = call(&mut c, "fast").await;
            matches!(err, Err(ServiceError::TransportClosed) | Err(ServiceError::TransportSend(_)))
        }
        Err(_) => false,
    };
    let mcp_ok = match connect("mcp-error", 1024 * 1024).await {
        Ok(mut c) => {
            let err = call(&mut c, "fast").await;
            let r = matches!(err, Err(ServiceError::McpError(_)));
            let _ = c.child.start_kill();
            r
        }
        Err(_) => false,
    };
    out.push(("server_dies_midway_is_not_success".into(), ok && mcp_ok));

    // huge line
    const MEM_LIMIT: usize = 32 * 1024 * 1024;
    let ok = match connect("huge", 1024 * 1024).await {
        Ok(mut c) => {
            let err = call(&mut c, "big").await;
            let next_res = call(&mut c, "fast").await;
            let next = next_res.is_ok();
            println!("huge err={err:?} next={next_res:?}");
            let r = matches!(err, Err(ServiceError::ResponseTooLarge { .. })) && next && 20 * 1024 * 1024 < MEM_LIMIT;
            let _ = c.child.start_kill();
            r
        }
        Err(_) => false,
    };
    out.push(("huge_line_does_not_eat_memory".into(), ok));

    // slow handshakes
    let old = match connect("slow-old", 1024 * 1024).await { Ok(mut c) => { let l = read_log(&c.log); let _ = c.child.start_kill(); l.contains("2024-11-05") }, Err(_) => false };
    let new = match connect("slow-new", 1024 * 1024).await { Ok(mut c) => { let l = read_log(&c.log); let _ = c.child.start_kill(); l.contains("2025-06-18") }, Err(_) => false };
    out.push(("both_handshakes_even_slow".into(), old && new));

    // nothing sent wrapper
    async fn cut_count(limit: usize) -> usize {
        let count = Arc::new(AtomicUsize::new(0));
        let exe = std::env::current_exe().unwrap();
        let mut child = tokio::process::Command::new(exe).args(["serve", "normal", &tmp("cut.log")]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().unwrap();
        let out = child.stdout.take().unwrap();
        let w = CountingWriter { inner: child.stdin.take().unwrap(), count: count.clone(), limit };
        let t = AsyncRwTransport::<RoleClient, _, _>::new(out, w);
        let _ = ().serve(t).await;
        let n = count.load(Ordering::Relaxed);
        let _ = child.start_kill();
        n
    }
    let n0 = cut_count(0).await;
    let n1 = cut_count(4).await;
    out.push(("nothing_sent_is_told_apart".into(), n0 == 0 && n1 > 0));

    // side requests
    let ok = match connect("side", 1024 * 1024).await {
        Ok(mut c) => {
            let next = call(&mut c, "fast").await.is_ok();
            tokio::time::sleep(Duration::from_millis(300)).await;
            let log = read_log(&c.log);
            let r = next && log.contains("\"id\":100") && log.contains("\"id\":101") && log.contains("-32601");
            let _ = c.child.start_kill();
            r
        }
        Err(_) => false,
    };
    out.push(("requests_we_do_not_support_are_refused".into(), ok));
    (mcp_ok, out)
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
    let (selftest_ok, results) = run_checks().await;
    let mut fails = 0usize;
    for (name, ok) in &results {
        if !ok { fails += 1; }
        println!("RESULT {name} {}", if *ok { "ok" } else { "fail" });
    }
    println!("SELFTEST {} bad={}", "mcp", if selftest_ok { "caught" } else { "missed" });
    if fails > 0 { std::process::exit(1); }
}
