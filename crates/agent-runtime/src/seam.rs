//! 测试设施：接缝、断电点、假时钟和接缝记录（P1-X47）。
//!
//! 没开 `testkit` 特性时这里的宏和函数全是空的，或直接照常工作；环境变量名和记录代码只在
//! `testkit_impl` 模块里出现。

#[cfg(feature = "testkit")]
mod testkit_impl {
    use std::collections::{BTreeSet, HashMap, HashSet};
    use std::io::Write;
    use std::panic::{catch_unwind, resume_unwind, AssertUnwindSafe, Location};
    use std::path::PathBuf;
    use std::sync::{Arc, Condvar, Mutex, OnceLock};
    use std::thread::ThreadId;
    use std::time::Duration;

    use crate::Clock;

    pub fn require_nextest() {
        if std::env::var_os("NEXTEST").is_none() {
            panic!("fakes need cargo nextest");
        }
    }

    fn sanitize(text: &str) -> String {
        text.replace("::", ".").replace('/', ".")
    }

    fn log_path() -> Option<PathBuf> {
        let dir = std::env::var_os("OA_SEAM_LOG")?;
        let binary = std::env::var("NEXTEST_BINARY_ID").unwrap_or_else(|_| "manual".to_string());
        let test = std::env::var("NEXTEST_TEST_NAME")
            .unwrap_or_else(|_| format!("pid{}", std::process::id()));
        Some(PathBuf::from(dir).join(format!("{}__{}.log", sanitize(&binary), sanitize(&test))))
    }

