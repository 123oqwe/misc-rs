//! 层（5.3 规矩 3、规矩 6、G1、G2）：内置 < 全局 `~/.open-agent` < 项目 `<项目>/.open-agent`。包（Phase 2，G9）由 P2-0 加。

use std::fs;
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

use agent_runtime::os::real_path;
use agent_runtime::Layer;

use super::{ConfigError, ConfigFile};

/// 一层目录（5.3 规矩 3）：层的清单由入口程序给。内置层没有目录，资产编进程序（第 17 节）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LayerDir {
    /// 哪一层，含是否可信（5.3 规矩 6）。
    pub layer: Layer,
    /// 这一层的目录。
    pub dir: PathBuf,
}

impl LayerDir {
    /// 这一层可不可信：内置、全局可信；项目只有被列为可信时才可信（5.3 规矩 6）。
    pub fn trusted(&self) -> bool {
        match self.layer {
            Layer::Builtin => true,
            Layer::Global => true,
            Layer::Project { trusted } => trusted,
        }
    }
}

/// 项目可不可信（5.3 规矩 6）：读全局那一层的 `<global>/config.toml` 的 `[trust] projects`，`project` 和其中一项
/// 按解析后的真实路径整项相等就可信，不做前缀匹配。`config.toml` 不存在算空清单。
pub fn project_trusted(global: &Path, project: &Path) -> Result<bool, ConfigError> {
    let config_path = global.join("config.toml");
    let path = config_path.display().to_string();
    let text = match fs::read_to_string(&config_path) {
        Ok(text) => text,
        Err(err) if err.kind() == ErrorKind::NotFound => return Ok(false),
        Err(err) => {
            return Err(ConfigError::Io {
                path,
                message: err.to_string(),
            })
        }
    };
    let file: ConfigFile = toml::from_str(&text).map_err(|err| ConfigError::Parse {
        path: path.clone(),
        message: err.to_string(),
    })?;
    for entry in &file.trust.projects {
        if !entry.is_absolute() {
            return Err(ConfigError::Parse {
                path,
                message: format!(
                    "[trust] projects entry is not an absolute path: {}",
                    entry.display()
                ),
            });
        }
    }
    let Ok(project_real) = real_path(project) else {
        return Ok(false);
    };
    let listed = file
        .trust
        .projects
        .iter()
        .any(|entry| real_path(entry).is_ok_and(|entry_real| entry_real == project_real));
    Ok(listed)
}

/// 标准的两层目录（第 17 节“运行时目录”）：全局 `global`（即 `~/.open-agent`）和项目 `<project>/.open-agent`；
/// 项目默认不可信，`project_trusted` 为真才可信（5.3 规矩 6）。
pub fn standard(global: &Path, project: &Path, project_trusted: bool) -> Vec<LayerDir> {
    vec![
        LayerDir {
            layer: Layer::Global,
            dir: global.to_path_buf(),
        },
        LayerDir {
            layer: Layer::Project {
                trusted: project_trusted,
            },
            dir: project.join(".open-agent"),
        },
    ]
}
