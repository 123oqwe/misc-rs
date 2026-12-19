//! `config::load` 的函数体（5.3 规矩 3、规矩 6、G1、G3、N16）：按层读文件，叠成 `Config`。

use std::collections::HashSet;
use std::fs;
use std::io::ErrorKind;
use std::path::{Component, Path, PathBuf, Prefix};

use agent_runtime::os::{display_path, real_path};
use agent_runtime::{Layer, ModelEntry, Source, Table};

use super::layers::LayerDir;
use super::mcp::McpServer;
use super::models;
use super::profiles::{self, Profile};
use super::prompts;
use super::skills::{self, Skill};
use super::{Config, ConfigError, ConfigFile, LimitsSection};

fn io_error(path: &Path, err: std::io::Error) -> ConfigError {
    ConfigError::Io {
        path: path.display().to_string(),
        message: err.to_string(),
    }
}

fn parse_error(path: &str, message: impl Into<String>) -> ConfigError {
    ConfigError::Parse {
        path: path.to_string(),
        message: message.into(),
    }
}

fn with_path(err: ConfigError, path: &str) -> ConfigError {
    match err {
        ConfigError::Parse { message, .. } => ConfigError::Parse {
            path: path.to_string(),
            message,
        },
        other => other,
    }
}

fn valid_mcp_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
}

fn valid_profile_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}

fn check_limits(limits: &LimitsSection, path: &str) -> Result<(), ConfigError> {
    for (name, value) in [
        ("tool_output_max_bytes", limits.tool_output_max_bytes),
        ("tool_output_max_lines", limits.tool_output_max_lines as u64),
        ("capture_head_bytes", limits.capture_head_bytes),
        ("capture_tail_bytes", limits.capture_tail_bytes),
        ("blob_max_bytes", limits.blob_max_bytes),
        ("blob_session_max_bytes", limits.blob_session_max_bytes),
        ("read_max_bytes", limits.read_max_bytes),
    ] {
        if value == 0 {
            return Err(parse_error(
                path,
                format!("[limits] {name} must be at least 1"),
            ));
        }
    }
    Ok(())
}

fn merge_tables(merged: &mut toml::Table, incoming: toml::Table) {
    for (key, value) in incoming {
        if let toml::Value::Table(sub) = value {
            if let Some(toml::Value::Table(existing)) = merged.get_mut(&key) {
                merge_tables(existing, sub);
            } else {
                merged.insert(key, toml::Value::Table(sub));
            }
        } else {
            merged.insert(key, value);
        }
    }
}

fn merge_layer(merged: &mut toml::Table, incoming: toml::Table, is_global: bool) {
    for (key, value) in incoming {
        match key.as_str() {
            "trust" => {
                if is_global {
                    merged.insert(key, value);
                }
            }
            "mcp" | "ext" => {
                let toml::Value::Table(sub) = value else {
                    continue;
                };
                let slot = merged
                    .entry(key.clone())
                    .or_insert_with(|| toml::Value::Table(toml::Table::new()));
                let toml::Value::Table(existing) = slot else {
                    continue;
                };
                for (name, entry) in sub {
                    existing.insert(name, entry);
                }
            }
            _ => {
                if let toml::Value::Table(sub) = value {
                    if let Some(toml::Value::Table(existing)) = merged.get_mut(&key) {
                        merge_tables(existing, sub);
                    } else {
                        merged.insert(key, toml::Value::Table(sub));
                    }
                } else {
                    merged.insert(key, value);
                }
            }
        }
    }
}

fn load_config_toml(
    layer: &LayerDir,
    merged: &mut toml::Table,
    mcp_table: &mut Table<McpServer>,
) -> Result<(), ConfigError> {
    let path = layer.dir.join("config.toml");
    let text = match fs::read_to_string(&path) {
        Ok(text) => text,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(()),
        Err(err) => return Err(io_error(&path, err)),
    };
    let path_str = path.display().to_string();
    let file: ConfigFile =
        toml::from_str(&text).map_err(|err| parse_error(&path_str, err.to_string()))?;
    for name in file.mcp.keys() {
        if !valid_mcp_name(name) {
            return Err(parse_error(
                &path_str,
                format!("mcp server name must match [A-Za-z0-9-]{{1,64}}: {name}"),
            ));
        }
    }
    check_limits(&file.limits, &path_str)?;
    let table: toml::Table =
        toml::from_str(&text).map_err(|err| parse_error(&path_str, err.to_string()))?;
    merge_layer(merged, table, layer.layer == Layer::Global);
    for (name, server) in &file.mcp {
        mcp_table.overlay(
            name,
            server.clone(),
            Source::File {
                layer: layer.layer,
                path: path_str.clone(),
            },
        );
    }
    Ok(())
}

