use std::sync::{Arc, Mutex};
use std::time::Duration;

use agent_runtime::testkit::delta_sink;
use agent_runtime::{CancelSource, FailClass, ModelDelta, ModelError, Usage};
use agent_std::provider::retry::{retry, retryable, Failure, DEFAULT_RETRY};

fn failure(class: FailClass, message: &str, retry_after_ms: Option<u64>, retry: bool) -> Failure {
    Failure {
        error: ModelError {
            class,
            message: message.to_string(),
            usage: None,
        },
        retry_after_ms,
        retry,
    }
}

#[test]
fn delay_ms() {
    let got: Vec<u64> = [1, 2, 3, 4, 5, 6, 40]
        .into_iter()
        .map(|n| DEFAULT_RETRY.delay_ms(n))
        .collect();
    assert_eq!(got, vec![500, 1000, 2000, 4000, 8000, 8000, 8000]);
}

#[test]
fn wait_ms() {
    assert_eq!(DEFAULT_RETRY.wait_ms(1, Some(3000)), 3000);
    assert_eq!(DEFAULT_RETRY.wait_ms(1, Some(0)), 0);
    assert_eq!(DEFAULT_RETRY.wait_ms(2, Some(120000)), 120000);
    assert_eq!(DEFAULT_RETRY.wait_ms(2, Some(120001)), 1000);
    assert_eq!(DEFAULT_RETRY.wait_ms(3, None), 2000);
}

#[test]
fn retryable_classes() {
    let cases = [
        (FailClass::Transient, true),
        (FailClass::Overloaded, true),
        (FailClass::ContextOverflow, false),
        (FailClass::Auth, false),
        (FailClass::Invalid, false),
        (FailClass::Refused, false),
        (FailClass::Cancelled, false),
        (FailClass::Prepare, false),
    ];
    for (class, want) in cases {
        assert_eq!(retryable(class), want, "class {class:?}");
    }
}

#[tokio::test(start_paused = true)]
async fn two_failures_then_ok() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(Vec::new()));
    let start = tokio::time::Instant::now();
    let calls2 = calls.clone();
    let out = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| {
        let calls = calls2.clone();
        async move {
            calls.lock().unwrap().push(n);
            if n < 3 {
                Err(failure(FailClass::Transient, "t", None, true))
            } else {
                Ok(7)
            }
        }
    })
    .await;
    assert_eq!(out, Ok(7));
    assert_eq!(*calls.lock().unwrap(), vec![1, 2, 3]);
    assert_eq!(
        *log.lock().unwrap(),
        vec![
            ModelDelta::Retry {
                attempt: 1,
                class: FailClass::Transient,
                delay_ms: 500,
            },
            ModelDelta::Retry {
                attempt: 2,
                class: FailClass::Transient,
                delay_ms: 1000,
            },
        ]
    );
    assert!(start.elapsed() >= Duration::from_millis(1500));
}

#[tokio::test]
async fn not_retryable_class() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, |_n| {
        let calls = calls2.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Err(failure(FailClass::Auth, "a", None, true))
        }
    })
    .await;
    assert_eq!(
        out,
        Err(ModelError {
            class: FailClass::Auth,
            message: "a".to_string(),
            usage: None,
        })
    );
    assert_eq!(*calls.lock().unwrap(), 1);
    assert!(log.lock().unwrap().is_empty());
}

#[tokio::test]
async fn retry_false() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, |_n| {
        let calls = calls2.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Err(failure(FailClass::Overloaded, "o", Some(10), false))
        }
    })
    .await;
    assert_eq!(out.unwrap_err().class, FailClass::Overloaded);
    assert_eq!(*calls.lock().unwrap(), 1);
    assert!(log.lock().unwrap().is_empty());
}

