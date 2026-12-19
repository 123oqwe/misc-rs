mod common;

#[test]
fn table() {
    common::run_decide_vectors("table.json");
}

#[test]
fn stale_usage() {
    common::run_decide_vectors("u_stale_usage.json");
}

#[test]
fn random_deep() {
    common::run_decide_vectors("random.json");
}
