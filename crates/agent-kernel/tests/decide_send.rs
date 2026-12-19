//! T1 Send（3.7）：t01_send 向量跑一遍，含 K3 三个分支。

mod common;

#[test]
fn send() {
    common::run_decide_vectors("t01_send.json");
}
