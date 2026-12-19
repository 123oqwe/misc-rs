//! T15 CustomEmit（3.7）：t15_custom_emit 向量跑一遍，含 T15.ended / custom。

mod common;

#[test]
fn custom_emit() {
    common::run_decide_vectors("t15_custom_emit.json");
}
