//! T5 Gated（3.7）：t05_gated 向量跑一遍，含 W 分波。

mod common;

#[test]
fn gated() {
    common::run_decide_vectors("t05_gated.json");
}