fn load_models_toml(layer: &LayerDir, models: &mut Table<ModelEntry>) -> Result<(), ConfigError> {
    let path = layer.dir.join("models.toml");
    let text = match fs::read_to_string(&path) {
        Ok(text) => text,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(()),
        Err(err) => return Err(io_error(&path, err)),
    };
    let path_str = path.display().to_string();
    let file = models::parse(&text).map_err(|err| with_path(err, &path_str))?;
    for (name, entry) in file.models {
        models.overlay(
            &name,
            entry,
            Source::File {
                layer: layer.layer,
                path: path_str.clone(),
            },
        );
    }
    Ok(())
}

fn load_profiles(layer: &LayerDir, profiles: &mut Table<Profile>) -> Result<(), ConfigError> {
    let dir = layer.dir.join("profiles");
    let entries = match fs::read_dir(&dir) {
        Ok(entries) => entries,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(()),
        Err(err) => return Err(io_error(&dir, err)),
    };
    let mut files: Vec<(String, PathBuf)> = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|err| io_error(&dir, err))?;
        let path = entry.path();
        if path.extension().and_then(|e| e.to_str()) != Some("toml") {
            continue;
        }
        let file_name = entry.file_name().to_string_lossy().into_owned();
        let name = file_name
            .strip_suffix(".toml")
            .unwrap_or(&file_name)
            .to_string();
        files.push((name, path));
    }
    files.sort();
    for (name, path) in files {
        if !valid_profile_name(&name) {
            return Err(parse_error(
                &path.display().to_string(),
                format!("profile file name must match [A-Za-z0-9_-]{{1,64}}: {name}.toml"),
            ));
        }
        let text = fs::read_to_string(&path).map_err(|err| io_error(&path, err))?;
        let profile =
            profiles::parse(&text).map_err(|err| with_path(err, &path.display().to_string()))?;
        profiles.overlay(
            &name,
            profile,
            Source::File {
                layer: layer.layer,
                path: path.display().to_string(),
            },
        );
    }
    Ok(())
}

fn collect_prompts(
    dir: &Path,
    prefix: &str,
    out: &mut Vec<(String, PathBuf)>,
) -> Result<(), ConfigError> {
    let entries = match fs::read_dir(dir) {
        Ok(entries) => entries,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(()),
        Err(err) => return Err(io_error(dir, err)),
    };
    for entry in entries {
        let entry = entry.map_err(|err| io_error(dir, err))?;
        let path = entry.path();
        if path.extension().and_then(|e| e.to_str()) != Some("md") {
            continue;
        }
        let meta = fs::metadata(&path).map_err(|err| io_error(&path, err))?;
        if !meta.is_file() {
            continue;
        }
        let file_name = entry.file_name().to_string_lossy().into_owned();
        let stem = file_name.strip_suffix(".md").unwrap_or(&file_name);
        out.push((format!("{prefix}{stem}"), path));
    }
    Ok(())
}

fn load_prompts(layer: &LayerDir, prompts: &mut Table<String>) -> Result<(), ConfigError> {
    let dir = layer.dir.join("prompts");
    let mut items: Vec<(String, PathBuf)> = Vec::new();
    collect_prompts(&dir, "", &mut items)?;
    let tools_dir = dir.join("tools");
    match fs::metadata(&tools_dir) {
        Ok(meta) if meta.is_dir() => collect_prompts(&tools_dir, "tools/", &mut items)?,
        Ok(_) => {}
        Err(err) if err.kind() == ErrorKind::NotFound => {}
        Err(err) => return Err(io_error(&tools_dir, err)),
    }
    items.sort();
    for (name, path) in items {
        let bytes = fs::read(&path).map_err(|err| io_error(&path, err))?;
        let body = String::from_utf8(bytes)
            .map_err(|_| parse_error(&path.display().to_string(), "not valid UTF-8"))?;
        prompts.overlay(
            &name,
            body,
            Source::File {
                layer: layer.layer,
                path: path.display().to_string(),
            },
        );
    }
    Ok(())
}

