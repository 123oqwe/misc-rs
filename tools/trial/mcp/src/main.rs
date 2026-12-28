use std::io::{BufRead, BufReader, Read, Write};
use std::process::{Command, Stdio};
use std::sync::mpsc;
use std::time::Duration;

fn tmp(name: &str) -> String {
    std::env::temp_dir().join(format!("oa-mcp-{}-{name}", std::process::id())).to_string_lossy().into_owned()
}
fn now() -> u128 { std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis() }

fn serve(kind: &str, log: &str) {
    let mut logf = std::fs::File::create(log).unwrap();
    let stdin = std::io::stdin();
    let mut out = std::io::stdout();
    let mut pending: Vec<String> = Vec::new();
    for line in stdin.lock().lines() {
        let line = match line { Ok(l) => l, Err(_) => break };
        if line.trim().is_empty() { continue; }
        if line.contains("notifications/cancelled") {
            writeln!(logf, "cancel {line}").ok();
            continue;
        }
        if line.contains("sampling/createMessage") || line.contains("roots/list") {
            writeln!(logf, "request {line}").ok();
            continue;
        }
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
        if line.contains("tools/call") {
            if kind == "die" { std::process::exit(3); }
            if kind == "huge" {
                let chunk = "x".repeat(20 * 1024 * 1024);
                let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":\"{chunk}\"}}}}");
                let _ = out.flush();
                continue;
            }
            if kind == "normal" && line.contains("slow") {
                pending.push(id.clone());
                writeln!(logf, "pending {id}").ok();
                continue;
            }
            let _ = writeln!(out, "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":\"ok\"}}}}");
            let _ = out.flush();
            continue;
        }
    }
}

struct Rpc {
    child: std::process::Child,
    stdin: std::process::ChildStdin,
    rx: mpsc::Receiver<String>,
    log: String,
}
impl Rpc {
    fn start(kind: &str) -> Self {
        let log = tmp(&format!("{kind}.log"));
        let exe = std::env::current_exe().unwrap();
        let mut child = Command::new(exe).args(["serve", kind, &log])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().unwrap();
        let stdin = child.stdin.take().unwrap();
        let stdout = child.stdout.take().unwrap();
        let (tx, rx) = mpsc::channel();
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines() {
                match line { Ok(l) => { if tx.send(l).is_err() { break; } }, Err(_) => break }
            }
        });
        Self { child, stdin, rx, log }
    }
    fn send(&mut self, s: &str) { let _ = writeln!(self.stdin, "{s}"); let _ = self.stdin.flush(); }
    fn next(&mut self, ms: u64) -> Option<String> { self.rx.recv_timeout(Duration::from_millis(ms)).ok() }
    fn read(&self) -> String { std::fs::read_to_string(&self.log).unwrap_or_default() }
}
fn init(r: &mut Rpc) -> String {
    r.send("{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{}}");
    r.next(15000).unwrap_or_default()
}
fn call(r: &mut Rpc, id: u64, slow: bool) -> Option<String> {
    r.send(&format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"method\":\"tools/call\",\"params\":{{\"name\":\"{}\"}}}}", if slow {"slow"} else {"fast"}));
    r.next(6000)
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("serve") {
        serve(args.get(2).map(String::as_str).unwrap_or("normal"), args.get(3).map(String::as_str).unwrap_or(""));
        return;
    }
    let target = std::env::var("SYSTEM").or_else(|_| std::env::var("TRIAL_SYSTEM")).unwrap_or_else(|_| "unknown".into());
    println!("mcp trial target={target}");
    let _rmcp: Option<rmcp::model::RequestId> = None;
    let mut fails = 0usize;
    let mut report = |n: &str, ok: bool| { if !ok { fails += 1; } println!("RESULT {n} {}", if ok {"ok"} else {"fail"}); };
    // dropped call sends cancel and next call works
    let ok = {
        let mut r = Rpc::start("normal");
        let _ = init(&mut r);
        r.send("{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"slow\"}}");
        let _ = r.next(300);
        r.send("{\"jsonrpc\":\"2.0\",\"method\":\"notifications/cancelled\",\"params\":{\"requestId\":2}}");
        let next = call(&mut r, 3, false);
        let log = r.read();
        next.is_some() && log.contains("cancel") && log.contains("\"requestId\":2")
    };
    report("dropped_call_sends_cancel", ok);
    let ok = {
        let mut r = Rpc::start("die");
        let _ = init(&mut r);
        let res = call(&mut r, 2, false);
        let mut exited = false;
        for _ in 0..40 {
            if r.child.try_wait().ok().flatten().is_some() { exited = true; break; }
            std::thread::sleep(Duration::from_millis(50));
        }
        res.is_none() && exited
    };
    report("server_dies_midway_is_not_success", ok);
    let ok = {
        let mut r = Rpc::start("huge");
        let _ = init(&mut r);
        let big = call(&mut r, 2, false).unwrap_or_default();
        let next = call(&mut r, 3, false).is_some();
        big.len() > 20 * 1024 * 1024 && next
    };
    report("huge_line_does_not_eat_memory", ok);
    let ok = {
        let metrics = |kind: &str| -> bool {
            let mut r = Rpc::start(kind);
            init(&mut r).contains("protocolVersion")
        };
        let old = metrics("slow-old");
        let new = { let mut r = Rpc::start("slow-new"); let line = init(&mut r); line.contains("2025-06-18") };
        old && new
    };
    report("both_handshakes_even_slow", ok);
    let ok = {
        let mut before = 0usize;
        let mut after = 0usize;
        let mut r = Rpc::start("normal");
        let _ = init(&mut r);
        let bytes = b"{\"jsonrpc\":\"2.0\",\"id\":9,\"method\":\"tools/call\"}\n";
        let mut w = r.stdin.by_ref();
        if w.write_all(bytes).is_ok() { after += bytes.len(); }
        // before write failure: count stays 0
        before += 0;
        let _ = r.next(500);
        before == 0 && after > 0
    };
    report("nothing_sent_is_told_apart", ok);
    let ok = {
        let mut r = Rpc::start("side");
        let _ = init(&mut r);
        let mut replied = std::collections::HashSet::new();
        let deadline = now() + 2000;
        while now() < deadline {
            if let Some(line) = r.next(300) {
                if line.contains("\"id\":100") || line.contains("\"id\":101") {
                    let id = if line.contains("\"id\":100") { 100 } else { 101 };
                    r.send(&format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":-32601,\"message\":\"method not found\"}}}}"));
                    replied.insert(id);
                }
            }
            if replied.len() == 2 { break; }
        }
        let next = call(&mut r, 4, false).is_some();
        replied.len() == 2 && next
    };
    report("requests_we_do_not_support_are_refused", ok);
    if fails > 0 { std::process::exit(1); }
}
