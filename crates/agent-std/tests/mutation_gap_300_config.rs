use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::Layer;
use agent_std::config::layers::LayerDir;
use agent_std::config::skills::{parse_frontmatter, SkillFrontmatter};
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
        let name = format!(
            "mut-300-config-{label}-{}-{count}-{nanos}",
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

fn profile_ok() -> &'static str {
    "default = \"deny\"\n"
}

fn parse_err(text: &str, message: &str) {
    assert_eq!(
        parse_frontmatter(text),
        Err(ConfigError::Parse {
            path: String::new(),
            message: message.to_string(),
        }),
        "parse_frontmatter must reject: {message}"
    );
}

#[test]
fn profile_names_valid_accepted() {
    let temp = TempDir::new("profile-names-valid");
    let g = temp.path.join("global");
    write(&g.join("profiles/simple.toml"), profile_ok());
    write(&g.join("profiles/a_b-c.toml"), profile_ok());
    let long = "a".repeat(64);
    write(&g.join(format!("profiles/{long}.toml")), profile_ok());
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("profile_names_valid_accepted: valid profile names load");
    assert!(
        config.profiles.get("simple").is_some(),
        "profile_names_valid_accepted: simple is loaded"
    );
    assert!(
        config.profiles.get("a_b-c").is_some(),
        "profile_names_valid_accepted: underscore and hyphen are allowed"
    );
    assert!(
        config.profiles.get(&long).is_some(),
        "profile_names_valid_accepted: 64 characters is allowed"
    );
}

#[test]
fn profile_name_too_long_rejected() {
    let temp = TempDir::new("profile-name-too-long");
    let g = temp.path.join("global");
    let name = "a".repeat(65);
    let path = g.join("profiles").join(format!("{name}.toml"));
    write(&path, profile_ok());
    let expected = format!("profile file name must match [A-Za-z0-9_-]{{1,64}}: {name}.toml");
    assert_eq!(
        load(&[layer(Layer::Global, &g)], None).err(),
        Some(ConfigError::Parse {
            path: path.display().to_string(),
            message: expected,
        }),
        "profile_name_too_long_rejected: 65 characters must be rejected"
    );
}

#[test]
fn profile_name_invalid_characters_rejected() {
    for name in ["bad.name", "bad name", "bad!name"] {
        let temp = TempDir::new("profile-name-invalid");
        let g = temp.path.join("global");
        let path = g.join("profiles").join(format!("{name}.toml"));
        write(&path, profile_ok());
        let expected = format!("profile file name must match [A-Za-z0-9_-]{{1,64}}: {name}.toml");
        assert_eq!(
            load(&[layer(Layer::Global, &g)], None).err(),
            Some(ConfigError::Parse {
                path: path.display().to_string(),
                message: expected,
            }),
            "profile_name_invalid_characters_rejected: {name} must be rejected"
        );
    }
}

#[test]
fn profile_non_toml_files_ignored() {
    let temp = TempDir::new("profile-non-toml");
    let g = temp.path.join("global");
    write(&g.join("profiles/keep.toml"), profile_ok());
    write(&g.join("profiles/notes.txt"), "not = [valid");
    write(&g.join("profiles/README"), "not = [valid");
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("profile_non_toml_files_ignored: non-toml files are ignored");
    assert!(
        config.profiles.get("keep").is_some(),
        "profile_non_toml_files_ignored: keep.toml is loaded"
    );
}

#[test]
fn prompts_tools_as_file_ignored() {
    let temp = TempDir::new("prompts-tools-file");
    let g = temp.path.join("global");
    write(&g.join("prompts/hello.md"), "H");
    write(&g.join("prompts/tools"), "not a directory");
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("prompts_tools_as_file_ignored: prompts/tools as a file is ignored");
    assert_eq!(
        config.prompts.get("hello").map(String::as_str),
        Some("H"),
        "prompts_tools_as_file_ignored: regular prompts still load"
    );
    let mut expected: Vec<String> = agent_std::config::prompts::builtin().into_keys().collect();
    expected.push("hello".to_string());
    expected.sort();
    assert_eq!(
        config.prompts.names(),
        expected,
        "prompts_tools_as_file_ignored: a file named tools adds no tool prompts"
    );
}

#[test]
fn prompts_tools_dir_loaded() {
    let temp = TempDir::new("prompts-tools-dir");
    let g = temp.path.join("global");
    write(&g.join("prompts/tools/extra.md"), "T");
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("prompts_tools_dir_loaded: prompts/tools directory loads");
    assert_eq!(
        config.prompts.get("tools/extra").map(String::as_str),
        Some("T"),
        "prompts_tools_dir_loaded: tools/extra is loaded"
    );
}

#[test]
fn skill_md_exactly_1_mib_allowed() {
    let temp = TempDir::new("skill-exact-1mib");
    let g = temp.path.join("global");
    let front = "---\nname: exact\ndescription: ok\n---\n";
    let mut body = String::with_capacity(1_048_576);
    body.push_str(front);
    body.push_str(&"x".repeat(1_048_576 - front.len()));
    assert_eq!(
        body.len(),
        1_048_576,
        "skill_md_exactly_1_mib_allowed: fixture size"
    );
    write(&g.join("skills/exact/SKILL.md"), &body);
    let config = load(&[layer(Layer::Global, &g)], None)
        .expect("skill_md_exactly_1_mib_allowed: exactly 1 MiB loads");
    assert_eq!(
        config.skills.names(),
        vec!["exact".to_string()],
        "skill_md_exactly_1_mib_allowed: the skill is kept"
    );
    assert!(
        config.warnings.is_empty(),
        "skill_md_exactly_1_mib_allowed: no warning for exactly 1 MiB"
    );
}

