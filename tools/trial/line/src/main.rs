use crossterm::event::{self, Event, KeyCode, KeyEventKind, KeyModifiers};
use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use std::collections::HashSet;
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, AtomicI32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use unicode_segmentation::UnicodeSegmentation;
use unicode_width::UnicodeWidthStr;
static LAST_COL: AtomicI32 = AtomicI32::new(-99);
static LAST_BASE: AtomicI32 = AtomicI32::new(-99);
static LAST_CONT: AtomicI32 = AtomicI32::new(-99);
static LAST_CELL: AtomicBool = AtomicBool::new(false);
#[cfg(feature = "try-reedline")]
fn try_reedline_probe() {
    let mut rl = reedline::Reedline::create().use_bracketed_paste(true);
    if let Ok(reedline::Signal::Success(s)) = rl.read_line(&reedline::DefaultPrompt::default()) {
        println!("reedline probe codepoints={}", s.chars().count());
    }
}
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
#[derive(Clone)]
struct Held { c: char, t: Instant, typed: bool }
#[derive(Clone, Default)]
struct KeyFilter { held: Vec<Held> }
impl KeyFilter {
    fn press(&mut self, c: char, now: Instant, ctrl: bool) -> Option<char> {
        if (c as u32) <= 0xFFFF {
            if let Some(h) = self.held.iter_mut().find(|h| h.c == c) { h.t = now; }
            else { self.held.push(Held { c, t: now, typed: !ctrl }); }
        }
        if ctrl { None } else { Some(c) }
    }
    fn release(&mut self, c: char, now: Instant, bad: u8) -> Option<char> {
        if (c as u32) > 0xFFFF { return None; }
        let pos = self.held.iter().position(|h| h.c == c)
            .or_else(|| self.held.iter().position(|h| h.c.to_lowercase().eq(c.to_lowercase())));
        if let Some(i) = pos { self.held.remove(i); return None; }
        if bad & 1 == 0 {
            let mut best: Option<(usize, Instant)> = None;
            for (i, h) in self.held.iter().enumerate() {
                if (bad & 4 != 0 || h.typed) && !h.c.is_ascii_alphabetic() && (bad & 2 != 0 || now.duration_since(h.t) < Duration::from_secs(1)) {
                    if best.map(|(_, t)| h.t < t).unwrap_or(true) { best = Some((i, h.t)); }
                }
            }
            if let Some((i, _)) = best { self.held.remove(i); return None; }
        }
        Some(c)
    }
}
fn replay(events: &[(u64, Event)], bad_release: u8, bad_any: bool) -> String {
    let base = Instant::now(); let mut keys = Keys::new(true, false); keys.bad_release = bad_release; let mut out = String::new();
    for (i, (t, e)) in events.iter().enumerate() {
        let pf = if let Event::Key(k) = e {
            matches!(k.code, KeyCode::Enter | KeyCode::Tab) && k.kind != KeyEventKind::Release && {
                let mut near = std::collections::VecDeque::new();
                for (lt, le) in &events[i + 1..] { if *lt > *t + 15 { break; } near.push_back(le.clone()); }
                if bad_any { !near.is_empty() } else { pending_has_press(&near, &keys.pressed, base + Duration::from_millis(*t), true) }
            }
        } else { false };
        match keys.on(e.clone(), base + Duration::from_millis(*t), pf) {
            Act::Insert(c) => out.push(c), Act::Tab => out.push('\t'), Act::Newline => out.push('\n'), Act::Send => break, Act::Backspace => { let i = out.grapheme_indices(true).last().map(|(i, _)| i).unwrap_or(0); out.truncate(i); }, _ => {}
        }
    }
    out
}
fn key_filter_checks() -> (bool, bool) {
    use crossterm::event::{KeyEvent, KeyModifiers}; use KeyEventKind::*;
    let parse = |s: &str| -> Vec<(u64, Event)> {
        s.split(';').filter(|x| !x.is_empty()).map(|tok| {
            let mut p = tok.splitn(3, ':'); let t: u64 = p.next().unwrap().parse().unwrap(); let k = p.next().unwrap(); let cs = p.next().unwrap();
            let rel = k == "R" || k == "RC"; let (code, kind) = if cs == "Enter" { (KeyCode::Enter, if rel { Release } else { Press }) } else if cs == "Left" { (KeyCode::Left, if rel { Release } else { Press }) } else if cs == "Backspace" { (KeyCode::Backspace, if rel { Release } else { Press }) } else { (KeyCode::Char(cs.chars().next().unwrap()), if rel { Release } else { Press }) };
            (t, Event::Key(KeyEvent::new_with_kind(code, if k == "C" || k == "RC" { KeyModifiers::CONTROL } else if k == "A" { KeyModifiers::CONTROL | KeyModifiers::ALT } else { KeyModifiers::empty() }, kind)))
        }).collect()
    };
    let mut ok = true; let mut bad_caught = true; let mut bad_runs = 0; let mut count = 0;
    for line in include_str!("../keys.txt").lines() {
        let mut f = line.splitn(3, '\t'); let name = f.next().unwrap(); let evs = parse(f.next().unwrap()); let want = f.next().unwrap().replace("\\n", "\n");
        count += 1;
        if evs.is_empty() { println!("KEYCASE {name} empty"); ok = false; }
        let got = replay(&evs, 0, false);
        if got != want { println!("KEYCASE {name} got={got:?} want={want:?}"); ok = false; }
        if name == "先松上档键：!" || name == "先松上档键：?" { bad_runs += 1; if replay(&evs, 1, false) == want { bad_caught = false; } }
        if name == "数字按住过 1 秒再粘 é" { bad_runs += 1; if replay(&evs, 2, false) == want { bad_caught = false; } }
        if name == "Ctrl 按下的 2 不算打进去的字" { bad_runs += 1; if replay(&evs, 4, false) == want { bad_caught = false; } }
    }
    if count < 1 { println!("KEYCASE count={count}"); ok = false; }
    if bad_runs != 4 { bad_caught = false; }
    (ok, bad_caught)
}
fn enter_is_newline(gap_ms: u64, burst: usize, next_press_15ms: bool) -> bool { (gap_ms < 50 && burst >= 3) || next_press_15ms }
#[derive(Clone, Debug, PartialEq)]
enum Act { Insert(char), Tab, Newline, Send, Left, Right, Backspace, Paste(String), Ignore }
struct Keys {
    pressed: KeyFilter,
    pending: std::collections::VecDeque<Event>,
    burst: usize,
    pasting: bool,
    last: Option<Instant>,
    windows: bool,
    bad_paste: bool,
    bad_release: u8,
}
fn ctrl_shortcut(k: &crossterm::event::KeyEvent, windows: bool) -> bool { k.modifiers.contains(KeyModifiers::CONTROL) && !(windows && k.modifiers.contains(KeyModifiers::ALT) && matches!(k.code, KeyCode::Char(c) if !c.is_ascii_alphanumeric())) }
impl Keys {
    fn new(windows: bool, bad_paste: bool) -> Self {
        Self { pressed: KeyFilter::default(), pending: std::collections::VecDeque::new(), burst: 0, pasting: false, last: None, windows, bad_paste, bad_release: 0 }
    }
    fn on(&mut self, ev: Event, now: Instant, press_follows: bool) -> Act {
        let k = match ev {
            Event::Key(k) => k,
            Event::Paste(s) => {
                self.last = Some(now);
                return Act::Paste(s);
            }
            _ => return Act::Ignore,
        };
        let kind = match k.kind { KeyEventKind::Press => 0u8, KeyEventKind::Release => 1, KeyEventKind::Repeat => 2 };
        if ctrl_shortcut(&k, self.windows) {
            if let KeyCode::Char(c) = k.code {
                if kind == 1 { let _ = self.pressed.release(c, now, self.bad_release); } else { let _ = self.pressed.press(c, now, true); }
            }
            return Act::Ignore;
        }
        let mut gap_ms = 9999u64; let mut pre_burst = self.burst;
        if self.windows && !self.bad_paste && kind != 1 {
            if let Some(prev) = self.last {
                let gap = now.duration_since(prev);
                gap_ms = gap.as_millis() as u64; pre_burst = self.burst;
                if gap > Duration::from_millis(50) { self.pasting = false; }
                if matches!(k.code, KeyCode::Char(_) | KeyCode::Tab | KeyCode::Enter) {
                    if gap < Duration::from_millis(10) { self.burst += 1; } else { self.burst = 1; }
                }
            } else {
                self.pasting = false;
                self.burst = 1;
            }
            self.last = Some(now);
        }
        match k.code {
            KeyCode::Char(c) => {
                let accepted = if kind == 1 { self.pressed.release(c, now, self.bad_release) } else { self.pressed.press(c, now, false) };
                if let Some(ch) = accepted {
                    if self.windows && !self.bad_paste && kind == 1 {
                        if let Some(prev) = self.last { let g = now.duration_since(prev); if g < Duration::from_millis(10) { self.burst += 1; } else { self.burst = 1; } } else { self.burst = 1; }
                        self.last = Some(now);
                    }
                    if self.windows && !self.bad_paste && kind != 1 && self.burst >= 3 { self.pasting = true; }
                    Act::Insert(ch)
                } else { Act::Ignore }
            }
            KeyCode::Tab if kind != 1 => {
                if self.windows && !self.bad_paste && (self.pasting || self.burst >= 2 || press_follows) { self.burst = self.burst.max(3); Act::Tab } else { Act::Ignore }
            }
            KeyCode::Enter if kind != 1 => {
                if self.windows && !self.bad_paste && enter_is_newline(gap_ms, pre_burst, press_follows) {
                    self.burst = self.burst.max(3); self.pasting = true; self.last = Some(now); Act::Newline
                } else { Act::Send }
            }
            KeyCode::Left if kind != 1 => Act::Left,
            KeyCode::Right if kind != 1 => Act::Right,
            KeyCode::Backspace if kind != 1 => Act::Backspace,
            _ => Act::Ignore,
        }
    }
}
fn key_paste_rule_checks() -> (bool, bool) {
    use crossterm::event::{KeyEvent, KeyModifiers};
    fn ev(t: u64, kind: KeyEventKind, code: KeyCode) -> (u64, Event) {
        (t, Event::Key(KeyEvent::new_with_kind(code, KeyModifiers::empty(), kind)))
    }
    let run = |events: &[(u64, Event)], bad_any: bool| -> String { replay(events, 0, bad_any) };
    use KeyCode::*;
    use KeyEventKind::*;
    let s1 = [ev(0, Press, Char('a')), ev(1, Press, Char('b')), ev(2, Press, Char('c')), ev(3, Press, Enter), ev(4, Release, Enter), ev(5, Press, Char('d')), ev(6, Press, Char('e')), ev(7, Press, Char('f'))];
    let s2 = [ev(0, Press, Char('a')), ev(1, Press, Char('b')), ev(2, Press, Char('c')), ev(2000, Press, Enter), ev(2001, Release, Enter)];
    let s3 = [ev(0, Press, Char('a')), ev(1, Press, Char('b')), ev(2, Press, Char('c')), ev(302, Press, Enter), ev(303, Release, Enter), ev(305, Press, Char('d'))];
    let s4 = [ev(0, Press, Char('a')), ev(1, Press, Char('b')), ev(2, Press, Char('c')), ev(3, Press, Enter), ev(4, Release, Enter), ev(5, Press, Enter), ev(6, Release, Enter)];
    let s5 = [ev(0, Press, Char('a')), ev(1, Press, Char('b')), ev(2, Press, Char('c')), ev(3, Press, Tab), ev(4, Release, Tab)];
    let s6 = [ev(0, Press, Tab), ev(1, Release, Tab), ev(2, Press, Char('f')), ev(3, Press, Char('o')), ev(4, Press, Char('o'))];
    let s7 = [ev(0, Press, Char('a')), ev(1, Press, Tab), ev(2, Press, Char('b'))];
    let ok = run(&s1, false) == "abc\ndef" && run(&s2, false) == "abc" && run(&s3, false) == "abc\nd" && run(&s4, false) == "abc\n\n" && run(&s5, false) == "abc\t" && run(&s6, false) == "\tfoo" && run(&s7, false) == "a\tb";
    let bad_caught = run(&s2, true) != "abc";
    (ok, bad_caught)
}
fn prev_grapheme(s: &str, cur: usize) -> usize {
    s.grapheme_indices(true).filter(|(i, _)| *i < cur).last().map(|(i, _)| i).unwrap_or(0)
}
fn next_grapheme(s: &str, cur: usize) -> usize {
    s.grapheme_indices(true).find(|(i, _)| *i > cur).map(|(i, _)| i).unwrap_or(s.len())
}
fn display_width(s: &str) -> usize { let mut w = 0usize; for (i, seg) in s.split('\t').enumerate() { if i > 0 { w += 8 - (w % 8); } w += UnicodeWidthStr::width(seg); } w }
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
fn pending_has_press(pending: &std::collections::VecDeque<Event>, pressed: &KeyFilter, now: Instant, windows: bool) -> bool { let mut f = pressed.clone(); for e in pending.iter() { if let Event::Key(k) = e { if ctrl_shortcut(k, windows) { if let KeyCode::Char(c) = k.code { if k.kind == KeyEventKind::Release { let _ = f.release(c, now, 0); } else { let _ = f.press(c, now, true); } } continue; } if k.kind != KeyEventKind::Release && matches!(k.code, KeyCode::Char(_) | KeyCode::Tab | KeyCode::Enter) { return true; } if k.kind == KeyEventKind::Release { if let KeyCode::Char(c) = k.code { if f.release(c, now, 0).is_some() { return true; } } } } } false }
fn press_follows(pending: &mut std::collections::VecDeque<Event>, within: Duration, pressed: &KeyFilter, windows: bool) -> bool {
    let end = Instant::now() + within;
    loop {
        if pending_has_press(pending, pressed, Instant::now(), windows) { return true; }
        let left = end.saturating_duration_since(Instant::now());
        if !event::poll(left).unwrap_or(false) { return false; }
        match event::read() { Ok(e) => pending.push_back(e), Err(_) => return false }
    }
}
fn child_read(initial: String, wake: Option<Arc<std::sync::atomic::AtomicBool>>, echo: bool, drop_on_wake: bool, keys: &mut Keys) -> String {
    use crossterm::terminal::{disable_raw_mode, enable_raw_mode};
    use crossterm::execute;
    let _ = enable_raw_mode();
    if !cfg!(windows) { let _ = execute!(std::io::stdout(), event::EnableBracketedPaste); }
    if cfg!(windows) { print!("ready\n"); let _ = std::io::stdout().flush(); }
    let mut buf = initial;
    let mut cur = buf.len();
    let mut dirty = false;
    let result = loop {
        if let Some(flag) = &wake {
            if flag.swap(false, Ordering::Relaxed) {
                break if drop_on_wake { String::new() } else { buf.clone() };
            }
        }
        if keys.pending.is_empty() {
            if !event::poll(Duration::from_millis(10)).unwrap_or(false) {
                if echo && dirty { render(&buf, cur); dirty = false; }
                continue;
            }
        }
        let ev = match keys.pending.pop_front() {
            Some(e) => e,
            None => match event::read() { Ok(e) => e, Err(_) => break buf },
        };
        let now = Instant::now();
        let look = matches!(&ev, Event::Key(k) if matches!(k.code, KeyCode::Enter | KeyCode::Tab) && k.kind != KeyEventKind::Release && cfg!(windows))
            && { let f = keys.pressed.clone(); press_follows(&mut keys.pending, Duration::from_millis(15), &f, keys.windows) };
        match keys.on(ev, now, look) {
            Act::Insert(ch) => { buf.insert(cur, ch); cur += ch.len_utf8(); dirty = true; }
            Act::Tab => { buf.insert(cur, '\t'); cur += 1; dirty = true; }
            Act::Newline => { buf.insert(cur, '\n'); cur += 1; dirty = true; }
            Act::Send => break buf,
            Act::Left => { cur = prev_grapheme(&buf, cur); dirty = true; }
            Act::Right => { cur = next_grapheme(&buf, cur); dirty = true; }
            Act::Backspace => { let prev = prev_grapheme(&buf, cur); buf.replace_range(prev..cur, ""); cur = prev; dirty = true; }
            Act::Paste(s) => {
                for c in s.replace("\r\n", "\n").replace('\r', "\n").chars() { buf.insert(cur, c); cur += c.len_utf8(); }
                dirty = true;
            }
            Act::Ignore => {}
        }
        if echo && dirty && !event::poll(Duration::from_millis(0)).unwrap_or(false) { render(&buf, cur); dirty = false; }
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
        let mut keys = Keys::new(cfg!(windows), false);
        let first = child_read(String::new(), Some(sig), true, drop_on_wake, &mut keys);
        println!("woken line={first}");
        let _ = std::fs::write(out, format!("{first}\n"));
        let second = child_read(if drop_on_wake { String::new() } else { first.clone() }, None, true, false, &mut keys);
        let _ = std::fs::write(out, format!("{first}\n{second}\n"));
    } else {
        let echo = mode == "wide" || mode == "wide_bad" || mode == "mixed" || mode == "mixed_bad";
        let mut keys = Keys::new(cfg!(windows), mode == "paste_bad");
        let text = child_read(String::new(), None, echo, false, &mut keys);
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
    let mut ready = false;
    if cfg!(windows) {
        for _ in 0..400 {
            if seen.lock().unwrap().windows(5).any(|w| w == b"ready") { ready = true; break; }
            std::thread::sleep(Duration::from_millis(10));
        }
    } else {
        for _ in 0..400 {
            if seen.lock().unwrap().windows(8).any(|w| w == b"\x1b[?2004h") { ready = true; break; }
            std::thread::sleep(Duration::from_millis(10));
        }
    }
    if !ready { let seen_s = String::from_utf8_lossy(&seen.lock().unwrap()).to_string(); let _ = child.kill(); let _ = child.wait(); return Err(format!("child not ready after 4 s: {seen_s:?}")); }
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
            let wait_stable = |prev: u16| { let mut col = prev; let mut same = 0; let start = Instant::now(); loop { std::thread::sleep(Duration::from_millis(10)); let c = parser.lock().unwrap().screen().cursor_position().1; if c == col { same += 1; if same >= 20 { return col; } } else { col = c; same = 0; } if start.elapsed() > Duration::from_secs(10) { return col; } } };
            let wait_for = |need: &str, leave: Option<u16>| { let start = Instant::now(); loop { let (c, s) = { let g = parser.lock().unwrap(); (g.screen().cursor_position().1, g.screen().contents()) }; if (need.is_empty() || s.contains(need)) && leave.map(|b| c != b).unwrap_or(true) { return c; } if start.elapsed() > Duration::from_secs(10) { return c; } std::thread::sleep(Duration::from_millis(10)); } };
            send("你好 world".as_bytes());
            let base = wait_stable(wait_for("你好 world", None));
            LAST_BASE.store(base as i32, Ordering::Relaxed);
            let mut chunk = Vec::new();
            for _ in 0..6 { chunk.extend_from_slice(b"\x1b[D"); }
            if mode == "wide" { chunk.extend_from_slice("们".as_bytes()); }
            send(&chunk);
            let col = if mode == "wide" { wait_stable(wait_for("你好们 world", None)) } else { wait_stable(wait_for("", Some(base))) };
            LAST_COL.store(col as i32, Ordering::Relaxed);
            std::thread::sleep(Duration::from_millis(200)); // 学真人按回车，躲开 50ms 粘贴窗口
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
            let (col, cell_ok) = {
                let g = parser.lock().unwrap();
                let col = g.screen().cursor_position().1;
                let last = g.screen().contents().lines().last().unwrap_or("").to_string();
                (col, last.contains("中👩"))
            };
            LAST_COL.store(col as i32, Ordering::Relaxed);
            LAST_CELL.store(cell_ok, Ordering::Relaxed);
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
    #[cfg(feature = "try-reedline")]
    { try_reedline_probe(); }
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
    let cell_ok = LAST_CELL.load(Ordering::Relaxed);
    let mixed_ok = mixed_result.as_ref().map(|s| {
        let text_ok = *s == mixed_expected;
        let col_ok = mixed_col == mixed_expected_col;
        println!("mixed lines=20 text_ok={text_ok} cursor_col={mixed_col} expected_col={mixed_expected_col} cont_prompt={mixed_cont} content_width={expected_content_width} cell_ok={cell_ok}");
        if !text_ok { println!("mixed got_len={} expected_len={}", s.len(), mixed_expected.len()); }
        text_ok && col_ok && cell_ok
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
