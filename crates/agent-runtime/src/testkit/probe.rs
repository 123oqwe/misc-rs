//! 只许用 core 的计数探针（红提交空壳）。

#[allow(unused_macros)]
macro_rules! hit {
    ($name:literal) => {{}};
}

#[allow(unused_macros)]
macro_rules! stub {
    ($id:literal) => {{
        panic!("not built yet")
    }};
    ($id:literal, $value:expr) => {{
        $value
    }};
}

#[allow(unused_imports)]
pub(crate) use hit;
#[allow(unused_imports)]
pub(crate) use stub;

pub fn hits(_name: &str) -> u32 {
    0
}

pub fn last_stub() -> Option<(char, u32)> {
    None
}
