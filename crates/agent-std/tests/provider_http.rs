use std::time::{Duration, Instant};

use agent_runtime::{CancelSource, FailClass, ModelError, Timeouts};
use agent_std::provider::http::{
    self, client, post, retry_after_ms, ReadError, NO_ROOT_CERTS_HINT,
};
use agent_std::provider::retry::Failure;
use agent_std::testkit::{FakeEnd, FakeModelServer, FakeTurn};

fn header_map(pairs: &[(&str, &str)]) -> reqwest::header::HeaderMap {
    let mut headers = reqwest::header::HeaderMap::new();
    for (name, value) in pairs {
        headers.insert(
            reqwest::header::HeaderName::from_bytes(name.as_bytes()).expect("a header name"),
            reqwest::header::HeaderValue::from_str(value).expect("a header value"),
        );
    }
    headers
}

#[test]
fn is_loopback() {
    let cases = [
        ("http://127.0.0.1:8080", true),
        ("http://localhost:11434/v1", true),
        ("http://LOCALHOST", true),
        ("http://[::1]:9000", true),
        ("http://127.200.0.9", true),
        ("https://api.deepseek.com", false),
        ("http://localhost.example.com", false),
        ("http://10.0.0.1", false),
        ("not a url", false),
    ];
    for (url, want) in cases {
        assert_eq!(http::is_loopback(url), want, "url {url}");
    }
}

#[test]
fn retry_after() {
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after", "2")])),
        Some(2000)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after", "1.5")])),
        Some(1500)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[
            ("retry-after", "9"),
            ("retry-after-ms", "250")
        ])),
        Some(250)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[(
            "retry-after",
            "Wed, 21 Oct 2026 07:28:00 GMT"
        )])),
        None
    );
    assert_eq!(retry_after_ms(&header_map(&[("retry-after", "-1")])), None);
    assert_eq!(retry_after_ms(&header_map(&[])), None);
}

#[test]
fn retry_after_ms_decimal() {
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after-ms", "250.7")])),
        Some(250)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after-ms", "1.9")])),
        Some(1)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after-ms", "0.4")])),
        Some(0)
    );
    assert_eq!(
        retry_after_ms(&header_map(&[
            ("retry-after-ms", "abc"),
            ("retry-after", "2")
        ])),
        Some(2000)
    );
}

