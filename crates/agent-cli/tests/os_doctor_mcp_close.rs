#![cfg(unix)]

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;

const BIN: &str = env!("CARGO_BIN_EXE_openagent");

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
            "os-doctor-mcp-close-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

struct Dirs {
    _tmp: TempDir,
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

fn setup(label: &str) -> Dirs {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).expect("create home");
    std::fs::create_dir_all(&user).expect("create user");
    std::fs::create_dir_all(&work).expect("create work");
    Dirs {
        _tmp: tmp,
        home,
        user,
        work,
    }
}

fn doctor(dirs: &Dirs) -> Output {
    Command::new(BIN)
        .args(["doctor", "--json"])
        .current_dir(&dirs.work)
        .env("OPEN_AGENT_HOME", &dirs.home)
        .env("HOME", &dirs.user)
        .env("USERPROFILE", &dirs.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

fn find_python3() -> Option<PathBuf> {
    for name in ["python3", "python"] {
        let Some(path) = os::find_program(
            name,
            std::env::var_os("PATH").as_deref(),
            std::env::var_os("PATHEXT").as_deref(),
        ) else {
            continue;
        };
        let probe = Command::new(&path)
            .args([
                "-c",
                "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)",
            ])
            .output();
        if let Ok(output) = probe {
            if output.status.code() == Some(0) {
                return Some(path);
            }
        }
    }
    None
}

#[test]
fn doctor_closes_mcp_server_with_eof_hook() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let dirs = setup("mcp-close");
    let marker = os::real_path(&dirs.work)
        .expect("real work")
        .join("closed.marker");
    let script = "\"$1\" \"$2\"; echo done > \"$3\"";
    let config = format!(
        "[mcp.x]\ncommand = \"sh\"\nargs = ['-c', '{}', 'sh', '{}', '{}', '{}']\n",
        script,
        python.display(),
        fixture.display(),
        marker.display()
    );
    std::fs::write(dirs.home.join("config.toml"), config).expect("write config.toml");

    let output = doctor(&dirs);
    let stdout = String::from_utf8_lossy(&output.stdout);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    assert!(
        marker.exists(),
        "the server did not get its stdin EOF hook: {stdout}"
    );
}
