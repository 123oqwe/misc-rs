use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os::{display_path, real_path};
use agent_runtime::testkit::{assemble_ctx, MemEnv};
use agent_runtime::{Extension, Json, Layer, Source};
use agent_std::config::layers::LayerDir;
use agent_std::config::mcp::McpServer;
use agent_std::config::{load, ConfigError, ConfigFile};
use agent_std::ext::skills::Skills;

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
        let name = format!("config-load-{label}-{}-{count}-{nanos}", std::process::id());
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

fn mkdir(dir: &Path) {
    fs::create_dir_all(dir).expect("create directories");
}

fn write(path: &Path, content: impl AsRef<[u8]>) {
    mkdir(path.parent().expect("path has a parent"));
    fs::write(path, content).expect("write file");
}

fn skill_md(name: &str, description: &str) -> String {
    format!("---\nname: {name}\ndescription: {description}\n---\n")
}

#[test]
fn builtin_only() {
    let config = load(&[], None).unwrap();
    assert_eq!(config.file, ConfigFile::default());
    assert!(config.file.compactor.is_none());
    assert_eq!(
        config.profiles.names(),
        vec!["default".to_string(), "readonly".to_string()]
    );
    assert_eq!(
        config.prompts.names(),
        vec![
            "compact".to_string(),
            "system".to_string(),
            "tools/bash".to_string(),
            "tools/edit".to_string(),
            "tools/read".to_string(),
            "tools/write".to_string(),
        ]
    );
    assert!(config.skills.names().is_empty());
    assert!(config.mcp.names().is_empty());
    assert_eq!(config.instructions, None);
    assert!(config.warnings.is_empty());
    assert_eq!(
        config.prompts.entry("system").unwrap().source,
        Source::File {
            layer: Layer::Builtin,
            path: "builtin:prompts/system.md".to_string(),
        }
    );
}

#[test]
fn global_overrides_prompt() {
    let temp = TempDir::new("global-overrides-prompt");
    let g = temp.path.join("home").join(".open-agent");
    write(&g.join("prompts/system.md"), "G");
    let config = load(&[layer(Layer::Global, &g)], None).unwrap();
    assert_eq!(config.prompts.get("system").unwrap().as_str(), "G");
    assert_eq!(
        config.prompts.entry("system").unwrap().shadowed,
        vec![Source::File {
            layer: Layer::Builtin,
            path: "builtin:prompts/system.md".to_string(),
        }]
    );
}

#[test]
fn config_merge() {
    let temp = TempDir::new("config-merge");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    write(
        &g.join("config.toml"),
        "model = \"a\"\ncompactor = \"summary\"\n[limits]\nread_max_bytes = 5\n[mcp.x]\ncommand = \"x1\"\nargs = [\"--a\"]\n[env.local]\npass_env = [\"A\"]\n[ext.e]\na = 1\nb = 2\n",
    );
    write(
        &p.join("config.toml"),
        "model = \"b\"\ncompactor = \"none\"\n[limits]\nblob_max_bytes = 7\n[mcp.x]\ncommand = \"x2\"\n[env.local]\nshell = \"sh\"\n[ext.e]\na = 3\n",
    );
    let layers = vec![
        layer(Layer::Global, &g),
        layer(Layer::Project { trusted: true }, &p),
    ];
    let config = load(&layers, None).unwrap();
    assert_eq!(config.file.model, Some("b".to_string()));
    assert_eq!(config.file.compactor, Some("none".to_string()));
    assert_eq!(config.file.limits.read_max_bytes, 5);
    assert_eq!(config.file.limits.blob_max_bytes, 7);
    assert_eq!(config.file.limits.tool_output_max_bytes, 51_200);
    assert_eq!(
        config.mcp.get("x"),
        Some(&McpServer {
            command: "x2".to_string(),
            args: Vec::new(),
            env: Vec::new(),
        })
    );
    assert_eq!(config.file.env.local.pass_env, vec!["A".to_string()]);
    assert_eq!(config.file.env.local.shell, Some("sh".to_string()));
    assert_eq!(
        config.file.ext.get("e"),
        Some(&serde_json::json!({"a": 3}))
    );
}

