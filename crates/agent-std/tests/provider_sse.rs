use agent_std::provider::sse::{SseError, SseEvent, SseParser};

fn ev(event: Option<&str>, data: &str, id: Option<&str>) -> SseEvent {
    SseEvent {
        event: event.map(str::to_string),
        data: data.to_string(),
        id: id.map(str::to_string),
    }
}

#[test]
fn two_events_one_chunk() {
    let mut p = SseParser::new(1024);
    assert_eq!(
        p.push(b"event: a\ndata: 1\n\ndata: 2\n\n"),
        Ok(vec![ev(Some("a"), "1", None), ev(None, "2", None)])
    );
}

#[test]
fn one_byte_at_a_time() {
    let mut p = SseParser::new(1024);
    let input = b"event: a\ndata: 1\n\ndata: 2\n\n";
    let mut seen = Vec::new();
    for (index, byte) in input.iter().enumerate() {
        let out = p.push(std::slice::from_ref(byte)).unwrap();
        if index < 17 {
            assert_eq!(out, Vec::new());
        }
        seen.extend(out);
    }
    assert_eq!(seen, vec![ev(Some("a"), "1", None), ev(None, "2", None)]);
}

#[test]
fn multiline_data() {
    let mut p = SseParser::new(1024);
    assert_eq!(
        p.push(b"data: a\ndata: b\n\n"),
        Ok(vec![ev(None, "a\nb", None)])
    );
}

#[test]
fn three_line_endings() {
    let mut p = SseParser::new(1024);
    assert_eq!(p.push(b"data: x\r"), Ok(Vec::new()));
    assert_eq!(
        p.push(b"\n\r\ndata: y\r\rdata: z\n\n"),
        Ok(vec![
            ev(None, "x", None),
            ev(None, "y", None),
            ev(None, "z", None)
        ])
    );
}

#[test]
fn comments_fields_and_spaces() {
    let mut p = SseParser::new(1024);
    assert_eq!(
        p.push(b": keep-alive\n\ndata:x\nid: 7\nretry: 10\nfoo: bar\n\nevent: only\n\ndata\n\n"),
        Ok(vec![ev(None, "x", Some("7")), ev(None, "", None)])
    );
}

#[test]
fn id_nul_ignored_and_not_inherited() {
    let mut p = SseParser::new(1024);
    assert_eq!(
        p.push(b"data: a\nid: 7\n\ndata: b\n\ndata: c\nid: 8\x00x\n\n"),
        Ok(vec![
            ev(None, "a", Some("7")),
            ev(None, "b", None),
            ev(None, "c", None),
        ])
    );
}

#[test]
fn bom_and_split_utf8() {
    let mut p = SseParser::new(1024);
    let mut bytes = vec![0xEF, 0xBB, 0xBF];
    bytes.extend_from_slice("data: 你好\n\n".as_bytes());
    let split = 3 + "data: ".len() + 1;
    assert_eq!(p.push(&bytes[..split]), Ok(Vec::new()));
    assert_eq!(p.push(&bytes[split..]), Ok(vec![ev(None, "你好", None)]));
}

#[test]
fn not_utf8() {
    let mut p = SseParser::new(1024);
    assert_eq!(p.push(b"data: \xff\n\n"), Err(SseError::NotUtf8));
    assert_eq!(p.push(b"data: ok\n\n"), Err(SseError::NotUtf8));
}

#[test]
fn event_too_large() {
    let mut p = SseParser::new(16);
    assert_eq!(
        p.push(b"data: 0123456789abcdef\n"),
        Err(SseError::EventTooLarge { limit: 16 })
    );
    assert_eq!(p.push(b"\n"), Err(SseError::EventTooLarge { limit: 16 }));
    assert_eq!(p.finish(), Err(SseError::EventTooLarge { limit: 16 }));
}

#[test]
fn limit_resets_on_blank_line() {
    let mut p = SseParser::new(16);
    assert_eq!(
        p.push(b"data: 0123456\n\ndata: 0123456\n\n"),
        Ok(vec![ev(None, "0123456", None), ev(None, "0123456", None)])
    );
}

#[test]
fn finish_pending() {
    let mut p = SseParser::new(1024);
    assert_eq!(p.push(b"data: tail"), Ok(Vec::new()));
    assert_eq!(p.finish(), Ok(Some(ev(None, "tail", None))));
    assert_eq!(p.finish(), Ok(None));
}

#[test]
fn finish_nothing_pending() {
    let mut p = SseParser::new(1024);
    assert_eq!(
        p.push(b"data: a\n\nevent: x\n"),
        Ok(vec![ev(None, "a", None)])
    );
    assert_eq!(p.finish(), Ok(None));
}

#[test]
fn unfinished_half_line_counts_toward_limit() {
    let mut p = SseParser::new(16);
    assert_eq!(p.push(b"data: 0123456789"), Ok(Vec::new()));
    assert_eq!(p.push(b"a"), Err(SseError::EventTooLarge { limit: 16 }));

    let mut p = SseParser::new(16);
    assert_eq!(p.push(b": 0123456789abcd"), Ok(Vec::new()));
    assert_eq!(p.push(b"e"), Err(SseError::EventTooLarge { limit: 16 }));
}

fn run(chunks: &[&[u8]]) -> (Vec<SseEvent>, Option<SseError>) {
    let mut parser = SseParser::new(1024);
    let mut frames = Vec::new();
    let mut error = None;
    for chunk in chunks {
        match parser.push(chunk) {
            Ok(events) => frames.extend(events),
            Err(e) => {
                error = Some(e);
                break;
            }
        }
    }
    if error.is_none() {
        match parser.finish() {
            Ok(Some(event)) => frames.push(event),
            Ok(None) => {}
            Err(e) => error = Some(e),
        }
    }
    (frames, error)
}

#[test]
fn valid_frames_survive_a_later_error() {
    let bytes: &[u8] = b"data: 1\n\ndata: 2\n\ndata: 3\n\ndata: \xff\n\n";
    let want_frames = vec![
        ev(None, "1", None),
        ev(None, "2", None),
        ev(None, "3", None),
    ];

    let (frames, error) = run(&[bytes]);
    assert_eq!(frames, want_frames, "one chunk");
    assert_eq!(error, Some(SseError::NotUtf8));

    for cut in 0..=bytes.len() {
        let (frames, error) = run(&[&bytes[..cut], &bytes[cut..]]);
        assert_eq!(frames, want_frames, "cut at {cut}");
        assert_eq!(error, Some(SseError::NotUtf8), "cut at {cut}");
    }

    let per_byte: Vec<&[u8]> = bytes.chunks(1).collect();
    let (frames, error) = run(&per_byte);
    assert_eq!(frames, want_frames, "one byte at a time");
    assert_eq!(error, Some(SseError::NotUtf8));
}