    fn logged_lines() -> &'static Mutex<HashSet<String>> {
        static LINES: OnceLock<Mutex<HashSet<String>>> = OnceLock::new();
        LINES.get_or_init(|| Mutex::new(HashSet::new()))
    }

    pub fn append_line(line: String) {
        let Some(path) = log_path() else {
            return;
        };
        {
            let mut lines = logged_lines().lock().unwrap_or_else(|e| e.into_inner());
            if !lines.insert(line.clone()) {
                return;
            }
        }
        if let Some(parent) = path.parent() {
            let _ = std::fs::create_dir_all(parent);
        }
        if let Ok(mut file) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(path)
        {
            let mut bytes = line.into_bytes();
            bytes.push(b'\n');
            let _ = file.write_all(&bytes);
        }
    }

    #[track_caller]
    pub fn log_real(name: &str) {
        let location = Location::caller();
        append_line(format!(
            "fn {name} real {}:{}",
            location.file(),
            location.line()
        ));
    }

    pub fn log_real_unknown(name: &str) {
        append_line(format!("fn {name} real ?"));
    }

    pub fn log_fake(name: &str) {
        append_line(format!("fn {name} fake"));
    }

    pub fn log_stub(id: &str) {
        append_line(format!("stub {id}"));
    }

    fn log_want(name: &str) {
        append_line(format!("want {name}"));
    }

    fn log_cut(name: &str) {
        append_line(format!("cut {name}"));
    }

    pub fn seen_real(name: &str, file: &str, line: u32) {
        static FILES: OnceLock<Mutex<HashSet<String>>> = OnceLock::new();
        let files = FILES.get_or_init(|| Mutex::new(HashSet::new()));
        let thread = format!("{:?}", std::thread::current().id());
        let key = format!("{name}|{file}|{thread}");
        let first = files.lock().unwrap_or_else(|e| e.into_inner()).insert(key);
        if first {
            append_line(format!("fn {name} real {file}:{line}"));
        }
    }

    pub fn seen_fake(name: &str) {
        append_line(format!("fn {name} fake"));
    }

    pub fn tail(name: &str) -> &str {
        name.rsplit("::").next().unwrap_or(name).trim()
    }

    struct Gate {
        owner: Option<ThreadId>,
        depth: u32,
    }

    struct Reentrant {
        state: Mutex<Gate>,
        cv: Condvar,
    }

    struct SeenGuard {
        lock: Arc<Reentrant>,
    }

    impl Drop for SeenGuard {
        fn drop(&mut self) {
            let me = std::thread::current().id();
            let mut gate = self.lock.state.lock().unwrap_or_else(|e| e.into_inner());
            if gate.owner.as_ref() == Some(&me) {
                gate.depth = gate.depth.saturating_sub(1);
                if gate.depth == 0 {
                    gate.owner = None;
                    self.lock.cv.notify_one();
                }
            }
        }
    }

    fn seen_lock(name: &str) -> SeenGuard {
        static MAP: OnceLock<Mutex<HashMap<String, Arc<Reentrant>>>> = OnceLock::new();
        let map = MAP.get_or_init(|| Mutex::new(HashMap::new()));
        let lock = {
            let mut map = map.lock().unwrap_or_else(|e| e.into_inner());
            map.entry(name.to_string())
                .or_insert_with(|| {
                    Arc::new(Reentrant {
                        state: Mutex::new(Gate {
                            owner: None,
                            depth: 0,
                        }),
                        cv: Condvar::new(),
                    })
                })
                .clone()
        };
        let me = std::thread::current().id();
        let mut gate = lock.state.lock().unwrap_or_else(|e| e.into_inner());
        loop {
            if gate.owner.as_ref() == Some(&me) {
                gate.depth += 1;
                break;
            }
            if gate.owner.is_none() {
                gate.owner = Some(me);
                gate.depth = 1;
                break;
            }
            gate = lock.cv.wait(gate).unwrap_or_else(|e| e.into_inner());
        }
        drop(gate);
        SeenGuard { lock }
    }

    pub fn seen_call<T>(
        name: &str,
        file: &str,
        line: u32,
        hits: impl Fn() -> u32,
        stub_serial: impl Fn() -> u32,
        last_stub: impl Fn() -> Option<(char, u32)>,
        call: impl FnOnce() -> T,
    ) -> T {
        let clean = name.replace(' ', "");
        let guard = seen_lock("__all_seen__");
        let before = hits();
        let stub_before = stub_serial();
        let result = catch_unwind(AssertUnwindSafe(call));
        let after = hits();
        let stub_after = stub_serial();
        if stub_after != stub_before {
            if let Some((family, number)) = last_stub() {
                append_line(format!("stub P15-{family}{number:02}"));
            }
        } else if after > before {
            seen_real(&clean, file, line);
        } else {
            seen_fake(&clean);
        }
        drop(guard);
        match result {
            Ok(value) => value,
            Err(payload) => resume_unwind(payload),
        }
    }

    struct Arm {
        name: String,
        nth: u64,
        start: u64,
        error: Option<std::io::Error>,
    }

    #[derive(Clone)]
    enum EnvCut {
        Point(String, u64),
        Index(u64),
    }

    struct CutState {
        seen: Vec<String>,
        counts: HashMap<String, u64>,
        visits: u64,
        arms: Vec<Arm>,
        env: Option<EnvCut>,
        env_loaded: bool,
        log_file: Option<PathBuf>,
    }

    fn cut_state() -> &'static Mutex<CutState> {
        static STATE: OnceLock<Mutex<CutState>> = OnceLock::new();
        STATE.get_or_init(|| {
            Mutex::new(CutState {
                seen: Vec::new(),
                counts: HashMap::new(),
                visits: 0,
                arms: Vec::new(),
                env: None,
                env_loaded: false,
                log_file: None,
            })
        })
    }

    fn load_env(state: &mut CutState) {
        if state.env_loaded {
            return;
        }
        state.env_loaded = true;
        state.log_file = std::env::var_os("OA_CUT_LOG").map(PathBuf::from);
        let Some(raw) = std::env::var_os("OA_CUT") else {
            return;
        };
        let raw = raw.to_string_lossy().to_string();
        if let Some(rest) = raw.strip_prefix('#') {
            if let Ok(index) = rest.parse::<u64>() {
                state.env = Some(EnvCut::Index(index));
            }
            return;
        }
        if let Some((name, number)) = raw.rsplit_once(':') {
            if let Ok(nth) = number.parse::<u64>() {
                state.env = Some(EnvCut::Point(name.to_string(), nth));
                log_want(name);
            }
        }
    }

    fn append_cut_log(path: &Option<PathBuf>, key: &str) {
        if let Some(path) = path {
            if let Some(parent) = path.parent() {
                let _ = std::fs::create_dir_all(parent);
            }
            if let Ok(mut file) = std::fs::OpenOptions::new()
                .create(true)
                .append(true)
                .open(path)
            {
                let _ = file.write_all(format!("{key}\n").as_bytes());
            }
        }
    }

    pub(crate) fn cut_point(name: &str, tag: &str) -> Option<std::io::Error> {
        let key = if tag.is_empty() {
            name.to_string()
        } else {
            format!("{name}@{tag}")
        };
        let mut state = cut_state().lock().unwrap_or_else(|e| e.into_inner());
        load_env(&mut state);
        let count = {
            let entry = state.counts.entry(key.clone()).or_insert(0);
            *entry += 1;
            *entry
        };
        state.visits += 1;
        state.seen.push(key.clone());
        let visits = state.visits;
        let log_file = state.log_file.clone();
        append_cut_log(&log_file, &key);

        if let Some(EnvCut::Index(index)) = state.env.clone() {
            if visits == index {
                log_cut(&key);
                drop(state);
                std::process::abort();
            }
        }
        if let Some(EnvCut::Point(name, nth)) = state.env.clone() {
            if key == name && count == nth {
                log_cut(&key);
                drop(state);
                std::process::abort();
            }
        }

        let quiet = matches!(&state.env, Some(EnvCut::Index(_)));
        let mut matched = None;
        let mut remove_at = None;
        for (index, arm) in state.arms.iter_mut().enumerate() {
            if arm.name == key && count.saturating_sub(arm.start) == arm.nth {
                matched = Some(arm.error.take());
                remove_at = Some(index);
                break;
            }
        }
        if let Some(index) = remove_at {
            state.arms.remove(index);
        }
        drop(state);
        if let Some(error) = matched {
            if !quiet {
                log_cut(&key);
            }
            return Some(error.unwrap_or_else(|| std::io::Error::other("power cut")));
        }
        None
    }

    pub fn cut_at(name: &str, nth: u32) {
        require_nextest();
        let mut state = cut_state().lock().unwrap_or_else(|e| e.into_inner());
        load_env(&mut state);
        match state.env {
            Some(EnvCut::Point(_, _)) => return,
            Some(EnvCut::Index(_)) => {}
            None => log_want(name),
        }
        let start = {
            let entry = state.counts.entry(name.to_string()).or_insert(0);
            *entry
        };
        state.arms.push(Arm {
            name: name.to_string(),
            nth: nth as u64,
            start,
            error: None,
        });
    }

    pub fn cut_fail(name: &str, nth: u32, error: std::io::Error) {
        require_nextest();
        let mut state = cut_state().lock().unwrap_or_else(|e| e.into_inner());
        load_env(&mut state);
        match state.env {
            Some(EnvCut::Point(_, _)) => return,
            Some(EnvCut::Index(_)) => {}
            None => log_want(name),
        }
        let start = {
            let entry = state.counts.entry(name.to_string()).or_insert(0);
            *entry
        };
        state.arms.push(Arm {
            name: name.to_string(),
            nth: nth as u64,
            start,
            error: Some(error),
        });
    }

    pub fn cut_seen() -> Vec<String> {
        let state = cut_state().lock().unwrap_or_else(|e| e.into_inner());
        state.seen.clone()
    }

    fn clock_path() -> Option<PathBuf> {
        std::env::var_os("OA_CLOCK").map(PathBuf::from)
    }

    fn read_u64(path: &std::path::Path) -> Option<u64> {
        std::fs::read_to_string(path)
            .ok()
            .and_then(|text| text.trim().parse::<u64>().ok())
    }

    fn deadlines() -> &'static Mutex<BTreeSet<u64>> {
        static SET: OnceLock<Mutex<BTreeSet<u64>>> = OnceLock::new();
        SET.get_or_init(|| Mutex::new(BTreeSet::new()))
    }

    struct DeadlineGuard {
        deadline: u64,
        clock_file: PathBuf,
    }

    impl Drop for DeadlineGuard {
        fn drop(&mut self) {
            {
                let mut set = deadlines().lock().unwrap_or_else(|e| e.into_inner());
                set.remove(&self.deadline);
            }
            write_next(&self.clock_file);
        }
    }

    fn write_next(clock_file: &std::path::Path) {
        let next = PathBuf::from(format!("{}.next", clock_file.display()));
        let set = deadlines().lock().unwrap_or_else(|e| e.into_inner());
        if let Some(first) = set.iter().next() {
            let _ = std::fs::write(next, first.to_string());
        } else {
            let _ = std::fs::remove_file(next);
        }
    }

    pub async fn wait_until_impl(clock: &dyn Clock, until_ms: u64) {
        if let Some(path) = clock_path() {
            deadlines()
                .lock()
                .unwrap_or_else(|e| e.into_inner())
                .insert(until_ms);
            let _guard = DeadlineGuard {
                deadline: until_ms,
                clock_file: path.clone(),
            };
            let mut now = 0u64;
            loop {
                if let Some(value) = read_u64(&path) {
                    now = value;
                }
                if now >= until_ms {
                    return;
                }
                write_next(&path);
                tokio::time::sleep(Duration::from_millis(20)).await;
            }
        }
        loop {
            let now = clock.now_ms();
            if now >= until_ms {
                return;
            }
            let remaining = until_ms - now;
            let slice = remaining.clamp(1, 60_000);
            tokio::time::sleep(Duration::from_millis(slice)).await;
        }
    }

    pub fn now_ms_impl() -> u64 {
        if let Some(path) = clock_path() {
            if let Some(value) = read_u64(&path) {
                return value;
            }
        }
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_millis() as u64)
            .unwrap_or(0)
    }

    pub fn file_ms_impl(real: u64) -> u64 {
        let Some(path) = clock_path() else {
            return real;
        };
        let log = PathBuf::from(format!("{}.log", path.display()));
        let Ok(text) = std::fs::read_to_string(log) else {
            return real;
        };
        let mut rows: Vec<(u64, u64)> = Vec::new();
        for line in text.lines() {
            let parts: Vec<&str> = line.split_whitespace().collect();
            if parts.len() == 2 {
                if let (Ok(a), Ok(b)) = (parts[0].parse::<u64>(), parts[1].parse::<u64>()) {
                    rows.push((a, b));
                }
            }
        }
        if rows.is_empty() {
            return real;
        }
        let mut chosen = rows[0];
        for row in &rows {
            if row.0 <= real {
                chosen = *row;
            } else {
                break;
            }
        }
        if real < rows[0].0 {
            let delta = rows[0].0 - real;
            return rows[0].1.saturating_sub(delta);
        }
        chosen.1
    }
}

