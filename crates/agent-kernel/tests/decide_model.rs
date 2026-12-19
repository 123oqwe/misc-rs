mod common;

#[test]
fn model_done() {
    common::run_decide_vectors("t03_model_done.json");
}

#[test]
fn model_failed() {
    common::run_decide_vectors("t04_model_failed.json");
}
