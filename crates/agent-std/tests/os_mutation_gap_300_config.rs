#![cfg(unix)]

use std::fs;
use std::os::unix::fs::symlink;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::Layer;
use agent_std::config::layers::LayerDir;
use agent_std::config::{load, ConfigError};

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
        let name = format!("mut-300-os-{label}-{}-{count}-{nanos}", std::process::id());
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

fn layer(layer: Layer, dir: &Path) -> LayerDir {
    LayerDir {
        layer,
        dir: dir.to_path_buf(),
    }
}

fn write(path: &Path, content: impl AsRef<[u8]>) {
    fs::create_dir_all(path.parent().expect("path has a parent")).expect("create directories");
    fs::write(path, content).expect("write file");
}

fn assert_io(err: Result<agent_std::config::Config, ConfigError>, path: &Path, name: &str) {
    match err {
        Err(ConfigError::Io { path: got, message }) => {
            assert_eq!(got, path.display().to_string(), "{name}: error path");
            assert!(!message.is_empty(), "{name}: error message is nonempty");
        }
        other => panic!("{name}: expected Io error, got {other:?}"),
    }
}

#[test]
fn load_profiles_non_directory_returns_io() {
    let temp = TempDir::new("profiles-not-dir");
    let g = temp.path.join("global");
    write(&g.join("profiles"), "not a directory");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("profiles"),
        "load_profiles_non_directory_returns_io",
    );
}

#[test]
fn collect_prompts_non_directory_returns_io() {
    let temp = TempDir::new("prompts-not-dir");
    let g = temp.path.join("global");
    write(&g.join("prompts"), "not a directory");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("prompts"),
        "collect_prompts_non_directory_returns_io",
    );
}

#[test]
fn collect_prompts_metadata_symlink_loop_returns_io() {
    let temp = TempDir::new("prompts-meta-loop");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("prompts")).expect("create prompts directory");
    symlink("loop.md", g.join("prompts/loop.md")).expect("create a symlink loop");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("prompts/loop.md"),
        "collect_prompts_metadata_symlink_loop_returns_io",
    );
}

#[test]
fn collect_prompts_dangling_symlink_skipped() {
    let temp = TempDir::new("prompts-dangling");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("prompts")).expect("create prompts directory");
    symlink("missing.md", g.join("prompts/bad.md")).expect("create a dangling symlink");
    write(&g.join("prompts/ok.md"), "OK");
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("collect_prompts_dangling_symlink_skipped: dangling prompt links are skipped");
    assert_eq!(
        config.prompts.get("ok").map(String::as_str),
        Some("OK"),
        "collect_prompts_dangling_symlink_skipped: ok.md loads"
    );
    assert!(
        config.prompts.get("bad").is_none(),
        "collect_prompts_dangling_symlink_skipped: bad.md is skipped"
    );
}

#[test]
fn load_prompts_tools_metadata_symlink_loop_returns_io() {
    let temp = TempDir::new("tools-meta-loop");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("prompts")).expect("create prompts directory");
    symlink("tools", g.join("prompts/tools")).expect("create a symlink loop");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("prompts/tools"),
        "load_prompts_tools_metadata_symlink_loop_returns_io",
    );
}

#[test]
fn scan_skill_dir_non_directory_returns_io() {
    let temp = TempDir::new("skills-not-dir");
    let g = temp.path.join("global");
    write(&g.join("skills"), "not a directory");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("skills"),
        "scan_skill_dir_non_directory_returns_io",
    );
}

#[test]
fn scan_skill_dir_skill_md_symlink_loop_returns_io() {
    let temp = TempDir::new("skill-md-loop");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("skills/s")).expect("create skill directory");
    symlink("SKILL.md", g.join("skills/s/SKILL.md")).expect("create a symlink loop");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("skills/s/SKILL.md"),
        "scan_skill_dir_skill_md_symlink_loop_returns_io",
    );
}

#[test]
fn load_instructions_symlink_loop_returns_io() {
    let temp = TempDir::new("instructions-loop");
    let g = temp.path.join("global");
    fs::create_dir_all(&g).expect("create global directory");
    symlink("AGENTS.override.md", g.join("AGENTS.override.md")).expect("create a symlink loop");
    assert_io(
        load(&[layer(Layer::Global, &g)], None),
        &g.join("AGENTS.override.md"),
        "load_instructions_symlink_loop_returns_io",
    );
}