#[cfg(feature = "testkit")]
pub use testkit_impl::{
    append_line, cut_at, cut_fail, cut_seen, file_ms_impl as file_ms_impl_public, log_fake,
    log_real, log_real_unknown, log_stub, now_ms_impl, require_nextest, seen_call, seen_fake,
    seen_real, tail, wait_until_impl,
};

/// 换假函数：`seam!(名字: fn(参数...) -> 返回);`。
#[macro_export]
macro_rules! seam {
    ($name:ident : $log:literal, fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!(@one $name ($log) [$($arg),*] -> $ret);
    };
    ($name:ident : fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!(@one $name (stringify!($name)) [$($arg),*] -> $ret);
    };
    ($name:ident : $log:literal, async fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!(@async $name ($log) [$($arg),*] -> $ret);
    };
    ($name:ident : async fn($($arg:ty),* $(,)?) -> $ret:ty) => {
        $crate::seam!(@async $name (stringify!($name)) [$($arg),*] -> $ret);
    };
    (@async $name:ident ($log:expr) [] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn() -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn() -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn() -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self ) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f().await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty, $a1:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0, a1: $a1) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0, a1).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0, a1: $a1, a2: $a2) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0, a1, a2).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0, a1, a2, a3).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty, $a4:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3, $a4) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3, a4: $a4) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0, a1, a2, a3, a4).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@async $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty, $a4:ty, $a5:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4, $a5) -> ::std::pin::Pin<::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>> + Send + Sync>>> {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4, $a5) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send + Sync>>,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3, $a4, $a5) -> ::std::pin::Pin<
                        ::std::boxed::Box<dyn ::std::future::Future<Output = $ret> + Send>,
                    > + Send
                    + Sync
                    + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub async fn call_async(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3, a4: $a4, a5: $a5) -> ::std::option::Option<$ret> {
                let f = Self::slot().lock().unwrap_or_else(|e| e.into_inner()).clone();
                match f {
                    ::std::option::Option::Some(f) => ::std::option::Option::Some(f(a0, a1, a2, a3, a4, a5).await),
                    ::std::option::Option::None => ::std::option::Option::None,
                }
            }
        }
    };
    (@one $name:ident ($log:expr) [] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn() -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn() -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn() -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f())
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0))
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty, $a1:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0, $a1) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0, $a1) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0, a1: $a1) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0, a1))
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0, $a1, $a2) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0, $a1, $a2) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0, a1: $a1, a2: $a2) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0, a1, a2))
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0, a1, a2, a3))
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty, $a4:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3, $a4) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3, a4: $a4) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0, a1, a2, a3, a4))
            }
        }
    };
    (@one $name:ident ($log:expr) [$a0:ty, $a1:ty, $a2:ty, $a3:ty, $a4:ty, $a5:ty] -> $ret:ty) => {
        #[cfg(feature = "testkit")]
        #[allow(non_camel_case_types)]
        pub struct $name;
        #[cfg(feature = "testkit")]
        impl $name {
            pub const LOG_NAME: &'static str = $log;
            fn slot() -> &'static ::std::sync::Mutex<
                ::std::option::Option<
                    ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4, $a5) -> $ret + Send + Sync>,
                >,
            > {
                static SLOT: ::std::sync::Mutex<
                    ::std::option::Option<
                        ::std::sync::Arc<dyn Fn($a0, $a1, $a2, $a3, $a4, $a5) -> $ret + Send + Sync>,
                    >,
                > = ::std::sync::Mutex::new(::std::option::Option::None);
                &SLOT
            }
            #[allow(dead_code)]
            pub fn set<F>(&self, f: F)
            where
                F: Fn($a0, $a1, $a2, $a3, $a4, $a5) -> $ret + Send + Sync + 'static,
            {
                $crate::seam::require_nextest();
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::Some(::std::sync::Arc::new(f));
            }
            #[allow(dead_code)]
            pub fn clear(&self) {
                *Self::slot().lock().unwrap_or_else(|e| e.into_inner()) =
                    ::std::option::Option::None;
            }
            #[allow(dead_code)]
            pub fn has_fake(&self) -> bool {
                Self::slot().lock().unwrap_or_else(|e| e.into_inner()).is_some()
            }
            #[allow(dead_code)]
            pub fn call(&self, a0: $a0, a1: $a1, a2: $a2, a3: $a3, a4: $a4, a5: $a5) -> ::std::option::Option<$ret> {
                let f = Self::slot()
                    .lock()
                    .unwrap_or_else(|e| e.into_inner())
                    .clone();
                f.map(|f| f(a0, a1, a2, a3, a4, a5))
            }
        }
    };
}