#[test]
fn load_config_toml_directory_returns_io() {
    let temp = TempDir::new("config-toml-dir");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("config.toml")).expect("create config.toml directory");
    match load(&[layer(Layer::Global, &g)], None) {
        Err(ConfigError::Io { path, message }) => {
            assert_eq!(
                path,
                g.join("config.toml").display().to_string(),
                "load_config_toml_directory_returns_io: path is config.toml"
            );
            assert!(
                !message.is_empty(),
                "load_config_toml_directory_returns_io: message is nonempty"
            );
        }
        other => panic!("load_config_toml_directory_returns_io: expected Io error, got {other:?}"),
    }
}

#[test]
fn load_models_toml_directory_returns_io() {
    let temp = TempDir::new("models-toml-dir");
    let g = temp.path.join("global");
    fs::create_dir_all(g.join("models.toml")).expect("create models.toml directory");
    match load(&[layer(Layer::Global, &g)], None) {
        Err(ConfigError::Io { path, message }) => {
            assert_eq!(
                path,
                g.join("models.toml").display().to_string(),
                "load_models_toml_directory_returns_io: path is models.toml"
            );
            assert!(
                !message.is_empty(),
                "load_models_toml_directory_returns_io: message is nonempty"
            );
        }
        other => panic!("load_models_toml_directory_returns_io: expected Io error, got {other:?}"),
    }
}

#[test]
fn frontmatter_empty_key_rejected() {
    parse_err(
        "---\n: value\nname: deploy\ndescription: x\n---\n",
        "unsupported front matter line 2: : value",
    );
}

#[test]
fn frontmatter_invalid_key_character_rejected() {
    parse_err(
        "---\nbad.key: value\nname: deploy\ndescription: x\n---\n",
        "unsupported front matter line 2: bad.key: value",
    );
}

#[test]
fn frontmatter_key_underscore_and_hyphen_allowed() {
    let text = "---\nname: deploy\ndescription: x\nx_y-z: value\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "x".to_string(),
        }),
        "frontmatter_key_underscore_and_hyphen_allowed: unknown keys with _ and - are accepted"
    );
}

#[test]
fn frontmatter_final_description_block_parsed() {
    let text = "---\nname: deploy\ndescription: >\n  long desc\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "long desc".to_string(),
        }),
        "frontmatter_final_description_block_parsed: a trailing block sets description"
    );
}

#[test]
fn frontmatter_empty_name_rejected() {
    parse_err(
        "---\nname: \"\"\ndescription: x\n---\n",
        "SKILL.md front matter has no name",
    );
}

#[test]
fn frontmatter_blank_description_rejected() {
    parse_err(
        "---\nname: deploy\ndescription: \"   \"\n---\n",
        "SKILL.md front matter has no description",
    );
}

#[test]
fn frontmatter_double_quoted_backslash_unescaped() {
    let text = "---\nname: deploy\ndescription: \"a\\\\b\"\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "a\\b".to_string(),
        }),
        "frontmatter_double_quoted_backslash_unescaped: double backslash becomes one"
    );
}

#[test]
fn frontmatter_single_quoted_escape_pairs_unescaped() {
    let text = "---\nname: deploy\ndescription: 'it''s ok'\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "it's ok".to_string(),
        }),
        "frontmatter_single_quoted_escape_pairs_unescaped: doubled quote becomes one"
    );
}

#[test]
fn frontmatter_single_quoted_lone_apostrophe_preserved() {
    let text = "---\nname: deploy\ndescription: 'it's'\n---\n";
    assert_eq!(
        parse_frontmatter(text),
        Ok(SkillFrontmatter {
            name: "deploy".to_string(),
            description: "it's".to_string(),
        }),
        "frontmatter_single_quoted_lone_apostrophe_preserved: lone apostrophe is kept"
    );
}

#[test]
fn frontmatter_unterminated_double_quote_rejected() {
    parse_err(
        "---\nname: deploy\ndescription: \"abc\n---\n",
        "unterminated quoted value for description",
    );
}

#[test]
fn frontmatter_unterminated_single_quote_rejected() {
    parse_err(
        "---\nname: deploy\ndescription: 'abc\n---\n",
        "unterminated quoted value for description",
    );
}

#[test]
fn frontmatter_flow_prefix_ampersand_rejected() {
    parse_err(
        "---\nname: &deploy\ndescription: x\n---\n",
        "name must be a single-line value or a | or > block",
    );
}

#[test]
fn frontmatter_flow_prefix_asterisk_rejected() {
    parse_err(
        "---\nname: *deploy\ndescription: x\n---\n",
        "name must be a single-line value or a | or > block",
    );
}

#[test]
fn frontmatter_flow_prefix_bang_rejected() {
    parse_err(
        "---\nname: !deploy\ndescription: x\n---\n",
        "name must be a single-line value or a | or > block",
    );
}
