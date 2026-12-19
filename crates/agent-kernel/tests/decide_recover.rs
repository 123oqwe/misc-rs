//! T14 Recover（3.7）：t14_recover 向量跑一遍，含 T14.ended / unknown / crashed / quiet。

mod common;

#[test]
fn recover() {
    common::run_decide_vectors("t14_recover.json");
}
