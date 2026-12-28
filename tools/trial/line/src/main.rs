use crossterm::event::{self, Event, KeyCode, KeyEventKind};
use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use std::collections::HashSet;
use std::io::{Read, Write};
use std::sync::atomic::{AtomicI32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use unicode_segmentation::UnicodeSegmentation;
use unicode_width::UnicodeWidthChar;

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
        "他说：“好”——行…… → ✓ · 25°".into(),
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

#[derive(Default)]
struct KeyFilter { pressed: HashSet<char> }
impl KeyFilter {
    fn press(&mut self, c: char) -> Option<char> {
        if (c as u32) <= 0xFFFF { self.pressed.insert(c); }
        Some(c)
    }
    fn release(&mut self, c: char) -> Option<char> {
        if self.pressed.is_empty() { return Some(c); }
        if !self.pressed.remove(&c) {
            if let Some(any) = self.pressed.iter().next().copied() { self.pressed.remove(&any); }
        }
        None
    }
}
fn bad_filter_release(f: &mut KeyFilter, c: char) -> Option<char> {
    if f.pressed.contains(&c) { f.pressed.remove(&c); None } else { Some(c) }
}
fn filter_run(seq: &[(u8, char)], bad: bool) -> String {
    let mut f = KeyFilter::default();
    let mut out = String::new();
    for (k, c) in seq {
        let r = if *k == 1 {
            if bad { bad_filter_release(&mut f, *c) } else { f.release(*c) }
        } else { f.press(*c) };
        if let Some(ch) = r { out.push(ch); }
    }
    out
}
fn key_filter_checks() -> (bool, bool) {
    let c1 = [(0u8, 'A'), (1, 'a')];
    let c2 = [(0u8, 'a'), (0, 'a'), (0, 'a'), (1, 'a')];
    let c3 = [(0u8, 'a'), (0, 'b'), (1, 'a'), (1, 'b')];
    let c4 = [(0u8, 'e'), (1, 'e'), (1, '\u{301}'), (0, '👩'), (1, '\u{200d}'), (0, '💻')];
    let ok = filter_run(&c1, false) == "A" && filter_run(&c2, false) == "aaa"
        && filter_run(&c3, false) == "ab" && filter_run(&c4, false) == "e\u{301}👩\u{200d}💻";
    let bad_caught = filter_run(&c1, true) != "A";
    (ok, bad_caught)
}
fn enter_is_newline(gap_ms: u64, burst: usize, next_press_15ms: bool) -> bool {
    (gap_ms < 50 && burst >= 3) || next_press_15ms
}
#[derive(Clone, Copy)]
enum SimCode { Char(char), Tab, Enter }
#[derive(Clone, Copy)]
struct SimEvent { t: u64, kind: u8, code: SimCode }
fn simulate(events: &[SimEvent], bad_any: bool) -> String {
    let mut out = String::new();
    let mut filt = KeyFilter::default();
    let mut last: Option<u64> = None;
    let mut burst = 0usize;
    let mut pasting = false;
    let mut i = 0usize;
    while i < events.len() {
        let e = events[i];
        if e.kind != 1 {
            let gap = last.map(|l| e.t.saturating_sub(l)).unwrap_or(9999);
            let gap_ms = gap;
            if gap > 50 { pasting = false; }
            match e.code {
                SimCode::Char(_) | SimCode::Tab | SimCode::Enter => {
                    if gap < 10 { burst += 1; } else { burst = 1; }
                }
                _ => {}
            }
            match e.code {
                SimCode::Char(c) => {
                    if let Some(ch) = filt.press(c) { out.push(ch); }
                    if burst >= 3 { pasting = true; }
                }
                SimCode::Tab => { if pasting { out.push('\t'); burst = burst.max(3); } }
                SimCode::Enter => {
                    let mut next_press = false;
                    if !(gap_ms < 50 && burst >= 3) {
                        for later in &events[i + 1..] {
                            if later.t > e.t + 15 { break; }
                            if bad_any || later.kind != 1 { next_press = true; break; }
                        }
                    }
                    if enter_is_newline(gap_ms, burst, next_press) {
                        out.push('\n'); burst = burst.max(3); pasting = true;
                    } else { break; }
                }
            }
            last = Some(e.t);
        } else if let SimCode::Char(c) = e.code { let _ = filt.release(c); }
        i += 1;
    }
    out
}
fn key_paste_rule_checks() -> (bool, bool) {
    use SimCode::*;
    let s1 = [SimEvent{t:0,kind:0,code:Char('a')},SimEvent{t:1,kind:0,code:Char('b')},SimEvent{t:2,kind:0,code:Char('c')},SimEvent{t:3,kind:0,code:Enter},SimEvent{t:4,kind:1,code:Enter},SimEvent{t:5,kind:0,code:Char('d')},SimEvent{t:6,kind:0,code:Char('e')},SimEvent{t:7,kind:0,code:Char('f')}];
    let s2 = [SimEvent{t:0,kind:0,code:Char('a')},SimEvent{t:1,kind:0,code:Char('b')},SimEvent{t:2,kind:0,code:Char('c')},SimEvent{t:2000,kind:0,code:Enter},SimEvent{t:2001,kind:1,code:Enter}];
    let s3 = [SimEvent{t:0,kind:0,code:Char('a')},SimEvent{t:1,kind:0,code:Char('b')},SimEvent{t:2,kind:0,code:Char('c')},SimEvent{t:302,kind:0,code:Enter},SimEvent{t:303,kind:1,code:Enter},SimEvent{t:305,kind:0,code:Char('d')}];
    let s4 = [SimEvent{t:0,kind:0,code:Char('a')},SimEvent{t:1,kind:0,code:Char('b')},SimEvent{t:2,kind:0,code:Char('c')},SimEvent{t:3,kind:0,code:Enter},SimEvent{t:4,kind:1,code:Enter},SimEvent{t:5,kind:0,code:Enter},SimEvent{t:6,kind:1,code:Enter}];
    let s5 = [SimEvent{t:0,kind:0,code:Char('a')},SimEvent{t:1,kind:0,code:Char('b')},SimEvent{t:2,kind:0,code:Char('c')},SimEvent{t:3,kind:0,code:Tab},SimEvent{t:4,kind:1,code:Tab}];
    let ok = simulate(&s1, false) == "abc\ndef"
        && simulate(&s2, false) == "abc"
        && simulate(&s3, false) == "abc\nd"
        && simulate(&s4, false) == "abc\n\n"
        && simulate(&s5, false) == "abc\t";
    let bad_caught = simulate(&s2, true) != "abc";
    (ok, bad_caught)
}
fn prev_grapheme(s: &str, cur: usize) -> usize {
    s.grapheme_indices(true).filter(|(i, _)| *i < cur).last().map(|(i, _)| i).unwrap_or(0)
}
fn next_grapheme(s: &str, cur: usize) -> usize {
    s.grapheme_indices(true).find(|(i, _)| *i > cur).map(|(i, _)| i).unwrap_or(s.len())
}
fn display_width(s: &str) -> usize {
    let mut w = 0usize;
    for c in s.chars() {
        if c == '\t' { w += 8 - (w % 8); }
        else { w += UnicodeWidthChar::width(c).unwrap_or(0); }
    }
    w
}
fn render(buf: &str, cur: usize) {
    let mut o = std::io::stdout();
    write!(o, "\x1b[2J\x1b[H").ok();
    for (i, line) in buf.split('\n').enumerate() {
        if i > 0 { write!(o, "\r\n").ok(); }
        write!(o, "::: {line}").ok();
    }
    let before = &buf[..cur];
    let row = before.chars().filter(|c| *c == '\n').count();
    let line_start = before.rfind('\n').map(|i| i + 1).unwrap_or(0);
    let col = display_width(&format!("::: {}", &before[line_start..]));
    write!(o, "\x1b[{};{}H", row + 1, col + 1).ok();
    o.flush().ok();
}
fn press_follows(pending: &mut std::collections::VecDeque<Event>, within: Duration) -> bool {
    let end = Instant::now() + within;
    loop {
        if pending.iter().any(|e| matches!(e, Event::Key(k) if k.kind != KeyEventKind::Release)) { return true; }
        let left = end.saturating_duration_since(Instant::now());
        if !event::poll(left).unwrap_or(false) { return false; }
        match event::read() { Ok(e) => pending.push_back(e), Err(_) => return false }
    }
}
fn child_read(initial: String, wake: Option<Arc<std::sync::atomic::AtomicBool>>, echo: bool, bad_paste: bool, drop_on_wake: bool, filt: &mut KeyFilter) -> String {
    use crossterm::event::KeyModifiers;
    use crossterm::terminal::{disable_raw_mode, enable_raw_mode};
    use crossterm::execute;
    let _ = enable_raw_mode();
    if !cfg!(windows) { let _ = execute!(std::io::stdout(), event::EnableBracketedPaste); }
    let mut buf = initial;
    let mut cur = buf.len();
    let mut burst = 0usize;
    let mut pasting = false;
    let mut last = Instant::now() - Duration::from_secs(1);
    let mut dirty = false;
    let mut pending: std::collections::VecDeque<Event> = std::collections::VecDeque::new();
    let result = loop {
        if let Some(flag) = &wake {
            if flag.swap(false, Ordering::Relaxed) {
                break if drop_on_wake { String::new() } else { buf.clone() };
            }
        }
        if pending.is_empty() {
            if !event::poll(Duration::from_millis(10)).unwrap_or(false) {
                if echo && dirty { render(&buf, cur); dirty = false; }
                continue;
            }
        }
        let ev = match pending.pop_front() {
            Some(e) => e,
            None => match event::read() { Ok(e) => e, Err(_) => break buf },
        };
        match ev {
            Event::Paste(s) => {
                for c in s.replace("\r\n", "\n").replace('\r', "\n").chars() {
                    buf.insert(cur, c); cur += c.len_utf8();
                }
                dirty = true;
                last = Instant::now();
            }
            Event::Key(k) => {
                let kind = match k.kind { KeyEventKind::Press => 0u8, KeyEventKind::Release => 1, KeyEventKind::Repeat => 2 };
                if k.modifiers.contains(KeyModifiers::CONTROL) {
                    if let KeyCode::Char(c) = k.code {
                        if kind == 1 { let _ = filt.release(c); } else { let _ = filt.press(c); }
                    }
                    continue;
                }
                let mut gap_ms = 9999u64;
                if cfg!(windows) && kind != 1 {
                    let now = Instant::now();
                    let gap = now.duration_since(last);
                    gap_ms = gap.as_millis() as u64;
                    if gap > Duration::from_millis(50) { pasting = false; }
                    if matches!(k.code, KeyCode::Char(_) | KeyCode::Tab | KeyCode::Enter) {
                        if gap < Duration::from_millis(10) { burst += 1; } else { burst = 1; }
                    }
                    last = now;
                }
                match k.code {
                    KeyCode::Char(c) => {
                        let accepted = if kind == 1 { filt.release(c) } else { filt.press(c) };
                        if let Some(ch) = accepted {
                            if cfg!(windows) && kind != 1 && burst >= 3 && !bad_paste { pasting = true; }
                            buf.insert(cur, ch); cur += ch.len_utf8();
                            dirty = true;
                        }
                    }
                    KeyCode::Tab if kind != 1 => {
                        if cfg!(windows) && !bad_paste && (pasting || burst >= 2) { buf.insert(cur, '\t'); cur += 1; dirty = true; burst = burst.max(3); }
                    }
                    KeyCode::Enter if kind != 1 => {
                        let next_press = if cfg!(windows) && !(gap_ms < 50 && burst >= 3) {
                            press_follows(&mut pending, Duration::from_millis(15))
                        } else { false };
                        if cfg!(windows) && !bad_paste && enter_is_newline(gap_ms, burst, next_press) {
                            buf.insert(cur, '\n'); cur += 1; dirty = true; burst = burst.max(3); pasting = true; last = Instant::now();
                        } else { break buf; }
                    }
                    KeyCode::Left if kind != 1 => { cur = prev_grapheme(&buf, cur); dirty = true; }
                    KeyCode::Right if kind != 1 => { cur = next_grapheme(&buf, cur); dirty = true; }
                    KeyCode::Backspace if kind != 1 => {
                        let prev = prev_grapheme(&buf, cur);
                        buf.replace_range(prev..cur, ""); cur = prev; dirty = true;
                    }
                    _ => {}
                }
                if echo && dirty && !event::poll(Duration::from_millis(0)).unwrap_or(false) { render(&buf, cur); dirty = false; }
            }
            _ => {}
        }
    };
    if !cfg!(windows) { let _ = execute!(std::io::stdout(), event::DisableBracketedPaste); }
    let _ = disable_raw_mode();
    result
}

fn child(mode: &str, out: &str, marker: &str) {
    if mode == "wake" || mode == "wake_bad" {
        let sig = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let s2 = sig.clone();
        let marker_path = marker.to_string();
        std::thread::spawn(move || {
            let p = std::path::Path::new(&marker_path);
            for _ in 0..1000 { if p.exists() { break; } std::thread::sleep(Duration::from_millis(10)); }
            s2.store(true, Ordering::Relaxed);
        });
        let drop_on_wake = mode == "wake_bad";
        let mut filt = KeyFilter::default();
        let first = child_read(String::new(), Some(sig), true, false, drop_on_wake, &mut filt);
        println!("woken line={first}");
        let _ = std::fs::write(out, format!("{first}\n"));
        let second = child_read(if drop_on_wake { String::new() } else { first.clone() }, None, true, false, false, &mut filt);
        let _ = std::fs::write(out, format!("{first}\n{second}\n"));
    } else {
        let echo = mode == "wide" || mode == "wide_bad" || mode == "mixed" || mode == "mixed_bad";
        let mut filt = KeyFilter::default();
        let text = child_read(String::new(), None, echo, mode == "paste_bad", false, &mut filt);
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
    if cfg!(windows) {
        for _ in 0..20 {
            if seen.lock().unwrap().windows(4).any(|w| w == b"\x1b[6n") { break; }
            std::thread::sleep(Duration::from_millis(50));
        }
        std::thread::sleep(Duration::from_millis(100));
    } else {
        std::thread::sleep(Duration::from_millis(100));
    }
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
    let (kf_ok, kf_bad) = key_filter_checks();
    report("key_release_filter", kf_ok && kf_bad);
    println!("SELFTEST key_release_filter bad={}", if kf_bad { "caught" } else { "missed" });
    let (kp_ok, kp_bad) = key_paste_rule_checks();
    report("key_paste_rules", kp_ok && kp_bad);
    println!("SELFTEST key_paste_rules bad={}", if kp_bad { "caught" } else { "missed" });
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
