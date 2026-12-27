//! P1-X47 挑战 2（when:pr，property）：断点次数全进程各线程一起数。

use std::io;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

fn walk() -> io::Result<()> {
    agent_runtime::cut!("challenge.thread.point");
    Ok(())
}

#[test]
fn cut_counts_are_process_wide() {
    if std::env::var_os("NEXTEST").is_none() {
        println!("skipped: needs cargo nextest");
        return;
    }
    for round in 0..50 {
        let before = agent_runtime::seam::cut::seen().len();
        let mut handles = Vec::new();
        for _ in 0..8 {
            handles.push(std::thread::spawn(|| {
                for _ in 0..100 {
                    walk().expect("no cut armed");
                }
            }));
        }
        for handle in handles {
            handle.join().unwrap();
        }
        let seen = agent_runtime::seam::cut::seen();
        let added = &seen[before..];
        let hits = added
            .iter()
            .filter(|name| *name == "challenge.thread.point")
            .count();
        assert_eq!(
            hits, 800,
            "round {round}: 8 threads x 100 calls must record 800 visits"
        );

        agent_runtime::seam::cut::fail(
            "challenge.thread.point",
            500,
            io::Error::new(io::ErrorKind::Other, "challenge-injected"),
        );
        let errors = Arc::new(AtomicUsize::new(0));
        let mut handles = Vec::new();
        for _ in 0..8 {
            let errors = Arc::clone(&errors);
            handles.push(std::thread::spawn(move || {
                for _ in 0..100 {
                    match walk() {
                        Ok(()) => {}
                        Err(error) => {
                            if error.to_string().contains("challenge-injected") {
                                errors.fetch_add(1, Ordering::SeqCst);
                            } else {
                                panic!("unexpected error: {error}");
                            }
                        }
                    }
                }
            }));
        }
        for handle in handles {
            handle.join().unwrap();
        }
        assert_eq!(
            errors.load(Ordering::SeqCst),
            1,
            "round {round}: the 500th visit must fire exactly once across all threads"
        );
    }
}
