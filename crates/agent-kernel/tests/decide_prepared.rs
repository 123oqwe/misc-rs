mod common;

#[test]
fn prepared() {
    common::run_decide_vectors("t02_prepared.json");
}

#[test]
fn prepare_failed() {
    common::run_decide_vectors("t02b_prepare_failed.json");
}
