mod common;

#[test]
fn cancel_graceful() {
    common::run_decide_vectors("t09_cancel_graceful.json");
}

#[test]
fn cancel_now() {
    common::run_decide_vectors("t10_cancel_now.json");
}

#[test]
fn cancel_end() {
    common::run_decide_vectors("t11_cancel_end.json");
}
