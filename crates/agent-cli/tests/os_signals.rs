use std::time::Duration;

use agent_cli::os_signals::{StopSignal, StopSignals};

#[cfg(unix)]
fn kill(signal: &str, case: &str) {
    let status = std::process::Command::new("kill")
        .args([signal, &std::process::id().to_string()])
        .status()
        .expect("run kill");
    assert!(status.success(), "{case}: kill {signal} failed: {status}");
}

#[cfg(unix)]
fn assert_signal(
    got: Result<std::io::Result<StopSignal>, tokio::time::error::Elapsed>,
    want: StopSignal,
    case: &str,
) {
    match got {
        Ok(Ok(signal)) => assert_eq!(signal, want, "{case}"),
        other => panic!("{case}: expected {want:?}, got {other:?}"),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn stop_signals() {
    let mut signals = StopSignals::new().expect("new_ok: register stop signals");

    let quiet = tokio::time::timeout(Duration::from_millis(200), signals.next()).await;
    assert!(
        quiet.is_err(),
        "quiet_pending: expected a timeout, got {quiet:?}"
    );

    #[cfg(unix)]
    {
        kill("-INT", "unix_sigint");
        let got = tokio::time::timeout(Duration::from_secs(5), signals.next()).await;
        assert_signal(got, StopSignal::Interrupt, "unix_sigint");

        kill("-TERM", "unix_sigterm");
        let got = tokio::time::timeout(Duration::from_secs(5), signals.next()).await;
        assert_signal(got, StopSignal::Terminate, "unix_sigterm");

        kill("-TERM", "unix_not_lost_between_calls");
        tokio::time::sleep(Duration::from_millis(200)).await;
        let got = tokio::time::timeout(Duration::from_secs(5), signals.next()).await;
        assert_signal(got, StopSignal::Terminate, "unix_not_lost_between_calls");

        tokio::select! {
            _ = signals.next() => panic!("unix_dropped_next_keeps_signal: next returned early"),
            _ = tokio::time::sleep(Duration::from_millis(50)) => {}
        }
        kill("-INT", "unix_dropped_next_keeps_signal");
        let got = tokio::time::timeout(Duration::from_secs(5), signals.next()).await;
        assert_signal(got, StopSignal::Interrupt, "unix_dropped_next_keeps_signal");
    }
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn hangup_is_terminate_when_enabled() {
    let mut signals = StopSignals::with_hangup(true)
        .expect("hangup_is_terminate_when_enabled: register stop signals");
    kill("-HUP", "hangup_is_terminate_when_enabled");
    let got = tokio::time::timeout(Duration::from_secs(5), signals.next()).await;
    assert_signal(
        got,
        StopSignal::Terminate,
        "hangup_is_terminate_when_enabled",
    );
}
