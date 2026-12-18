//! 假模型服务器的自测（STD7、D9）：`agent_std::testkit::FakeModelServer` 的每一种应答（SSE 流、出错的 JSON、额外的响应头、
//! 慢速、四种结束方式、按字节给的块、回显请求头），以及记录请求、脚本的账（`remaining()`、`FakeSummary`）、脚本用完、
//! 不认识的请求、并发、端口、停服务器，各走一遍并断言；还有在普通 `#[test]` 里用、测试线程阻塞时用。
//! 客户端用 reqwest（工作区定的特性：`rustls`、`stream`、`json`；不走代理），要看线路上原始字节的地方用 tokio 或标准库的 `TcpStream`。
//!
//! 要带 `testkit` 特性跑：`cargo test -p agent-std --features testkit --test fake_server_selfcheck`。`Cargo.toml` 用
//! `required-features` 声明它：不带特性时 `cargo test -p agent-std` 跳过它，点名 `--test fake_server_selfcheck` 却不带特性会报错。
//!
//! 用的是真套接字和真时间，延迟只有几十到几百毫秒。和时间有关的断言：
//! - 到达时刻只断言下限：从发请求算（服务器一定会等够的时间），也从前一样东西到达算（头、各块是分开发的）。后一种能查出
//!   “睡够总时长再一起发”；它的代价写在那条测试里：客户端读到前一样东西之后被卡住超过半个 `delay_ms` 才会误报。
//! - “这段时间里什么都不来”只用在服务器在测试结束前根本不会发的地方（一分钟的 `head_delay_ms`、`StallAfter`），没有隐含的上限。
//!
//! 每一步网络操作都套着超时（`STEP`）；`start()`、`stop()` 有看门的线程，卡住就带着说明中止测试进程。服务器出毛病时测试
//! 带着说明失败，不会挂住。三个系统都能跑：不看是哪种错（错误种类各系统不同），只看出没出错；没有系统路径、没有信号。

use std::any::Any;
use std::future::Future;
use std::io::{self, Read, Write};
use std::net::SocketAddr;
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use serde_json::json;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;
use tokio::time::{sleep, timeout};

use agent_runtime::Json;
use agent_std::testkit::{
    FakeEnd, FakeModelServer, FakeRequest, FakeSummary, FakeTurn, BAD_REQUEST_BODY,
    ECHO_PLACEHOLDER, MAX_BODY_BYTES, MAX_HEAD_BYTES, SCRIPT_EXHAUSTED_BODY,
};

/// 每一步的上限：超过它就算服务器（或客户端）卡住了，测试带着说明失败。
const STEP: Duration = Duration::from_secs(5);

// ───────────────────────────── 小工具 ─────────────────────────────

/// 在 `STEP` 之内等 `work` 做完；超时就带着 `what` panic，不一直挂着。
async fn within<T>(what: &str, work: impl Future<Output = T>) -> T {
    match timeout(STEP, work).await {
        Ok(value) => value,
        Err(_) => panic!("{what}: nothing after {STEP:?}; the fake server or the client is stuck"),
    }
}

/// 等到 `done()` 成立，每 10 毫秒看一次；`STEP` 之内不成立就 panic。
async fn wait_until(what: &str, done: impl Fn() -> bool) {
    let deadline = Instant::now() + STEP;
    while !done() {
        assert!(
            Instant::now() < deadline,
            "{what}: still not true after {STEP:?}"
        );
        sleep(Duration::from_millis(10)).await;
    }
}

/// 在当前线程上做一件会阻塞的事（`start()`、`stop()`），旁边起一个看门的线程：`STEP` 之内没做完就打印说明并中止
/// 整个测试进程。阻塞的调用没法从外面取消，这样至少不会一直挂着。`work` 自己 panic 时看门的线程也跟着结束。
fn guarded<T>(what: &str, work: impl FnOnce() -> T) -> T {
    let (done, finished) = mpsc::channel::<()>();
    let what = what.to_string();
    let watchdog = thread::spawn(move || {
        if matches!(finished.recv_timeout(STEP), Err(RecvTimeoutError::Timeout)) {
            eprintln!(
                "{what}: not done after {STEP:?}; the fake server is stuck, aborting the test run"
            );
            std::process::abort();
        }
    });
    let value = work();
    drop(done);
    let _ = watchdog.join();
    value
}

/// 起服务器（脚本必须合规）。直接在调用的线程上调，不管那里有没有 tokio 运行时。
fn start(script: Vec<FakeTurn>) -> FakeModelServer {
    guarded("start()", || FakeModelServer::start(script)).expect("start the fake model server")
}

/// 停服务器，交回账；后台出过错的话 `stop()` 会 panic，测试跟着失败。直接在调用的线程上调。
fn stop(server: FakeModelServer) -> FakeSummary {
    guarded("stop()", || server.stop())
}

/// reqwest 客户端：工作区定的特性，不走代理（环境变量里配的代理不能把发往 127.0.0.1 的请求带走）。
fn client() -> reqwest::Client {
    reqwest::Client::builder()
        .no_proxy()
        .build()
        .expect("build a reqwest client")
}

/// 服务器上某个路径的完整地址。
fn url(server: &FakeModelServer, path: &str) -> String {
    format!("{}{path}", server.base_url())
}

/// 服务器的 `主机:端口`，给原始的 `TcpStream` 用。
fn addr_of(server: &FakeModelServer) -> String {
    server
        .base_url()
        .strip_prefix("http://")
        .expect("base_url starts with http://")
        .to_string()
}

/// 发一个请求、拿到响应（有超时）；发不出去就 panic。
async fn send(request: reqwest::RequestBuilder) -> reqwest::Response {
    within("send a request", request.send())
        .await
        .expect("send a request to the fake server")
}

/// 一口气读完响应体，按文字交回（有超时）；读出错就 panic。
async fn text(response: reqwest::Response) -> String {
    within("read the whole body", response.text())
        .await
        .expect("read the body")
}

/// 响应头的值（按文字）；没有就是 `None`。
fn header_of(response: &reqwest::Response, name: &str) -> Option<String> {
    response.headers().get(name).map(|value| {
        value
            .to_str()
            .expect("a printable header value")
            .to_string()
    })
}

