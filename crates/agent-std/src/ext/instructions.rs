//! instructions 扩展（STD5、G4）：说明文件只读两处（全局目录、会话根目录），交进系统提示词。

use async_trait::async_trait;

use agent_runtime::{Access, AssembleCtx, Assembly, EnvError, ExtError, Extension, FileKind};

/// 正文上限（G4、4.5 第 1 步）：32 KiB，按 UTF-8 字节数。
const MAX_BYTES: u64 = 32768;

/// 读的时候多读一个字节，用来判断文件是不是读满了。
const READ_LIMIT: u64 = MAX_BYTES + 1;

/// 每处找说明文件的顺序（G4）：取第一个能用的。
const NAMES: [&str; 3] = ["AGENTS.override.md", "AGENTS.md", "CLAUDE.md"];

const HEADER: &str = "# Instructions from AGENTS.md";

const TRUNCATION: &str = "\n\n[instructions truncated at 32768 bytes]";

/// instructions 扩展（G4）：全局一份（`Config.instructions`，由 `config::load` 读好），会话根目录一份，全局在前；
/// 每处按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 取第一个能用的；不沿目录往上找；总量上限 32 KiB；
/// 不跟符号链接出项目根；不支持 `@import`。
pub struct Instructions {
    /// 全局那一份说明文件的原文。
    global: Option<String>,
}

impl Instructions {
    /// 新建；`global` 是全局那一份说明文件的原文，即 `Config.instructions`（`register()` 传进来），没有就是 `None`。
    pub fn new(global: Option<String>) -> Instructions {
        Instructions { global }
    }
}

#[async_trait]
impl Extension for Instructions {
    /// 扩展名 `instructions`（5.2）。
    fn name(&self) -> &str {
        "instructions"
    }

    /// 经 `ctx.env` 读会话根目录的说明文件，和全局那一份拼成系统提示词的一段（G4、4.5 第 1 步）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let mut parts = Vec::new();
        if let Some(text) = &self.global {
            if !text.trim().is_empty() {
                parts.push(text.trim_end().to_string());
            }
        }
        let mut read_full = false;
        if let Some((text, full)) = project_instructions(ctx).await? {
            parts.push(text);
            read_full = full;
        }
        if parts.is_empty() {
            return Ok(Assembly::default());
        }
        let mut body = parts.join("\n\n");
        if read_full || body.len() as u64 > MAX_BYTES {
            if body.len() as u64 > MAX_BYTES {
                let mut end = MAX_BYTES as usize;
                while !body.is_char_boundary(end) {
                    end -= 1;
                }
                body.truncate(end);
            }
            body.push_str(TRUNCATION);
        }
        Ok(Assembly {
            tools: Vec::new(),
            prompt: Some(format!("{HEADER}\n\n{body}")),
            redacts: false,
            ..Assembly::default()
        })
    }
}

/// 只读会话根目录这一处（G4）：按 `NAMES` 的顺序取第一个能用的，交出（去掉末尾空白的正文，是否读满了）。
async fn project_instructions(ctx: &AssembleCtx) -> Result<Option<(String, bool)>, ExtError> {
    for name in NAMES {
        let path = match ctx.env.resolve(name, Access::Read) {
            Ok(path) => path,
            Err(
                EnvError::NotFound { .. }
                | EnvError::OutsideRoot { .. }
                | EnvError::ReadOnly { .. },
            ) => continue,
            Err(error) => return Err(cannot_read(name, &error)),
        };
        let metadata = match ctx.env.metadata(&path).await {
            Ok(metadata) => metadata,
            Err(EnvError::NotFound { .. }) => continue,
            Err(error) => return Err(cannot_read(name, &error)),
        };
        if metadata.kind != FileKind::File {
            continue;
        }
        let bytes = match ctx.env.read(&path, Some(0..READ_LIMIT)).await {
            Ok(bytes) => bytes,
            Err(EnvError::NotFound { .. }) => continue,
            Err(error) => return Err(cannot_read(name, &error)),
        };
        let read_full = bytes.len() as u64 == READ_LIMIT;
        let text = match std::str::from_utf8(&bytes) {
            Ok(text) => text,
            Err(error) if read_full && error.error_len().is_none() => {
                match std::str::from_utf8(&bytes[..error.valid_up_to()]) {
                    Ok(text) => text,
                    Err(_) => continue,
                }
            }
            Err(_) => continue,
        };
        if text.trim().is_empty() {
            continue;
        }
        return Ok(Some((text.trim_end().to_string(), read_full)));
    }
    Ok(None)
}

/// 读说明文件时别的错误：带上文件名和 `EnvError` 的 Debug 写法（G4）。
fn cannot_read(name: &str, error: &EnvError) -> ExtError {
    ExtError {
        message: format!("instructions: cannot read {name}: {error:?}"),
    }
}