/// 走到一个换假函数的正文，或者交回假的答案。
#[macro_export]
macro_rules! via {
    ($name:ident, $($arg:expr),* $(,)?) => {{
        #[cfg(feature = "testkit")]
        {
            if $name.has_fake() {
                match $name.call($($arg),*) {
                    ::std::option::Option::Some(value) => {
                        $crate::seam::log_fake($name::LOG_NAME);
                        return value;
                    }
                    ::std::option::Option::None => unreachable!("seam fake disappeared"),
                }
            }
            $crate::seam::log_real($name::LOG_NAME);
        }
    }};
}

/// 异步函数的接缝：换上的假返回 BoxFuture，`.await` 它。
#[macro_export]
macro_rules! via_async {
    ($name:ident, $($arg:expr),* $(,)?) => {{
        #[cfg(feature = "testkit")]
        {
            if $name.has_fake() {
                match $name.call_async($($arg),*).await {
                    ::std::option::Option::Some(value) => {
                        $crate::seam::log_fake($name::LOG_NAME);
                        return value;
                    }
                    ::std::option::Option::None => unreachable!("seam fake disappeared"),
                }
            }
            $crate::seam::log_real_unknown($name::LOG_NAME);
        }
    }};
}

/// 不能换假、只记一笔接缝的函数开头用。
#[macro_export]
macro_rules! mark {
    ($name:literal) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::seam::log_real($name);
        }
    }};
    ($name:literal, ?) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::seam::log_real_unknown($name);
        }
    }};
}

