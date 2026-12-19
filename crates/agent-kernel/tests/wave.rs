//! W 分波（3.7）：冲突表和第一波长度的断言。

use agent_kernel::{conflicts, wave, Concurrency};

fn keyed(k: &str) -> Concurrency {
    Concurrency::Keyed { key: k.to_string() }
}

#[test]
fn waves() {
    use Concurrency::{Exclusive, Shared};
    assert_eq!(wave(&[]), 0);
    assert_eq!(wave(&[Shared]), 1);
    assert_eq!(wave(&[Exclusive]), 1);
    assert_eq!(wave(&[Shared, Shared, Exclusive]), 2);
    assert_eq!(wave(&[Shared, Exclusive, Shared]), 1);
    assert_eq!(wave(&[Exclusive, Shared]), 1);
    assert_eq!(wave(&[Exclusive, Exclusive]), 1);
    assert_eq!(wave(&[keyed("a"), keyed("a")]), 1);
    assert_eq!(wave(&[keyed("a"), keyed("b")]), 2);
    assert_eq!(wave(&[Shared, keyed("a"), Shared, keyed("a")]), 3);
}

#[test]
fn conflict_table() {
    use Concurrency::{Exclusive, Shared};
    assert!(!conflicts(&Shared, &Shared));
    assert!(!conflicts(&Shared, &keyed("a")));
    assert!(conflicts(&Shared, &Exclusive));
    assert!(conflicts(&keyed("a"), &keyed("a")));
    assert!(!conflicts(&keyed("a"), &keyed("b")));
    assert!(conflicts(&keyed("a"), &Exclusive));
    assert!(conflicts(&Exclusive, &Shared));
    assert!(conflicts(&Exclusive, &Exclusive));
}