#[test]
fn untrusted_project_files_ignored() {
    let temp = TempDir::new("untrusted-project-files-ignored");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    mkdir(&g);
    write(&p.join("config.toml"), "model = \"b\"\n");
    write(
        &p.join("models.toml"),
        "[models.evil]\nvendor = \"v\"\nprotocol = \"openai_compat\"\nid = \"e\"\nbase_url = \"https://api.example.com\"\nkey = { env = \"EVIL_KEY\" }\nwindow = 1000\nprice = { input = 1, output = 2, cache_read = 3, cache_write = 4 }\ncaps = { images = false, parallel_tools = true, thinking = false }\n",
    );
    write(&p.join("prompts/system.md"), "P");
    write(
        &p.join("profiles/default.toml"),
        "default = \"deny\"\nunknown_key = 1\n",
    );
    let layers = vec![
        layer(Layer::Global, &g),
        layer(Layer::Project { trusted: false }, &p),
    ];
    let config = load(&layers, None).unwrap();
    assert_eq!(config.file.model, None);
    assert_eq!(config.models.get("evil"), None);
    let builtin_prompts = agent_std::config::prompts::builtin();
    assert_eq!(
        config.prompts.get("system"),
        Some(&builtin_prompts["system"])
    );
    let builtin_profiles = agent_std::config::profiles::builtin();
    assert_eq!(
        config.profiles.get("default"),
        Some(&builtin_profiles["default"])
    );
    assert_eq!(
        config.warnings,
        vec![
            format!(
                "{} ignored: the project is not trusted",
                display_path(&p.join("config.toml"))
            ),
            format!(
                "{} ignored: the project is not trusted",
                display_path(&p.join("models.toml"))
            ),
            format!(
                "{} ignored: the project is not trusted",
                display_path(&p.join("profiles"))
            ),
            format!(
                "{} ignored: the project is not trusted",
                display_path(&p.join("prompts"))
            ),
        ]
    );
}

#[test]
fn trust_only_from_global() {
    let temp = TempDir::new("trust-only-from-global");
    let p = temp.path.join("proj").join(".open-agent");
    write(&p.join("config.toml"), "[trust]\nprojects = [\"/x\"]\n");
    let config = load(&[layer(Layer::Project { trusted: true }, &p)], None).unwrap();
    assert!(config.file.trust.projects.is_empty());
}

#[test]
fn skill_trust() {
    let temp = TempDir::new("skill-trust");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    write(&g.join("skills/deploy/SKILL.md"), skill_md("deploy", "g"));
    write(&p.join("skills/deploy/SKILL.md"), skill_md("deploy", "p"));
    write(&p.join("skills/lint/SKILL.md"), skill_md("lint", "l"));

    let untrusted = load(
        &[
            layer(Layer::Global, &g),
            layer(Layer::Project { trusted: false }, &p),
        ],
        None,
    )
    .unwrap();
    assert_eq!(
        untrusted.skills.names(),
        vec!["deploy".to_string(), "lint".to_string()]
    );
    assert_eq!(untrusted.skills.get("deploy").unwrap().description, "g");
    let deploy = untrusted.skills.entry("deploy").unwrap();
    assert_eq!(deploy.ignored.len(), 1);
    assert_eq!(
        deploy.ignored[0],
        Source::File {
            layer: Layer::Project { trusted: false },
            path: real_path(&p.join("skills/deploy/SKILL.md"))
                .unwrap()
                .display()
                .to_string(),
        }
    );
    assert!(untrusted.warnings.is_empty());

    let trusted = load(
        &[
            layer(Layer::Global, &g),
            layer(Layer::Project { trusted: true }, &p),
        ],
        None,
    )
    .unwrap();
    assert_eq!(trusted.skills.get("deploy").unwrap().description, "p");
    let deploy = trusted.skills.entry("deploy").unwrap();
    assert_eq!(deploy.shadowed.len(), 1);
    assert_eq!(
        deploy.shadowed[0],
        Source::File {
            layer: Layer::Global,
            path: real_path(&g.join("skills/deploy/SKILL.md"))
                .unwrap()
                .display()
                .to_string(),
        }
    );
}

