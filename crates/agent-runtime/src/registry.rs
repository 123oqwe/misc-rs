//! 名字表（5.1、5.3）：通用的 `Table<T>`（名字 → 条目 + 来源），加 6 张代码类的表。
//!
//! 文件类的 7 张表也用 `Table<T>`，由 agent-std 的 `config/` 按层读进来（5.1）。

use std::collections::BTreeMap;
use std::sync::Arc;

use crate::traits::{Compactor, EnvFactory, Extension, Provider, Store, Tool};

/// 一张名字表（5.1、5.3 规矩 1）：一种东西一张表，按名字登记、按名字取，遍历按名字排序。
#[derive(Debug)]
pub struct Table<T> {
    entries: BTreeMap<String, Entry<T>>,
}

impl<T> Table<T> {
    /// 空表（5.1）。
    pub fn new() -> Table<T> {
        Table {
            entries: BTreeMap::new(),
        }
    }

    /// 登记代码类的条目（5.3 规矩 3）：重名直接报错。
    pub fn add(&mut self, name: &str, value: T, source: Source) -> Result<(), RegistryError> {
        if self.entries.contains_key(name) {
            return Err(RegistryError::Duplicate {
                name: name.to_string(),
            });
        }
        self.entries.insert(
            name.to_string(),
            Entry {
                value,
                source,
                shadowed: Vec::new(),
                ignored: Vec::new(),
            },
        );
        Ok(())
    }

    /// 按层叠文件类的条目（5.3 规矩 3、G1）：后来的可信层盖掉前面的；不可信层只能加新名字，重名的记进 `ignored`。
    pub fn overlay(&mut self, name: &str, value: T, source: Source) {
        let trusted = match &source {
            Source::File { layer, .. } => match layer {
                Layer::Builtin | Layer::Global => true,
                Layer::Project { trusted } => *trusted,
            },
            Source::Code { .. } | Source::Process { .. } => true,
        };
        match self.entries.entry(name.to_string()) {
            std::collections::btree_map::Entry::Vacant(slot) => {
                slot.insert(Entry {
                    value,
                    source,
                    shadowed: Vec::new(),
                    ignored: Vec::new(),
                });
            }
            std::collections::btree_map::Entry::Occupied(mut slot) if trusted => {
                let entry = slot.get_mut();
                entry.value = value;
                entry
                    .shadowed
                    .push(std::mem::replace(&mut entry.source, source));
            }
            std::collections::btree_map::Entry::Occupied(mut slot) => {
                slot.get_mut().ignored.push(source);
            }
        }
    }

    /// 按名字取（5.3 规矩 1）。
    pub fn get(&self, name: &str) -> Option<&T> {
        self.entries.get(name).map(|entry| &entry.value)
    }

    /// 按名字取整条，含来源、盖掉了谁、哪些被忽略（5.3 规矩 5，`openagent list` 用）。
    pub fn entry(&self, name: &str) -> Option<&Entry<T>> {
        self.entries.get(name)
    }

    /// 全部名字，按名字排序（5.3 规矩 1）。
    pub fn names(&self) -> Vec<String> {
        self.entries.keys().cloned().collect()
    }
}

impl<T> Default for Table<T> {
    /// 同 `Table::new()`（5.1）。
    fn default() -> Table<T> {
        Table::new()
    }
}

/// 名字表里的一条（5.3 规矩 5）：值、来源、盖掉了谁、因为不可信被忽略的同名条目。
#[derive(Debug)]
pub struct Entry<T> {
    /// 值。
    pub value: T,
    /// 来自哪里。
    pub source: Source,
    /// 被它盖掉的条目的来源（按层从低到高）。
    pub shadowed: Vec<Source>,
    /// 因为不可信被忽略的同名条目的来源（G1：“不可信的同名条目已忽略”）。
    pub ignored: Vec<Source>,
}

/// 条目的来源（5.3 规矩 2）：编译进来的 Rust、md 或 toml 文件、另一个进程。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    /// 编译进来的 Rust：哪个包的 `register()`。
    Code {
        /// 包名。
        package: String,
    },
    /// md 或 toml 文件。
    File {
        /// 哪一层。
        layer: Layer,
        /// 文件路径。
        path: String,
    },
    /// 另一个进程带来的工具（MCP 服务），工具名是 `<服务名>__<工具名>`。
    Process {
        /// 服务名。
        server: String,
    },
}

/// 文件类的层（5.3 规矩 3）：内置 < 全局 < 项目。包（Phase 2）由 P2-0 加。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Layer {
    /// 内置（编进程序的资产文件），可信。
    Builtin,
    /// 全局 `~/.open-agent`，可信。
    Global,
    /// 项目 `<项目>/.open-agent`：默认不可信，在全局配置里列出来才可信（5.3 规矩 6）。
    Project {
        /// 是否被列为可信。
        trusted: bool,
    },
}

/// 名字表的错误（5.3 规矩 3）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RegistryError {
    /// 代码类重名。
    Duplicate {
        /// 重名的名字。
        name: String,
    },
}

/// 6 张代码类的表（5.1、5.2）。由各包的 `register()` 填（5.3 规矩 2）。
pub struct Registry {
    /// 模型协议表：`openai_compat`、`anthropic`。
    pub providers: Table<Arc<dyn Provider>>,
    /// 工具表：`read`、`write`、`edit`、`bash`。
    pub tools: Table<Arc<dyn Tool>>,
    /// 扩展表：`instructions`、`skills`、`permissions`、`mcp`。
    pub extensions: Table<Arc<dyn Extension>>,
    /// 执行环境表：`local`；条目是按根目录造 Env 的函数（R14）。
    pub envs: Table<EnvFactory>,
    /// 存储表：`jsonl`。
    pub stores: Table<Arc<dyn Store>>,
    /// 压缩器表：`summary`、`none`。
    pub compactors: Table<Arc<dyn Compactor>>,
}

impl Registry {
    /// 6 张空表（5.1、5.2）。
    pub fn new() -> Registry {
        Registry {
            providers: Table::new(),
            tools: Table::new(),
            extensions: Table::new(),
            envs: Table::new(),
            stores: Table::new(),
            compactors: Table::new(),
        }
    }
}

impl Default for Registry {
    /// 同 `Registry::new()`（5.1）。
    fn default() -> Registry {
        Registry::new()
    }
}
