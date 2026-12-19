//! T12、T13 Resume（3.7）：继续向量跑一遍，含 K4 四个分支。

mod common;

#[test]
fn resume_continue() {
    common::run_decide_vectors("t12_resume_continue.json");
}

#[test]
fn resume_budget() {
    common::run_decide_vectors("t13_resume_budget.json");
}