#[test]
fn project_agents_skills_dir_loaded() {
    let temp = TempDir::new("project-agents-skills-dir");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    let project_skills = temp.path.join("proj").join(".agents").join("skills");
    write(
        &project_skills.join("x/SKILL.md"),
        skill_md("x", "from project"),
    );
    let config = load(
        &[
            layer(Layer::Global, &g),
            layer(Layer::Project { trusted: false }, &p),
        ],
        None,
    )
    .unwrap();
    assert!(config.skills.get("x").is_some(), "x is loaded");
    assert_eq!(
        config.skills.entry("x").unwrap().source,
        Source::File {
            layer: Layer::Project { trusted: false },
            path: real_path(&project_skills.join("x/SKILL.md"))
                .unwrap()
                .display()
                .to_string(),
        }
    );
}

#[test]
fn global_skill_wins_over_untrusted_project_skill() {
    let temp = TempDir::new("global-skill-wins");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    let project_skills = temp.path.join("proj").join(".agents").join("skills");
    write(&g.join("skills/x/SKILL.md"), skill_md("x", "from global"));
    write(
        &project_skills.join("x/SKILL.md"),
        skill_md("x", "from project"),
    );
    let config = load(
        &[
            layer(Layer::Global, &g),
            layer(Layer::Project { trusted: false }, &p),
        ],
        None,
    )
    .unwrap();
    assert_eq!(config.skills.get("x").unwrap().description, "from global");
    let entry = config.skills.entry("x").unwrap();
    assert_eq!(
        entry.source,
        Source::File {
            layer: Layer::Global,
            path: real_path(&g.join("skills/x/SKILL.md"))
                .unwrap()
                .display()
                .to_string(),
        }
    );
    assert_eq!(
        entry.ignored,
        vec![Source::File {
            layer: Layer::Project { trusted: false },
            path: real_path(&project_skills.join("x/SKILL.md"))
                .unwrap()
                .display()
                .to_string(),
        }]
    );
}

#[tokio::test]
async fn skill_layers_prompt_and_reload() {
    let temp = TempDir::new("skill-layers-prompt");
    let g = temp.path.join("home").join(".open-agent");
    let p = temp.path.join("proj").join(".open-agent");
    write(&g.join("skills/deploy/SKILL.md"), skill_md("deploy", "g"));
    write(&g.join("skills/only-g/SKILL.md"), skill_md("only-g", "og"));
    write(&p.join("skills/deploy/SKILL.md"), skill_md("deploy", "p"));

    let trusted = [
        layer(Layer::Global, &g),
        layer(Layer::Project { trusted: true }, &p),
    ];
    let first = load(&trusted, None).unwrap();
    let second = load(&trusted, None).unwrap();
    let first_entry = first.skills.entry("deploy").unwrap();
    let second_entry = second.skills.entry("deploy").unwrap();
    assert_eq!(first_entry.source, second_entry.source);
    assert_eq!(first_entry.shadowed, second_entry.shadowed);
    let path = first.skills.get("deploy").unwrap().path.clone();
    let ctx = assemble_ctx(
        Arc::new(MemEnv::new(PathBuf::from("/work"))),
        Json::Null,
        Vec::new(),
    );
    let prompt = Skills::new(first.skills)
        .assemble(&ctx)
        .await
        .expect("skills assemble")
        .prompt
        .expect("skills prompt");
    assert!(
        prompt.contains(&format!("- deploy: p ({path})")),
        "unexpected prompt: {prompt:?}"
    );
    assert!(
        prompt.contains("- only-g: og ("),
        "unexpected prompt: {prompt:?}"
    );
    assert!(
        !prompt.contains("- deploy: g ("),
        "unexpected prompt: {prompt:?}"
    );
    assert!(
        prompt.find("- deploy:").unwrap() < prompt.find("- only-g:").unwrap(),
        "deploy must come before only-g: {prompt:?}"
    );

    let untrusted = [
        layer(Layer::Global, &g),
        layer(Layer::Project { trusted: false }, &p),
    ];
    let first = load(&untrusted, None).unwrap();
    let second = load(&untrusted, None).unwrap();
    let first_entry = first.skills.entry("deploy").unwrap();
    let second_entry = second.skills.entry("deploy").unwrap();
    assert_eq!(first_entry.source, second_entry.source);
    assert_eq!(first_entry.shadowed, second_entry.shadowed);
    let ctx = assemble_ctx(
        Arc::new(MemEnv::new(PathBuf::from("/work"))),
        Json::Null,
        Vec::new(),
    );
    let prompt = Skills::new(first.skills)
        .assemble(&ctx)
        .await
        .expect("skills assemble")
        .prompt
        .expect("skills prompt");
    assert!(
        prompt.contains("- deploy: g ("),
        "unexpected prompt: {prompt:?}"
    );
    assert!(
        !prompt.contains("- deploy: p ("),
        "unexpected prompt: {prompt:?}"
    );
}

