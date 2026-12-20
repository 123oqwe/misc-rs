use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::Layer;
use agent_std::config::layers::{project_trusted, standard, LayerDir};
use agent_std::config::ConfigError;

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
            "config-layers-{label}-{}-{count}-{nanos}",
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

fn toml_path(path: &Path) -> String {
    path.display().to_string().replace('\\', "/")
}

fn layer_dir(layer: Layer, dir: &str) -> LayerDir {
    LayerDir {
        layer,
        dir: PathBuf::from(dir),
    }
}

#[test]
fn trusted_flags() {
    assert!(layer_dir(Layer::Builtin, "/b").trusted());
    assert!(layer_dir(Layer::Global, "/g").trusted());
    assert!(!layer_dir(Layer::Project { trusted: false }, "/p").trusted());
    assert!(layer_dir(Layer::Project { trusted: true }, "/p").trusted());
}

#[test]
fn standard_two_layers() {
    assert_eq!(
        standard(Path::new("/g"), Path::new("/p"), true),
        vec![
            LayerDir {
                layer: Layer::Global,
                dir: PathBuf::from("/g"),
            },
            LayerDir {
                layer: Layer::Project { trusted: true },
                dir: PathBuf::from("/p").join(".open-agent"),
            },
        ]
    );
}

#[test]
fn no_global_config() {
    let temp = TempDir::new("no-global-config");
    let global = temp.path.join("global");
    let project = temp.path.join("project");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&project).expect("create the project directory");
    assert_eq!(project_trusted(&global, &project), Ok(false));
}

#[test]
fn listed_project_trusted() {
    let temp = TempDir::new("listed-project-trusted");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    let toml = format!("[trust]\nprojects = [\"{}\"]\n", toml_path(&app));
    fs::write(global.join("config.toml"), toml).expect("write config.toml");
    assert_eq!(project_trusted(&global, &app), Ok(true));
}

#[test]
fn missing_project_entries_skipped() {
    let temp = TempDir::new("missing-project-entries");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    let gone = temp.path.join("gone");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    let toml = format!(
        "[trust]\nprojects = [\"{}\", \"{}\"]\n",
        toml_path(&gone),
        toml_path(&app)
    );
    fs::write(global.join("config.toml"), toml).expect("write config.toml");
    assert_eq!(project_trusted(&global, &app), Ok(true));
    let only_gone = format!("[trust]\nprojects = [\"{}\"]\n", toml_path(&gone));
    fs::write(global.join("config.toml"), only_gone).expect("write config.toml");
    assert_eq!(project_trusted(&global, &app), Ok(false));
}

#[test]
fn subdir_not_trusted() {
    let temp = TempDir::new("subdir-not-trusted");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    let sub = app.join("sub");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    fs::create_dir(&sub).expect("create the sub directory");
    let toml = format!("[trust]\nprojects = [\"{}\"]\n", toml_path(&app));
    fs::write(global.join("config.toml"), toml).expect("write config.toml");
    assert_eq!(project_trusted(&global, &sub), Ok(false));
}

#[test]
fn relative_entry_rejected() {
    let temp = TempDir::new("relative-entry-rejected");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    fs::write(
        global.join("config.toml"),
        "[trust]\nprojects = [\"app\"]\n",
    )
    .expect("write config.toml");
    assert_eq!(
        project_trusted(&global, &app),
        Err(ConfigError::Parse {
            path: global.join("config.toml").display().to_string(),
            message: "[trust] projects entry is not an absolute path: app".to_string(),
        })
    );
}

#[test]
fn unknown_key_rejected() {
    let temp = TempDir::new("unknown-key-rejected");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    fs::write(global.join("config.toml"), "[trust]\nproject = []\n").expect("write config.toml");
    match project_trusted(&global, &app) {
        Err(ConfigError::Parse { path, message }) => {
            assert_eq!(path, global.join("config.toml").display().to_string());
            assert!(message.contains("unknown field `project`"), "{message}");
        }
        other => panic!("expected a parse error, got {other:?}"),
    }
}