/// 骨架放的还没有正文的空函数。
#[macro_export]
macro_rules! stub {
    ($id:literal) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::seam::log_stub($id);
        }
        panic!("not built yet: {}", $id)
    }};
    ($id:literal, $value:expr) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::seam::log_stub($id);
        }
        $value
    }};
}

/// 断电点。
#[macro_export]
macro_rules! cut {
    ($name:literal) => {{
        #[cfg(feature = "testkit")]
        {
            if let ::std::option::Option::Some(error) = $crate::seam::cut::fire($name, "") {
                return ::std::result::Result::Err(error.into());
            }
        }
    }};
    ($name:literal, $tag:expr) => {{
        #[cfg(feature = "testkit")]
        {
            let tag: &str = &$tag;
            if let ::std::option::Option::Some(error) = $crate::seam::cut::fire($name, tag) {
                return ::std::result::Result::Err(error.into());
            }
        }
    }};
}

/// 包住一个只许用 `core` 的包里的函数调用：照计数探针的前后差写接缝记录。
#[macro_export]
macro_rules! seen {
    ($($seg:ident)::+ ( $($arg:expr),* $(,)? )) => {{
        #[cfg(feature = "testkit")]
        {
            let full = stringify!($($seg)::+);
            $crate::seam::seen_call(
                full,
                file!(),
                line!(),
                || probe::hits($crate::seam::tail(full)),
                || probe::stub_serial(),
                || probe::last_stub(),
                || $($seg)::+($($arg),*),
            )
        }
        #[cfg(not(feature = "testkit"))]
        {
            $($seg)::+($($arg),*)
        }
    }};
}