#[test]
fn skill_bad_ones_skipped() {
    let temp = TempDir::new("skill-bad-ones-skipped");
    let g = temp.path.join("home").join(".open-agent");
    write(&g.join("skills/a/SKILL.md"), skill_md("b", "x"));
    write(
        &g.join("skills/c/SKILL.md"),
        "---\nname: c\ndescription: x\n",
    );
    mkdir(&g.join("skills/d"));
    let config = load(&[layer(Layer::Global, &g)], None).unwrap();
    assert!(config.skills.names().is_empty());
    assert_eq!(
        config.warnings,
        vec![
            format!(
                "skill {} skipped: name b does not match folder a",
                display_path(&g.join("skills/a/SKILL.md"))
            ),
            format!(
                "skill {} skipped: SKILL.md front matter is not closed with a --- line",
                display_path(&g.join("skills/c/SKILL.md"))
            ),
        ]
    );
}

#[test]
fn skill_md_over_limit_skipped() {
    let temp = TempDir::new("skill-md-over-limit-skipped");
    let g = temp.path.join("home").join(".open-agent");
    let front = "---\nname: big\ndescription: b\n---\n".to_string();
    let mut big = front.clone();
    big.push_str(&"x".repeat(1_048_577 - front.len()));
    write(&g.join("skills/big/SKILL.md"), big);
    write(&g.join("skills/ok/SKILL.md"), skill_md("ok", "fine"));
    let config = load(&[layer(Layer::Global, &g)], None).unwrap();
    assert_eq!(config.skills.names(), vec!["ok".to_string()]);
    assert_eq!(
        config.warnings,
        vec![format!(
            "skill {} skipped: it is larger than 1048576 bytes",
            display_path(&g.join("skills/big/SKILL.md"))
        )]
    );
}

#[test]
fn agents_dir_second() {
    let temp = TempDir::new("agents-dir-second");
    let g = temp.path.join("home").join(".open-agent");
    let h = temp.path.join("user");
    write(&g.join("skills/s/SKILL.md"), skill_md("s", "first"));
    write(
        &h.join(".agents/skills/s/SKILL.md"),
        skill_md("s", "second"),
    );
    let config = load(&[layer(Layer::Global, &g)], Some(h.as_path())).unwrap();
    assert_eq!(config.skills.get("s").unwrap().description, "first");
    assert_eq!(
        config.skills.get("s").unwrap().path,
        real_path(&g.join("skills/s/SKILL.md"))
            .unwrap()
            .display()
            .to_string()
    );
}

