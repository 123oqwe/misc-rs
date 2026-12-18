//! 截断（3.9）：truncate 向量跑一遍。

mod common;

#[test]
fn truncate_vectors() {
    common::run_truncate_vectors("truncate.json");
}
