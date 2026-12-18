//! Phase 0 就该是绿的：测试数据和内核的类型对得上。
//!
//! 向量和 golden 里出现 `Unknown`（内核不认识的事件或块种类）算失败；专门测 `Unknown` 的是 codec_roundtrip.rs。

mod common;

use common::{
    finish, list_data, load_vectors, parse_decide, parse_evolve, parse_truncate, parse_view,
    read_log, read_text, vector_label, Mode, DATA,
};

/// `vectors/` 下每个 `.json`：`evolve.json`、`view.json`、`truncate.json` 按各自的形状，其余按 decide 向量的形状；
/// 每条向量里的事件、输入、期望的事件、effect、拒绝码、截断的上限和方式都能读成内核的类型，且读了再写和原值相等。
#[test]
fn every_vector_parses() {
    let mut failures = Vec::new();
    for file in list_data("vectors", "json") {
        let label = format!("vectors/{file}");
        let vectors = match load_vectors(&label) {
            Ok(vectors) => vectors,
            Err(err) => {
                failures.push(err);
                continue;
            }
        };
        for (index, raw) in vectors.iter().enumerate() {
            let result = match file.as_str() {
                "evolve.json" => parse_evolve(Mode::Strict, raw).map(drop),
                "view.json" => parse_view(Mode::Strict, raw).map(drop),
                "truncate.json" => parse_truncate(Mode::Strict, raw).map(drop),
                _ => parse_decide(Mode::Strict, raw).map(drop),
            };
            if let Err(errors) = result {
                failures.push(format!(
                    "{label} [{}]\n    {}",
                    vector_label(raw, index),
                    errors.join("\n    ")
                ));
            }
        }
    }
    finish("vectors", failures);
}

/// `golden/v1/` 下每个 `.jsonl`：每条事件能读、读写一致、seq 从 1 起连续。
#[test]
fn every_golden_log_parses() {
    let mut failures = Vec::new();
    for file in list_data("golden/v1", "jsonl") {
        let label = format!("golden/v1/{file}");
        match read_text(&label) {
            Ok(text) => failures.extend(read_log(&label, &text).1),
            Err(err) => failures.push(err),
        }
    }
    finish("golden/v1", failures);
}

/// 数据在：`vectors/` 下至少一个 `.json`，`golden/v1/` 下至少一个 `.jsonl`。
#[test]
fn data_is_present() {
    assert!(
        !list_data("vectors", "json").is_empty(),
        "{DATA}/vectors 下没有 .json"
    );
    assert!(
        !list_data("golden/v1", "jsonl").is_empty(),
        "{DATA}/golden/v1 下没有 .jsonl"
    );
}
