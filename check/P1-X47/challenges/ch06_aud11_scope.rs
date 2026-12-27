//! P1-X47 挑战 6（when:pr，mutation）：AUD11 作用域不是全局变量，两个会话交错不串号。

use agent_runtime::testkit::Scope;

#[test]
fn interleaved_scopes_keep_their_own_session_and_seq() {
    let a = Scope::new("session-a", 1);
    let b = Scope::new("session-b", 2);
    assert_eq!(a.session(), "session-a", "scope a keeps its session");
    assert_eq!(b.session(), "session-b", "scope b keeps its session");
    assert_eq!(a.next_seq(), Some(1));
    assert_eq!(b.next_seq(), Some(1), "another session starts its own numbering");
    assert_eq!(a.next_seq(), Some(2), "interleaving did not advance a from b");
    assert_eq!(b.next_seq(), Some(2));
    b.close();
    assert_eq!(b.next_seq(), None, "closed scope stops issuing");
    assert_eq!(a.next_seq(), Some(3), "closing b does not close a");
    assert_eq!(a.session(), "session-a", "a still reports its own session");
}