#[tokio::test]
async fn post_and_chunks() {
    let server = FakeModelServer::start(vec![FakeTurn::sse(&["data: a\n\n", "data: b\n\n"])])
        .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let headers = [("x-test".to_string(), "1".to_string())];
    let mut r = post(
        &c,
        &(server.base_url() + "/x"),
        &headers,
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(r.status, 200);
    assert_eq!(r.retry_after_ms, None);
    assert_eq!(r.should_retry, None);
    let mut body = Vec::new();
    loop {
        match r.chunk(2000, &token).await {
            Ok(Some(bytes)) => body.extend_from_slice(&bytes),
            Ok(None) => break,
            Err(error) => panic!("chunk failed: {error:?}"),
        }
    }
    assert_eq!(body, b"data: a\n\ndata: b\n\n".to_vec());
    let requests = server.requests();
    let first = &requests[0];
    assert_eq!(first.method, "POST");
    assert_eq!(first.path, "/x");
    assert_eq!(first.header("x-test"), Some("1"));
    assert_eq!(first.body_text, "{}");
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn error_status_and_headers() {
    let server = FakeModelServer::start(vec![FakeTurn::json(429, "{}")
        .with_header("retry-after", "1")
        .with_header("x-should-retry", "false")])
    .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(r.status, 429);
    assert_eq!(r.retry_after_ms, Some(1000));
    assert_eq!(r.should_retry, Some(false));
    assert_eq!(r.text(65536, 2000, &token).await, "{}");
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn text_truncates() {
    let server = FakeModelServer::start(vec![FakeTurn::json(500, "0123456789")])
        .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(r.text(4, 2000, &token).await, "0123");
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn headers_timeout() {
    let server = FakeModelServer::start(vec![FakeTurn::sse(&["data: a\n\n"]).with_delays(3000, 0)])
        .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 300,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let started = Instant::now();
    let outcome = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await;
    let elapsed = started.elapsed();
    assert!(
        elapsed < Duration::from_millis(2000),
        "post took {elapsed:?}"
    );
    let expected = Failure {
        error: ModelError {
            class: FailClass::Transient,
            message: "no response headers within 300 ms".to_string(),
            usage: None,
        },
        retry_after_ms: None,
        retry: true,
    };
    assert_eq!(outcome.err(), Some(expected));
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn idle_timeout() {
    let server = FakeModelServer::start(vec![
        FakeTurn::sse(&["data: a\n\n", "data: b\n\n"]).with_end(FakeEnd::StallAfter(1))
    ])
    .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let mut r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(
        r.chunk(300, &token).await,
        Ok(Some(b"data: a\n\n".to_vec()))
    );
    assert_eq!(r.chunk(300, &token).await, Err(ReadError::Idle { ms: 300 }));
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn cut_mid_body() {
    let server = FakeModelServer::start(vec![
        FakeTurn::sse(&["data: a\n\n", "data: b\n\n"]).with_end(FakeEnd::CutAfter(1))
    ])
    .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let mut r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(
        r.chunk(2000, &token).await,
        Ok(Some(b"data: a\n\n".to_vec()))
    );
    match r.chunk(2000, &token).await {
        Err(ReadError::Broken { message }) => {
            assert!(!message.is_empty(), "Broken must carry a message");
        }
        other => panic!("expected Broken, got {other:?}"),
    }
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn close_before_head() {
    let server =
        FakeModelServer::start(vec![FakeTurn::sse(&[]).with_end(FakeEnd::CloseBeforeHead)])
            .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let outcome = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await;
    let failure = outcome.err().expect("post must fail");
    assert_eq!(failure.error.class, FailClass::Transient);
    assert!(
        failure.error.message.starts_with("connection failed: "),
        "message: {}",
        failure.error.message
    );
    assert!(failure.retry);
    assert_eq!(failure.retry_after_ms, None);
    assert_eq!(failure.error.usage, None);
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn cancel_while_waiting() {
    let server = FakeModelServer::start(vec![FakeTurn::sse(&["data: a\n\n"]).with_delays(3000, 0)])
        .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 10000,
        idle_ms: 2000,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let src = CancelSource::new();
    let token = src.token();
    let canceller = tokio::spawn(async move {
        tokio::time::sleep(Duration::from_millis(100)).await;
        src.cancel();
    });
    let outcome = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await;
    canceller.await.expect("the canceller task");
    let expected = Failure {
        error: ModelError {
            class: FailClass::Cancelled,
            message: "model call cancelled".to_string(),
            usage: None,
        },
        retry_after_ms: None,
        retry: false,
    };
    assert_eq!(outcome.err(), Some(expected));
    server.stop().assert_script_exactly_used();
}

#[test]
fn hint_text() {
    assert_eq!(
        NO_ROOT_CERTS_HINT,
        "If this system has no root certificates, install the ca-certificates package or set SSL_CERT_FILE to a file of PEM certificates."
    );
}

#[tokio::test]
async fn timeouts_zero_unlimited() {
    let server = FakeModelServer::start(vec![
        FakeTurn::sse(&["data: a\n\n", "data: b\n\n"]).with_delays(100, 100)
    ])
    .expect("start the fake model server");
    let timeouts = Timeouts {
        connect_ms: 0,
        headers_ms: 0,
        idle_ms: 0,
    };
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let source = CancelSource::new();
    let token = source.token();
    let mut r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    let mut body = Vec::new();
    loop {
        match r.chunk(timeouts.idle_ms, &token).await {
            Ok(Some(bytes)) => body.extend_from_slice(&bytes),
            Ok(None) => break,
            Err(error) => panic!("chunk failed: {error:?}"),
        }
    }
    assert_eq!(body, b"data: a\n\ndata: b\n\n".to_vec());
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn redirect_is_not_followed() {
    let second = FakeModelServer::start(Vec::new()).expect("start the second fake server");
    let location = format!("{}/x", second.base_url());
    let first = FakeModelServer::start(vec![
        FakeTurn::json(307, "").with_header("location", &location)
    ])
    .expect("start the first fake server");
    let timeouts = Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let c = client(&first.base_url(), &timeouts).expect("build the HTTP client");
    let source = CancelSource::new();
    let token = source.token();
    let r = post(
        &c,
        &(first.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post returns the 307 reply");
    assert_eq!(r.status, 307);
    assert!(
        second.requests().is_empty(),
        "the redirect target got a request"
    );
    first.stop().assert_script_exactly_used();
    second.stop().assert_script_exactly_used();
}
