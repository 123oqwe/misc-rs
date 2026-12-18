//! 订阅流（RT8、R13）：先补落盘事件再接实时，去重，Lagged，停掉后给 Stopped 再结束。

use std::sync::{Arc, OnceLock};

use agent_runtime::testkit::update_stream;
use agent_runtime::{Event, EventBody, Progress, RuntimeError, Status, Update, LOG_VERSION};
use tokio::sync::broadcast;

fn ev(seq: u64) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 0,
        body: EventBody::Ended {},
    }
}

fn stopped_cell() -> Arc<OnceLock<String>> {
    Arc::new(OnceLock::new())
}

#[tokio::test]
async fn backlog_then_live_dedup() {
    let (tx, rx) = broadcast::channel(16);
    let e1 = ev(1);
    let e2 = ev(2);
    let e3 = ev(3);
    tx.send(Update::Event { event: e2.clone() }).unwrap();
    tx.send(Update::Event { event: e3.clone() }).unwrap();
    tx.send(Update::Settled {
        status: Status::Idle,
    })
    .unwrap();
    let mut s = update_stream(
        vec![e1.clone(), e2.clone()],
        1,
        Some(rx),
        stopped_cell(),
        2,
        None,
    );
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e1 })));
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e2 })));
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e3 })));
    assert_eq!(
        s.next().await,
        Some(Ok(Update::Settled {
            status: Status::Idle
        }))
    );
}

#[tokio::test]
async fn closed_gives_stopped_then_end() {
    let (tx, rx) = broadcast::channel(16);
    let e1 = ev(1);
    let e2 = ev(2);
    let e3 = ev(3);
    tx.send(Update::Event { event: e2.clone() }).unwrap();
    tx.send(Update::Event { event: e3.clone() }).unwrap();
    tx.send(Update::Settled {
        status: Status::Idle,
    })
    .unwrap();
    let stopped = stopped_cell();
    let mut s = update_stream(
        vec![e1.clone(), e2.clone()],
        1,
        Some(rx),
        stopped.clone(),
        2,
        None,
    );
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e1 })));
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e2 })));
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: e3 })));
    assert_eq!(
        s.next().await,
        Some(Ok(Update::Settled {
            status: Status::Idle
        }))
    );
    stopped.set("boom".to_string()).unwrap();
    drop(tx);
    assert_eq!(
        s.next().await,
        Some(Err(RuntimeError::Stopped {
            message: "boom".to_string()
        }))
    );
    assert_eq!(s.next().await, None);
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn from_skips_older_live() {
    let (tx, rx) = broadcast::channel(16);
    tx.send(Update::Event { event: ev(2) }).unwrap();
    tx.send(Update::Event { event: ev(3) }).unwrap();
    let mut s = update_stream(vec![], 3, Some(rx), stopped_cell(), 1, None);
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: ev(3) })));
}

#[tokio::test]
async fn lagged_without_delivery() {
    let (tx, rx) = broadcast::channel(2);
    for seq in 1..=4 {
        tx.send(Update::Event { event: ev(seq) }).unwrap();
    }
    let mut s = update_stream(vec![], 0, Some(rx), stopped_cell(), 4, None);
    assert_eq!(s.next().await, Some(Ok(Update::Lagged { resume_from: 1 })));
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn lagged_after_delivery() {
    let (tx, rx) = broadcast::channel(2);
    for seq in 2..=5 {
        tx.send(Update::Event { event: ev(seq) }).unwrap();
    }
    let mut s = update_stream(vec![ev(1)], 1, Some(rx), stopped_cell(), 5, None);
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: ev(1) })));
    assert_eq!(s.next().await, Some(Ok(Update::Lagged { resume_from: 2 })));
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn no_live_stopped() {
    let stopped = stopped_cell();
    stopped
        .set("could not write the session log: x".to_string())
        .unwrap();
    let mut s = update_stream(vec![], 1, None, stopped, 1, None);
    assert_eq!(
        s.next().await,
        Some(Err(RuntimeError::Stopped {
            message: "could not write the session log: x".to_string()
        }))
    );
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn no_live_ignores_backlog() {
    let stopped = stopped_cell();
    stopped.set("x".to_string()).unwrap();
    let mut s = update_stream(vec![ev(1), ev(2)], 1, None, stopped, 2, None);
    assert_eq!(
        s.next().await,
        Some(Err(RuntimeError::Stopped {
            message: "x".to_string()
        }))
    );
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn no_live_unset_fallback() {
    let mut s = update_stream(vec![], 1, None, stopped_cell(), 1, None);
    assert_eq!(
        s.next().await,
        Some(Err(RuntimeError::Stopped {
            message: "the session stopped".to_string()
        }))
    );
}

#[tokio::test]
async fn progress_passthrough() {
    let (tx, rx) = broadcast::channel(16);
    tx.send(Update::Progress {
        progress: Progress::ModelDelta {
            text: "hi".to_string(),
            thinking: false,
        },
    })
    .unwrap();
    let stopped = stopped_cell();
    stopped.set("x".to_string()).unwrap();
    drop(tx);
    let mut s = update_stream(vec![], 1, Some(rx), stopped, 1, None);
    assert_eq!(
        s.next().await,
        Some(Ok(Update::Progress {
            progress: Progress::ModelDelta {
                text: "hi".to_string(),
                thinking: false
            }
        }))
    );
    assert_eq!(
        s.next().await,
        Some(Err(RuntimeError::Stopped {
            message: "x".to_string()
        }))
    );
    assert_eq!(s.next().await, None);
}

#[tokio::test]
async fn head_and_settled_some() {
    let (tx, rx) = broadcast::channel(16);
    for seq in 1..=3 {
        tx.send(Update::Event { event: ev(seq) }).unwrap();
    }
    tx.send(Update::Event { event: ev(4) }).unwrap();
    let mut s = update_stream(
        vec![ev(1), ev(2), ev(3)],
        1,
        Some(rx),
        stopped_cell(),
        3,
        Some(Status::Idle),
    );
    assert_eq!(s.head(), 3);
    assert_eq!(s.settled(), Some(&Status::Idle));
    for seq in 1..=4 {
        assert_eq!(s.next().await, Some(Ok(Update::Event { event: ev(seq) })));
    }
    assert_eq!(s.head(), 3);
    assert_eq!(s.settled(), Some(&Status::Idle));
}

#[tokio::test]
async fn settled_none_kept() {
    let (tx, rx) = broadcast::channel(2);
    for seq in 1..=4 {
        tx.send(Update::Event { event: ev(seq) }).unwrap();
    }
    let mut s = update_stream(vec![], 1, Some(rx), stopped_cell(), 5, None);
    assert_eq!(s.next().await, Some(Ok(Update::Lagged { resume_from: 1 })));
    assert_eq!(s.next().await, None);
    assert_eq!(s.head(), 5);
    assert_eq!(s.settled(), None);
}

#[tokio::test]
async fn from_beyond_head() {
    let (tx, rx) = broadcast::channel(16);
    tx.send(Update::Event { event: ev(4) }).unwrap();
    tx.send(Update::Event { event: ev(5) }).unwrap();
    let mut s = update_stream(vec![], 5, Some(rx), stopped_cell(), 3, Some(Status::Idle));
    assert_eq!(s.next().await, Some(Ok(Update::Event { event: ev(5) })));
    assert_eq!(s.head(), 3);
}
