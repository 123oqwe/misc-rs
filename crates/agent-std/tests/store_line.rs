//! jsonl 行格式和扫描（STD3、D2、G12、D1）：文件名、编码一行、认坏行和半行、sha256
//! （`08-std-store-env.md#jsonl-line`、`#jsonl-scan`）。

use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{Event, SessionId};
use agent_std::store::jsonl_line::{
    blob_dir, encode_line, lock_file, log_file, scan, sha256_hex, LogScan,
};

const EXAMPLE_LINE: &str = r#"{"v":1,"first":1,"events":[{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}},{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}]}"#;

const E1_JSON: &str = r#"{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}}"#;

const E2_JSON: &str = r#"{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}"#;

fn e1() -> Event {
    serde_json::from_str(E1_JSON).expect("parse e1")
}

fn e2() -> Event {
    serde_json::from_str(E2_JSON).expect("parse e2")
}

fn e3() -> Event {
    let mut event = e2();
    event.seq = 3;
    event
}

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("store-line-{label}-{}-{nanos}", std::process::id());
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

#[test]
fn encode_line_example() {
    let e1 = e1();
    let e2 = e2();
    let expected = format!("{EXAMPLE_LINE}\n");
    assert_eq!(encode_line(1, &[e1, e2]), expected.into_bytes());
}

#[test]
fn file_names() {
    let temp = TempDir::new("names");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let id = SessionId("s1".to_string());
    assert_eq!(log_file(&dir, &id), dir.join("s1.jsonl"));
    assert_eq!(lock_file(&dir, &id), dir.join("s1.lock"));
    assert_eq!(blob_dir(&dir, &id), dir.join("s1.blobs"));
}

#[test]
fn scan_empty() {
    assert_eq!(
        scan(b""),
        Ok(LogScan {
            events: vec![],
            last_seq: 0,
            valid_len: 0,
        })
    );
}

#[test]
fn scan_two_lines() {
    let e1 = e1();
    let e2 = e2();
    let l1 = encode_line(1, std::slice::from_ref(&e1));
    let l2 = encode_line(2, std::slice::from_ref(&e2));
    let input = [l1.as_slice(), l2.as_slice()].concat();
    assert_eq!(
        scan(&input),
        Ok(LogScan {
            events: vec![e1, e2],
            last_seq: 2,
            valid_len: (l1.len() + l2.len()) as u64,
        })
    );
}

#[test]
fn scan_half_line() {
    let e1 = e1();
    let l1 = encode_line(1, std::slice::from_ref(&e1));
    let input = [l1.as_slice(), b"{\"v\":1,\"fi".as_slice()].concat();
    assert_eq!(
        scan(&input),
        Ok(LogScan {
            events: vec![e1],
            last_seq: 1,
            valid_len: l1.len() as u64,
        })
    );
}

#[test]
fn scan_only_half_line() {
    assert_eq!(
        scan(b"{\"v\":1"),
        Ok(LogScan {
            events: vec![],
            last_seq: 0,
            valid_len: 0,
        })
    );
}

#[test]
fn scan_empty_line() {
    let e1 = e1();
    let e2 = e2();
    let l1 = encode_line(1, &[e1]);
    let l2 = encode_line(2, &[e2]);
    let input = [l1.as_slice(), b"\n", l2.as_slice()].concat();
    assert_eq!(scan(&input), Err("line 2 is empty".to_string()));
}

#[test]
fn scan_bad_json() {
    let e1 = e1();
    let e2 = e2();
    let l1 = encode_line(1, &[e1]);
    let l2 = encode_line(2, &[e2]);
    let input = [l1.as_slice(), b"xyz\n", l2.as_slice()].concat();
    let err = scan(&input).expect_err("bad json line fails");
    assert!(
        err.starts_with("line 2 is not a valid log line: "),
        "unexpected error: {err}"
    );
}

#[test]
fn scan_first_gap() {
    let e2 = e2();
    let l2 = encode_line(2, &[e2]);
    assert_eq!(
        scan(&l2),
        Err("line 1: expected first = 1, found 2".to_string())
    );
}

#[test]
fn scan_first_mismatch_on_later_line() {
    let e1 = e1();
    let l1 = encode_line(1, &[e1]);
    let duplicated = [l1.as_slice(), l1.as_slice()].concat();
    assert_eq!(
        scan(&duplicated),
        Err("line 2: expected first = 2, found 1".to_string())
    );
    let l3 = encode_line(3, &[e3()]);
    let skipped = [l1.as_slice(), l3.as_slice()].concat();
    assert_eq!(
        scan(&skipped),
        Err("line 2: expected first = 2, found 3".to_string())
    );
}

#[test]
fn scan_complete_line_without_newline_is_half_line() {
    let e1 = e1();
    let e2 = e2();
    let l1 = encode_line(1, std::slice::from_ref(&e1));
    let l2 = encode_line(2, std::slice::from_ref(&e2));
    let input = [l1.as_slice(), &l2[..l2.len() - 1]].concat();
    assert_eq!(
        scan(&input),
        Ok(LogScan {
            events: vec![e1],
            last_seq: 1,
            valid_len: l1.len() as u64,
        })
    );
}

#[test]
fn scan_no_events() {
    assert_eq!(
        scan(b"{\"v\":1,\"first\":1,\"events\":[]}\n"),
        Err("line 1 has no events".to_string())
    );
}

#[test]
fn scan_seq_inside_line() {
    let e1 = e1();
    let e3 = e3();
    let line = encode_line(1, &[e1, e3]);
    assert_eq!(
        scan(&line),
        Err("line 1: event 1 has seq 3, expected 2".to_string())
    );
}

#[test]
fn hash_helpers() {
    assert_eq!(
        sha256_hex(b""),
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    );
    assert_eq!(
        sha256_hex(b"abc"),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
}