fn same_component(a: Component<'_>, b: Component<'_>) -> bool {
    match (a, b) {
        (Component::Prefix(pa), Component::Prefix(pb)) => match (pa.kind(), pb.kind()) {
            (
                Prefix::Disk(da) | Prefix::VerbatimDisk(da),
                Prefix::Disk(db) | Prefix::VerbatimDisk(db),
            ) => da.eq_ignore_ascii_case(db),
            (
                Prefix::UNC(sa, sha) | Prefix::VerbatimUNC(sa, sha),
                Prefix::UNC(sb, shb) | Prefix::VerbatimUNC(sb, shb),
            ) => sa == sb && sha == shb,
            (ka, kb) => ka == kb,
        },
        (ca, cb) => ca == cb,
    }
}

fn path_starts_with(path: &Path, base: &Path) -> bool {
    let mut path_comps = path.components();
    for base_comp in base.components() {
        match path_comps.next() {
            Some(path_comp) if same_component(path_comp, base_comp) => {}
            _ => return false,
        }
    }
    true
}

fn scan_skill_dir(
    layer: &LayerDir,
    dir: &Path,
    seen: &mut HashSet<String>,
    skills: &mut Table<Skill>,
    warnings: &mut Vec<String>,
) -> Result<(), ConfigError> {
    let entries = match fs::read_dir(dir) {
        Ok(entries) => entries,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(()),
        Err(err) => return Err(io_error(dir, err)),
    };
    let mut subdirs: Vec<PathBuf> = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|err| io_error(dir, err))?;
        if entry
            .file_type()
            .map_err(|err| io_error(dir, err))?
            .is_dir()
        {
            subdirs.push(entry.path());
        }
    }
    subdirs.sort();
    for subdir in subdirs {
        let skill_md = subdir.join("SKILL.md");
        let meta = match fs::metadata(&skill_md) {
            Ok(meta) => meta,
            Err(err) if err.kind() == ErrorKind::NotFound => continue,
            Err(err) => return Err(io_error(&skill_md, err)),
        };
        if !meta.is_file() {
            continue;
        }
        let folder = subdir
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();
        let md_display = display_path(&skill_md);
        let dir_display = display_path(dir);
        let dir_real = real_path(dir).map_err(|err| io_error(dir, err))?;
        let md_real = real_path(&skill_md).map_err(|err| io_error(&skill_md, err))?;
        if !path_starts_with(&md_real, &dir_real) {
            warnings.push(format!(
                "skill {md_display} skipped: it links outside {dir_display}"
            ));
            continue;
        }
        let len = fs::metadata(&md_real)
            .map_err(|err| io_error(&md_real, err))?
            .len();
        if len > 1_048_576 {
            warnings.push(format!(
                "skill {md_display} skipped: it is larger than 1048576 bytes"
            ));
            continue;
        }
        let bytes = fs::read(&md_real).map_err(|err| io_error(&md_real, err))?;
        let text = match String::from_utf8(bytes) {
            Ok(text) => text,
            Err(_) => {
                warnings.push(format!("skill {md_display} skipped: not valid UTF-8"));
                continue;
            }
        };
        let front = match skills::parse_frontmatter(&text) {
            Ok(front) => front,
            Err(ConfigError::Parse { message, .. }) => {
                warnings.push(format!("skill {md_display} skipped: {message}"));
                continue;
            }
            Err(err) => return Err(err),
        };
        if front.name != folder {
            warnings.push(format!(
                "skill {md_display} skipped: name {} does not match folder {folder}",
                front.name
            ));
            continue;
        }
        if seen.contains(&front.name) {
            continue;
        }
        let name = front.name;
        seen.insert(name.clone());
        let path_str = md_real.display().to_string();
        let skill = Skill {
            name: name.clone(),
            description: front.description,
            path: path_str.clone(),
        };
        skills.overlay(
            &name,
            skill,
            Source::File {
                layer: layer.layer,
                path: path_str,
            },
        );
    }
    Ok(())
}

fn load_skills(
    layer: &LayerDir,
    home: Option<&Path>,
    skills: &mut Table<Skill>,
    warnings: &mut Vec<String>,
) -> Result<(), ConfigError> {
    let mut dirs: Vec<PathBuf> = vec![layer.dir.join("skills")];
    match layer.layer {
        Layer::Global => {
            if let Some(home) = home {
                dirs.push(home.join(".agents").join("skills"));
            }
        }
        Layer::Project { .. } => {
            if let Some(parent) = layer.dir.parent() {
                dirs.push(parent.join(".agents").join("skills"));
            }
        }
        Layer::Builtin => {}
    }
    let mut seen: HashSet<String> = HashSet::new();
    for dir in &dirs {
        scan_skill_dir(layer, dir, &mut seen, skills, warnings)?;
    }
    Ok(())
}