#[tokio::test(start_paused = true)]
async fn attempts_exhausted() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| {
        let calls = calls2.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Err(failure(FailClass::Overloaded, &format!("o{n}"), None, true))
        }
    })
    .await;
    let err = out.unwrap_err();
    assert_eq!(err.class, FailClass::Overloaded);
    assert_eq!(err.message, "o6");
    assert_eq!(*calls.lock().unwrap(), 6);
    assert_eq!(
        *log.lock().unwrap(),
        vec![
            ModelDelta::Retry {
                attempt: 1,
                class: FailClass::Overloaded,
                delay_ms: 500,
            },
            ModelDelta::Retry {
                attempt: 2,
                class: FailClass::Overloaded,
                delay_ms: 1000,
            },
            ModelDelta::Retry {
                attempt: 3,
                class: FailClass::Overloaded,
                delay_ms: 2000,
            },
            ModelDelta::Retry {
                attempt: 4,
                class: FailClass::Overloaded,
                delay_ms: 4000,
            },
            ModelDelta::Retry {
                attempt: 5,
                class: FailClass::Overloaded,
                delay_ms: 8000,
            },
        ]
    );
}

#[tokio::test(start_paused = true)]
async fn five_failures_then_ok() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(Vec::new()));
    let start = tokio::time::Instant::now();
    let calls2 = calls.clone();
    let out = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| {
        let calls = calls2.clone();
        async move {
            calls.lock().unwrap().push(n);
            if n < 6 {
                Err(failure(FailClass::Overloaded, "o", None, true))
            } else {
                Ok(7)
            }
        }
    })
    .await;
    assert_eq!(out, Ok(7));
    assert_eq!(*calls.lock().unwrap(), vec![1, 2, 3, 4, 5, 6]);
    assert_eq!(
        *log.lock().unwrap(),
        vec![
            ModelDelta::Retry {
                attempt: 1,
                class: FailClass::Overloaded,
                delay_ms: 500,
            },
            ModelDelta::Retry {
                attempt: 2,
                class: FailClass::Overloaded,
                delay_ms: 1000,
            },
            ModelDelta::Retry {
                attempt: 3,
                class: FailClass::Overloaded,
                delay_ms: 2000,
            },
            ModelDelta::Retry {
                attempt: 4,
                class: FailClass::Overloaded,
                delay_ms: 4000,
            },
            ModelDelta::Retry {
                attempt: 5,
                class: FailClass::Overloaded,
                delay_ms: 8000,
            },
        ]
    );
    assert!(start.elapsed() >= Duration::from_millis(15500));
}

#[tokio::test(start_paused = true)]
async fn slow_failures_stop_after_three() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(Vec::new()));
    let calls2 = calls.clone();
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| {
        let calls = calls2.clone();
        async move {
            calls.lock().unwrap().push(n);
            tokio::time::sleep(Duration::from_secs(30)).await;
            Err(failure(FailClass::Overloaded, &format!("o{n}"), None, true))
        }
    })
    .await;
    let err = out.unwrap_err();
    assert_eq!(err.class, FailClass::Overloaded);
    assert_eq!(err.message, "o3");
    assert_eq!(*calls.lock().unwrap(), vec![1, 2, 3]);
    assert_eq!(log.lock().unwrap().len(), 2);
}

#[tokio::test(start_paused = true)]
async fn retry_after_used() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let start = tokio::time::Instant::now();
    let out = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| async move {
        if n == 1 {
            Err(failure(FailClass::Overloaded, "o", Some(2500), true))
        } else {
            Ok(1)
        }
    })
    .await;
    assert_eq!(out, Ok(1));
    assert_eq!(
        *log.lock().unwrap(),
        vec![ModelDelta::Retry {
            attempt: 1,
            class: FailClass::Overloaded,
            delay_ms: 2500,
        }]
    );
    assert!(start.elapsed() >= Duration::from_millis(2500));
}

