//! 向量检查器自己的自测：改动一份期望必须报错，原样的向量必须通过。

mod common;

use serde_json::{json, Value};

fn first_decide_vector() -> Value {
    common::load_vectors("vectors/t01_send.json")
        .unwrap_or_else(|err| panic!("{err}"))[1]
        .clone()
}

#[test]
fn decide_check_fails_when_expected_event_changes() {
    let mut vector = first_decide_vector();
    vector["expect"]["accepted"]["events"][0]["body"]["content"][0]["text"] = json!("changed");
    let err = common::check_decide(&vector).expect_err("expected Err");
    assert!(err.contains("不同"), "unexpected error: {err}");
}

#[test]
fn decide_check_fails_when_expect_key_is_removed() {
    let mut vector = first_decide_vector();
    vector.as_object_mut().unwrap().remove("expect");
    let err = common::check_decide(&vector).expect_err("expected Err");
    assert!(err.contains("缺这个字段"), "unexpected error: {err}");
}

#[test]
fn evolve_check_fails_when_expected_state_changes() {
    let vectors = common::load_vectors("vectors/evolve.json")
        .unwrap_or_else(|err| panic!("{err}"));
    let mut vector = vectors[0].clone();
    vector["expect_state"]["last_seq"] = json!(99);
    assert!(common::check_evolve(&vector).is_err());
}

#[test]
fn view_check_fails_when_expected_view_changes() {
    let vectors =
        common::load_vectors("vectors/view.json").unwrap_or_else(|err| panic!("{err}"));
    let mut vector = vectors[0].clone();
    vector["expect_view"] = json!([{"bogus": true}]);
    assert!(common::check_view(&vector).is_err());
}

#[test]
fn truncate_check_fails_when_expected_text_changes() {
    let vectors =
        common::load_vectors("vectors/truncate.json").unwrap_or_else(|err| panic!("{err}"));
    let mut vector = vectors[0].clone();
    vector["expect"]["text"] = json!("zzz");
    assert!(common::check_truncate(&vector).is_err());
}

#[test]
fn unmodified_vectors_pass() {
    let decide =
        common::load_vectors("vectors/t01_send.json").unwrap_or_else(|err| panic!("{err}"));
    assert!(common::check_decide(&decide[0]).is_ok());
    assert!(common::check_decide(&decide[1]).is_ok());
    let evolve =
        common::load_vectors("vectors/evolve.json").unwrap_or_else(|err| panic!("{err}"));
    assert!(common::check_evolve(&evolve[0]).is_ok());
    let view = common::load_vectors("vectors/view.json").unwrap_or_else(|err| panic!("{err}"));
    assert!(common::check_view(&view[0]).is_ok());
    let truncate =
        common::load_vectors("vectors/truncate.json").unwrap_or_else(|err| panic!("{err}"));
    assert!(common::check_truncate(&truncate[0]).is_ok());
}
