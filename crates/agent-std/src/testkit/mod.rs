//! 测试件（STD7、D9）：只在 `testkit` feature 后面；agent-std 的测试和 agent-cli 的验收测试共用。

mod fake_server;

pub use fake_server::{
    FakeEnd, FakeModelServer, FakeRequest, FakeSummary, FakeTurn, BAD_REQUEST_BODY,
    ECHO_PLACEHOLDER, MAX_BODY_BYTES, MAX_HEAD_BYTES, SCRIPT_EXHAUSTED_BODY,
};