pub mod cut {
    #[cfg(feature = "testkit")]
    pub fn at(name: &str, nth: u32) {
        crate::seam::testkit_impl::cut_at(name, nth);
    }

    #[cfg(not(feature = "testkit"))]
    pub fn at(_name: &str, _nth: u32) {}

    #[cfg(feature = "testkit")]
    pub fn fail(name: &str, nth: u32, error: std::io::Error) {
        crate::seam::testkit_impl::cut_fail(name, nth, error);
    }

    #[cfg(not(feature = "testkit"))]
    pub fn fail(_name: &str, _nth: u32, _error: std::io::Error) {}

    #[cfg(feature = "testkit")]
    pub fn seen() -> Vec<String> {
        crate::seam::testkit_impl::cut_seen()
    }

    #[cfg(not(feature = "testkit"))]
    pub fn seen() -> Vec<String> {
        Vec::new()
    }

    #[cfg(feature = "testkit")]
    pub fn fire(name: &str, tag: &str) -> Option<std::io::Error> {
        crate::seam::testkit_impl::cut_point(name, tag)
    }
}

/// 等到某个毫秒时刻；给了 `OA_CLOCK` 就每 20 毫秒看一次文件，没有就照真时间睡。
pub async fn wait_until(clock: &dyn crate::Clock, until_ms: u64) {
    #[cfg(feature = "testkit")]
    {
        testkit_impl::wait_until_impl(clock, until_ms).await;
    }
    #[cfg(not(feature = "testkit"))]
    {
        loop {
            let now = clock.now_ms();
            if now >= until_ms {
                break;
            }
            let remaining = until_ms - now;
            let slice = remaining.clamp(1, 60_000);
            tokio::time::sleep(std::time::Duration::from_millis(slice)).await;
        }
    }
}

/// 现在的毫秒数；给了 `OA_CLOCK` 就读文件。
pub fn now_ms() -> u64 {
    #[cfg(feature = "testkit")]
    {
        testkit_impl::now_ms_impl()
    }
    #[cfg(not(feature = "testkit"))]
    {
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_millis() as u64)
            .unwrap_or(0)
    }
}

/// 文件的真实时间换算成拨过的钟。
pub fn file_ms(real: u64) -> u64 {
    #[cfg(feature = "testkit")]
    {
        testkit_impl::file_ms_impl(real)
    }
    #[cfg(not(feature = "testkit"))]
    {
        real
    }
}
