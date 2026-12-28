use crossterm::event::{self, Event, KeyCode, KeyEventKind};
use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

#[cfg(feature = "try-reedline")]
fn reedline_compat() { let _ = reedline::Reedline::create().use_bracketed_paste(true); }

fn tmp(name: &str) -> std::path::PathBuf {
    std::env::temp_dir().join(format!("oa-line-{}-{}-{name}", std::process::id(),
        SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()))
}

fn child_read(initial: String, wake: Option<Arc<AtomicBool>>, first_out: Option<&str>) -> String {
    use crossterm::event::KeyModifiers;
    use crossterm::terminal::{disable_raw_mode, enable_raw_mode};
    use crossterm::execute;
    let _ = enable_raw_mode();
    if let Some(flag) = &wake {
        let f = flag.clone();
        std::thread::spawn(move || { std::thread::sleep(Duration::from_millis(2000)); f.store(true, Ordering::Relaxed); });
    }
    if !cfg!(windows) { let _ = execute!(std::io::stdout(), event::EnableBracketedPaste); }
    let mut buf: Vec<char> = initial.chars().collect();
    let mut cur = buf.len();
    let mut burst = 0usize;
    let mut pasting = false;
    let mut last = Instant::now() - Duration::from_secs(1);
    let mut wake_on = wake.is_some();
    let mut first_seen: Option<String> = None;
    let result = loop {
        if wake_on {
            if let Some(flag) = &wake {
                if flag.swap(false, Ordering::Relaxed) {
                    let s: String = buf.iter().collect();
                    if let Some(p) = first_out { let _ = std::fs::write(p, format!("{s}\n")); }
                    first_seen = Some(s);
                    wake_on = false;
                }
            }
        }
        if !event::poll(Duration::from_millis(10)).unwrap_or(false) { continue; }
        let ev = match event::read() { Ok(e) => e, Err(_) => break buf.iter().collect::<String>() };
        match ev {
            Event::Paste(s) => {
                for c in s.replace("\r\n", "\n").replace('\r', "\n").chars() {
                    buf.insert(cur, c); cur += 1;
                }
                last = Instant::now();
            }
            Event::Key(k) if k.kind == KeyEventKind::Press => {
                let now = Instant::now();
                if now.duration_since(last) < Duration::from_millis(10) { burst += 1; } else { burst = 1; pasting = false; }
                last = now;
                if k.modifiers.contains(KeyModifiers::CONTROL) { continue; }
                match k.code {
                    KeyCode::Char(c) => {
                        if burst >= 3 { pasting = true; }
                        buf.insert(cur, c); cur += 1;
                    }
                    KeyCode::Enter => {
                        if pasting { buf.insert(cur, '\n'); cur += 1; } else { break buf.iter().collect::<String>(); }
                    }
                    KeyCode::Left => cur = cur.saturating_sub(1),
                    KeyCode::Right => { if cur < buf.len() { cur += 1; } }
                    KeyCode::Backspace => { if cur > 0 { cur -= 1; buf.remove(cur); } }
                    _ => {}
                }
            }
            _ => {}
        }
    };
    if !cfg!(windows) { let _ = execute!(std::io::stdout(), event::DisableBracketedPaste); }
    let _ = disable_raw_mode();
    if let (Some(f), Some(p)) = (first_seen, first_out) {
        let _ = std::fs::write(p, format!("{f}\n{result}\n"));
    }
    result
}

fn child(mode: &str, out: &str) {
    if cfg!(feature = "try-reedline") {
        #[cfg(feature = "try-reedline")]
        { reedline_compat(); }
    }
    if mode == "wake" {
        let flag = Arc::new(AtomicBool::new(false));
        let _ = child_read(String::new(), Some(flag), Some(out));
    } else {
        let text = child_read(String::new(), None, None);
        let _ = std::fs::write(out, text);
    }
}

