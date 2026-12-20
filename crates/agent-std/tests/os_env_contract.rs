//! Env 契约测试里只在 Unix 上成立的一例（`08-std-store-env.md#env-path`、`08-std-store-env.md#env-resolve`）：
//! 指向根外的符号链接要报 `OutsideRoot`。

#[cfg(unix)]
mod unix {
    use std::fs;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU32, Ordering};
    use std::time::{SystemTime, UNIX_EPOCH};

    use agent_runtime::os;
    use agent_runtime::testkit::MemEnv;
    use agent_runtime::{Access, Env, EnvError};
    use agent_std::env::local::LocalEnv;

    static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

    struct TempDir {
        path: PathBuf,
    }

    impl TempDir {
        fn new(label: &str) -> TempDir {
            let nanos = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_or(0, |since| since.subsec_nanos());
            let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
            let name = format!(
                "os-env-contract-{label}-{}-{count}-{nanos}",
                std::process::id()
            );
            let path = std::env::temp_dir().join(name);
            fs::create_dir(&path).expect("create the temporary directory");
            TempDir { path }
        }
    }

    impl Drop for TempDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.path);
        }
    }

    #[tokio::test]
    async fn os_resolve_symlink_outside_root() {
        let temp = TempDir::new("symlink-outside");
        let t = os::real_path(&temp.path).expect("resolve the temporary directory");
        let root = t.join("root");
        fs::create_dir(&root).expect("create the local root");
        let outside = t.join("outside.txt");
        fs::write(&outside, b"secret").expect("write outside.txt");
        std::os::unix::fs::symlink(&outside, root.join("escape")).expect("create the symlink");

        let local = LocalEnv::new(root, Vec::new(), Vec::new(), None, 1048576, 1048576)
            .expect("create the local env");
        let mem = MemEnv::new(PathBuf::from("/work"));
        mem.alias("escape", "/outside/target.txt");

        let mem_error = mem
            .resolve("escape", Access::Read)
            .expect_err("MemEnv symlink escape must be rejected");
        let local_error = local
            .resolve("escape", Access::Read)
            .expect_err("LocalEnv symlink escape must be rejected");
        assert!(
            matches!(mem_error, EnvError::OutsideRoot { .. }),
            "MemEnv: {mem_error:?}"
        );
        assert!(
            matches!(local_error, EnvError::OutsideRoot { .. }),
            "LocalEnv: {local_error:?}"
        );
        assert_eq!(
            std::mem::discriminant(&mem_error),
            std::mem::discriminant(&local_error),
            "error kind differs"
        );
    }
}
