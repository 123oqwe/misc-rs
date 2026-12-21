//! 长路径的 skill 在 Windows 上不被误判成 links outside（`10-std-extensions.md#skills`）。

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os::real_path;
use agent_runtime::Layer;
use agent_std::config::layers::LayerDir;
use agent_std::config::load;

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
            "os-config-skills-{label}-{}-{count}-{nanos}",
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

#[test]
fn long_skill_path_loaded() {
    let temp = TempDir::new("long-skill");
    let mut parent = real_path(&temp.path).expect("resolve the temporary directory");
    while parent
        .join("home")
        .join(".open-agent")
        .join("skills")
        .to_string_lossy()
        .chars()
        .count()
        < 200
    {
        parent = parent.join("padding-directory-name");
    }
    let g = parent.join("home").join(".open-agent");
    let skills = g.join("skills");
    let folder = "long-skill-folder-name-for-windows-long-path-check-letters";
    let skill_md = skills.join(folder).join("SKILL.md");
    write(
        &skill_md,
        format!("---\nname: {folder}\ndescription: long path\n---\n"),
    );

    let skills_len = skills.to_string_lossy().chars().count();
    let md_len = skill_md.to_string_lossy().chars().count();
    assert!(
        (200..=250).contains(&skills_len),
        "the skills directory length {skills_len} must be within 200..=250"
    );
    assert!(md_len > 260, "the SKILL.md length {md_len} must exceed 260");

    let config = load(&[layer(Layer::Global, &g)], None).expect("load the config");
    assert_eq!(
        config.skills.names(),
        vec![folder.to_string()],
        "the skill in the long path is loaded"
    );
    assert!(
        config.warnings.iter().all(|w| !w.contains("links outside")),
        "no links outside warning, got {:?}",
        config.warnings
    );
}