#[tokio::test(start_paused = true)]
async fn retry_after_too_large_falls_back() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let start = tokio::time::Instant::now();
    let out = retry(&DEFAULT_RETRY, &src.token(), &sink, |n| async move {
        if n == 1 {
            Err(failure(FailClass::Overloaded, "o", Some(600000), true))
        } else {
            Ok(1)
        }
    })
    .await;
    assert_eq!(out, Ok(1));
    assert_eq!(
        *log.lock().unwrap(),
        vec![ModelDelta::Retry {
            attempt: 1,
            class: FailClass::Overloaded,
            delay_ms: 500,
        }]
    );
    assert!(start.elapsed() >= Duration::from_millis(500));
}

#[tokio::test(start_paused = true)]
async fn cancel_during_backoff() {
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let token = src.token();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let canceller = tokio::spawn(async move {
        tokio::time::sleep(Duration::from_millis(100)).await;
        src.cancel();
    });
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &token, &sink, |_n| {
        let calls = calls2.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Err(failure(FailClass::Transient, "t", Some(60000), true))
        }
    })
    .await;
    canceller.await.unwrap();
    assert_eq!(
        out,
        Err(ModelError {
            class: FailClass::Cancelled,
            message: "model call cancelled".to_string(),
            usage: None,
        })
    );
    assert_eq!(*calls.lock().unwrap(), 1);
    assert_eq!(
        *log.lock().unwrap(),
        vec![ModelDelta::Retry {
            attempt: 1,
            class: FailClass::Transient,
            delay_ms: 60000,
        }]
    );
}

#[tokio::test]
async fn cancelled_before_first() {
    let (sink, _log) = delta_sink();
    let src = CancelSource::new();
    src.cancel();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let out: Result<u32, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, |_n| {
        let calls = calls2.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Ok(1)
        }
    })
    .await;
    assert_eq!(
        out,
        Err(ModelError {
            class: FailClass::Cancelled,
            message: "model call cancelled".to_string(),
            usage: None,
        })
    );
    assert_eq!(*calls.lock().unwrap(), 0);
}

fn usage(input_tokens: u64, output_tokens: u64) -> Usage {
    Usage {
        model: "m".to_string(),
        served_by: "m".to_string(),
        input_tokens,
        output_tokens,
        cache_read: 0,
        cache_write: 0,
        context_used: input_tokens + output_tokens,
        context_window: 1000,
        cost_micros: 0,
        call: None,
    }
}

#[tokio::test(start_paused = true)]
async fn failed_attempt_usage_is_neither_lost_nor_doubled() {
    let u1 = usage(10, 5);
    let (sink, log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let error = ModelError {
        class: FailClass::Invalid,
        message: "stream is not valid UTF-8".to_string(),
        usage: Some(u1.clone()),
    };
    let want = error.clone();
    let out: Result<Usage, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, move |_n| {
        let calls = calls2.clone();
        let error = error.clone();
        async move {
            *calls.lock().unwrap() += 1;
            Err(Failure {
                error,
                retry_after_ms: None,
                retry: false,
            })
        }
    })
    .await;
    assert_eq!(out, Err(want));
    assert_eq!(*calls.lock().unwrap(), 1);
    assert!(log.lock().unwrap().is_empty());

    let u2 = usage(7, 3);
    let (sink, _log) = delta_sink();
    let src = CancelSource::new();
    let calls = Arc::new(Mutex::new(0u32));
    let calls2 = calls.clone();
    let second = u2.clone();
    let out: Result<Usage, ModelError> = retry(&DEFAULT_RETRY, &src.token(), &sink, move |n| {
        let calls = calls2.clone();
        let usage = second.clone();
        async move {
            *calls.lock().unwrap() += 1;
            if n == 1 {
                Err(failure(FailClass::Transient, "t", None, true))
            } else {
                Ok(usage)
            }
        }
    })
    .await;
    assert_eq!(out, Ok(u2));
    assert_eq!(*calls.lock().unwrap(), 2);
}