/// 一帧一帧读完的响应体：每一帧的内容和收到的时刻（从读之前给的起点算起），以及结尾是正常结束（`Ok`）还是读出错（`Err`）。
struct Body {
    /// 收到的每一帧和它的时刻。
    frames: Vec<(Vec<u8>, Duration)>,
    /// 正常结束是 `Ok`，异常结束（连接在结尾块之前断了）是 `Err`。
    end: Result<(), reqwest::Error>,
}

impl Body {
    /// 全部字节连起来。
    fn bytes(&self) -> Vec<u8> {
        self.frames
            .iter()
            .flat_map(|(bytes, _)| bytes.iter().copied())
            .collect()
    }

    /// 全部字节按 UTF-8 解。
    fn text(&self) -> String {
        String::from_utf8(self.bytes()).expect("the body is UTF-8")
    }

    /// 每一帧结尾处的累计字节数。
    fn frame_ends(&self) -> Vec<usize> {
        let mut total = 0;
        self.frames
            .iter()
            .map(|(bytes, _)| {
                total += bytes.len();
                total
            })
            .collect()
    }

    /// 累计收满 `len` 字节的时刻；没收满是 `None`。
    fn reached(&self, len: usize) -> Option<Duration> {
        let mut total = 0;
        self.frames.iter().find_map(|(bytes, at)| {
            total += bytes.len();
            (total >= len).then_some(*at)
        })
    }
}

/// 一帧一帧读完响应体（每读一帧都有超时），记下每帧收到的时刻（从 `since` 算起）。
async fn read_body(mut response: reqwest::Response, since: Instant) -> Body {
    let mut frames = Vec::new();
    loop {
        match within("read the next piece of the body", response.chunk()).await {
            Ok(Some(bytes)) => frames.push((bytes.to_vec(), since.elapsed())),
            Ok(None) => {
                return Body {
                    frames,
                    end: Ok(()),
                }
            }
            Err(error) => {
                return Body {
                    frames,
                    end: Err(error),
                }
            }
        }
    }
}

/// 原始的一来一回（tokio 的套接字）：连上服务器，把 `pieces` 一段段写进去（段与段之间停 `pause`，关掉 Nagle 让每段单独到），
/// 然后一直读到服务器关连接，交回读到的全部字节（按 UTF-8 解，不合法的字节换掉）。
async fn raw_exchange(addr: &str, pieces: &[&[u8]], pause: Duration) -> String {
    let mut stream = within("connect", TcpStream::connect(addr))
        .await
        .expect("connect to the fake server");
    stream.set_nodelay(true).expect("turn off Nagle");
    for piece in pieces {
        within("write a piece of the request", stream.write_all(piece))
            .await
            .expect("write to the fake server");
        sleep(pause).await;
    }
    let mut response = Vec::new();
    within(
        "read until the server closes",
        stream.read_to_end(&mut response),
    )
    .await
    .expect("read the response");
    String::from_utf8_lossy(&response).into_owned()
}

/// 原始的一来一回（标准库的阻塞套接字，连、读、写都有 `STEP` 的超时）：写进整个请求，一直读到服务器关连接。
/// 不需要任何运行时，给普通的 `#[test]` 和单独的系统线程用。
fn blocking_exchange(addr: &str, request: &[u8]) -> String {
    let addr: SocketAddr = addr.parse().expect("base_url holds a socket address");
    let mut stream =
        std::net::TcpStream::connect_timeout(&addr, STEP).expect("connect to the fake server");
    stream
        .set_read_timeout(Some(STEP))
        .expect("set a read timeout");
    stream
        .set_write_timeout(Some(STEP))
        .expect("set a write timeout");
    stream.write_all(request).expect("write the request");
    let mut response = Vec::new();
    stream
        .read_to_end(&mut response)
        .expect("read until the server closes");
    String::from_utf8_lossy(&response).into_owned()
}

/// 服务器发一块就完的应答在线路上的原样字节：状态行、服务器自己的两条头、`content-type`、一块、结尾块。
fn one_chunk_reply(status: u16, content_type: &str, body: &str) -> String {
    let head =
        format!("HTTP/1.1 {status} Fake\r\ntransfer-encoding: chunked\r\nconnection: close\r\n");
    format!(
        "{head}content-type: {content_type}\r\n\r\n{:x}\r\n{body}\r\n0\r\n\r\n",
        body.len()
    )
}

/// 一条应答头要等一分钟的脚本：用来造一个“正在处理中”的连接，测试结束前它一个字节都不会发。
fn stalled_turn() -> FakeTurn {
    FakeTurn::sse(&["data: never\n\n"]).with_delays(60_000, 0)
}

/// panic 带的说明（`panic!` 带格式时是 `String`，不带时是 `&str`）。
fn panic_text(payload: &(dyn Any + Send)) -> String {
    match payload.downcast_ref::<String>() {
        Some(text) => text.clone(),
        None => payload
            .downcast_ref::<&str>()
            .map(|text| text.to_string())
            .unwrap_or_default(),
    }
}

// ───────────────────────────── 构造函数、脚本检查、端口 ─────────────────────────────

