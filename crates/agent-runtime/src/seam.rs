//! 测试设施的空壳（红提交，mod testkit_impl 空标记）。

#[macro_export]
macro_rules! seam {
    ($name:ident : $log:literal, fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!($name : fn($($arg),*) -> $ret);
    };
    ($name:ident : fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        #[allow(non_camel_case_types)]
        pub struct $name;
        impl $name {
            #[allow(dead_code)]
            pub fn set<F>(&self, _f: F)
            where
                F: Fn($($arg),*) -> $ret + Send + Sync + 'static,
            {
            }
            #[allow(dead_code)]
            pub fn clear(&self) {}
        }
    };
    ($name:ident : $log:literal, async fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!($name : async fn($($arg),*) -> $ret);
    };
    ($name:ident : async fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        #[allow(non_camel_case_types)]
        pub struct $name;
        impl $name {
            #[allow(dead_code)]
            pub fn set<F>(&self, _f: F)
            where
                F: Fn($($arg),*) -> ::core::pin::Pin<::std::boxed::Box<dyn ::core::future::Future<Output = $ret> + Send>>
                    + Send
                    + Sync
                    + 'static,
            {
            }
            #[allow(dead_code)]
            pub fn clear(&self) {}
        }
    };
}

#[macro_export]
macro_rules! via {
    ($name:ident, $($arg:expr),* $(,)?) => {{
        $crate::seam::touch_log();
    }};
}

#[macro_export]
macro_rules! mark {
    ($name:literal) => {{
        $crate::seam::touch_log();
    }};
    ($name:literal, ?) => {{
        $crate::seam::touch_log();
    }};
}

#[macro_export]
macro_rules! stub {
    ($id:literal) => {{
        panic!("not built yet: stub")
    }};
    ($id:literal, $value:expr) => {{
        $value
    }};
}

#[macro_export]
macro_rules! cut {
    ($name:literal) => {{}};
    ($name:literal, $tag:expr) => {{}};
}

#[macro_export]
macro_rules! seen {
    ($($seg:ident)::+ ( $($arg:expr),* $(,)? )) => {{
        $crate::seam::touch_log();
        $($seg)::+($($arg),*)
    }};
}

pub mod cut {
    /// 空壳：一个点都不记。
    pub fn seen() -> Vec<String> {
        Vec::new()
    }

    pub fn at(_name: &str, _nth: u32) {}

    pub fn fail(_name: &str, _nth: u32, _error: std::io::Error) {}
}

pub fn touch_log() {
    if let Some(dir) = std::env::var_os("OA_SEAM_LOG") {
        let name = format!("stub-{}.log", std::process::id());
        let _ = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(std::path::Path::new(&dir).join(name));
    }
}

pub fn file_ms(real: u64) -> u64 {
    real
}

pub fn now_ms() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

pub async fn wait_until(_clock: &dyn crate::Clock, _until_ms: u64) {
    tokio::time::sleep(std::time::Duration::from_millis(10)).await;
}
