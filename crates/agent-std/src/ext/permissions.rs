//! permissions 扩展（STD5、5.6、G6、G7、W）：按权限档当闸门。路径通配用 globset，NFC 归一用 unicode-normalization。

use std::path::Path;

use async_trait::async_trait;
use globset::GlobBuilder;
use unicode_normalization::UnicodeNormalization;

use agent_runtime::os::{display_path, path_strip_prefix};
use agent_runtime::{Access, CallView, ExtError, Extension, HookCtx, PathAccess, Table, Verdict};

use crate::config::profiles::{Profile, Rule, RuleAccess, RuleVerdict};

/// permissions 扩展（STD5）：按会话的 `names.profile` 取权限档；`before_tool` 能被重复调用、不带副作用（W）。它不知道调用是否已批准（R11）。
pub struct Permissions {
    profiles: Table<Profile>,
}

impl Permissions {
    /// 新建；`profiles` 是只从可信层读的权限档表（5.3 规矩 6）。
    pub fn new(profiles: Table<Profile>) -> Permissions {
        Permissions { profiles }
    }
}

#[async_trait]
impl Extension for Permissions {
    /// 扩展名 `permissions`（5.2）。
    fn name(&self) -> &str {
        "permissions"
    }

    /// 钩子 2：取会话的权限档，按 `evaluate` 答（G7、W）；规则答 `ask` 就照常答 `Ask`，批准过的怎么算、`ask = "deny"` 怎么算由闸门执行器管（R11）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let name = &ctx.state.names.profile;
        let Some(profile) = self.profiles.get(name) else {
            return Ok(Verdict::Deny {
                reason: format!("permission profile '{name}' not found"),
            });
        };
        let root = ctx.env.root();
        let mut view = call.clone();
        for entry in &mut view.info.paths {
            let path = Path::new(&entry.path);
            entry.path = match path_strip_prefix(path, root) {
                Some(rest) if rest.as_os_str().is_empty() => display_path(Path::new(".")),
                Some(rest) => display_path(&rest),
                None => display_path(path),
            };
        }
        Ok(evaluate(profile, &view))
    }
}

/// 纯函数（G7）：把所有匹配到的规则都找出来取最严，一条都没匹配到用 `default`；每个路径单独匹配再取最严；没有路径的调用（bash）只匹配不带 `paths` 的规则。
/// 不分大小写：规则里的写法和路径两边都先 NFC 归一、再用标准库的 `to_lowercase` 转小写，然后才做 globset 匹配。
pub fn evaluate(profile: &Profile, call: &CallView) -> Verdict {
    let paths: Vec<String> = call
        .info
        .paths
        .iter()
        .map(|entry| normalize_path(&entry.path))
        .collect();
    if paths.is_empty() {
        let mut candidates = Vec::new();
        for (index, rule) in profile.rule.iter().enumerate() {
            if rule.paths.is_none() && rule.access.is_none() && rule_matches_call(rule, call) {
                candidates.push((index + 1, rule.verdict));
            }
        }
        let (verdict, source) = match pick(candidates) {
            Some((rule, verdict)) => (verdict, Some(rule)),
            None => (profile.default, None),
        };
        return to_verdict(verdict, source, None);
    }

    let mut best: Option<(usize, RuleVerdict, Option<usize>)> = None;
    for (position, entry) in call.info.paths.iter().enumerate() {
        let mut candidates = Vec::new();
        for (index, rule) in profile.rule.iter().enumerate() {
            if !rule_matches_call(rule, call) {
                continue;
            }
            match rule_matches_path(rule, entry, &paths[position]) {
                Ok(true) => candidates.push((index + 1, rule.verdict)),
                Ok(false) => {}
                Err(reason) => return Verdict::Deny { reason },
            }
        }
        let (verdict, source) = match pick(candidates) {
            Some((rule, verdict)) => (verdict, Some(rule)),
            None => (profile.default, None),
        };
        let better = match &best {
            None => true,
            Some((_, current, _)) => strictness(verdict) > strictness(*current),
        };
        if better {
            best = Some((position, verdict, source));
        }
    }
    let (position, verdict, source) = best.unwrap_or((0, profile.default, None));
    to_verdict(verdict, source, Some(&paths[position]))
}

fn strictness(verdict: RuleVerdict) -> u8 {
    match verdict {
        RuleVerdict::Allow => 0,
        RuleVerdict::Ask => 1,
        RuleVerdict::Deny => 2,
    }
}

fn pick(candidates: Vec<(usize, RuleVerdict)>) -> Option<(usize, RuleVerdict)> {
    let mut best = None;
    for (rule, verdict) in candidates {
        let better = match best {
            None => true,
            Some((_, current)) => strictness(verdict) > strictness(current),
        };
        if better {
            best = Some((rule, verdict));
        }
    }
    best
}

fn to_verdict(verdict: RuleVerdict, source: Option<usize>, path: Option<&str>) -> Verdict {
    let origin = match source {
        Some(rule) => format!("profile rule {rule}"),
        None => "profile default".to_string(),
    };
    let action = match verdict {
        RuleVerdict::Allow => "allows this call",
        RuleVerdict::Ask => "requires approval",
        RuleVerdict::Deny => "denies this call",
    };
    let mut reason = format!("{origin} {action}");
    if let Some(path) = path {
        reason.push_str(&format!(" (path {path})"));
    }
    match verdict {
        RuleVerdict::Allow => Verdict::Allow { reason },
        RuleVerdict::Ask => Verdict::Ask { reason },
        RuleVerdict::Deny => Verdict::Deny { reason },
    }
}

fn normalize_path(raw: &str) -> String {
    let absolute = raw.starts_with('/');
    let mut segments: Vec<&str> = Vec::new();
    for segment in raw.split('/') {
        match segment {
            "" | "." => {}
            ".." => {
                let can_pop = matches!(segments.last(), Some(last) if *last != "..");
                if can_pop {
                    segments.pop();
                } else {
                    segments.push("..");
                }
            }
            other => segments.push(other),
        }
    }
    if absolute {
        if segments.is_empty() {
            "/".to_string()
        } else {
            format!("/{}", segments.join("/"))
        }
    } else if segments.is_empty() {
        ".".to_string()
    } else {
        segments.join("/")
    }
}

fn key(text: &str) -> String {
    text.nfc().collect::<String>().to_lowercase()
}

fn rule_matches_call(rule: &Rule, call: &CallView) -> bool {
    if !rule.tools.iter().any(|tool| tool_matches(tool, &call.name)) {
        return false;
    }
    match &rule.effect {
        None => true,
        Some(effects) => effects.contains(&call.info.effect),
    }
}

fn tool_matches(pattern: &str, name: &str) -> bool {
    match pattern.strip_suffix('*') {
        Some(prefix) => name.starts_with(prefix),
        None => pattern == name,
    }
}

fn rule_matches_path(rule: &Rule, entry: &PathAccess, normalized: &str) -> Result<bool, String> {
    if let Some(accesses) = &rule.access {
        let wanted = match entry.access {
            Access::Read => RuleAccess::Read,
            Access::Write => RuleAccess::Write,
        };
        if !accesses.contains(&wanted) {
            return Ok(false);
        }
    }
    let Some(patterns) = &rule.paths else {
        return Ok(true);
    };
    let target = key(normalized);
    for pattern in patterns {
        let glob = GlobBuilder::new(&key(pattern))
            .literal_separator(true)
            .build()
            .map_err(|_| format!("invalid path pattern in permission profile: {pattern}"))?;
        if glob.compile_matcher().is_match(&target) {
            return Ok(true);
        }
    }
    Ok(false)
}
