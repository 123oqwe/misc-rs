use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use std::io::{Read, Write};
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

fn tmp(name: &str) -> std::path::PathBuf {
    std::env::temp_dir().join(format!("oa-line-{}-{}-{name}", std::process::id(),
        SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()))
}

fn child(mode: &str, out: &str) {
    use reedline::{DefaultPrompt, Signal};
    let mut first = reedline::Reedline::create();
    let prompt = DefaultPrompt::default();
    if mode == "wake" {
        let sig = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let s2 = sig.clone();
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_millis(400));
            s2.store(true, std::sync::atomic::Ordering::Relaxed);
        });
        first = first.with_break_signal(sig);
    }
    let r1 = first.read_line(&prompt);
    let mut text = String::new();
    if let Ok(sig) = r1 {
        match sig {
            Signal::Success(s) | Signal::ExternalBreak(s) | Signal::CtrlC(s) => text = s,
            _ => {}
        }
    }
    if mode == "wake" {
        let _ = std::fs::write(out, format!("{text}\n"));
        let mut second = reedline::Reedline::create();
        let r2 = second.read_line(&prompt);
        let tail = match r2 { Ok(Signal::Success(s)) => s, _ => String::new() };
        let _ = std::fs::write(out, format!("{text}\n{text}{tail}\n"));
    } else {
        let _ = std::fs::write(out, text);
    }
}

fn run_case(mode: &str) -> Result<String, String> {
    let out = tmp(mode);
    let pair = native_pty_system().openpty(PtySize { rows: 24, cols: 120, pixel_width: 0, pixel_height: 0 })
        .map_err(|e| format!("openpty: {e}"))?;
    let mut cmd = CommandBuilder::new(std::env::current_exe().map_err(|e| e.to_string())?);
    cmd.args(["child", mode, out.to_str().unwrap_or("")]);
    cmd.env("TERM", "xterm-256color");
    let mut child = pair.slave.spawn_command(cmd).map_err(|e| format!("spawn: {e}"))?;
    drop(pair.slave);
    let mut reader = pair.master.try_clone_reader().map_err(|e| format!("reader: {e}"))?;
    let writer = Arc::new(Mutex::new(pair.master.take_writer().map_err(|e| format!("writer: {e}"))?));
    let seen = Arc::new(Mutex::new(Vec::<u8>::new()));
    let (w2, s2) = (writer.clone(), seen.clone());
    let reader_thread = std::thread::spawn(move || {
        let mut buf = [0u8; 2048];
        loop {
            match reader.read(&mut buf) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    s2.lock().unwrap().extend_from_slice(&buf[..n]);
                    if buf[..n].windows(4).any(|w| w == b"\x1b[6n") {
                        let mut w = w2.lock().unwrap();
                        let _ = w.write_all(b"\x1b[1;1R");
                        let _ = w.flush();
                    }
                }
            }
        }
    });
    std::thread::sleep(Duration::from_millis(250));
    let mut input = Vec::new();
    let mut pause = Duration::from_millis(0);
    match mode {
        "paste30" => {
            let mut lines = Vec::new();
            for i in 0..30 {
                if i == 7 { lines.push(format!("line{i}-{}", "x".repeat(5000))); }
                else { lines.push(format!("line{i}")); }
            }
            input.extend_from_slice(b"\x1b[200~");
            let sep = if cfg!(windows) { "\r" } else { "\n" };
            input.extend_from_slice(lines.join(sep).as_bytes());
            input.extend_from_slice(b"\x1b[201~\r");
        }
        "wide" => {
            input.extend_from_slice("你好 world".as_bytes());
            for _ in 0..6 { input.extend_from_slice(b"\x1b[D"); }
            input.extend_from_slice("们\r".as_bytes());
        }
        "wake" => { input.extend_from_slice(b"half a"); pause = Duration::from_millis(700); }
        _ => input.extend_from_slice(b"hello\r"),
    }
    {
        let mut w = writer.lock().unwrap();
        w.write_all(&input).map_err(|e| format!("write: {e}"))?;
        w.flush().ok();
    }
    if mode == "wake" {
        std::thread::sleep(pause);
        let mut w = writer.lock().unwrap();
        w.write_all(b" line\r").map_err(|e| format!("write2: {e}"))?;
        w.flush().ok();
    }
    let mut waited = 0;
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None) if waited < 150 => { std::thread::sleep(Duration::from_millis(100)); waited += 1; }
            _ => { let _ = child.kill(); break; }
        }
    }
    drop(writer);
    drop(reader_thread);
    std::thread::sleep(Duration::from_millis(150));
    let got = std::fs::read_to_string(&out).unwrap_or_default();
    let _ = std::fs::remove_file(&out);
    let transcript = String::from_utf8_lossy(&seen.lock().unwrap()).to_string();
    println!("{mode} transcript_len={} result={:?}", transcript.len(), got);
    Ok(got)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("child") {
        child(args.get(2).map(String::as_str).unwrap_or("read"), args.get(3).map(String::as_str).unwrap_or(""));
        return;
    }
    let target = std::env::var("SYSTEM").or_else(|_| std::env::var("TRIAL_SYSTEM")).unwrap_or_else(|_| "unknown".into());
    println!("line editor trial target={target}");
    let mut failures = 0usize;
    let mut report = |name: &str, ok: bool| {
        if !ok { failures += 1; }
        println!("RESULT {} {}", name, if ok { "ok" } else { "fail" });
    };
    let build_ok = run_case("read").map(|s| s == "hello").unwrap_or(false);
    report("line_builds_on_five_targets", build_ok);
    let paste_ok = run_case("paste30").map(|s| {
        let lines: Vec<&str> = s.split('\n').collect();
        lines.len() == 30 && lines[7].len() == 5000 + "line7-".len()
    }).unwrap_or(false);
    report("thirty_pasted_lines_are_one_message", paste_ok);
    let wide_ok = run_case("wide").map(|s| s == "你好们 world").unwrap_or(false);
    report("wide_characters_keep_the_cursor", wide_ok);
    let wake_ok = run_case("wake").map(|s| {
        let lines: Vec<&str> = s.lines().collect();
        lines.len() == 2 && lines[0] == "half a" && lines[1] == "half a line"
    }).unwrap_or(false);
    report("woken_up_keeps_the_half_typed_text", wake_ok);
    for (name, ok) in [("paste", paste_ok), ("wide", wide_ok), ("wake", wake_ok)] {
        println!("SELFTEST {} bad={}", name, if ok { "caught" } else { "missed" });
    }
    if failures > 0 { std::process::exit(1); }
}
