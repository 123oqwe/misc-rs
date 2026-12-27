//! 投递捣乱器的用例。

use agent_runtime::testkit::chaos::{diagnose, first_duplicate, Chaos};

fn events() -> Vec<u32> {
    (0..100u32).collect()
}

#[test]
fn chaos_same_seed_same_order() {
    let a = Chaos::new(7)
        .drop_percent(10)
        .dup_percent(10)
        .mix(&events());
    let b = Chaos::new(7)
        .drop_percent(10)
        .dup_percent(10)
        .mix(&events());
    assert_eq!(a, b, "同一个种子逐条相同");
    let c = Chaos::new(8)
        .drop_percent(10)
        .dup_percent(10)
        .mix(&events());
    assert_ne!(a, c, "换一个种子就不一样");
}

#[test]
fn chaos_can_drop_and_repeat() {
    let source = events();
    let out = Chaos::new(7).drop_percent(10).dup_percent(10).mix(&source);
    let mut counts = std::collections::BTreeMap::new();
    for item in &out {
        *counts.entry(*item).or_insert(0u32) += 1;
    }
    let dropped = source.iter().filter(|x| !counts.contains_key(x)).count();
    let repeated = counts.values().filter(|n| **n == 2).count();
    assert_eq!(dropped, 10, "恰好 10 条没出现");
    assert_eq!(repeated, 10, "恰好 10 条出现两次");
    assert!(counts.values().all(|n| *n <= 2), "同一条最多两次");
    assert_eq!(out.len(), 110, "100 条丢 10 再重复 10");
}

#[test]
fn chaos_finds_a_planted_bug() {
    let source = events();
    let out = Chaos::new(7).drop_percent(10).dup_percent(10).mix(&source);
    let mut buggy_counter = 0usize;
    for _event in &out {
        buggy_counter += 1;
    }
    assert_ne!(buggy_counter, 100, "故意不去重的计数器数出来不是 100");
    let index = first_duplicate(&out).expect("要找到重复的那一条");
    let message = diagnose(&source, &out).expect_err("坏样本要报出来");
    assert!(
        message.contains(&format!("#{index}")) || message.contains(&format!("index {index}")),
        "报出是第几条造成的：{message}"
    );
}