#[test]
fn agents_dir_from_home() {
    let temp = TempDir::new("agents-dir-from-home");
    let g = temp.path.join("home").join(".open-agent");
    let h = temp.path.join("user");
    let g_parent = temp.path.join("home");
    mkdir(&g);
    write(&h.join(".agents/skills/t/SKILL.md"), skill_md("t", "home"));
    write(
        &g_parent.join(".agents/skills/u/SKILL.md"),
        skill_md("u", "parent"),
    );

    let with_home = load(&[layer(Layer::Global, &g)], Some(h.as_path())).unwrap();
    let names = with_home.skills.names();
    assert!(names.contains(&"t".to_string()));
    assert!(!names.contains(&"u".to_string()));
    assert_eq!(
        with_home.skills.get("t").unwrap().path,
        real_path(&h.join(".agents/skills/t/SKILL.md"))
            .unwrap()
            .display()
            .to_string()
    );

    let no_home = load(&[layer(Layer::Global, &g)], None).unwrap();
    let names = no_home.skills.names();
    assert!(!names.contains(&"t".to_string()));
    assert!(!names.contains(&"u".to_string()));
}

#[test]
fn parse_error_has_path() {
    let temp = TempDir::new("parse-error-has-path");
    let g = temp.path.join("home").join(".open-agent");
    write(&g.join("models.toml"), "[models.m]\nvendor = 1\n");
    match load(&[layer(Layer::Global, &g)], None) {
        Err(ConfigError::Parse { path, .. }) => {
            assert_eq!(path, g.join("models.toml").display().to_string());
        }
        other => panic!("expected a parse error, got {other:?}"),
    }
}

#[test]
fn config_value_errors() {
    let temp = TempDir::new("config-value-errors");
    let g1 = temp.path.join("g1");
    let g2 = temp.path.join("g2");
    write(&g1.join("config.toml"), "[limits]\nread_max_bytes = 0\n");
    write(&g2.join("config.toml"), "[mcp.a_b]\ncommand = \"x\"\n");

    match load(&[layer(Layer::Global, &g1)], None) {
        Err(ConfigError::Parse { path, message }) => {
            assert_eq!(path, g1.join("config.toml").display().to_string());
            assert_eq!(message, "[limits] read_max_bytes must be at least 1");
        }
        other => panic!("expected a parse error, got {other:?}"),
    }
    match load(&[layer(Layer::Global, &g2)], None) {
        Err(ConfigError::Parse { path, message }) => {
            assert_eq!(path, g2.join("config.toml").display().to_string());
            assert_eq!(
                message,
                "mcp server name must match [A-Za-z0-9-]{1,64}: a_b"
            );
        }
        other => panic!("expected a parse error, got {other:?}"),
    }
}

#[test]
fn global_instructions() {
    let temp = TempDir::new("global-instructions");
    let g1 = temp.path.join("g1");
    let g2 = temp.path.join("g2");
    let g3 = temp.path.join("g3");
    let g4 = temp.path.join("g4");
    let p = temp.path.join("proj").join(".open-agent");
    for dir in [&g1, &g2, &g3, &g4, &p] {
        mkdir(dir);
    }

    write(&g1.join("AGENTS.override.md"), "  \n");
    write(&g1.join("AGENTS.md"), "Rules\n");

    write(&g2.join("AGENTS.override.md"), [0xff]);
    write(&g2.join("CLAUDE.md"), "C");

    mkdir(&g3.join("AGENTS.md"));
    write(&g3.join("CLAUDE.md"), "D");

    write(&temp.path.join("proj/AGENTS.md"), "proj");
    write(&p.join("AGENTS.md"), "proj");

    let c1 = load(&[layer(Layer::Global, &g1)], None).unwrap();
    assert_eq!(c1.instructions, Some("Rules\n".to_string()));

    let c2 = load(&[layer(Layer::Global, &g2)], None).unwrap();
    assert_eq!(c2.instructions, Some("C".to_string()));

    let c3 = load(&[layer(Layer::Global, &g3)], None).unwrap();
    assert_eq!(c3.instructions, Some("D".to_string()));

    let c4 = load(
        &[
            layer(Layer::Global, &g4),
            layer(Layer::Project { trusted: true }, &p),
        ],
        None,
    )
    .unwrap();
    assert_eq!(c4.instructions, None);
}
