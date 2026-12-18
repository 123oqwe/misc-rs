//! skills 表（5.2、G5）：按 agentskills.io 的 `SKILL.md`。管内容的文件，宽松：开头有不认识的字段就忽略（N16）。

use serde::{Deserialize, Serialize};

use super::ConfigError;

/// 一个 skill（G5）：系统提示词里只列“名字 + 一句话 + 路径”。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Skill {
    /// 名字。
    pub name: String,
    /// 一句话说明。
    pub description: String,
    /// `SKILL.md` 的路径；可信层的 skill 目录作为只读根交给 Env（G5）。
    pub path: String,
}

/// `SKILL.md` 开头的字段（G5）：只取用得上的两个，别的忽略（N16），不提示。不用 YAML 库，手写解析。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SkillFrontmatter {
    /// 名字。
    pub name: String,
    /// 一句话说明。
    pub description: String,
}

fn parse_error(message: impl Into<String>) -> ConfigError {
    ConfigError::Parse {
        path: String::new(),
        message: message.into(),
    }
}

fn unescape_double_quoted(inner: &str) -> String {
    let mut out = String::new();
    let mut chars = inner.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\\' {
            match chars.peek() {
                Some('"') => {
                    chars.next();
                    out.push('"');
                }
                Some('\\') => {
                    chars.next();
                    out.push('\\');
                }
                _ => out.push('\\'),
            }
        } else {
            out.push(c);
        }
    }
    out
}

fn unescape_single_quoted(inner: &str) -> String {
    let mut out = String::new();
    let mut chars = inner.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\'' && chars.peek() == Some(&'\'') {
            chars.next();
        }
        out.push(c);
    }
    out
}

fn parse_scalar(key: &str, value: &str) -> Result<String, ConfigError> {
    if let Some(inner) = value.strip_prefix('"') {
        if inner.is_empty() || !inner.ends_with('"') {
            return Err(parse_error(format!("unterminated quoted value for {key}")));
        }
        return Ok(unescape_double_quoted(&inner[..inner.len() - 1]));
    }
    if let Some(inner) = value.strip_prefix('\'') {
        if inner.is_empty() || !inner.ends_with('\'') {
            return Err(parse_error(format!("unterminated quoted value for {key}")));
        }
        return Ok(unescape_single_quoted(&inner[..inner.len() - 1]));
    }
    if value.is_empty()
        || value.starts_with('[')
        || value.starts_with('{')
        || value.starts_with('&')
        || value.starts_with('*')
        || value.starts_with('!')
    {
        return Err(parse_error(format!(
            "{key} must be a single-line value or a | or > block"
        )));
    }
    let scalar = match value.find(" #") {
        Some(pos) => value[..pos].trim(),
        None => value,
    };
    Ok(scalar.to_string())
}

fn valid_skill_name(name: &str) -> bool {
    let len = name.chars().count();
    (1..=64).contains(&len)
        && name
            .chars()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-')
        && !name.starts_with('-')
        && !name.ends_with('-')
        && !name.contains("--")
}

/// 解析一份 `SKILL.md` 的开头（G5、N16）：开头 `---` 行和下一个 `---` 行之间，只认这个子集：
/// `键: 值` 的单行标量（值可带单引号或双引号）、值是 `|` 或 `>` 开头的多行块、缩进的子项整体跳过。只取 `name`、`description`。
/// 超出子集或缺这两个键，报 `ConfigError::Parse`：这个 skill 跳过，记进 `Config.warnings`，`openagent list`、`openagent doctor` 把它打出来。
pub fn parse_frontmatter(text: &str) -> Result<SkillFrontmatter, ConfigError> {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let lines: Vec<&str> = text
        .split('\n')
        .map(|line| line.strip_suffix('\r').unwrap_or(line))
        .collect();
    if lines.first().map(|line| line.trim_end()) != Some("---") {
        return Err(parse_error("SKILL.md must start with a --- line"));
    }
    let close = (1..lines.len())
        .find(|&idx| lines[idx].trim_end() == "---")
        .ok_or_else(|| parse_error("SKILL.md front matter is not closed with a --- line"))?;

    let mut name: Option<String> = None;
    let mut description: Option<String> = None;
    let mut block: Option<(String, Vec<String>)> = None;
    let mut i = 1;
    while i < close {
        let raw = lines[i];
        let lineno = i + 1;
        let trimmed = raw.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            i += 1;
            continue;
        }
        if raw.starts_with(' ') || raw.starts_with('\t') {
            if let Some((_, parts)) = block.as_mut() {
                parts.push(trimmed.to_string());
            }
            i += 1;
            continue;
        }
        if let Some((key, parts)) = block.take() {
            let value = parts.join(" ");
            if key == "name" {
                name = Some(value);
            } else {
                description = Some(value);
            }
        }
        let Some(colon) = raw.find(':') else {
            return Err(parse_error(format!(
                "unsupported front matter line {lineno}: {raw}"
            )));
        };
        let key = &raw[..colon];
        if key.is_empty()
            || !key
                .chars()
                .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')
        {
            return Err(parse_error(format!(
                "unsupported front matter line {lineno}: {raw}"
            )));
        }
        let rest = &raw[colon + 1..];
        if !rest.is_empty() && !rest.starts_with(' ') {
            return Err(parse_error(format!(
                "unsupported front matter line {lineno}: {raw}"
            )));
        }
        let known = match key {
            "name" => {
                if name.is_some() {
                    return Err(parse_error("duplicate key name"));
                }
                true
            }
            "description" => {
                if description.is_some() {
                    return Err(parse_error("duplicate key description"));
                }
                true
            }
            _ => false,
        };
        if !known {
            i += 1;
            continue;
        }
        let value = rest.trim();
        if matches!(value, "|" | "|-" | "|+" | ">" | ">-" | ">+") {
            block = Some((key.to_string(), Vec::new()));
        } else {
            let parsed = parse_scalar(key, value)?;
            if key == "name" {
                name = Some(parsed);
            } else {
                description = Some(parsed);
            }
        }
        i += 1;
    }
    if let Some((key, parts)) = block.take() {
        let value = parts.join(" ");
        if key == "name" {
            name = Some(value);
        } else {
            description = Some(value);
        }
    }

    let name = match name {
        Some(n) if !n.is_empty() => n,
        _ => return Err(parse_error("SKILL.md front matter has no name")),
    };
    let description = match description {
        Some(d) if !d.trim().is_empty() => d.trim().to_string(),
        _ => return Err(parse_error("SKILL.md front matter has no description")),
    };
    if !valid_skill_name(&name) {
        return Err(parse_error(format!("invalid skill name: {name}")));
    }
    if description.chars().count() > 1024 {
        return Err(parse_error("description is longer than 1024 characters"));
    }
    Ok(SkillFrontmatter { name, description })
}
