//! 配置的层里只在 Unix 上成立的用例（`06-registry-config.md#layers`）。

#[cfg(unix)]
use std::fs;
#[cfg(unix)]
use std::path::PathBuf;
#[cfg(unix)]
use std::sync::atomic::{AtomicU32, Ordering};
#[cfg(unix)]
use std::time::{SystemTime, UNIX_EPOCH};

#[cfg(unix)]
use agent_std::config::layers::project_trusted;

#[cfg(unix)]
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

#[cfg(unix)]
struct TempDir {
    path: PathBuf,
}

#[cfg(unix)]
impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "os-config-layers-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }
}

#[cfg(unix)]
impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

#[cfg(unix)]
#[test]
fn symlink_resolved() {
    use std::os::unix::fs::symlink;

    let temp = TempDir::new("symlink-resolved");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    let link = temp.path.join("link");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    symlink(&app, &link).expect("create the symlink");
    let real_app = fs::canonicalize(&app).expect("canonicalize app");
    let toml = format!(
        "[trust]\nprojects = [\"{}\"]\n",
        real_app.display().to_string().replace('\\', "/")
    );
    fs::write(global.join("config.toml"), toml).expect("write config.toml");
    assert_eq!(project_trusted(&global, &link), Ok(true));
}