fn warn_untrusted(layer: &LayerDir, warnings: &mut Vec<String>) {
    for name in ["config.toml", "models.toml", "profiles", "prompts"] {
        let path = layer.dir.join(name);
        if fs::symlink_metadata(&path).is_ok() {
            warnings.push(format!(
                "{} ignored: the project is not trusted",
                display_path(&path)
            ));
        }
    }
}

fn load_instructions(layers: &[LayerDir]) -> Result<Option<String>, ConfigError> {
    let Some(global) = layers.iter().find(|l| l.layer == Layer::Global) else {
        return Ok(None);
    };
    for name in ["AGENTS.override.md", "AGENTS.md", "CLAUDE.md"] {
        let path = global.dir.join(name);
        let meta = match fs::metadata(&path) {
            Ok(meta) => meta,
            Err(err) if err.kind() == ErrorKind::NotFound => continue,
            Err(err) => return Err(io_error(&path, err)),
        };
        if !meta.is_file() {
            continue;
        }
        let bytes = fs::read(&path).map_err(|err| io_error(&path, err))?;
        let text = match String::from_utf8(bytes) {
            Ok(text) => text,
            Err(_) => continue,
        };
        if text.trim().is_empty() {
            continue;
        }
        return Ok(Some(text));
    }
    Ok(None)
}

/// 按层读全部配置（5.3 规矩 3）：内置 < 全局 < 项目，后来的可信层盖掉前面的；不可信层只能加新名字（G1）。
/// `config.toml`、权限档、模型条目、提示词、MCP 服务只从可信层读（5.3 规矩 6、G3）；`[trust]` 只取全局那一层的。
/// 另外读全局层的说明文件放进 `Config.instructions`（G4），跳过的 skill 和不可信项目层里没读的文件记进 `Config.warnings`。
/// 全局层的 skill 目录另有一处 `<home>/.agents/skills`（`home` 是 `None` 就没有），项目层另有一处 `<项目>/.agents/skills`。
pub(crate) fn load(layers: &[LayerDir], home: Option<&Path>) -> Result<Config, ConfigError> {
    let mut models_table: Table<ModelEntry> = Table::new();
    let mut prompts_table: Table<String> = Table::new();
    let mut profiles_table: Table<Profile> = Table::new();
    let mut mcp_table: Table<McpServer> = Table::new();
    let mut skills_table: Table<Skill> = Table::new();
    let mut warnings: Vec<String> = Vec::new();
    let mut merged: toml::Table = toml::Table::new();

    for (name, entry) in models::builtin().models {
        models_table.overlay(
            &name,
            entry,
            Source::File {
                layer: Layer::Builtin,
                path: "builtin:models.toml".to_string(),
            },
        );
    }
    for (name, body) in prompts::builtin() {
        prompts_table.overlay(
            &name,
            body,
            Source::File {
                layer: Layer::Builtin,
                path: format!("builtin:prompts/{name}.md"),
            },
        );
    }
    for (name, profile) in profiles::builtin() {
        profiles_table.overlay(
            &name,
            profile,
            Source::File {
                layer: Layer::Builtin,
                path: format!("builtin:profiles/{name}.toml"),
            },
        );
    }

    for layer in layers {
        if layer.layer == Layer::Builtin {
            continue;
        }
        if layer.trusted() {
            load_config_toml(layer, &mut merged, &mut mcp_table)?;
            load_models_toml(layer, &mut models_table)?;
            load_profiles(layer, &mut profiles_table)?;
            load_prompts(layer, &mut prompts_table)?;
        }
        load_skills(layer, home, &mut skills_table, &mut warnings)?;
        if !layer.trusted() {
            warn_untrusted(layer, &mut warnings);
        }
    }

    let instructions = load_instructions(layers)?;

    let file: ConfigFile = if merged.is_empty() {
        ConfigFile::default()
    } else {
        merged
            .try_into()
            .map_err(|err: toml::de::Error| parse_error("config.toml", err.to_string()))?
    };

    Ok(Config {
        file,
        models: models_table,
        prompts: prompts_table,
        profiles: profiles_table,
        mcp: mcp_table,
        skills: skills_table,
        instructions,
        warnings,
    })
}