#[test]
fn constructors_and_chain_helpers_fill_the_documented_fields() {
    let content_type = |value: &str| vec![("content-type".to_string(), value.to_string())];
    assert_eq!(
        FakeTurn::sse(&["data: a\n\n", "data: b\n\n"]),
        FakeTurn {
            status: 200,
            headers: content_type("text/event-stream"),
            chunks: vec![b"data: a\n\n".to_vec(), b"data: b\n\n".to_vec()],
            head_delay_ms: 0,
            delay_ms: 0,
            end: FakeEnd::Clean,
            echo_header: None,
        }
    );
    assert_eq!(
        FakeTurn::sse_bytes(&[&b"data: \xe6"[..], &b"\x95\xb0\n\n"[..]]),
        FakeTurn {
            chunks: vec![b"data: \xe6".to_vec(), b"\x95\xb0\n\n".to_vec()],
            ..FakeTurn::sse(&[])
        },
        "sse_bytes is sse with the chunks taken as bytes"
    );
    let json = FakeTurn::json(429, r#"{"error":{}}"#);
    assert_eq!(
        json,
        FakeTurn {
            status: 429,
            headers: content_type("application/json"),
            chunks: vec![br#"{"error":{}}"#.to_vec()],
            head_delay_ms: 0,
            delay_ms: 0,
            end: FakeEnd::Clean,
            echo_header: None,
        }
    );
    // 链式小函数只改自己那一项；with_header 是追加，原来的 content-type 留着。
    let chained = json
        .clone()
        .with_header("retry-after", "2")
        .with_end(FakeEnd::CutAfter(1))
        .with_delays(10, 20);
    let mut headers = content_type("application/json");
    headers.push(("retry-after".to_string(), "2".to_string()));
    assert_eq!(
        chained,
        FakeTurn {
            headers,
            end: FakeEnd::CutAfter(1),
            head_delay_ms: 10,
            delay_ms: 20,
            ..json
        }
    );
    assert_eq!(
        ECHO_PLACEHOLDER, "{{echo}}",
        "the placeholder the docs promise"
    );
}

#[test]
fn start_rejects_a_script_it_cannot_send() {
    let ok = || FakeTurn::json(200, "{}");
    let echo = |name: &str, body: &str| FakeTurn {
        echo_header: Some(name.to_string()),
        ..FakeTurn::json(200, body)
    };
    let cases = [
        ("a 1xx status", FakeTurn::json(101, "{}")),
        ("status 204", FakeTurn::json(204, "{}")),
        ("status 304", FakeTurn::json(304, "{}")),
        ("a status above 599", FakeTurn::json(600, "{}")),
        (
            "its own content-length",
            ok().with_header("Content-Length", "2"),
        ),
        (
            "its own transfer-encoding",
            ok().with_header("transfer-encoding", "chunked"),
        ),
        (
            "its own connection header",
            ok().with_header("connection", "keep-alive"),
        ),
        (
            "a header name with a space",
            ok().with_header("bad name", "x"),
        ),
        ("an empty header name", ok().with_header("", "x")),
        (
            "a line break in a header value",
            ok().with_header("x-a", "1\r\nx-b: 2"),
        ),
        // 回显两头都查：有占位符没点名头，点了名头没有占位符，都不收；点的名字不是头名也不收。
        (
            "the echo placeholder without echo_header",
            FakeTurn::json(401, r#"{"key":"{{echo}}"}"#),
        ),
        (
            "echo_header without the echo placeholder",
            echo("x-api-key", r#"{"key":"none"}"#),
        ),
        (
            "an echo_header that is not a header name",
            echo("x api key", r#"{"key":"{{echo}}"}"#),
        ),
    ];
    for (what, bad) in cases {
        // 坏的放在第二条（下标 1）：报错要说出是哪一条。
        match guarded("start()", || FakeModelServer::start(vec![ok(), bad])) {
            Ok(server) => {
                drop(server);
                panic!("start() accepted a script with {what}");
            }
            Err(error) => {
                assert_eq!(error.kind(), io::ErrorKind::InvalidInput, "{what}: {error}");
                assert!(
                    error.to_string().starts_with("fake model server: turn 1: "),
                    "{what}: the error names the bad turn: {error}"
                );
            }
        }
    }
}

#[tokio::test]
async fn base_url_is_loopback_on_a_port_the_system_picked() {
    let first = start(vec![FakeTurn::json(200, "{}")]);
    let second = start(Vec::new());
    for server in [&first, &second] {
        let base = server.base_url();
        // 端口后面什么都没有（不带 `/`），能整个解析成端口号。
        let port = base
            .strip_prefix("http://127.0.0.1:")
            .unwrap_or_else(|| panic!("not loopback http: {base}"));
        let port: u16 = port
            .parse()
            .unwrap_or_else(|_| panic!("not just a port after the host: {base}"));
        assert_ne!(port, 0, "the system picked a real port");
    }
    assert_ne!(
        first.base_url(),
        second.base_url(),
        "two servers at once get two ports"
    );
    // start() 一返回端口就在听；模型条目的 base_url 后面直接接协议的路径就能用。
    let response = send(
        client()
            .post(format!("{}/chat/completions", first.base_url()))
            .json(&json!({})),
    )
    .await;
    assert_eq!(response.status(), 200);
    assert_eq!(first.requests()[0].path, "/chat/completions");
    stop(first).assert_script_exactly_used();
    stop(second).assert_script_exactly_used();
}

// ───────────────────────────── 在哪儿都能用 ─────────────────────────────

#[test]
fn works_from_a_plain_test_without_any_runtime() {
    // 没有 tokio 运行时：start、stop 是普通函数，客户端是标准库的阻塞套接字。
    let server = start(vec![FakeTurn::json(200, r#"{"ok":true}"#)]);
    let response = blocking_exchange(
        &addr_of(&server),
        b"GET /plain HTTP/1.1\r\nhost: fake\r\n\r\n",
    );
    assert_eq!(
        response,
        one_chunk_reply(200, "application/json", r#"{"ok":true}"#)
    );
    assert_eq!(server.requests()[0].path, "/plain");
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn answers_while_the_test_thread_is_blocked() {
    // 默认的单线程运行时：测试线程一阻塞，这个运行时上什么都不动。服务器在自己的线程上，照样应答；
    // 和验收测试同步地等命令行子进程退出是同一个情形。
    let server = start(vec![FakeTurn::sse(&["data: a\n\n"])]);
    let addr = addr_of(&server);
    let (answered, answer) = mpsc::channel();
    let client_thread = thread::spawn(move || {
        let response = blocking_exchange(
            &addr,
            b"POST /v1/messages HTTP/1.1\r\ncontent-length: 2\r\n\r\n{}",
        );
        let _ = answered.send(response);
    });
    // 同步阻塞地等（不 `.await`），有上限。
    let response = answer
        .recv_timeout(STEP)
        .expect("the client thread got its answer while the test thread was blocked");
    client_thread.join().expect("the client thread");
    assert_eq!(
        response,
        one_chunk_reply(200, "text/event-stream", "data: a\n\n")
    );
    stop(server).assert_script_exactly_used();
}

// ───────────────────────────── 应答的几种样子 ─────────────────────────────

#[tokio::test]
async fn sse_turn_streams_chunk_by_chunk_and_ends_cleanly() {
    let chunks = [
        "data: {\"n\":1}\n\n",
        "event: ping\ndata: x\n\n",
        "data: [DONE]\n\n",
    ];
    let server = start(vec![FakeTurn::sse(&chunks)]);
    let response = send(
        client()
            .post(url(&server, "/chat/completions"))
            .json(&json!({"stream": true})),
    )
    .await;
    assert_eq!(response.status(), 200);
    assert_eq!(
        header_of(&response, "content-type").as_deref(),
        Some("text/event-stream")
    );
    assert_eq!(
        header_of(&response, "transfer-encoding").as_deref(),
        Some("chunked")
    );
    assert_eq!(header_of(&response, "connection").as_deref(), Some("close"));
    let body = read_body(response, Instant::now()).await;
    assert!(
        body.end.is_ok(),
        "FakeEnd::Clean ends the body cleanly: {:?}",
        body.end
    );
    assert_eq!(body.text(), chunks.concat());
    // 一块一块发：客户端解出来的帧不会跨块，所以每一块的结尾都是某一帧的结尾。
    let frame_ends = body.frame_ends();
    let mut chunk_end = 0;
    for chunk in chunks {
        chunk_end += chunk.len();
        assert!(
            frame_ends.contains(&chunk_end),
            "no frame ends at chunk boundary {chunk_end}: {frame_ends:?}"
        );
    }
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn json_turns_answer_with_their_status_and_body() {
    let bad_request = r#"{"error":{"type":"invalid_request_error","message":"bad"}}"#;
    let overloaded = r#"{"error":{"type":"overloaded_error"}}"#;
    let server = start(vec![
        FakeTurn::json(400, bad_request),
        FakeTurn::json(503, overloaded),
    ]);
    let http = client();
    let cases: [(u16, &str); 2] = [(400, bad_request), (503, overloaded)];
    for (status, body) in cases {
        let response = send(http.post(url(&server, "/v1/messages")).json(&json!({}))).await;
        assert_eq!(response.status(), status);
        assert_eq!(
            header_of(&response, "content-type").as_deref(),
            Some("application/json")
        );
        let got = within("read the JSON body", response.json::<Json>())
            .await
            .expect("a JSON body");
        assert_eq!(
            got,
            serde_json::from_str::<Json>(body).expect("the test data is JSON")
        );
    }
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn extra_response_headers_are_sent_as_given() {
    let limited = FakeTurn::json(429, r#"{"error":{"type":"rate_limit_error"}}"#)
        .with_header("retry-after", "2")
        .with_header("x-ratelimit-reset-requests", "1s");
    let server = start(vec![limited]);
    let response = send(
        client()
            .post(url(&server, "/chat/completions"))
            .json(&json!({})),
    )
    .await;
    assert_eq!(response.status(), 429);
    assert_eq!(header_of(&response, "retry-after").as_deref(), Some("2"));
    assert_eq!(
        header_of(&response, "x-ratelimit-reset-requests").as_deref(),
        Some("1s")
    );
    assert_eq!(
        header_of(&response, "content-type").as_deref(),
        Some("application/json")
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn delays_hold_back_the_head_and_every_chunk_separately() {
    const HEAD_DELAY_MS: u64 = 150;
    const DELAY_MS: u64 = 300;
    let ms = Duration::from_millis;
    let chunks = ["data: a\n\n", "data: b\n\n"];
    let server = start(vec![
        FakeTurn::sse(&chunks).with_delays(HEAD_DELAY_MS, DELAY_MS)
    ]);
    let since = Instant::now();
    let response = send(client().get(url(&server, "/slow"))).await;
    let head_at = since.elapsed();
    let body = read_body(response, since).await;
    assert!(body.end.is_ok(), "{:?}", body.end);
    assert_eq!(body.text(), chunks.concat());
    let first = body
        .reached(chunks[0].len())
        .expect("the first chunk arrived");
    let second = body
        .reached(chunks[0].len() + chunks[1].len())
        .expect("the second chunk arrived");
    // 从发请求算的下限：服务器读完请求（在 `since` 之后）先等 HEAD_DELAY_MS 发头，每块之前再等 DELAY_MS。
    assert!(
        head_at >= ms(HEAD_DELAY_MS),
        "the head came {head_at:?} after sending, before head_delay_ms"
    );
    assert!(
        first >= ms(HEAD_DELAY_MS + DELAY_MS),
        "the first chunk came at {first:?}; delay_ms applies to it too"
    );
    assert!(
        second >= ms(HEAD_DELAY_MS + 2 * DELAY_MS),
        "the second chunk came at {second:?}"
    );
    // 从前一样东西到达算的下限：头、第一块、第二块是分开发的，各隔 DELAY_MS。“睡够总时长再一起发”时三样几乎同时到，
    // 这里会失败。只要求半个 DELAY_MS：客户端读到前一样东西之后被卡住不到 150 毫秒就不会误报。
    let first_gap = first.saturating_sub(head_at);
    let second_gap = second.saturating_sub(first);
    assert!(
        first_gap >= ms(DELAY_MS / 2),
        "the first chunk came only {first_gap:?} after the head"
    );
    assert!(
        second_gap >= ms(DELAY_MS / 2),
        "the second chunk came only {second_gap:?} after the first"
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn head_delay_holds_back_the_very_first_byte() {
    let server = start(vec![stalled_turn()]);
    let addr = addr_of(&server);
    let mut stream = within("connect", TcpStream::connect(addr.as_str()))
        .await
        .expect("connect");
    let request = b"GET /stalled HTTP/1.1\r\nhost: fake\r\n\r\n";
    within("write the request", stream.write_all(request))
        .await
        .expect("write the request");
    wait_until("the request is recorded", || server.requests().len() == 1).await;
    // 请求已经读完，状态行要一分钟以后才发：这 300 毫秒里一个字节也收不到。离一分钟还远，没有隐含的上限。
    let mut first = [0u8; 1];
    let early = timeout(Duration::from_millis(300), stream.read(&mut first)).await;
    assert!(
        early.is_err(),
        "no byte may arrive before head_delay_ms is over; got {early:?}"
    );
    drop(stream);
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn cut_after_ends_the_body_abnormally() {
    let three = ["data: 1\n\n", "data: 2\n\n", "data: 3\n\n"];
    let script = vec![
        FakeTurn::sse(&three).with_end(FakeEnd::CutAfter(2)),
        FakeTurn::sse(&three).with_end(FakeEnd::CutAfter(9)),
        FakeTurn::sse(&three).with_end(FakeEnd::CutAfter(0)),
    ];
    let server = start(script);
    let http = client();
    // 发完前两块就断：收到的正好是前两块，结尾是读出错，不是正常结束。
    let response = send(http.get(url(&server, "/cut"))).await;
    assert_eq!(response.status(), 200, "the head goes out before the cut");
    let body = read_body(response, Instant::now()).await;
    assert_eq!(body.text(), three[..2].concat());
    assert!(
        body.end.is_err(),
        "a cut body must not look like a clean end"
    );
    // n 比块数大：全部块都到了，可没有结尾块，照样是异常结束。
    let response = send(http.get(url(&server, "/cut"))).await;
    let body = read_body(response, Instant::now()).await;
    assert_eq!(body.text(), three.concat());
    assert!(
        body.end.is_err(),
        "every chunk but no final chunk is still an abnormal end"
    );
    // 0：只有响应头。客户端要么在拿响应时就报错，要么拿到响应后读响应体时报错，都不会是正常结束。
    match within("send a request", http.get(url(&server, "/cut")).send()).await {
        Err(_) => {}
        Ok(response) => {
            let body = read_body(response, Instant::now()).await;
            assert!(body.bytes().is_empty(), "nothing comes after the head");
            assert!(
                body.end.is_err(),
                "a head with no final chunk is an abnormal end"
            );
        }
    }
    assert_eq!(server.requests().len(), 3);
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn stall_after_keeps_the_connection_open_until_stop() {
    let chunks = ["data: 1\n\n", "data: 2\n\n"];
    let server = start(vec![FakeTurn::sse(&chunks).with_end(FakeEnd::StallAfter(1))]);
    let mut response = send(client().get(url(&server, "/stall"))).await;
    assert_eq!(response.status(), 200);
    let first = within("read the first chunk", response.chunk())
        .await
        .expect("the first chunk");
    assert_eq!(first.as_deref(), Some(chunks[0].as_bytes()));
    // 服务器停之前什么都不会再来：不是第二块，不是结尾，也不是断开。
    let quiet = timeout(Duration::from_millis(300), response.chunk()).await;
    assert!(
        quiet.is_err(),
        "a stalled stream must send nothing more and stay open; got {quiet:?}"
    );
    let summary = stop(server);
    // stop() 把卡住的连接断开：客户端马上读出错（没有结尾块），不用等自己的超时。
    let rest = within("read after stop()", response.chunk()).await;
    assert!(
        rest.is_err(),
        "stop() must cut the stalled connection without a final chunk; got {rest:?}"
    );
    summary.assert_script_exactly_used();
}

#[tokio::test]
async fn close_before_head_drops_the_connection_without_a_reply() {
    let script = vec![
        FakeTurn::json(200, r#"{"try":1}"#).with_end(FakeEnd::CloseBeforeHead),
        FakeTurn::json(200, r#"{"try":2}"#),
    ];
    let server = start(script);
    let http = client();
    // 第一次：连接在应答头之前就断了，`send()` 本身出错（不是读响应体时才出错）。
    let first = within(
        "send the first request",
        http.post(url(&server, "/v1/messages"))
            .json(&json!({}))
            .send(),
    )
    .await;
    assert!(
        first.is_err(),
        "a connection closed before the head must fail send(); got {first:?}"
    );
    assert_eq!(
        server.requests().len(),
        1,
        "the request was read and recorded before the close"
    );
    assert_eq!(server.remaining(), 1, "and it used up its turn");
    // 第二次（像客户端重试那样）拿到下一条。
    let response = send(http.post(url(&server, "/v1/messages")).json(&json!({}))).await;
    assert_eq!(response.status(), 200);
    assert_eq!(text(response).await, r#"{"try":2}"#);
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn empty_chunks_are_not_sent_but_still_counted() {
    let with_gap = ["data: a\n\n", "", "data: b\n\n"];
    let server = start(vec![
        FakeTurn::sse(&with_gap),
        FakeTurn::sse(&with_gap).with_end(FakeEnd::CutAfter(2)),
    ]);
    let http = client();
    // 空的不会发成零长度的块（那表示结束），所以后面那块照样到，结尾正常。
    let body = read_body(send(http.get(url(&server, "/gap"))).await, Instant::now()).await;
    assert_eq!(body.text(), "data: a\n\ndata: b\n\n");
    assert!(
        body.end.is_ok(),
        "an empty chunk must not end the body early: {:?}",
        body.end
    );
    // 空的照样算一块：发完前两块（一块有字、一块是空的）就断。
    let body = read_body(send(http.get(url(&server, "/gap"))).await, Instant::now()).await;
    assert_eq!(body.text(), "data: a\n\n");
    assert!(
        body.end.is_err(),
        "the cut comes right after the empty chunk"
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn byte_chunks_can_split_a_character_across_two_reads() {
    let whole = "data: 数据\n\n".as_bytes();
    // 在“数”（三个字节）中间切开：前一块以半个字符结尾，单独拿出来不是合法的 UTF-8。
    let split = "data: ".len() + 2;
    let (front, back) = whole.split_at(split);
    assert!(
        std::str::from_utf8(front).is_err(),
        "the test data really splits a character"
    );
    let server = start(vec![FakeTurn::sse_bytes(&[front, back]).with_delays(0, 50)]);
    let response = send(client().get(url(&server, "/split"))).await;
    let body = read_body(response, Instant::now()).await;
    assert!(body.end.is_ok(), "{:?}", body.end);
    // 两块隔 50 毫秒分两次到，有一次读正好停在字符中间；连起来一个字节都不差。
    let frame_ends = body.frame_ends();
    assert!(
        frame_ends.contains(&split),
        "no read ended inside the character: {frame_ends:?}"
    );
    assert_eq!(body.bytes(), whole);
    assert_eq!(body.text(), "data: 数据\n\n");
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn echo_copies_the_named_request_header_into_the_body() {
    let script = vec![
        FakeTurn {
            echo_header: Some("authorization".to_string()),
            ..FakeTurn::json(401, r#"{"error":{"message":"bad key: {{echo}}"}}"#)
        },
        FakeTurn {
            echo_header: Some("X-Api-Key".to_string()),
            ..FakeTurn::sse(&["data: {{echo}}\n\n", "data: again {{echo}}\n\n"])
        },
    ];
    let server = start(script);
    let http = client();
    // `openai_compat` 那一路：密钥在 `authorization` 头里，回显进出错的 JSON。
    let request = http
        .post(url(&server, "/chat/completions"))
        .header("authorization", "Bearer sk-test-openai")
        .json(&json!({}));
    let response = send(request).await;
    assert_eq!(response.status(), 401);
    assert_eq!(
        text(response).await,
        r#"{"error":{"message":"bad key: Bearer sk-test-openai"}}"#
    );
    // `anthropic` 那一路：密钥在 `x-api-key` 头里；名字不分大小写，每一块里的占位符都换。
    let request = http
        .post(url(&server, "/v1/messages"))
        .header("x-api-key", "sk-ant-test")
        .json(&json!({}));
    assert_eq!(
        text(send(request).await).await,
        "data: sk-ant-test\n\ndata: again sk-ant-test\n\n"
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
#[should_panic(expected = "echo_missing 1 (served 1, bad_requests 0)")]
async fn a_request_without_the_echo_header_is_counted_and_fails_the_final_check() {
    let turn = FakeTurn {
        echo_header: Some("x-api-key".to_string()),
        ..FakeTurn::sse(&["data: [{{echo}}]\n\n"])
    };
    let server = start(vec![turn]);
    // 请求里没有点名的头：照样应答，占位符换成空串；
    let response = send(client().post(url(&server, "/v1/messages")).json(&json!({}))).await;
    assert_eq!(text(response).await, "data: []\n\n");
    // 同时记一次“回显落空”，最后的检查失败：回显的测试不会什么都没测就绿。
    let summary = stop(server);
    let expected = FakeSummary {
        served: 1,
        unserved: 0,
        exhausted: 0,
        echo_missing: 1,
        bad_requests: 0,
    };
    assert_eq!(summary, expected);
    summary.assert_script_exactly_used();
}

// ───────────────────────────── 读请求、记请求 ─────────────────────────────

#[tokio::test]
async fn requests_are_recorded_with_method_path_headers_and_body() {
    let server = start(vec![
        FakeTurn::json(200, "{}"),
        FakeTurn::json(200, "{}"),
        FakeTurn::json(200, "{}"),
    ]);
    let http = client();
    let payload =
        json!({"model": "m", "messages": [{"role": "user", "content": "hi"}], "stream": true});
    let request = http
        .post(url(&server, "/v1/messages?beta=true"))
        .header("x-api-key", "sk-ant-test")
        .header("anthropic-version", "2023-06-01")
        .json(&payload);
    assert_eq!(send(request).await.status(), 200);
    assert_eq!(
        send(http.get(url(&server, "/v1/models"))).await.status(),
        200
    );
    let request = http
        .post(url(&server, "/raw"))
        .header("content-type", "text/plain")
        .body("not json");
    assert_eq!(send(request).await.status(), 200);

    let requests = server.requests();
    assert_eq!(requests.len(), 3);
    let first = &requests[0];
    assert_eq!(first.method, "POST");
    assert_eq!(
        first.path, "/v1/messages?beta=true",
        "the path keeps its query string"
    );
    assert_eq!(first.header("x-api-key"), Some("sk-ant-test"));
    assert_eq!(
        first.header("X-API-Key"),
        Some("sk-ant-test"),
        "header() ignores case"
    );
    assert_eq!(first.header("anthropic-version"), Some("2023-06-01"));
    assert_eq!(first.header("content-type"), Some("application/json"));
    assert_eq!(first.header("x-not-sent"), None);
    assert!(
        first
            .headers
            .iter()
            .all(|(name, _)| *name == name.to_ascii_lowercase()),
        "header names are lower case: {:?}",
        first.headers
    );
    assert_eq!(first.body, payload);
    assert_eq!(
        first.body_text,
        serde_json::to_string(&payload).expect("serialize the payload")
    );
    let second = &requests[1];
    assert_eq!(
        (second.method.as_str(), second.path.as_str()),
        ("GET", "/v1/models")
    );
    assert_eq!(second.body, Json::Null, "no body is Null");
    assert!(
        second.body_text.is_empty(),
        "no body is an empty body_text: {:?}",
        second.body_text
    );
    let third = &requests[2];
    assert_eq!(third.body, Json::Null, "a body that is not JSON is Null");
    assert_eq!(third.body_text, "not json");
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn a_request_arriving_in_pieces_is_read_whole_and_answered_byte_for_byte() {
    let server = start(vec![FakeTurn::json(200, "{}")]);
    let addr = addr_of(&server);
    let body = r#"{"a":"split"}"#;
    let head = format!(
        "POST /split?q=1 HTTP/1.1\r\nHost: {addr}\r\nX-Mixed-Case:  Keep This \r\nContent-Length: {}\r\n\r\n",
        body.len()
    );
    // 头拆成两段、体拆成两段，段与段之间停 30 毫秒，各自单独到。
    let (head_1, head_2) = head.split_at(20);
    let (body_1, body_2) = body.split_at(5);
    let pieces = [
        head_1.as_bytes(),
        head_2.as_bytes(),
        body_1.as_bytes(),
        body_2.as_bytes(),
    ];
    let response = raw_exchange(&addr, &pieces, Duration::from_millis(30)).await;
    assert_eq!(response, one_chunk_reply(200, "application/json", "{}"));
    // 名字转小写，值去掉两头的空白，顺序照收到的。
    assert_eq!(
        server.requests(),
        vec![FakeRequest {
            method: "POST".to_string(),
            path: "/split?q=1".to_string(),
            headers: vec![
                ("host".to_string(), addr.clone()),
                ("x-mixed-case".to_string(), "Keep This".to_string()),
                ("content-length".to_string(), body.len().to_string()),
            ],
            body: json!({"a": "split"}),
            body_text: body.to_string(),
        }]
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test]
async fn requests_it_does_not_understand_get_400_and_use_no_turn() {
    let server = start(vec![FakeTurn::json(200, r#"{"ok":true}"#)]);
    let addr = addr_of(&server);
    let mut too_long_head = b"GET /big HTTP/1.1\r\nx-big: ".to_vec();
    too_long_head.resize(too_long_head.len() + MAX_HEAD_BYTES, b'a');
    too_long_head.extend_from_slice(b"\r\n\r\n");
    let too_long_body = format!(
        "POST /big HTTP/1.1\r\ncontent-length: {}\r\n\r\n",
        MAX_BODY_BYTES + 1
    );
    let cases: [(&str, &[u8]); 9] = [
        (
            "a POST without content-length",
            &b"POST /x HTTP/1.1\r\nhost: fake\r\n\r\n"[..],
        ),
        (
            "a chunked request body",
            &b"POST /x HTTP/1.1\r\ntransfer-encoding: chunked\r\n\r\n0\r\n\r\n"[..],
        ),
        (
            "a content-length that is not a number",
            &b"POST /x HTTP/1.1\r\ncontent-length: 1x\r\n\r\n1x"[..],
        ),
        (
            "two different content-lengths",
            &b"POST /x HTTP/1.1\r\ncontent-length: 1\r\ncontent-length: 2\r\n\r\n12"[..],
        ),
        ("HTTP/1.0", &b"GET /x HTTP/1.0\r\n\r\n"[..]),
        (
            "a header line without a colon",
            &b"GET /x HTTP/1.1\r\nno colon here\r\n\r\n"[..],
        ),
        (
            "a folded header line",
            &b"GET /x HTTP/1.1\r\nx-a: 1\r\n  x-b: 2\r\n\r\n"[..],
        ),
        (
            "a head longer than MAX_HEAD_BYTES",
            too_long_head.as_slice(),
        ),
        (
            "a body longer than MAX_BODY_BYTES",
            too_long_body.as_bytes(),
        ),
    ];
    let expected = one_chunk_reply(400, "text/plain; charset=utf-8", BAD_REQUEST_BODY);
    for (what, request) in cases {
        let response = raw_exchange(&addr, &[request], Duration::ZERO).await;
        assert_eq!(response, expected, "{what}");
    }
    assert!(
        server.requests().is_empty(),
        "a request answered with 400 is not recorded"
    );
    assert_eq!(
        server.remaining(),
        1,
        "a request answered with 400 uses no turn"
    );
    // 一条脚本都没用掉：正常的请求照样拿到第一条。
    let response = send(client().get(url(&server, "/ok"))).await;
    assert_eq!(response.status(), 200);
    assert_eq!(text(response).await, r#"{"ok":true}"#);
    assert_eq!(server.requests().len(), 1);
    let summary = stop(server);
    assert_eq!(summary.bad_requests, cases.len(), "every 400 is counted");
    summary.assert_script_exactly_used();
}

// ───────────────────────────── 脚本的账 ─────────────────────────────

#[tokio::test]
async fn requests_after_the_script_runs_out_get_a_fixed_500() {
    let server = start(vec![FakeTurn::json(200, "{}")]);
    let http = client();
    assert_eq!(
        send(
            http.post(url(&server, "/chat/completions"))
                .json(&json!({}))
        )
        .await
        .status(),
        200
    );
    for _ in 0..2 {
        let response = send(
            http.post(url(&server, "/chat/completions"))
                .json(&json!({})),
        )
        .await;
        assert_eq!(response.status(), 500);
        assert_eq!(
            header_of(&response, "content-type").as_deref(),
            Some("text/plain; charset=utf-8")
        );
        assert_eq!(text(response).await, SCRIPT_EXHAUSTED_BODY);
    }
    assert_eq!(
        server.requests().len(),
        3,
        "requests past the end of the script are still recorded"
    );
    assert_eq!(
        server.remaining(),
        0,
        "remaining() stays at 0 once the script is used up"
    );
    // 故意用完脚本的测试：不调 assert_script_exactly_used，自己查账。
    let summary = stop(server);
    let expected = FakeSummary {
        served: 1,
        unserved: 0,
        exhausted: 2,
        echo_missing: 0,
        bad_requests: 0,
    };
    assert_eq!(summary, expected);

    // 空脚本：第一个请求就是 500。
    let empty = start(Vec::new());
    assert_eq!(empty.remaining(), 0);
    let response = send(http.get(url(&empty, "/"))).await;
    assert_eq!(response.status(), 500);
    assert_eq!(text(response).await, SCRIPT_EXHAUSTED_BODY);
    assert_eq!(empty.requests().len(), 1);
    assert_eq!(stop(empty).exhausted, 1);
}

#[tokio::test]
async fn remaining_counts_down_and_the_summary_adds_up() {
    let server = start(vec![
        FakeTurn::json(200, "{}"),
        FakeTurn::json(200, "{}"),
        FakeTurn::json(200, "{}"),
    ]);
    assert_eq!(server.remaining(), 3);
    assert_eq!(send(client().get(url(&server, "/one"))).await.status(), 200);
    assert_eq!(server.remaining(), 2, "one turn used");
    // 不认识的请求不用掉脚本，只数进 bad_requests。
    let bad = raw_exchange(
        &addr_of(&server),
        &[&b"GET /x HTTP/1.0\r\n\r\n"[..]],
        Duration::ZERO,
    )
    .await;
    assert!(bad.starts_with("HTTP/1.1 400 Fake\r\n"), "{bad}");
    assert_eq!(server.remaining(), 2, "a bad request uses no turn");
    let summary = stop(server);
    let expected = FakeSummary {
        served: 1,
        unserved: 2,
        exhausted: 0,
        echo_missing: 0,
        bad_requests: 1,
    };
    assert_eq!(summary, expected);
}

#[test]
fn assert_script_exactly_used_fails_on_each_kind_of_misuse_but_not_on_bad_requests() {
    // 故意发坏请求不算脚本用错：bad_requests 不是 0 也过。
    let exact = FakeSummary {
        served: 2,
        unserved: 0,
        exhausted: 0,
        echo_missing: 0,
        bad_requests: 3,
    };
    exact.assert_script_exactly_used();
    let cases = [
        (
            "unserved 1, exhausted 0, echo_missing 0 (served 2, bad_requests 3)",
            FakeSummary {
                unserved: 1,
                ..exact
            },
        ),
        (
            "unserved 0, exhausted 1, echo_missing 0 (served 2, bad_requests 3)",
            FakeSummary {
                exhausted: 1,
                ..exact
            },
        ),
        (
            "unserved 0, exhausted 0, echo_missing 1 (served 2, bad_requests 3)",
            FakeSummary {
                echo_missing: 1,
                ..exact
            },
        ),
    ];
    for (numbers, summary) in cases {
        let failure = std::panic::catch_unwind(move || summary.assert_script_exactly_used())
            .expect_err("assert_script_exactly_used() must panic");
        assert_eq!(
            panic_text(&*failure),
            format!("fake model server: the script was not used exactly: {numbers}")
        );
    }
}

#[tokio::test]
#[should_panic(
    expected = "fake model server: the script was not used exactly: unserved 1, exhausted 0, echo_missing 0 (served 1, bad_requests 0)"
)]
async fn stop_reports_a_script_that_was_not_used_up() {
    let server = start(vec![FakeTurn::json(200, "{}"), FakeTurn::json(200, "{}")]);
    assert_eq!(
        send(client().get(url(&server, "/once"))).await.status(),
        200
    );
    stop(server).assert_script_exactly_used();
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn concurrent_requests_each_use_one_turn_in_arrival_order() {
    const N: usize = 8;
    let script = (0..N)
        .map(|turn| FakeTurn::json(200, &format!(r#"{{"turn":{turn}}}"#)))
        .collect();
    let server = start(script);
    let http = client();
    let mut pending = Vec::new();
    for id in 0..N {
        let http = http.clone();
        let target = url(&server, "/chat/completions");
        pending.push(tokio::spawn(async move {
            let response = http
                .post(target)
                .json(&json!({ "id": id }))
                .send()
                .await
                .expect("send");
            let reply: Json = response.json().await.expect("a JSON body");
            (
                id,
                reply["turn"].as_u64().expect("the reply names its turn"),
            )
        }));
    }
    // 谁先拿到哪一条不保证；保证的是每条脚本恰好用一次，`requests()` 的第 k 条正是拿到第 k 条脚本的那个请求。
    let mut taken_by: [Option<usize>; N] = [None; N];
    for task in pending {
        let (id, turn) = within("a concurrent request", task)
            .await
            .expect("the client task");
        let turn = usize::try_from(turn).expect("a small turn number");
        assert!(turn < N, "turn {turn} is outside the script");
        assert!(taken_by[turn].is_none(), "turn {turn} was used twice");
        taken_by[turn] = Some(id);
    }
    let requests = server.requests();
    assert_eq!(requests.len(), N);
    for (turn, request) in requests.iter().enumerate() {
        let id = taken_by[turn].expect("every turn was used");
        assert_eq!(
            request.body,
            json!({ "id": id }),
            "entry {turn} of requests() is the request that got turn {turn}"
        );
    }
    stop(server).assert_script_exactly_used();
}

// ───────────────────────────── 停 ─────────────────────────────

#[tokio::test]
async fn stop_closes_the_port_and_ends_open_connections() {
    let server = start(vec![stalled_turn()]);
    let addr = addr_of(&server);
    let http = client();
    let target = url(&server, "/stalled");
    let in_flight = tokio::spawn(async move {
        http.get(target)
            .send()
            .await
            .map(|response| response.status())
    });
    wait_until("the stalled request is recorded", || {
        server.requests().len() == 1
    })
    .await;
    stop(server).assert_script_exactly_used();
    // 正在等应答头的连接被断开：客户端马上拿到错误，不用等那一分钟。
    let outcome = within("the in-flight request after stop()", in_flight)
        .await
        .expect("the client task");
    assert!(
        outcome.is_err(),
        "stop() must cut the open connection; got {outcome:?}"
    );
    // stop() 返回时端口已经关了：连不上。
    let probe = within("connect after stop()", TcpStream::connect(addr.as_str())).await;
    assert!(
        probe.is_err(),
        "the port must be closed once stop() returns"
    );
}

#[tokio::test]
async fn dropping_the_server_stops_it_too() {
    let server = start(vec![stalled_turn()]);
    let addr = addr_of(&server);
    let http = client();
    let target = url(&server, "/stalled");
    let in_flight = tokio::spawn(async move {
        http.get(target)
            .send()
            .await
            .map(|response| response.status())
    });
    wait_until("the stalled request is recorded", || {
        server.requests().len() == 1
    })
    .await;
    drop(server);
    let outcome = within("the in-flight request after drop", in_flight)
        .await
        .expect("the client task");
    assert!(
        outcome.is_err(),
        "dropping the server must cut the open connection; got {outcome:?}"
    );
    // 丢掉时不等服务器线程停稳，端口在它收到信号后才关：在 STEP 之内一定关上。
    let deadline = Instant::now() + STEP;
    while within("connect after drop", TcpStream::connect(addr.as_str()))
        .await
        .is_ok()
    {
        assert!(
            Instant::now() < deadline,
            "the port is still open {STEP:?} after the server was dropped"
        );
        sleep(Duration::from_millis(20)).await;
    }
}