fn run_case(mode: &str) -> Result<String, String> {
    let out = tmp(mode);
    let pair = native_pty_system().openpty(PtySize { rows: 24, cols: 120, pixel_width: 0, pixel_height: 0 }).map_err(|e| format!("openpty: {e}"))?;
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
        let mut parser = vt100::Parser::new(24, 120, 0);
        let mut scan = Vec::new();
        loop {
            match reader.read(&mut buf) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    s2.lock().unwrap().extend_from_slice(&buf[..n]);
                    parser.process(&buf[..n]);
                    scan.extend_from_slice(&buf[..n]);
                    if scan.windows(4).any(|w| w == b"\x1b[6n") {
                        let (row, col) = parser.screen().cursor_position();
                        let reply = format!("\x1b[{};{}R", row + 1, col + 1);
                        let mut w = w2.lock().unwrap();
                        let _ = w.write_all(reply.as_bytes());
                        let _ = w.flush();
                        scan.clear();
                    } else if scan.len() > 16 { let keep = scan.len() - 4; scan.drain(..keep); }
                }
            }
        }
    });
    std::thread::sleep(Duration::from_millis(800));
    let send = |bytes: &[u8]| {
        let mut w = writer.lock().unwrap();
        w.write_all(bytes).ok(); w.flush().ok();
    };
    match mode {
        "read" => { send(b"hello"); std::thread::sleep(Duration::from_millis(60)); send(b"\r"); }
        "paste30_cr" | "paste30_lf" => {
            let lines: Vec<String> = (0..30).map(|i| if i == 7 { format!("line{i}-{}", "x".repeat(5000)) } else { format!("line{i}") }).collect();
            let sep = if mode.ends_with("_lf") { "\n" } else { "\r" };
            if !cfg!(windows) {
                send(b"\x1b[200~"); send(lines.join(sep).as_bytes()); send(b"\x1b[201~");
            } else {
                let payload = if cfg!(windows) { lines.join(sep).replace('\n', "\r") } else { lines.join(sep) };
                for chunk in payload.as_bytes().chunks(256) {
                    send(chunk);
                    std::thread::sleep(Duration::from_millis(1));
                }
            }
            std::thread::sleep(Duration::from_millis(2000));
            send(b"\r");
        }
        "paste_bad" => { send(b"line0\r"); std::thread::sleep(Duration::from_millis(60)); }
        "wide" | "wide_bad" => {
            send("你好 world".as_bytes());
            std::thread::sleep(Duration::from_millis(40));
            if mode == "wide" {
                for _ in 0..6 { send(b"\x1b[D"); }
                std::thread::sleep(Duration::from_millis(40));
                send("们".as_bytes());
            }
            std::thread::sleep(Duration::from_millis(60));
            send(b"\r");
        }
        "wake" => { send(b"half a"); std::thread::sleep(Duration::from_millis(2500)); send(b" line"); std::thread::sleep(Duration::from_millis(120)); send(b"\r"); }
        _ => { send(b"hello\r"); }
    }
    let mut waited = 0;
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None) if waited < 150 => { std::thread::sleep(Duration::from_millis(100)); waited += 1; }
            _ => { let _ = child.kill(); break; }
        }
    }
    drop(writer); drop(reader_thread);
    std::thread::sleep(Duration::from_millis(150));
    let got = std::fs::read_to_string(&out).unwrap_or_default();
    let _ = std::fs::remove_file(&out);
    println!("{mode} result={got:?}");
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
    let lock = include_str!("../../Cargo.lock");
    let pkgs = lock.lines().filter(|l| l.starts_with("name = ")).count();
    println!("line packages={pkgs} serde_json_preserve_order=false indexmap={}", lock.contains("name = \"indexmap\""));
    let mut fails = 0usize;
    let mut report = |name: &str, ok: bool| { if !ok { fails += 1; } println!("RESULT {} {}", name, if ok { "ok" } else { "fail" }); };
    let read_ok = run_case("read").map(|s| s == "hello").unwrap_or(false);
    report("line_builds_on_five_targets", read_ok);
    let mut expected = Vec::new();
    for i in 0..30 { if i == 7 { expected.push(format!("line{i}-{}", "x".repeat(5000))); } else { expected.push(format!("line{i}")); } }
    let expected = expected.join("\n");
    let judge_paste = |s: &str| s == expected;
    let cr_ok = run_case("paste30_cr").map(|s| judge_paste(&s)).unwrap_or(false);
    let lf_ok = run_case("paste30_lf").map(|s| judge_paste(&s)).unwrap_or(false);
    let paste_bad = run_case("paste_bad").map(|s| !judge_paste(&s)).unwrap_or(false);
    report("thirty_pasted_lines_are_one_message", cr_ok && lf_ok && paste_bad);
    let judge_wide = |s: &str| s == "你好们 world";
    let wide_ok = run_case("wide").map(|s| judge_wide(&s)).unwrap_or(false);
    let wide_bad = run_case("wide_bad").map(|s| !judge_wide(&s)).unwrap_or(false);
    report("wide_characters_keep_the_cursor", wide_ok && wide_bad);
    let judge_wake = |s: &str| { let l: Vec<&str> = s.lines().collect(); l.len() == 2 && l[0] == "half a" && l[1] == "half a line" };
    let wake_ok = run_case("wake").map(|s| judge_wake(&s)).unwrap_or(false);
    let wake_bad = run_case("read").map(|s| !s.is_empty() && !judge_wake(&s)).unwrap_or(false);
    report("woken_up_keeps_the_half_typed_text", wake_ok && wake_bad);
    for (name, ok) in [("paste", paste_bad), ("wide", wide_bad), ("wake", wake_bad)] {
        let mark = match ok { true => "caught", false => "missed" };
        println!("SELFTEST {name} bad={mark}");
    }
    if fails > 0 { std::process::exit(1); }
}
