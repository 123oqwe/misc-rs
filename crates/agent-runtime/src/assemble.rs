//! 装配（4.4、R17、R18、N17）：按名字从名字表取实现，拼系统提示词，定工具清单。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use agent_kernel::{Event, EventBody, Json, Names, SessionId};

use crate::guard::{guarded, GuardFail};
use crate::registry::{Registry, Table};
use crate::runtime::RuntimeError;
use crate::traits::{AssembleCtx, Assembly, Env, Extension, Tool, ToolSpec};

/// 一次装配的结果（4.4）：一次装配内固定不变（N17、SEC7）。`start`、`open` 用它造 `EffectCtx`；测试件重导出它，
/// 装配卡的测试直接调 `assemble`。
pub struct Assembled {
    /// 系统提示词 = 提示词表里的 system + 各扩展交的段 + 工具说明（4.4）。
    pub system: String,
    /// 工具，按名字排序：工具表里的（R18）加扩展交出来的。
    pub tools: BTreeMap<String, Arc<dyn Tool>>,
    /// 扩展，按 `names.extensions` 的顺序（R6）。
    pub extensions: Vec<Arc<dyn Extension>>,
    /// 有扩展声明 `redacts`（R16）。
    pub redacts: bool,
    /// 工具名 → 这个工具的 `Emitter` 的 `owner`：工具表里的工具是工具名，扩展交出的工具是那个扩展的名字。
    pub owners: BTreeMap<String, String>,
    /// 装配时的警告。
    pub warnings: Vec<String>,
}

/// 按名字装配（4.4）：名字找不到就报错不开；每个扩展拿到 `ext_config` 里自己的那张表（没有是 `Json::Null`）、
/// 这个会话的只读根 `ro_roots`（原样，`AssembleCtx.ro_roots`）和自己发过的 `Custom` 事件（R17）；
/// 结果记进 `Custom{owner:"runtime", kind:KIND_ASSEMBLY}`。
#[allow(
    clippy::too_many_arguments,
    reason = "参数是一次装配的全部输入，各从运行时的不同地方来；为这条 lint 包成结构体，两处调用反而各要多造一个只用一次的值"
)]
pub async fn assemble(
    registry: &Registry,
    prompts: &Table<String>,
    ext_config: &BTreeMap<String, Json>,
    session: &SessionId,
    names: &Names,
    env: Arc<dyn Env>,
    ro_roots: &[PathBuf],
    log: &[Event],
) -> Result<Assembled, RuntimeError> {
    let mut tools: BTreeMap<String, Arc<dyn Tool>> = BTreeMap::new();
    let mut owners: BTreeMap<String, String> = BTreeMap::new();
    let mut specs: BTreeMap<String, ToolSpec> = BTreeMap::new();
    let mut listed_tools: Vec<String> = Vec::new();
    for name in &names.tools {
        if listed_tools.contains(name) {
            continue;
        }
        listed_tools.push(name.clone());
        let tool = registry
            .tools
            .get(name)
            .ok_or_else(|| RuntimeError::UnknownName {
                table: "tools".to_string(),
                name: name.clone(),
            })?;
        let spec = tool.spec();
        if &spec.name != name {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool {name} reports a different name: {}", spec.name),
            });
        }
        if spec.name == "runtime" || spec.name == "kernel" {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool name is reserved: {}", spec.name),
            });
        }
        if tools.contains_key(&spec.name) {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool name is already taken: {}", spec.name),
            });
        }
        if !valid_tool_name(&spec.name) {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool name is not valid: {}", spec.name),
            });
        }
        let key = spec.name.clone();
        tools.insert(key.clone(), tool.clone());
        owners.insert(key.clone(), key);
        specs.insert(spec.name.clone(), spec);
    }

    let mut extensions: Vec<Arc<dyn Extension>> = Vec::new();
    let mut listed_extensions: Vec<String> = Vec::new();
    let mut extension_prompts: Vec<String> = Vec::new();
    let mut warnings: Vec<String> = Vec::new();
    let mut redacts = false;
    for name in &names.extensions {
        let ext = registry
            .extensions
            .get(name)
            .ok_or_else(|| RuntimeError::UnknownName {
                table: "extensions".to_string(),
                name: name.clone(),
            })?;
        if name == "runtime" || name == "kernel" {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: "extension name is reserved".to_string(),
            });
        }
        if listed_extensions.contains(name) {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: "extension is listed twice".to_string(),
            });
        }
        listed_extensions.push(name.clone());
        if ext.name() != name {
            return Err(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("the extension reports a different name: {}", ext.name()),
            });
        }
        let own_events = log
            .iter()
            .filter(|event| match &event.body {
                EventBody::Custom { owner, .. } => owner == name,
                _other => false,
            })
            .cloned()
            .collect();
        let ctx = AssembleCtx {
            session: session.clone(),
            config: ext_config.get(name).cloned().unwrap_or(Json::Null),
            env: env.clone(),
            ro_roots: ro_roots.to_vec(),
            own_events,
        };
        let call = {
            let ext = ext.clone();
            async move { ext.assemble(&ctx).await }
        };
        let assembly: Assembly = match guarded(call, None).await {
            Ok(Ok(assembly)) => assembly,
            Ok(Err(error)) => {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: error.message,
                })
            }
            Err(GuardFail::Panicked { message }) => {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: format!("the extension panicked: {message}"),
                })
            }
            Err(GuardFail::Cancelled) => {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: "the runtime is shutting down".to_string(),
                })
            }
            Err(GuardFail::TimedOut) => {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: "the extension timed out".to_string(),
                })
            }
        };
        for tool in assembly.tools {
            let spec = tool.spec();
            let key = spec.name.clone();
            if key == "runtime" || key == "kernel" {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: format!("tool name is reserved: {key}"),
                });
            }
            if tools.contains_key(&key) {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: format!("tool name is already taken: {key}"),
                });
            }
            if !valid_tool_name(&key) {
                return Err(RuntimeError::Assemble {
                    name: name.clone(),
                    message: format!("tool name is not valid: {key}"),
                });
            }
            tools.insert(key.clone(), tool);
            owners.insert(key.clone(), name.clone());
            specs.insert(key, spec);
        }
        if let Some(prompt) = assembly.prompt {
            extension_prompts.push(prompt);
        }
        if assembly.redacts {
            redacts = true;
        }
        warnings.extend(assembly.warnings);
        extensions.push(ext.clone());
    }

    let system_prompt = prompts
        .get("system")
        .ok_or_else(|| RuntimeError::UnknownName {
            table: "prompts".to_string(),
            name: "system".to_string(),
        })?;
    let mut sections: Vec<String> = Vec::new();
    let trimmed = system_prompt.trim_end();
    if !trimmed.is_empty() {
        sections.push(trimmed.to_string());
    }
    for prompt in &extension_prompts {
        let trimmed = prompt.trim_end();
        if !trimmed.is_empty() {
            sections.push(trimmed.to_string());
        }
    }
    if !tools.is_empty() {
        let mut lines: Vec<String> = Vec::new();
        for (name, spec) in &specs {
            let first_line = spec.description.lines().next().unwrap_or("").trim();
            if first_line.is_empty() {
                lines.push(format!("- {name}"));
            } else {
                lines.push(format!("- {name}: {first_line}"));
            }
        }
        sections.push(format!("# Tools\n\n{}", lines.join("\n")));
    }
    let system = sections.join("\n\n");
    Ok(Assembled {
        system,
        tools,
        extensions,
        redacts,
        owners,
        warnings,
    })
}

fn valid_tool_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
}
