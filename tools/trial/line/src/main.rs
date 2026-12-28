use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use std::io::{Read, Write};
use std::sync::atomic::{AtomicI32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

static LAST_COL: AtomicI32 = AtomicI32::new(-99);
static LAST_BASE: AtomicI32 = AtomicI32::new(-99);
static LAST_CONT: AtomicI32 = AtomicI32::new(-99);

fn mixed_lines() -> Vec<String> {
    vec![
        "👩‍👩‍👧‍👦 family emoji".into(),
        "e\u{0301} a\u{0308} n\u{0303} combining".into(),
        "全角，。！？：；（）".into(),
        "مرحبا بالعالم".into(),
        "tab\there\tenglish".into(),
        "😀 smile 👨‍👩‍👧‍👦".into(),
        "e\u{0301}cole cafe\u{0301}".into(),
        "【全角】「引号」".into(),
        "العربية\tmixed English".into(),
        "a\u{0308}o\u{0308}u\u{0308} combining".into(),
        "😀\tzwj 👩\u{200d}💻".into(),
        "，。！？ abc".into(),
        "مرحبا\techo".into(),
        "x\u{0301}y\u{0301}z\u{0301}".into(),
        "full-width！？（）".into(),
        "عربي 😀 text".into(),
        "tab\tstop\tcheck".into(),
        "👩\u{200d}💻 dev".into(),
        "e\u{0301}，عربي 😀 end".into(),
        "mix e\u{0301}，مرحبا 😀 👩\u{200d}💻e\u{0301}م\t！全x".into(),
    ]
}


fn tmp(name: &str) -> std::path::PathBuf {
    std::env::temp_dir().join(format!("oa-line-{}-{}-{name}", std::process::id(),
        SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()))
}

const BURST_GAP: Duration = Duration::from_millis(10);
const BURST_IDLE: Duration = Duration::from_millis(60);

#[derive(Default)]
struct DetState { last: Option<Instant>, fast: usize, burst: bool }
#[derive(Default)]
struct PasteBurst { state: Mutex<DetState> }
impl reedline::PasteBurstHook for PasteBurst {
    fn on_char(&self, _c: char) {
        let mut st = self.state.lock().unwrap();
        let now = Instant::now();
        if st.last.is_some_and(|l| now.duration_since(l) < BURST_GAP) { st.fast += 1; } else { st.fast = 1; }
        st.last = Some(now);
        if st.fast >= 3 { st.burst = true; }
    }
    fn enter_is_newline(&self) -> bool {
        let mut st = self.state.lock().unwrap();
        if st.burst { return true; }
        let now = Instant::now();
        let embedded = st.last.is_some_and(|l| now.duration_since(l) < BURST_GAP);
        if embedded { st.last = Some(now); }
        embedded
    }
    fn is_burst_active(&self) -> bool { self.state.lock().unwrap().burst }
    fn poll_timeout(&self) -> Duration { BURST_IDLE }
    fn settle(&self) {
        let mut st = self.state.lock().unwrap();
        st.last = None; st.fast = 0; st.burst = false;
    }
    fn resolve_burst(&self, _coalesced: &str) -> Option<String> { None }
}

fn child(mode: &str, out: &str, marker: &str) {
    use reedline::{DefaultPrompt, Signal};
    let prompt = DefaultPrompt::default();
    if mode == "wake" || mode == "wake_bad" {
        let sig = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let s2 = sig.clone();
        let marker_path = marker.to_string();
        std::thread::spawn(move || {
            let p = std::path::Path::new(&marker_path);
            for _ in 0..1000 {
                if p.exists() { break; }
                std::thread::sleep(Duration::from_millis(10));
            }
            s2.store(true, Ordering::Relaxed);
        });
        let mut first = reedline::Reedline::create().use_bracketed_paste(true);
        if cfg!(windows) { first = first.with_paste_burst(Arc::new(PasteBurst::default())); }
        first = first.with_break_signal(sig);
        let r1 = first.read_line(&prompt);
        let text = match r1 { Ok(Signal::Success(s)) | Ok(Signal::ExternalBreak(s)) => s, _ => String::new() };
        println!("woken line={text}");
        let _ = std::fs::write(out, format!("{text}\n"));
        let mut second = reedline::Reedline::create().use_bracketed_paste(true);
        if cfg!(windows) { second = second.with_paste_burst(Arc::new(PasteBurst::default())); }
        if mode == "wake" {
            second.run_edit_commands(&[reedline::EditCommand::InsertString(text.clone())]);
        }
        let r2 = second.read_line(&prompt);
        let whole = match r2 { Ok(Signal::Success(s)) => s, _ => String::new() };
        let _ = std::fs::write(out, format!("{text}\n{whole}\n"));
    } else if mode == "diag_raw" {
        let mut bytes = Vec::new();
        let mut one = [0u8; 1];
        let mut stdin = std::io::stdin();
        loop {
            match std::io::Read::read(&mut stdin, &mut one) {
                Ok(0) | Err(_) => break,
                Ok(_) => {
                    if one[0] == b'\r' || one[0] == b'\n' { break; }
                    bytes.push(one[0]);
                }
            }
        }
        let text = String::from_utf8_lossy(&bytes).to_string();
        let cps: Vec<String> = text.chars().map(|c| format!("U+{:04X}", c as u32)).collect();
        let _ = std::fs::write(out, cps.join(" "));
    } else if mode == "diag_crossterm" {
        use crossterm::event::{self, Event, KeyCode, KeyEventKind};
        let _ = crossterm::terminal::enable_raw_mode();
        let mut cps = Vec::new();
        loop {
            match event::read() {
                Ok(Event::Key(k)) => match k.code {
                    KeyCode::Char(c) => {
                        let kind = match k.kind { KeyEventKind::Press => "Press", KeyEventKind::Release => "Release", KeyEventKind::Repeat => "Repeat" };
                        cps.push(format!("{kind}:U+{:04X}", c as u32));
                    }
                    KeyCode::Enter if k.kind == KeyEventKind::Press => break,
                    _ => {}
                },
                Ok(_) => {}
                Err(_) => break,
            }
        }
        let _ = crossterm::terminal::disable_raw_mode();
        let _ = std::fs::write(out, cps.join(" "));
    } else if mode == "diag_crossterm_all" {
        use crossterm::event::{self, Event, KeyCode, KeyEventKind};
        use std::collections::HashSet;
        let _ = crossterm::terminal::enable_raw_mode();
        let mut text = String::new();
        let mut pending: HashSet<char> = HashSet::new();
        loop {
            match event::read() {
                Ok(Event::Key(k)) => match k.code {
                    KeyCode::Char(c) => match k.kind {
                        KeyEventKind::Press => { text.push(c); pending.insert(c); }
                        KeyEventKind::Repeat => { text.push(c); }
                        KeyEventKind::Release => { if !pending.remove(&c) { text.push(c); } }
                    },
                    KeyCode::Enter if k.kind == KeyEventKind::Press => break,
                    _ => {}
                },
                Ok(_) => {}
                Err(_) => break,
            }
        }
        let _ = crossterm::terminal::disable_raw_mode();
        let cps: Vec<String> = text.chars().map(|c| format!("U+{:04X}", c as u32)).collect();
        let _ = std::fs::write(out, cps.join(" "));
    } else if mode == "diag_insert" {
        let mut rl = reedline::Reedline::create();
        if cfg!(windows) { rl = rl.with_paste_burst(Arc::new(PasteBurst::default())); }
        rl.run_edit_commands(&[reedline::EditCommand::InsertString("e\u{0301}👩\u{200d}💻".into())]);
        let r = rl.read_line(&prompt);
        let text = match r { Ok(Signal::Success(s)) => s, _ => String::new() };
        let cps: Vec<String> = text.chars().map(|c| format!("U+{:04X}", c as u32)).collect();
        let _ = std::fs::write(out, cps.join(" "));
    } else {
        let mut rl = reedline::Reedline::create();
        if mode != "paste_bad" { rl = rl.use_bracketed_paste(true); }
        if cfg!(windows) && mode != "paste_bad" { rl = rl.with_paste_burst(Arc::new(PasteBurst::default())); }
        let r = rl.read_line(&prompt);
        let text = match r { Ok(Signal::Success(s)) => s, _ => String::new() };
        let _ = std::fs::write(out, text);
    }
}

fn run_case(mode: &str) -> Result<String, String> {
    let out = tmp(mode);
    let marker = tmp(&format!("{mode}.ready"));
    let pair = native_pty_system().openpty(PtySize { rows: 24, cols: 120, pixel_width: 0, pixel_height: 0 }).map_err(|e| format!("openpty: {e}"))?;
    let mut cmd = CommandBuilder::new(std::env::current_exe().map_err(|e| e.to_string())?);
    cmd.args(["child", mode, out.to_str().unwrap_or(""), marker.to_str().unwrap_or("")]);
    cmd.env("TERM", "xterm-256color");
    let mut child = pair.slave.spawn_command(cmd).map_err(|e| format!("spawn: {e}"))?;
    drop(pair.slave);
    let mut reader = pair.master.try_clone_reader().map_err(|e| format!("reader: {e}"))?;
    let writer = Arc::new(Mutex::new(pair.master.take_writer().map_err(|e| format!("writer: {e}"))?));
    let seen = Arc::new(Mutex::new(Vec::<u8>::new()));
    let (w2, s2) = (writer.clone(), seen.clone());
    let parser = Arc::new(Mutex::new(vt100::Parser::new(24, 120, 0)));
    let p2 = parser.clone();
    let reader_thread = std::thread::spawn(move || {
        let mut buf = [0u8; 2048];
        let mut scan = Vec::new();
        loop {
            match reader.read(&mut buf) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    s2.lock().unwrap().extend_from_slice(&buf[..n]);
                    let mut p = p2.lock().unwrap();
                    p.process(&buf[..n]);
                    scan.extend_from_slice(&buf[..n]);
                    if scan.windows(4).any(|w| w == b"\x1b[6n") {
                        let (row, col) = p.screen().cursor_position();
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
    for _ in 0..80 {
        if seen.lock().unwrap().windows(4).any(|w| w == b"\x1b[6n") { break; }
        std::thread::sleep(Duration::from_millis(50));
    }
    std::thread::sleep(Duration::from_millis(200));
    let send = |bytes: &[u8]| {
        let mut w = writer.lock().unwrap();
        w.write_all(bytes).ok(); w.flush().ok();
    };
    match mode {
        "read" => {
            for b in b"hello" { send(&[*b]); std::thread::sleep(Duration::from_millis(30)); }
            std::thread::sleep(Duration::from_millis(60)); send(b"\r");
        }
        "fast" => {
            for b in b"hello" { send(&[*b]); std::thread::sleep(Duration::from_millis(30)); }
            send(b"\r");
        }
        "paste30_cr" | "paste30_lf" | "paste30_pause" => {
            let lines: Vec<String> = (0..30).map(|i| if i == 7 { format!("line{i}-{}", "x".repeat(5000)) } else { format!("line{i}") }).collect();
            let sep = if mode == "paste30_lf" { "\n" } else { "\r" };
            let payload = if cfg!(windows) { lines.join(sep).replace('\n', "\r") } else { lines.join(sep) };
            if !cfg!(windows) {
                send(b"\x1b[200~");
                let bytes = payload.as_bytes();
                let mid = bytes.len() / 2;
                send(&bytes[..mid]);
                if mode == "paste30_pause" { std::thread::sleep(Duration::from_millis(30)); }
                send(&bytes[mid..]);
                send(b"\x1b[201~");
            } else {
                let chunks: Vec<&[u8]> = payload.as_bytes().chunks(256).collect();
                let mid = chunks.len() / 2;
                for (i, chunk) in chunks.iter().enumerate() {
                    send(chunk);
                    std::thread::sleep(Duration::from_millis(1));
                    if mode == "paste30_pause" && i == mid { std::thread::sleep(Duration::from_millis(30)); }
                }
            }
            std::thread::sleep(Duration::from_millis(2000));
            send(b"\r");
        }
        "paste_bad" => {
            let lines: Vec<String> = (0..30).map(|i| if i == 7 { format!("line{i}-{}", "x".repeat(5000)) } else { format!("line{i}") }).collect();
            let payload = lines.join("\r");
            for chunk in payload.as_bytes().chunks(256) { send(chunk); std::thread::sleep(Duration::from_millis(1)); }
            std::thread::sleep(Duration::from_millis(300));
        }
        "wide" | "wide_bad" => {
            send("你好 world".as_bytes());
            std::thread::sleep(Duration::from_millis(200));
            let base = parser.lock().unwrap().screen().cursor_position().1;
            LAST_BASE.store(base as i32, Ordering::Relaxed);
            let mut chunk = Vec::new();
            for _ in 0..6 { chunk.extend_from_slice(b"\x1b[D"); }
            if mode == "wide" { chunk.extend_from_slice("们".as_bytes()); }
            send(&chunk);
            std::thread::sleep(Duration::from_millis(300));
            let col = parser.lock().unwrap().screen().cursor_position().1;
            LAST_COL.store(col as i32, Ordering::Relaxed);
            send(b"\r");
        }
        "mixed" | "mixed_bad" => {
            let lines = mixed_lines();
            let payload = lines.join("\n");
            let payload = if cfg!(windows) { payload.replace('\n', "\r") } else { payload };
            if !cfg!(windows) {
                send(b"\x1b[200~"); send(payload.as_bytes()); send(b"\x1b[201~");
            } else {
                for chunk in payload.as_bytes().chunks(256) { send(chunk); std::thread::sleep(Duration::from_millis(1)); }
            }
            std::thread::sleep(Duration::from_millis(2000));
            {
                let p = parser.lock().unwrap();
                let (r, c) = p.screen().cursor_position();
                let cont = p.screen().contents();
                let last = cont.lines().last().unwrap_or("");
                let prefix = last.split("mix e").next().unwrap_or("");
                let prefix_w: usize = prefix.chars().count();
                LAST_CONT.store(prefix_w as i32, Ordering::Relaxed);
                println!("mixed before_lefts row={r} col={c} cont_prefix={:?} prefix_w={prefix_w}", prefix);
            }
            let lefts = if mode == "mixed_bad" { 6 } else { 7 };
            for _ in 0..lefts { send(b"\x1b[D"); std::thread::sleep(Duration::from_millis(20)); }
            std::thread::sleep(Duration::from_millis(200));
            send("中".as_bytes());
            std::thread::sleep(Duration::from_millis(300));
            let col = parser.lock().unwrap().screen().cursor_position().1;
            LAST_COL.store(col as i32, Ordering::Relaxed);
            send(b"\r");
        }
        "diag_raw" | "diag_crossterm" | "diag_crossterm_all" | "diag_insert" => {
            if mode != "diag_insert" {
                send("e\u{301}👩\u{200d}💻".as_bytes());
                std::thread::sleep(Duration::from_millis(120));
            }
            send(b"\r");
        }
        "wake" | "wake_bad" => {
            for b in b"half a" { send(&[*b]); std::thread::sleep(Duration::from_millis(30)); }
            let mut seen_half = false;
            for _ in 0..500 {
                if parser.lock().unwrap().screen().contents().contains("half a") { seen_half = true; break; }
                std::thread::sleep(Duration::from_millis(20));
            }
            if !seen_half {
                let _ = child.kill();
                return Err(format!("{mode}: half a not seen on screen"));
            }
            let _ = std::fs::write(&marker, b"ready");
            for _ in 0..100 { if out.exists() { break; } std::thread::sleep(Duration::from_millis(20)); }
            for b in b" line" { send(&[*b]); std::thread::sleep(Duration::from_millis(30)); }
            std::thread::sleep(Duration::from_millis(60)); send(b"\r");
        }
        _ => { send(b"hello\r"); }
    }
    let mut waited = 0;
    let mut timed_out = false;
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None) if waited < 150 => { std::thread::sleep(Duration::from_millis(100)); waited += 1; }
            _ => { let _ = child.kill(); timed_out = true; break; }
        }
    }
    drop(writer); drop(reader_thread);
    std::thread::sleep(Duration::from_millis(150));
    if timed_out { let transcript = String::from_utf8_lossy(&seen.lock().unwrap()).to_string(); println!("{mode} TIMEOUT transcript={:?}", transcript); let _ = std::fs::remove_file(&out); return Err(format!("{mode}: timeout")); }
    let got = std::fs::read_to_string(&out).map_err(|e| format!("{mode}: no output: {e}"))?;
    let _ = std::fs::remove_file(&out);
    let _ = std::fs::remove_file(&marker);
    println!("{mode} result={got:?}");
    Ok(got)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.get(1).map(String::as_str) == Some("child") {
        child(args.get(2).map(String::as_str).unwrap_or("read"), args.get(3).map(String::as_str).unwrap_or(""), args.get(4).map(String::as_str).unwrap_or(""));
        return;
    }
    let target = std::env::var("SYSTEM").or_else(|_| std::env::var("TRIAL_SYSTEM")).unwrap_or_else(|_| "unknown".into());
    println!("line editor trial target={target}");
    let lock = include_str!("../Cargo.lock");
    let pkgs = lock.lines().filter(|l| l.starts_with("name = ")).count();
    let has_serde = lock.lines().any(|l| l.trim() == "name = \"serde_json\"");
    if has_serde { println!("line packages={pkgs} serde_json=present preserve_order={}", lock.contains("name = \"indexmap\"")); }
    else { println!("line packages={pkgs} serde_json=not_in_lock preserve_order=absent"); }
    let mut fails = 0usize;
    let mut report = |name: &str, ok: bool| { if !ok { fails += 1; } println!("RESULT {} {}", name, if ok { "ok" } else { "fail" }); };
    let read_ok = run_case("read").map(|s| s == "hello").unwrap_or(false);
    for dm in ["diag_raw", "diag_crossterm", "diag_insert"] {
        let r = run_case(dm);
        println!("{dm} codepoints={:?}", r.unwrap_or_else(|e| format!("ERR {e}")));
    }
    if cfg!(windows) {
        let expected5 = "U+0065 U+0301 U+1F469 U+200D U+1F4BB";
        let got5 = run_case("diag_crossterm_all").unwrap_or_else(|e| format!("ERR {e}"));
        println!("diag_crossterm_all codepoints={got5:?} expected={expected5:?}");
        report("diag_release_recovery", got5 == expected5);
    }
    report("line_builds_on_five_targets", read_ok);
    let mut expected = Vec::new();
    for i in 0..30 { if i == 7 { expected.push(format!("line{i}-{}", "x".repeat(5000))); } else { expected.push(format!("line{i}")); } }
    let expected = expected.join("\n");
    let judge_paste = |s: &str| s == expected;
    let cr_ok = run_case("paste30_cr").map(|s| judge_paste(&s)).unwrap_or(false);
    let lf_ok = run_case("paste30_lf").map(|s| judge_paste(&s)).unwrap_or(false);
    let pause_ok = run_case("paste30_pause").map(|s| judge_paste(&s)).unwrap_or(false);
    let fast_ok = run_case("fast").map(|s| s == "hello").unwrap_or(false);
    if cfg!(windows) { println!("paste note=Windows only tests CR; LF normalized to CR"); }
    let paste_bad = run_case("paste_bad").map(|s| !judge_paste(&s)).unwrap_or(false);
    report("thirty_pasted_lines_are_one_message", cr_ok && lf_ok && pause_ok && fast_ok && paste_bad);
    let judge_wide_at = |s: &str, col: i32, expected_col: i32| s == "你好们 world" && col == expected_col;
    let (wide_res, base) = {
        let r = run_case("wide");
        (r, LAST_BASE.load(Ordering::Relaxed))
    };
    let wide_ok = wide_res.map(|s| {
        let col = LAST_COL.load(Ordering::Relaxed);
        let expected_col = base - 6 + 2;
        println!("wide cursor col={col} expected={expected_col}");
        judge_wide_at(&s, col, expected_col)
    }).unwrap_or(false);
    let wide_bad = run_case("wide_bad").map(|s| !judge_wide_at(&s, LAST_COL.load(Ordering::Relaxed), base - 6 + 2)).unwrap_or(false);
    let wide_off = !judge_wide_at("你好们 world", LAST_COL.load(Ordering::Relaxed) - 1, base - 6 + 2);
    report("wide_characters_keep_the_cursor", wide_ok && wide_bad && wide_off);
    let mut mixed_lines_expected = mixed_lines();
    *mixed_lines_expected.last_mut().unwrap() = "mix e\u{301}，مرحبا 😀 中👩\u{200d}💻e\u{301}م\t！全x".into();
    let mixed_expected = mixed_lines_expected.join("\n");
    // Cursor after 中 in the last line: "mix " 4 + é 1 + ，2 + مرحبا 5 + space 1 + 😀 2 + space 1 + 中 2 = 18 cells; plus prompt prefix read from screen.
    let expected_content_width = 18usize;
    let mixed_result = run_case("mixed");
    let mixed_cont = LAST_CONT.load(Ordering::Relaxed) as usize;
    let mixed_col = LAST_COL.load(Ordering::Relaxed) as usize;
    let mixed_expected_col = mixed_cont + expected_content_width;
    let mixed_ok = mixed_result.as_ref().map(|s| {
        let text_ok = *s == mixed_expected;
        let col_ok = mixed_col == mixed_expected_col;
        println!("mixed lines=20 text_ok={text_ok} cursor_col={mixed_col} expected_col={mixed_expected_col} cont_prompt={mixed_cont} content_width={expected_content_width}");
        if !text_ok { println!("mixed got_len={} expected_len={}", s.len(), mixed_expected.len()); }
        text_ok && col_ok
    }).unwrap_or(false);
    let mixed_bad_res = run_case("mixed_bad");
    let mixed_bad_col = LAST_COL.load(Ordering::Relaxed) as usize;
    let mixed_bad_judge = mixed_bad_res.as_ref().map(|s| *s == mixed_expected && mixed_bad_col == mixed_expected_col).unwrap_or(false);
    let mixed_bad = mixed_bad_res.is_ok() && !mixed_bad_judge;
    report("challenge_mixed_unicode", mixed_ok && mixed_bad);
    let judge_wake = |s: &str| { let l: Vec<&str> = s.lines().collect(); l.len() == 2 && l[0] == "half a" && l[1] == "half a line" };
    let wake_ok = run_case("wake").map(|s| judge_wake(&s)).unwrap_or(false);
    let wake_bad = run_case("wake_bad").map(|s| !judge_wake(&s)).unwrap_or(false);
    report("woken_up_keeps_the_half_typed_text", wake_ok && wake_bad);
    for (name, ok) in [("paste", paste_bad), ("wide", wide_bad), ("wake", wake_bad), ("challenge_mixed_unicode", mixed_bad)] {
        let mark = match ok { true => "caught", false => "missed" };
        println!("SELFTEST {name} bad={mark}");
    }
    if fails > 0 { std::process::exit(1); }
}
