# 08 默认存储和本地执行环境 {#std-store-env}

> 范围：`agent-std` 的 jsonl Store（日志、写锁、内容块）和本地 Env（路径解析、文件读写、起进程）。
> 架构依据：`docs/02-architecture.md` 第 4.1 节（R13、R14、RT11）、第 6 节 STD2、STD3（D1、D2、D5、D11、D12、G5、G7、G11、G12、G14）、第 9 节（SEC2、SEC12）。
> 接口原文（`Store`、`StoreError`、`WriterLock`、`Env`、`ExecSpec`、`ExecCommand`、`ExecStatus`、`Captured`、`EnvError`）在 `04-runtime-contracts.md#interfaces`；出口、取消信号在 `04-runtime-contracts.md#ctx`。本文件只写这两个实现怎么做。
> 平台相关的事（真实路径、路径写法、找 shell、找程序、同步目录、改名重试、环境变量白名单）一律调 `agent_runtime::os` 的函数，原文见 {#os}。本包里只有 `env/os_spawn.rs` 可以写 `cfg`（X26）。
> 报错原文一律英文，测试逐字比。

## 0 一览 {#store-env-overview}

### 0.1 文件和任务卡 {#store-env-files}

结论：存储拆成 5 个文件、4 张卡；本地 Env 拆成 4 个文件、3 张卡。入口文件只转调，冻结。

| 文件 | 做什么 | 卡 |
|---|---|---|
| `store/jsonl.rs` | `JsonlLine`、`JsonlStore` 的字段和 `new`；`impl Store` 的七个方法各一行，转调下面的文件 | 冻结 |
| `store/jsonl_line.rs`（新） | 文件名、行的编码、扫描日志（认坏行和半行）、sha256 | P1-S40 |
| `store/jsonl_log.rs`（新） | `create`、`append`、`read`、`list` | P1-S41 |
| `store/jsonl_blobs.rs`（新） | `put_blob`、`get_blob` | P1-S42 |
| `store/jsonl_lock.rs`（新） | `lock`、它的锁守卫、截掉半行（私有函数 `recover`，只由 `lock` 调） | P1-S43 |
| `env/local.rs` | `LocalEnv` 的字段、`new`、`root`、`resolve`；`exec`、`read`、`write`、`metadata`、`read_dir` 五个方法各一行，转调下面的文件 | P1-S44 |
| `env/local_files.rs`（新） | 四个文件方法 `read`、`write`、`metadata`、`read_dir`；`write` 建缺的上级目录、写临时文件、落盘、保住权限、改名、同步目录 | P1-S45 |
| `env/local_exec.rs`（新） | `exec`：找程序、白名单、采集、超时、取消、记住当前目录 | P1-S46 |
| `env/os_spawn.rs` | 起一棵进程树（Unix 进程组、Windows 作业对象），整组杀 | P1-S46 |

理由：`jsonl.rs` 和 `local.rs` 原样实现要 300 多行，拆卡时 L 的上限是 300 行，一张卡装不下（上限后来翻倍成 S 200、M 400、L 600，拆法没改）；入口只转调，各卡只改自己的文件，可以按依赖并行。

存储的四张卡按这个先后做：P1-S40 → P1-S43 → P1-S41 → P1-S42（由各卡的 `needs_real` 算出来）。

| 先后 | 卡 | 写的文件 | 测试要用的真文件 | 这张卡的测试查什么 |
|---|---|---|---|---|
| 1 | P1-S40 | `store/jsonl_line.rs` | 无 | 文件名、编码一行、扫描、sha256；纯函数，不碰文件 |
| 2 | P1-S43 | `store/jsonl_lock.rs` | `store/jsonl_line.rs` | 上锁、拿锁时截半行、守卫丢掉放锁、进程死了自动放锁；要用的日志直接写文件（`log_file`、`encode_line`），截没截掉看文件的字节 |
| 3 | P1-S41 | `store/jsonl_log.rs` | `store/jsonl_line.rs`、`store/jsonl_lock.rs` | 建、追加、读、列；用 `lock` 真的拿锁，拿锁之后的追加在这张卡测 |
| 4 | P1-S42 | `store/jsonl_blobs.rs` | `store/jsonl_line.rs`、`store/jsonl_log.rs`、`store/jsonl_lock.rs` | 内容块；Store 一致性套件（`run_store_suite`，这时前三张卡的文件都是真的） |

理由：每张卡自己的测试要盖住自己写的代码。`append` 要先拿锁，所以写锁排在建、追加、读、列前面；截半行只在拿锁时做，归写锁那张卡；一致性套件四个文件都要用，放在最后一张。

### 0.2 os 函数原文 {#os}

本文件用到的 `agent_runtime::os` 函数和常量都在这里，以源码为准：`create_private_dir`、`real_path`、`real_path_or_new`、`root_problem`、`real_path_problem`、`display_path`、`expand_home`、`user_path`、`path_problem`、`find_shell`、`no_shell_message`、`CONFIGURED_SHELL_NOT_FOUND`、`find_program`、`shell_cwd_probe`、`sync_dir`、`rename_replace`、`env_allowed`、`UNIX_ENV`、`WINDOWS_ENV`。

<!-- include: crates/agent-runtime/src/os.rs -->
```rust
//! 和操作系统有关的代码都在这里（X26）：全局目录、私有目录（G16）、真实路径和给人看的写法（R14）、用户和模型写的路径、
//! Windows 的名字检查（G7）、会话根目录和真实路径的复查、找 shell（R14、D12）、找可执行文件（D4）、目录落盘（D2）、
//! 改名替换（D12）、子进程环境变量白名单（G11、STD2）。
//!
//! 写法（X26）：逻辑写成每个系统都编译的纯函数，输入（环境变量的值、“这个文件在不在”）由参数给，所以 Windows 的逻辑在
//! macOS、Linux 上也有测试。按系统分的地方很薄，分两种：
//! - `if cfg!(windows)`：两边在每个系统上都编译，只是运行时走哪边不同。能这样写的都这样写。
//! - `#[cfg(unix)]`、`#[cfg(windows)]`：只用在要 `std::os::unix` 的三个小函数上（建私有目录、查执行位、查目录的权限位）。
//!
//! 只用标准库、tokio 和 `dunce`。给人看的文字都是固定英文，放在常量里。这个文件是真实现，冻结。

use std::ffi::{OsStr, OsString};
use std::io;
use std::path::{Component, Path, PathBuf, Prefix};
use std::time::Duration;

#[cfg(unix)]
use std::os::unix::fs::{DirBuilderExt, PermissionsExt};

// ───────────────────────────── 全局目录 ─────────────────────────────

/// 全局目录的环境变量：给了且不空就用它（必须是绝对路径），否则是 `<主目录>/.open-agent`（5.3）。
pub const HOME_ENV: &str = "OPEN_AGENT_HOME";

/// 主目录下全局目录的名字（5.3）。
const GLOBAL_DIR_NAME: &str = ".open-agent";

/// `OPEN_AGENT_HOME` 给了，但不是绝对路径。
pub const HOME_NOT_ABSOLUTE: &str = "OPEN_AGENT_HOME must be an absolute path";

/// 没给 `OPEN_AGENT_HOME`，又找不到主目录（或者主目录不是绝对路径）。
pub const HOME_NOT_FOUND: &str =
    "cannot find the home directory; set OPEN_AGENT_HOME to an absolute path";

/// 找不到全局目录的原因。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OsError {
    /// 给人看的说明：`HOME_NOT_ABSOLUTE` 或 `HOME_NOT_FOUND`。
    pub message: String,
}

/// 全局目录（5.3）：`OPEN_AGENT_HOME`，没有就是 `<主目录>/.open-agent`；主目录取 `std::env::home_dir()`。
/// 只查不建：要用的地方自己用 `create_private_dir` 建（G16）。
pub fn global_dir() -> Result<PathBuf, OsError> {
    global_dir_from(std::env::var_os(HOME_ENV), std::env::home_dir())
}

/// `global_dir` 的纯函数部分：`override_value` 是 `OPEN_AGENT_HOME` 的值，`home` 是主目录。
/// - `override_value` 给了且不空：是绝对路径就用它，否则报 `HOME_NOT_ABSOLUTE`。
/// - 否则 `home` 给了、不空、是绝对路径：`<home>/.open-agent`。
/// - 否则报 `HOME_NOT_FOUND`。主目录是相对路径时也报这个：不能把数据悄悄放进当前目录。
pub fn global_dir_from(
    override_value: Option<OsString>,
    home: Option<PathBuf>,
) -> Result<PathBuf, OsError> {
    if let Some(value) = override_value.filter(|value| !value.is_empty()) {
        let dir = PathBuf::from(value);
        return if dir.is_absolute() {
            Ok(dir)
        } else {
            Err(os_error(HOME_NOT_ABSOLUTE))
        };
    }
    match home {
        Some(home) if home.is_absolute() => Ok(home.join(GLOBAL_DIR_NAME)),
        _ => Err(os_error(HOME_NOT_FOUND)),
    }
}

/// 带固定文字的 `OsError`。
fn os_error(message: &str) -> OsError {
    OsError {
        message: message.to_string(),
    }
}

/// 建目录，连同缺的上级目录（同 `create_dir_all`；已经有了不算错）。Unix 上这次新建的每一层权限都是 0700，已有的不动
/// （G16）；Windows 上照常建，靠用户目录自带的访问控制。
pub fn create_private_dir(path: &Path) -> io::Result<()> {
    create_dir_tree(path)
}

/// Unix：新建的每一层都给 0700（再经 umask，只会更严）。
#[cfg(unix)]
fn create_dir_tree(path: &Path) -> io::Result<()> {
    std::fs::DirBuilder::new()
        .recursive(true)
        .mode(0o700)
        .create(path)
}

/// Windows：照常建（G16）。
#[cfg(windows)]
fn create_dir_tree(path: &Path) -> io::Result<()> {
    std::fs::create_dir_all(path)
}

/// 目录对别的用户开着（Unix 上组或其他人有权限位）。
pub const DIR_NOT_PRIVATE: &str =
    "other users can access this directory (group or other permission bits are set); run chmod 700 on it";

/// 一个已有的目录是不是只有自己能进（G16）。Unix：权限位里组或其他人有任何一位（`mode & 0o077 != 0`，跟着符号链接看）
/// 是 `Some(DIR_NOT_PRIVATE)`，没有是 `None`；读不了它的属性（例如不存在）是 `Err`。Windows：总是 `Ok(None)`，不碰文件
/// （靠用户目录自带的访问控制；把全局目录指到别人也能进的位置是用户自己的事，记为已知限制）。
/// `create_private_dir` 新建的目录不会有这个问题；已有的目录它不改，`doctor` 用这个函数提醒。
pub fn dir_private_problem(path: &Path) -> io::Result<Option<&'static str>> {
    Ok(dir_open_to_others(path)?.then_some(DIR_NOT_PRIVATE))
}

/// Unix：权限位里组或其他人有没有任何一位（跟着符号链接看）。
#[cfg(unix)]
fn dir_open_to_others(path: &Path) -> io::Result<bool> {
    Ok(std::fs::metadata(path)?.permissions().mode() & 0o077 != 0)
}

/// Windows：不看（见 `dir_private_problem`）。
#[cfg(windows)]
fn dir_open_to_others(_path: &Path) -> io::Result<bool> {
    Ok(false)
}

// ───────────────────────────── 路径的写法 ─────────────────────────────

/// 真实路径（R14）：解开符号链接、`.`、`..`，大小写取盘上存的写法（不分大小写的文件系统上）。路径不存在是错；悬空的
/// 符号链接（链接在、目标不在）也是错。
///
/// 用 `dunce`：Windows 上结果能安全地写成普通路径时去掉 `\\?\` 前缀（`\\?\C:\a` → `C:\a`）。下面这些仍带前缀，照常能
/// 读写，但不能当子进程的工作目录：
/// - 不是盘符开头的：网络共享（`\\?\UNC\<服务器>\<共享>\<路径>`）、卷的 GUID 路径（`\\?\Volume{<GUID>}\<路径>`）等。
/// - 有一段名字：超过 255 个字符（按 UTF-16 算）；不是合法的 Unicode（有落单的代理项）；含控制字符或
///   `< > : " / \ | ? *`；以点或空格结尾；是 `dunce` 认的保留设备名（`con prn aux nul`、`com1`–`com9`、`lpt1`–`lpt9`，
///   带一个扩展名也算）。
/// - 整个路径超过 260 个字符（按 UTF-16 算）。
///
/// `dunce` 认的保留名比 `windows_name_problem` 少（没有 `com0`、`lpt0`、上标数字、`conin$`、`conout$`，`con.tar.gz` 也
/// 不算），这样的名字前缀会被去掉：结果要当路径再用，先过 `real_path_problem`。
pub fn real_path(path: &Path) -> io::Result<PathBuf> {
    dunce::canonicalize(path)
}

/// `real_path_or_new` 收到相对路径时的错误说明。
const NOT_ABSOLUTE: &str = "the path must be absolute";

/// `real_path_or_new` 在不存在的那几段里碰到 `..` 时的错误说明。
const UP_FROM_MISSING: &str = "the path goes up with .. from a directory that does not exist";

/// 可能还不存在的路径的真实路径（本地环境解析路径时用，要新建的文件也能解析）。`path` 必须是绝对路径，否则是
/// `InvalidInput`。
/// 1. 整个路径都在（用 `symlink_metadata` 看，所以悬空的符号链接也算在）：结果就是 `real_path(path)`。
/// 2. 否则从后往前找最长的、已经在的开头部分（同样用 `symlink_metadata` 看）；一段都不在（例如没有这个盘）时取根
///    （`/`、`C:\`）。
/// 3. 对这一部分取 `real_path`，出错原样返回。在的那部分是悬空的符号链接时就在这里出错（`NotFound`），不会经链接把文件
///    建到别处。
/// 4. 后面不在的各段按原样接上：`.` 跳过，`..` 是 `InvalidInput`（它的上一级不存在），别的名字照写。
///
/// 只看文字和盘上现在的样子，不建任何东西；名字合不合法由调用方先用 `path_problem` 查。Windows 解析路径时按字面消掉
/// `..`（`C:\a\x\..\b` 就是 `C:\a\b`，不管 `x` 在不在），所以在 Windows 上 `..` 落在不存在的那几段里也可能不报错。
pub fn real_path_or_new(path: &Path) -> io::Result<PathBuf> {
    if !path.is_absolute() {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, NOT_ABSOLUTE));
    }
    if std::fs::symlink_metadata(path).is_ok() {
        return real_path(path);
    }
    let parts: Vec<Component<'_>> = path.components().collect();
    let root = parts
        .iter()
        .take_while(|part| matches!(part, Component::Prefix(_) | Component::RootDir))
        .count();
    let existing = (root..parts.len())
        .rev()
        .find(|&end| std::fs::symlink_metadata(parts[..end].iter().collect::<PathBuf>()).is_ok())
        .unwrap_or(root);
    let mut real = real_path(&parts[..existing].iter().collect::<PathBuf>())?;
    for part in &parts[existing..] {
        match part {
            Component::Normal(name) => real.push(name),
            Component::CurDir => {}
            // 只剩 `..`：前缀和根只会在开头，已经算在 `root` 里。
            _ => return Err(io::Error::new(io::ErrorKind::InvalidInput, UP_FROM_MISSING)),
        }
    }
    Ok(real)
}

/// 一条真实路径在不在另一个真实路径下面（`config/loader.rs` 查 SKILL.md 有没有指向 skills 目录外）：`path` 等于 `base`
/// 或在它下面。Windows 上 `real_path` 对能写成普通路径的去掉 `\\?\` 前缀、对长路径（整个路径超过 260 个字符）留着，
/// 同一棵树里的两条真实路径前缀可能不一样，`Path::starts_with` 会把它们判成不同的盘；这里按分量比，前缀只差
/// `\\?\`（`VerbatimDisk` 对 `Disk`、`VerbatimUNC` 对 `UNC`）算一样。分量用 `Component::as_os_str()` 比，不转成
/// 字符串，带非法 Unicode 的名字不会因为替换字符而被当成同一个。
pub fn path_starts_with(path: &Path, base: &Path) -> bool {
    let mut path_parts = path.components();
    base.components().all(|base_part| match path_parts.next() {
        Some(path_part) => same_component(path_part, base_part),
        None => false,
    })
}

/// `path` 在 `base` 下面（按 `path_starts_with` 判断）时，给出去掉 `base` 以后剩下的部分；不在就是 `None`。
/// 两边相等时是空路径。
pub fn path_strip_prefix(path: &Path, base: &Path) -> Option<PathBuf> {
    if !path_starts_with(path, base) {
        return None;
    }
    Some(path.components().skip(base.components().count()).collect())
}

/// 两个分量是不是同一个：前缀允许一边带 `\\?\`、另一边不带，其余原样比 `OsStr`。
fn same_component(path: Component<'_>, base: Component<'_>) -> bool {
    match (path, base) {
        (Component::Prefix(path_prefix), Component::Prefix(base_prefix)) => {
            same_prefix(path_prefix.kind(), base_prefix.kind())
        }
        (Component::Prefix(_), _) | (_, Component::Prefix(_)) => false,
        _ => path.as_os_str() == base.as_os_str(),
    }
}

fn same_prefix(path: Prefix<'_>, base: Prefix<'_>) -> bool {
    match (path, base) {
        (Prefix::VerbatimDisk(path_drive), Prefix::Disk(base_drive))
        | (Prefix::Disk(path_drive), Prefix::VerbatimDisk(base_drive)) => path_drive == base_drive,
        (Prefix::VerbatimUNC(path_server, path_share), Prefix::UNC(base_server, base_share))
        | (Prefix::UNC(path_server, path_share), Prefix::VerbatimUNC(base_server, base_share)) => {
            path_server == base_server && path_share == base_share
        }
        _ => path == base,
    }
}

/// Windows 上会话的根目录（或只读根）不能用。
pub const ROOT_NOT_LOCAL: &str = r"the session root must be on a local drive and need no \\?\ prefix (no network shares or very long paths)";

/// 会话的根目录（或只读根）在当前系统上能不能用；`real` 已经是 `real_path` 的结果。本地环境建的时候查，不能用就起不来，
/// 说明是这里给的固定英文。Windows 上是 `windows_root_problem`，Unix 上总是 `None`。
pub fn root_problem(real: &Path) -> Option<&'static str> {
    if cfg!(windows) {
        windows_root_problem(&real.to_string_lossy())
    } else {
        None
    }
}

/// Windows 上会话的根目录能不能用（纯函数，每个系统都编译）：`text` 必须以盘符、冒号、分隔符（`\` 或 `/`）开头
/// （`C:\work`），也就是 `real_path` 去掉了 `\\?\` 前缀的样子；别的都是 `ROOT_NOT_LOCAL`：`\\?\` 开头的（超长、网络
/// 共享、卷的 GUID 路径、含 `dunce` 不肯去前缀的名字）、`\\server\share`、相对路径、`C:`。理由：带前缀的路径不能当子
/// 进程的工作目录；`\\localhost\c$` 这种回环共享是本机文件的别名。根目录里面的路径超长时照常能读写（那时 `real_path`
/// 的结果带前缀，由 `real_path_problem` 查）。
pub fn windows_root_problem(text: &str) -> Option<&'static str> {
    if starts_with_drive_root(text) {
        None
    } else {
        Some(ROOT_NOT_LOCAL)
    }
}

/// 对真实路径再查一遍（本地环境解析路径时，在 `real_path_or_new` 之后调）：Windows 上是 `windows_real_path_problem`，
/// Unix 上总是 `None`。理由：符号链接可以指向名字在 Windows 上不能用的文件（例如 `C:\x\com¹`），`dunce` 又会去掉这种
/// 路径的前缀（见 `real_path`），按结果再打开就接到了设备上。
pub fn real_path_problem(real: &Path) -> Option<&'static str> {
    if cfg!(windows) {
        windows_real_path_problem(&real.to_string_lossy())
    } else {
        None
    }
}

/// Windows 上一个真实路径为什么不能用（纯函数，每个系统都编译）；能用是 `None`。开头有 `\\?\` 就先跳过；剩下的必须以
/// 盘符、冒号、分隔符开头，否则是 `PATH_DOUBLE_SEPARATOR`（不是盘符开头的真实路径只会是 `\\?\UNC\<路径>`、
/// `\\?\Volume{<GUID>}\<路径>`、`\\<服务器>\<共享>\<路径>` 这类）。然后按 `/`、`\` 切段，跳过空段，给第一段的 `windows_name_problem`；
/// `.`、`..` 不跳过（真实路径里不该有，有就是字面的名字）。盘符下的超长路径（带不带前缀）能用。
pub fn windows_real_path_problem(text: &str) -> Option<&'static str> {
    let rest = text.strip_prefix(r"\\?\").unwrap_or(text);
    if !starts_with_drive_root(rest) {
        return Some(PATH_DOUBLE_SEPARATOR);
    }
    rest.get(2..)
        .unwrap_or_default()
        .split(['/', '\\'])
        .filter(|part| !part.is_empty())
        .find_map(windows_name_problem)
}

/// 给用户和模型看的路径：不是 UTF-8 的部分换成替换字符。Windows 上去掉 `\\?\` 前缀、`\` 一律写成 `/`
/// （`windows_display_path`）；Unix 上原样（`\` 在 Unix 上是文件名里的普通字符）。
pub fn display_path(path: &Path) -> String {
    let text = path.to_string_lossy();
    if cfg!(windows) {
        windows_display_path(&text)
    } else {
        text.into_owned()
    }
}

/// Windows 路径给人看的写法（纯函数，每个系统都编译）：
/// - `\\?\C:\a` → `C:/a`；`\\?\UNC\server\share\a` → `//server/share/a`（`UNC` 不分大小写）。
/// - 别的 `\\?\` 开头的（例如卷的 GUID 路径）前缀留着，免得看起来像另一个路径：`\\?\Volume{<GUID>}\a` → `//?/Volume{<GUID>}/a`。
/// - 然后所有 `\` 换成 `/`：`C:\a\b` → `C:/a/b`，`\\server\share` → `//server/share`。
pub fn windows_display_path(text: &str) -> String {
    let plain = if let Some(rest) = strip_prefix_ignore_ascii_case(text, r"\\?\UNC\") {
        format!(r"\\{rest}")
    } else {
        match text.strip_prefix(r"\\?\") {
            Some(rest) if starts_with_drive(rest) => rest.to_string(),
            _ => text.to_string(),
        }
    };
    plain.replace('\\', "/")
}

/// 用户或模型写的路径换成本系统的路径。Unix：原样。Windows：Git Bash 的写法 `/c/Users/x` 换成 `C:\Users\x`
/// （`msys_to_windows`）；`C:/a/b`、`C:\a\b` 原样（Windows 两种分隔符都认）。
pub fn user_path(text: &str) -> PathBuf {
    if cfg!(windows) {
        if let Some(native) = msys_to_windows(text) {
            return PathBuf::from(native);
        }
    }
    PathBuf::from(text)
}

/// 把开头的 `~` 换成 `home`：正好是 `~`，或者以 `~/`（Windows 上还认 `~\`）开头时给换好的文字；别的写法、没有 `home`、
/// `home` 不是 UTF-8 都给 `None`。
pub fn expand_home(text: &str, home: Option<&Path>) -> Option<String> {
    let home = home?.to_str()?;
    if text == "~" {
        return Some(home.to_string());
    }
    let rest = if let Some(rest) = text.strip_prefix("~/") {
        rest
    } else if cfg!(windows) {
        text.strip_prefix("~\\")?
    } else {
        return None;
    };
    let separator = &text[1..2];
    Some(format!("{home}{separator}{rest}"))
}

/// Git Bash 的路径写法换成 Windows 的（纯函数，每个系统都编译）：第一段是单个英文字母时，它就是盘符。
/// `/c` 和 `/c/` → `C:\`；`/c/Users/x` → `C:\Users\x`（盘符大写，其余的 `/` 换成 `\`）。
/// 不是这种写法的（`/cc/x`、`/1/x`、`c:`、`C:/a`、`/`、`//server`、相对路径）给 `None`。
pub fn msys_to_windows(text: &str) -> Option<String> {
    let rest = text.strip_prefix('/')?;
    let (first, tail) = match rest.find('/') {
        Some(at) => rest.split_at(at),
        None => (rest, ""),
    };
    let drive = match first.as_bytes() {
        [letter] if letter.is_ascii_alphabetic() => char::from(letter.to_ascii_uppercase()),
        _ => return None,
    };
    let tail = if tail.is_empty() {
        r"\".to_string()
    } else {
        tail.replace('/', r"\")
    };
    Some(format!("{drive}:{tail}"))
}

/// `text` 是不是以盘符 `X:` 开头。
fn starts_with_drive(text: &str) -> bool {
    matches!(text.as_bytes(), [letter, b':', ..] if letter.is_ascii_alphabetic())
}

/// `text` 是不是以盘符、冒号、分隔符开头（`C:\`、`C:/`）。
fn starts_with_drive_root(text: &str) -> bool {
    matches!(text.as_bytes(), [letter, b':', separator, ..] if letter.is_ascii_alphabetic() && is_separator(*separator))
}

/// Windows 的路径分隔符：`/` 或 `\`。
fn is_separator(byte: u8) -> bool {
    byte == b'/' || byte == b'\\'
}

/// 按 `windows` 说的系统，从文字判断是不是绝对路径（纯函数）：Unix 上以 `/` 开头；Windows 上以盘符、冒号、分隔符开头，
/// 或者以两个分隔符开头（网络共享等），`/`、`\` 都算分隔符。不用 `Path::is_absolute`：它按编译的系统算，Unix 上
/// `C:\a` 不算绝对路径。
fn is_absolute_text(text: &str, windows: bool) -> bool {
    if !windows {
        return text.starts_with('/');
    }
    match text.as_bytes() {
        [first, second, ..] if is_separator(*first) && is_separator(*second) => true,
        _ => starts_with_drive_root(text),
    }
}

/// `text` 以 `prefix`（ASCII）开头时（不分大小写）给后面的部分。
fn strip_prefix_ignore_ascii_case<'a>(text: &'a str, prefix: &str) -> Option<&'a str> {
    let head = text.get(..prefix.len())?;
    if head.eq_ignore_ascii_case(prefix) {
        text.get(prefix.len()..)
    } else {
        None
    }
}

// ───────────────────────────── Windows 的名字 ─────────────────────────────

/// Windows 的保留设备名（G7、G12），比的时候不分大小写。`¹ ² ³` 是上标数字（U+00B9、U+00B2、U+00B3），Windows 也把它们
/// 认成设备的编号。`conin$`、`conout$` 是控制台的输入和输出。
const WINDOWS_DEVICE_NAMES: [&str; 32] = [
    "con", "prn", "aux", "nul", "conin$", "conout$", "com0", "com1", "com2", "com3", "com4",
    "com5", "com6", "com7", "com8", "com9", "lpt0", "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6",
    "lpt7", "lpt8", "lpt9", "com¹", "com²", "com³", "lpt¹", "lpt²", "lpt³",
];

/// 名字里有 Windows 不许用的字符。
pub const NAME_FORBIDDEN_CHAR: &str =
    "the name contains a character that Windows does not allow: < > : \" | ? * / \\";

/// 名字里有控制字符（U+0000 到 U+001F）。
pub const NAME_CONTROL_CHAR: &str = "the name contains a control character";

/// 名字以点或空格结尾。
pub const NAME_TRAILING_DOT_OR_SPACE: &str = "the name ends with a dot or a space";

/// 名字是 Windows 的保留设备名（带不带扩展名都算）。
pub const NAME_DEVICE: &str = "the name is a reserved Windows device name";

/// `stem` 整个是不是 Windows 的保留设备名（纯函数，每个系统都编译）：`con prn aux nul conin$ conout$`、`com0`–`com9`、
/// `lpt0`–`lpt9`、`com¹ com² com³ lpt¹ lpt² lpt³`，不分大小写。比的是整个 `stem`：`nul.txt` 要先取点前面的部分
/// （`windows_name_problem` 这样做）；`con1`、`com10`、`null`、`aux-1`、`conin` 不是。会话编号的检查（G12）也调它。
pub fn is_windows_device_name(stem: &str) -> bool {
    WINDOWS_DEVICE_NAMES
        .iter()
        .any(|name| name.eq_ignore_ascii_case(stem))
}

/// 一个文件名或目录名为什么在 Windows 上不能用（纯函数，每个系统都编译）；能用是 `None`。按这个顺序查，给第一个原因：
/// 1. 含 `< > : " | ? * / \` 之一：`NAME_FORBIDDEN_CHAR`。
/// 2. 含控制字符：`NAME_CONTROL_CHAR`。
/// 3. 以点或空格结尾：`NAME_TRAILING_DOT_OR_SPACE`（`.`、`..` 也算，查路径时由 `windows_path_problem` 先跳过它们）。
/// 4. 第一个点前面的部分（去掉结尾的空格）是保留设备名：`NAME_DEVICE`（`NUL`、`nul.txt`、`COM1.tar.gz` 都算）。
pub fn windows_name_problem(name: &str) -> Option<&'static str> {
    if name.contains(['<', '>', ':', '"', '|', '?', '*', '/', '\\']) {
        return Some(NAME_FORBIDDEN_CHAR);
    }
    if name.chars().any(|c| u32::from(c) < 0x20) {
        return Some(NAME_CONTROL_CHAR);
    }
    if name.ends_with(['.', ' ']) {
        return Some(NAME_TRAILING_DOT_OR_SPACE);
    }
    let stem = name.split_once('.').map_or(name, |(stem, _)| stem);
    if is_windows_device_name(stem.trim_end_matches(' ')) {
        return Some(NAME_DEVICE);
    }
    None
}

/// 路径以两个分隔符开头：设备路径（`\\.\`）、`\\?\` 开头的、网络共享（`\\server\share`）。
pub const PATH_DOUBLE_SEPARATOR: &str =
    "device paths and network shares (paths that start with two slashes or backslashes) are not allowed";

/// 盘符和冒号后面不是分隔符（`C:`、`C:dir`）。
pub const PATH_DRIVE_RELATIVE: &str =
    "a drive letter and colon must be followed by a slash or backslash, as in C:/dir (not C: or C:dir)";

/// 正好一个分隔符开头，又不是 Git Bash 的写法（`\Windows`、`/tmp/x`）。
pub const PATH_ROOT_RELATIVE: &str =
    "the path starts with one slash or backslash but has no drive letter; write C:/dir or /c/dir";

/// 用户或模型写的路径为什么在 Windows 上不能用（纯函数，每个系统都编译）；能用是 `None`。
///
/// 先在这里把 Git Bash 的写法换掉（`msys_to_windows`：`/c/x` → `C:\x`），所以换没换过的都能直接传进来，结果一样：
/// 在 `user_path` 之前或之后调都行。换完以后只收两种开头（`/`、`\` 都算分隔符，混着写也一样）：
/// - 相对路径（不以分隔符开头，也不以盘符加冒号开头）。
/// - 盘符、冒号、分隔符开头（`C:\<路径>`、`C:/<路径>`）。
///
/// 别的开头一律拒绝，按开头给这几句：
/// - 两个分隔符开头：`PATH_DOUBLE_SEPARATOR`。设备路径（`\\.\`、`//./`）、`\\?\` 开头的、网络共享（`\\server\share`，
///   包括 `\\localhost\c$` 这种本机文件的别名）都是：它们能打开裸盘、命名管道、控制台、卷影副本里的文件。
/// - 盘符加冒号，后面不是分隔符：`PATH_DRIVE_RELATIVE`（`C:`、`C:dir` 指向那个盘的“当前目录”，跟着进程变）。
/// - 正好一个分隔符开头：`PATH_ROOT_RELATIVE`（`\Windows`、`/tmp/x` 指向进程当前所在的盘，跟着进程变）。
///
/// 开头没问题时，按 `/`、`\` 切段（盘符那一段不算），跳过空段、`.`、`..`，给第一段的 `windows_name_problem`。
pub fn windows_path_problem(path: &str) -> Option<&'static str> {
    let converted = msys_to_windows(path);
    let path = converted.as_deref().unwrap_or(path);
    let rest = match path.as_bytes() {
        [first, second, ..] if is_separator(*first) && is_separator(*second) => {
            return Some(PATH_DOUBLE_SEPARATOR)
        }
        [first, ..] if is_separator(*first) => return Some(PATH_ROOT_RELATIVE),
        _ if starts_with_drive_root(path) => path.get(2..).unwrap_or_default(),
        _ if starts_with_drive(path) => return Some(PATH_DRIVE_RELATIVE),
        _ => path,
    };
    rest.split(['/', '\\'])
        .filter(|part| !matches!(*part, "" | "." | ".."))
        .find_map(windows_name_problem)
}

/// 一个名字在当前系统上为什么不能用：Windows 上是 `windows_name_problem`，Unix 上总是 `None`。
///
/// Windows 上本地环境解析的每个路径的每一段都要过这个检查（盘符和 `.`、`..` 除外），不管文件已经在不在，不只是要新建的
/// 名字；整条路径一起查用 `path_problem`。理由（G7）：Win32 会悄悄把这种名字换成另一个文件（结尾的点和空格被去掉；
/// `name:stream` 打开的是 `name` 的另一条数据流；设备名接到设备上），按字面写的路径就能绕过点名真实文件的权限规则。
pub fn name_problem(name: &str) -> Option<&'static str> {
    if cfg!(windows) {
        windows_name_problem(name)
    } else {
        None
    }
}

/// 一个路径在当前系统上为什么不能用：Windows 上是 `windows_path_problem`（查开头的写法，再查每一段，理由见
/// `name_problem`），Unix 上总是 `None`。
pub fn path_problem(path: &str) -> Option<&'static str> {
    if cfg!(windows) {
        windows_path_problem(path)
    } else {
        None
    }
}

// ───────────────────────────── 找 shell、找程序 ─────────────────────────────

/// Unix 上 `PATH` 里没有 `bash` 时用的 shell。
const UNIX_FALLBACK_SHELL: &str = "/bin/sh";

/// 没设 `PATHEXT` 时 Windows 默认的可执行扩展名，按顺序试。
const DEFAULT_PATHEXT: &str = ".COM;.EXE;.BAT;.CMD";

/// Windows 上 `PATH` 里这几种目录下的 `bash.exe` 不要（先整理写法再不分大小写地比，见 `is_wsl_launcher_dir`）：那是
/// WSL 的启动器，看到的是另一套文件系统。
const WSL_LAUNCHER_DIRS: [&str; 3] = [r"\windows\system32", r"\windows\sysnative", r"\windowsapps"];

/// 找不到 shell 时的说明（Unix）。
pub const NO_SHELL_UNIX: &str =
    "no shell found; install bash, or set [env.local] shell in the config file";

/// 找不到 shell 时的说明（Windows）。
pub const NO_SHELL_WINDOWS: &str =
    "no shell found; install Git for Windows (https://gitforwindows.org), or set [env.local] shell in the config file";

/// 配置了 `[env.local] shell` 却找不到时的说明（`find_shell` 给了 `configured` 却是 `None`）：本地环境起不来和 `doctor`
/// 的 `shell` 那一项都用它。
pub const CONFIGURED_SHELL_NOT_FOUND: &str =
    "the shell set in [env.local] shell was not found; use a program name that is on PATH or an absolute path";

/// 找不到 shell 时给用户看的说明（R14）：当前系统用哪句。`doctor` 和本地环境起不来时都用它。
pub fn no_shell_message() -> &'static str {
    if cfg!(windows) {
        NO_SHELL_WINDOWS
    } else {
        NO_SHELL_UNIX
    }
}

/// 本地环境跑命令行用的 shell（R14、D12）：三个系统上都这样调 `<shell> -c <命令>`。结果一定是绝对路径。找不到是
/// `None`：本地环境起不来，会话不开（R14），说明用 `no_shell_message`。
/// - `configured`（`[env.local] shell`）给了就只找它，找不到是 `None`，不退回到别的：用户点名要的就是它。带路径分隔符的
///   必须是绝对路径（Windows 上先换 Git Bash 写法），相对的当作找不到；不带的是名字，按 `PATH` 找（`find_program` 的
///   规矩；Windows 上见 `find_windows_shell`，跳过 WSL 启动器所在的目录）。
/// - Unix：没配置时 `PATH` 里的 `bash`，再没有是 `/bin/sh`。
/// - Windows：`find_windows_shell` 的顺序。
///
/// 调用方起进程时必须用这里返回的路径，不能只写名字：Windows 上 `Command::new("bash")` 先搜 System32、后搜 `PATH`，
/// 会起到 WSL 的启动器。
pub fn find_shell(configured: Option<&str>) -> Option<PathBuf> {
    if cfg!(windows) {
        return find_windows_shell(
            configured,
            |name| std::env::var_os(name),
            |path| path.is_file(),
        );
    }
    let path = std::env::var_os("PATH");
    if let Some(configured) = configured {
        return find_program(configured, path.as_deref(), None);
    }
    find_program("bash", path.as_deref(), None)
        .or_else(|| Some(PathBuf::from(UNIX_FALLBACK_SHELL)).filter(|shell| is_executable(shell)))
}

/// Windows 上找 shell（纯函数，每个系统都编译）。`var` 读一个环境变量（空值当作没有），`exists` 查一个文件在不在。
/// 拼出来的路径一律用 `\`。按这个顺序，取第一个在的：
/// 1. `configured`：先把 Git Bash 写法换成 Windows 的（`msys_to_windows`），再按 `program_candidates` 的规矩找：带分隔符的
///    必须是绝对路径，相对的没有候选；名字按 `PATH` 和 `PATHEXT` 找，跳过 WSL 启动器所在的目录（同第 5 步）。给了就只
///    看它，找不到是 `None`。
/// 2. `%ProgramFiles%\Git\bin\bash.exe`、`%ProgramFiles(x86)%\Git\bin\bash.exe`、`%LOCALAPPDATA%\Programs\Git\bin\bash.exe`。
/// 3. `PATH` 里每个放着 `git.exe` 的目录 `<dir>`：`<dir>\..\bin\bash.exe`、`<dir>\..\..\bin\bash.exe`（`Git\cmd` 和
///    `Git\mingw64\bin` 两种布局）。
/// 4. `%SCOOP%\apps\git\current\bin\bash.exe`；没设 `SCOOP` 用 `%USERPROFILE%\scoop`。
/// 5. `PATH` 里的 `bash.exe`，跳过 WSL 启动器所在的目录：路径里含 `\Windows\System32`、`\Windows\Sysnative`、
///    `\WindowsApps` 的（不分大小写；先把 `/` 换成 `\`、合并连续的分隔符、去掉 `.` 段再比）。
///
/// 结果一定是绝对路径（盘符、冒号、分隔符开头，或两个分隔符开头）：不是的候选跳过（例如 `ProgramFiles` 的值是相对路径）。
/// `PATH` 按 `;` 切，双引号里的 `;` 不算，引号去掉，空段和不是绝对路径的段（`.`、`bin`、`\bin`、`C:bin`）跳过：会话的
/// 当前目录是模型能写的地方，不能从那里起 shell。不是 UTF-8 的部分换成替换字符（那样的目录就找不到）。
pub fn find_windows_shell(
    configured: Option<&str>,
    var: impl Fn(&str) -> Option<OsString>,
    exists: impl Fn(&Path) -> bool,
) -> Option<PathBuf> {
    let non_empty = |name: &str| var(name).filter(|value| !value.is_empty());
    let path_dirs = non_empty("PATH")
        .map(|path| split_windows_path(&path))
        .unwrap_or_default();
    let shell_dirs: Vec<PathBuf> = path_dirs
        .iter()
        .filter(|dir| !is_wsl_launcher_dir(dir))
        .cloned()
        .collect();
    if let Some(configured) = configured {
        let configured = msys_to_windows(configured).unwrap_or_else(|| configured.to_string());
        let pathext = non_empty("PATHEXT").map(|pathext| pathext.to_string_lossy().into_owned());
        return program_candidates(&configured, &shell_dirs, pathext.as_deref(), true)
            .into_iter()
            .find(|candidate| exists(candidate));
    }
    let mut candidates = Vec::new();
    let installs = [
        ("ProgramFiles", r"Git\bin\bash.exe"),
        ("ProgramFiles(x86)", r"Git\bin\bash.exe"),
        ("LOCALAPPDATA", r"Programs\Git\bin\bash.exe"),
    ];
    for (name, tail) in installs {
        if let Some(base) = non_empty(name) {
            candidates.push(windows_join(Path::new(&base), tail));
        }
    }
    for dir in &path_dirs {
        if exists(&windows_join(dir, "git.exe")) {
            candidates.push(windows_join(dir, r"..\bin\bash.exe"));
            candidates.push(windows_join(dir, r"..\..\bin\bash.exe"));
        }
    }
    let scoop = non_empty("SCOOP")
        .map(PathBuf::from)
        .or_else(|| non_empty("USERPROFILE").map(|home| windows_join(Path::new(&home), "scoop")));
    if let Some(scoop) = scoop {
        candidates.push(windows_join(&scoop, r"apps\git\current\bin\bash.exe"));
    }
    for dir in &shell_dirs {
        candidates.push(windows_join(dir, "bash.exe"));
    }
    candidates
        .into_iter()
        .find(|candidate| is_absolute_text(&candidate.to_string_lossy(), true) && exists(candidate))
}

/// 切 Windows 的 `PATH`：按 `;` 切，双引号里的 `;` 不算，引号去掉（和标准库在 Windows 上的切法一样，只是不是 UTF-8 的
/// 部分换成替换字符）；空段和不是绝对路径的段（按 Windows 的规矩从文字判断）跳过。
fn split_windows_path(value: &OsStr) -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    let mut current = String::new();
    let mut quoted = false;
    for c in value.to_string_lossy().chars() {
        match c {
            '"' => quoted = !quoted,
            ';' if !quoted => dirs.push(std::mem::take(&mut current)),
            _ => current.push(c),
        }
    }
    dirs.push(current);
    dirs.into_iter()
        .filter(|dir| is_absolute_text(dir, true))
        .map(PathBuf::from)
        .collect()
}

/// 这个 `PATH` 目录是不是 WSL 启动器所在的目录（见 `WSL_LAUNCHER_DIRS`）。先整理写法：`/` 换成 `\`，连续的分隔符算一个，
/// `.` 段去掉（`C:\Windows\\System32`、`C:\Windows\.\System32`、`C:/Windows/System32/` 都算）；`..` 不处理。
/// 已知限制：`C:\Windows\System32\..\System32` 这种写法认不出。不改的理由：`PATH` 是用户自己机器上的设置，
/// 不是攻击面；认不出的后果是找到 WSL 的 `bash.exe`，`doctor` 的 shell 检查会照实报出来。
fn is_wsl_launcher_dir(dir: &Path) -> bool {
    let lower = dir.to_string_lossy().to_ascii_lowercase();
    let normal: String = lower
        .split(['/', '\\'])
        .filter(|part| !matches!(*part, "" | "."))
        .flat_map(|part| [r"\", part])
        .collect();
    WSL_LAUNCHER_DIRS
        .iter()
        .any(|launcher| normal.contains(launcher))
}

/// 按 Windows 的写法拼路径：`dir` 结尾没有分隔符就加一个 `\`，再接 `tail`。在每个系统上结果都一样。
fn windows_join(dir: &Path, tail: &str) -> PathBuf {
    let mut joined = dir.as_os_str().to_os_string();
    if !dir.to_string_lossy().ends_with(['\\', '/']) {
        joined.push(r"\");
    }
    joined.push(tail);
    PathBuf::from(joined)
}

/// 像 shell 那样找一个可执行文件（D4：MCP 服务的 `command`；本地环境起程序前用）。`path` 是 `PATH` 的值（按本系统的规矩切），
/// `pathext` 是 `PATHEXT` 的值（只有 Windows 用）。候选按 `program_candidates` 的顺序，取第一个能执行的：Unix 上要是普通
/// 文件且有执行位（跟着符号链接看）；Windows 上是文件就行。都不行是 `None`。Windows 上名字有扩展名时先试原样，再试接上
/// 每个 `PATHEXT` 扩展名的（`python3.11` 原样找不到，还能找到 `python3.11.exe`）；没有扩展名时只试接上扩展名的。
///
/// 结果一定是绝对路径：`PATH` 里空的、`.`、相对的目录跳过；名字带路径分隔符又是相对路径的（`tools/npx`、`./run.sh`）
/// 是 `None`，不按进程的当前目录解析。本地环境要找这种名字，先把它接到会话根目录后面，再拿绝对路径来找。
pub fn find_program(name: &str, path: Option<&OsStr>, pathext: Option<&OsStr>) -> Option<PathBuf> {
    let dirs: Vec<PathBuf> = path
        .map(|path| std::env::split_paths(path).collect())
        .unwrap_or_default();
    let pathext = pathext.map(OsStr::to_string_lossy);
    program_candidates(name, &dirs, pathext.as_deref(), cfg!(windows))
        .into_iter()
        .find(|candidate| is_executable(candidate))
}

/// 找程序时按顺序试的路径（纯函数，每个系统都编译；`windows` 说按哪个系统的规矩）：
/// - 名字：Windows 上依次接上 `pathext` 里的每个扩展名（按 `;` 切，原样保留大小写；没给或是空的用
///   `.COM;.EXE;.BAT;.CMD`）；名字有扩展名（最后一段里第一个字符之后有点）时，原样的名字排在这些前面。比如 `python3.11`
///   有扩展名 `.11`，先试 `python3.11`，再依次试 `python3.11.COM`、`python3.11.EXE` 这些；`npx` 没有扩展名，只依次试 `npx.COM`、
///   `npx.EXE` 这些。Unix 上原样。
/// - 目录：名字里有路径分隔符（Unix 是 `/`；Windows 是 `/` 或 `\`）时，名字必须是绝对路径，直接用这些名字，不看
///   `dirs`；是相对路径的（`tools/npx`、`./tool`，Windows 上还有 `\tools\npx`、`C:tools\npx`）没有候选：调用方要先把它
///   接到会话根目录后面再来找。名字里没有分隔符时，`dirs` 里每个绝对路径的目录依次接上每个名字；空的、`.`、相对的目录
///   跳过（会话的当前目录是模型能写的地方，不能从那里起程序）。Windows 上用 `\` 拼，结果在每个系统上一样。
/// - 绝对路径按 `windows` 说的系统从文字判断：Unix 上以 `/` 开头；Windows 上以盘符、冒号、分隔符开头，或以两个分隔符
///   开头（网络共享等）。不用 `Path::is_absolute`（它按编译的系统算，Unix 上 `C:\a` 不算绝对路径）。所以候选都是
///   绝对路径。
/// - `name` 是空的：没有候选。
pub fn program_candidates(
    name: &str,
    dirs: &[PathBuf],
    pathext: Option<&str>,
    windows: bool,
) -> Vec<PathBuf> {
    let has_separator = name.contains('/') || (windows && name.contains('\\'));
    if name.is_empty() || (has_separator && !is_absolute_text(name, windows)) {
        return Vec::new();
    }
    let mut names = Vec::new();
    if !windows || has_extension(name) {
        names.push(name.to_string());
    }
    if windows {
        let pathext = pathext
            .filter(|pathext| !pathext.trim().is_empty())
            .unwrap_or(DEFAULT_PATHEXT);
        names.extend(
            pathext
                .split(';')
                .map(str::trim)
                .filter(|ext| !ext.is_empty())
                .map(|ext| format!("{name}{ext}")),
        );
    }
    if has_separator {
        return names.into_iter().map(PathBuf::from).collect();
    }
    dirs.iter()
        .filter(|dir| is_absolute_text(&dir.to_string_lossy(), windows))
        .flat_map(|dir| {
            names.iter().map(move |name| {
                if windows {
                    windows_join(dir, name)
                } else {
                    dir.join(name)
                }
            })
        })
        .collect()
}

/// 名字的最后一段（`/`、`\` 之后）在第一个字符之后有没有点。
fn has_extension(name: &str) -> bool {
    let last = name.rsplit(['/', '\\']).next().unwrap_or(name);
    last.rfind('.').is_some_and(|at| at > 0)
}

/// Unix：普通文件（跟着符号链接看）且至少有一个执行位。
#[cfg(unix)]
fn is_executable(path: &Path) -> bool {
    std::fs::metadata(path)
        .is_ok_and(|meta| meta.is_file() && meta.permissions().mode() & 0o111 != 0)
}

/// Windows：是文件就行（能不能执行看扩展名，候选已经按 `PATHEXT` 拼好了）。
#[cfg(windows)]
fn is_executable(path: &Path) -> bool {
    path.is_file()
}

/// 打印 shell 当前所在目录的命令（D12：`Shell` 命令跑完后取 shell 最后所在的目录），打出来的是本系统路径的写法：
/// Unix 上 `pwd -P`（解开符号链接）；Windows 的 Git Bash 上 `pwd -W`（`C:/a/b` 这种，不是 `/c/a/b`）。
pub fn shell_cwd_probe() -> &'static str {
    if cfg!(windows) {
        "pwd -W"
    } else {
        "pwd -P"
    }
}

// ───────────────────────────── 落盘和改名 ─────────────────────────────

/// 把目录项写到盘上（D2：新建文件、改名之后）。Unix：打开这个目录、sync。Windows：什么都不做，返回 `Ok(())`（SQLite 在
/// Windows 上也不做）；已知限制：刚建的文件断电时可能丢目录项，已有文件里的数据和 Unix 一样可靠。
pub async fn sync_dir(path: &Path) -> io::Result<()> {
    if cfg!(windows) {
        return Ok(());
    }
    tokio::fs::File::open(path).await?.sync_all().await
}

/// 改名后重试前等的时长（毫秒）：最多再试 5 次。
const RENAME_RETRY_DELAYS_MS: [u64; 5] = [10, 20, 40, 80, 160];

/// Windows 的原始错误码：拒绝访问。
const ERROR_ACCESS_DENIED: i32 = 5;

/// Windows 的原始错误码：共享冲突（别的进程开着这个文件）。
const ERROR_SHARING_VIOLATION: i32 = 32;

/// Windows 的原始错误码：锁冲突。
const ERROR_LOCK_VIOLATION: i32 = 33;

/// 改名，目标已经在就替换掉它（D12：临时文件写完再改名）。Windows 上改名失败而错误像“别的进程（多半是杀毒软件）正开着
/// 这个文件”（`windows_rename_should_retry`），就隔 10、20、40、80、160 毫秒再试，最多再试 5 次，还不行返回最后一次的
/// 错误。等待用 tokio 的时间，暂停时钟的测试能直接快进。Unix 上不重试。
///
/// 要在开了计时器的 tokio 运行时里调（`enable_time` 或 `enable_all`）：没开的话，Windows 上一要重试就 panic。目标是目录
/// 或只读文件时 Windows 报的也是拒绝访问（5），会白等这 310 毫秒再返回那个错误。
pub async fn rename_replace(from: &Path, to: &Path) -> io::Result<()> {
    let mut delays = RENAME_RETRY_DELAYS_MS.iter();
    loop {
        let error = match tokio::fs::rename(from, to).await {
            Ok(()) => return Ok(()),
            Err(error) => error,
        };
        let retry =
            cfg!(windows) && windows_rename_should_retry(error.raw_os_error(), error.kind());
        match delays.next() {
            Some(&delay_ms) if retry => tokio::time::sleep(Duration::from_millis(delay_ms)).await,
            _ => return Err(error),
        }
    }
}

/// Windows 上改名失败该不该重试（纯函数，每个系统都编译）：按原始错误码认，5（拒绝访问）、32（共享冲突）、33（锁冲突）
/// 重试，别的不重试；32、33 在标准库里没有对应的 `ErrorKind`，所以只能看错误码。没有原始错误码时，`kind` 是
/// `PermissionDenied` 才重试。
pub fn windows_rename_should_retry(code: Option<i32>, kind: io::ErrorKind) -> bool {
    match code {
        Some(code) => matches!(
            code,
            ERROR_ACCESS_DENIED | ERROR_SHARING_VIOLATION | ERROR_LOCK_VIOLATION
        ),
        None => kind == io::ErrorKind::PermissionDenied,
    }
}

// ───────────────────────────── 子进程的环境变量 ─────────────────────────────

/// Unix 上传给子进程的环境变量（G11、STD2），名字分大小写；结尾是 `*` 的是前缀。代理变量两种写法都在：不传的话，agent
/// 跑的命令（git、npm、pip、curl 这些）在代理后面都连不上网；代价是代理地址里带的账号密码，模型跑的命令也读得到（G11）。
pub const UNIX_ENV: &[&str] = &[
    "PATH",
    "HOME",
    "LANG",
    "LC_*",
    "TERM",
    "TMPDIR",
    "USER",
    "SHELL",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
];

/// Windows 上传给子进程的环境变量（G11、STD2），名字不分大小写；结尾是 `*` 的是前缀。少了 `SystemRoot`，Windows 上很多
/// 程序连网络都初始化不了。代理变量的理由和代价同 `UNIX_ENV`；不分大小写，所以只列一种写法。
pub const WINDOWS_ENV: &[&str] = &[
    "PATH",
    "PATHEXT",
    "SystemRoot",
    "SystemDrive",
    "windir",
    "ComSpec",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "APPDATA",
    "LOCALAPPDATA",
    "ProgramData",
    "ProgramFiles",
    "ProgramFiles(x86)",
    "ProgramW6432",
    "CommonProgramFiles",
    "CommonProgramFiles(x86)",
    "CommonProgramW6432",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "OS",
    "USERNAME",
    "USERDOMAIN",
    "COMPUTERNAME",
    "HOME",
    "LANG",
    "LC_*",
    "TERM",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
];

/// 这个环境变量能不能传给子进程（G11）：当前系统的清单（Unix `UNIX_ENV` 分大小写；Windows `WINDOWS_ENV` 不分），
/// 加上 `extra`（可信配置里 `[env.local] pass_env` 列的，按名字整个比）。
pub fn env_allowed(name: &str, extra: &[String]) -> bool {
    if cfg!(windows) {
        env_allowed_in(name, extra, WINDOWS_ENV, true)
    } else {
        env_allowed_in(name, extra, UNIX_ENV, false)
    }
}

/// `env_allowed` 的纯函数部分（每个系统都编译）：`list` 里的条目结尾是 `*` 的按前缀比，别的整个比；`extra` 一律整个比
/// （结尾的 `*` 也只是字符）。`ignore_case` 时按 ASCII 不分大小写比。
pub fn env_allowed_in(name: &str, extra: &[String], list: &[&str], ignore_case: bool) -> bool {
    let same = |a: &str, b: &str| {
        if ignore_case {
            a.eq_ignore_ascii_case(b)
        } else {
            a == b
        }
    };
    let listed = list.iter().any(|entry| match entry.strip_suffix('*') {
        Some(prefix) => name
            .get(..prefix.len())
            .is_some_and(|head| same(head, prefix)),
        None => same(name, entry),
    });
    listed || extra.iter().any(|entry| same(name, entry.as_str()))
}
```

## 1 jsonl 日志 {#jsonl}

结论：一个会话一个日志文件，一批事件一行，一次 `write_all` 加一次 `sync_data`。读的时候认坏行（报 `Corrupt`）和半行（不算数）；拿写锁时把半行截掉。本进程没拿着这个会话的写锁就 `append`，返回 `Locked{id}`，什么都不写。

<!-- include: crates/agent-std/src/store/jsonl.rs -->
````rust
//! jsonl 存储（STD3、D1、D2、G12）：一批一行；内容块按会话放；不支持擦除。
//!
//! ```text
//! <会话目录>/<session_id>.jsonl            一次追加写一行：{"v":1,"first":<seq>,"events":[<这一批的事件>]}
//! <会话目录>/<session_id>.lock             写锁用的锁文件，不删
//! <会话目录>/<session_id>.blobs/<sha256>   内容块，按会话放，不跨会话共用
//! ```

use std::collections::HashMap;
use std::ops::Range;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use serde::{Deserialize, Serialize};

use agent_runtime::{
    BlobMeta, BlobRead, BlobRef, Event, Seq, SessionId, SessionMeta, Store, StoreError, WriterLock,
};

use super::jsonl_blobs::BlobUsage;

/// jsonl 文件的一行（STD3、N12）：一批事件，所以一批要么都在要么都不在。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct JsonlLine {
    /// 日志版本（S1）。
    pub v: u16,
    /// 这一批第一条的 seq。
    pub first: Seq,
    /// 这一批的事件。
    pub events: Vec<Event>,
}

/// jsonl Store（STD3）：日志用读 + 追加方式打开。写锁是日志旁边另放的锁文件 `<会话目录>/<会话编号>.lock`：用读写方式打开，
/// `File::try_lock` 上锁，用完不删（D2）。不锁日志本身，因为 Windows 的文件锁是强制的，锁住日志别的句柄就都读不了它，
/// 而且 Windows 上只用追加方式打开的文件锁不了。
///
/// 七个方法各一行，转调 `jsonl_log`（建、追加、读、列）、`jsonl_lock`（上锁）、`jsonl_blobs`（内容块）；文件名、行的编码、
/// 扫描日志在 `jsonl_line`。
pub struct JsonlStore {
    /// 会话目录。
    pub(crate) dir: PathBuf,
    /// 单个内容块的上限（字节）。
    pub(crate) blob_max_bytes: u64,
    /// 每个会话内容块总量的上限（字节）。
    pub(crate) blob_session_max_bytes: u64,
    /// 本进程拿着写锁的会话 → 日志里最后一条的 seq；锁守卫丢掉时去掉。
    pub(crate) tails: Arc<Mutex<HashMap<String, Seq>>>,
    /// 每个会话内容块的状态：会话编号 → 一把异步锁守着的已用量（spec `08-std-store-env.md#blobs` 第 5、6 步）。
    pub(crate) blob_usage: Arc<Mutex<HashMap<String, Arc<BlobUsage>>>>,
}

impl JsonlStore {
    /// 新建：`dir` 是会话目录。内容块的两个上限由 Store 把关（D1、SEC12），参数顺序和 `[limits]` 里两个键一样（同
    /// `MemStore::with_blob_limits`）：`blob_max_bytes` 是单个内容块的上限，超了 `put_blob` 报 `BlobTooLarge`；
    /// `blob_session_max_bytes` 是每个会话内容块总量的上限，超了报 `BlobQuota`。
    pub fn new(dir: PathBuf, blob_max_bytes: u64, blob_session_max_bytes: u64) -> JsonlStore {
        JsonlStore {
            dir,
            blob_max_bytes,
            blob_session_max_bytes,
            tails: Arc::new(Mutex::new(HashMap::new())),
            blob_usage: Arc::new(Mutex::new(HashMap::new())),
        }
    }
}

#[async_trait]
impl Store for JsonlStore {
    /// 新建会话文件，新建后 fsync 目录（D2）；编号查 G12。
    async fn create(&self, id: &SessionId) -> Result<(), StoreError> {
        super::jsonl_log::create(self, id).await
    }

    /// 上锁；拿到锁先扫一遍：最后一行残缺就截掉，中间有坏行报 `Corrupt`（STD3、D2）。
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError> {
        super::jsonl_lock::lock(self, id).await
    }

    /// 核对期望序号，一批拼成一行、一次 `write_all`、一次 `sync_data`（R13、D2）。本进程没拿着这个会话的写锁时返回
    /// `Locked{id}`，什么都不写。
    async fn append(
        &self,
        id: &SessionId,
        expected: Seq,
        batch: &[Event],
    ) -> Result<(), StoreError> {
        super::jsonl_log::append(self, id, expected, batch).await
    }

    /// 读 `seq >= from` 的事件（S6 版本闸）。
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError> {
        super::jsonl_log::read(self, id, from).await
    }

    /// 列出会话目录里的全部会话（4.1 `list`、STD3）。
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError> {
        super::jsonl_log::list(self).await
    }

    /// 临时文件 → fsync → 改名 → fsync 目录（D1）；超了单块上限报 `BlobTooLarge`、超了总量上限报 `BlobQuota`，什么都不存，
    /// 查的顺序见 `Store::put_blob`（SEC12）。
    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError> {
        super::jsonl_blobs::put(self, id, bytes, meta).await
    }

    /// 读的时候核对 sha256；缺了或对不上读成 `Gone(NotKept)`（D1、G12）。
    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        super::jsonl_blobs::get(self, id, r, range).await
    }
}
````

### 1.1 目录布局 {#jsonl-layout}

会话目录是 `JsonlStore::new` 的 `dir`（命令行登记 Store 时给的会话目录，`06-registry-config.md#register`）。一个会话 `<id>` 有三样东西：

| 路径 | 是什么 | 谁建 | 删不删 |
|---|---|---|---|
| `<dir>/<id>.jsonl` | 日志，一批一行 | `create` | 不删 |
| `<dir>/<id>.lock` | 写锁用的锁文件，内容永远是空的 | 第一次 `lock` | 不删 |
| `<dir>/<id>.blobs/<hash>` | 内容块，`<hash>` 是内容的 sha256（64 位小写十六进制） | 第一次 `put_blob` 建目录 | 不删（没有擦除，`docs/02-architecture.md` 第 3.11 节） |
| `<dir>/<id>.blobs/.tmp-<hash>-<进程号>-<序号>` | 写内容块时的临时文件，改名后就没了 | `put_blob` | 改名失败时删；进程死在中途会留下，没有自动清理 |

- 会话目录不存在时 `create` 用 `os::create_private_dir(dir)` 建（Unix 上新建的每一层是 0700）。别的方法不建目录。
- 文件名只认 `<id>.jsonl`：`list` 只看以 `.jsonl` 结尾、去掉后缀以后 `agent_runtime::is_session_id` 为真的文件，别的文件不管。

### 1.2 会话编号和 hash 的检查 {#jsonl-ids}

1. 每个带编号的方法第一步调 `agent_runtime::is_session_id(&id.0)`：为假 → `BadSessionId{id: id.0}`，不碰任何文件。规则（`[a-z0-9][a-z0-9_-]{0,63}`，不是 Windows 保留设备名）只在那个函数里，本包不另写。
2. 第二步查会话在不在：`<dir>/<id>.jsonl` 不存在 → `NotFound{id}`（`create` 反过来：已存在 → `Exists{id}`）。
3. 内容块的 hash 用 `agent_runtime::is_blob_hash`（和 `is_session_id` 一样由 `agent-runtime` 导出，本包不另写一份）：恰好 64 个字符，每个是 `0-9` 或 `a-f`。

### 1.3 行格式 {#jsonl-line}

一行 = `serde_json::to_vec(&JsonlLine{v: LOG_VERSION, first, events})` 再接一个 `\n`。`LOG_VERSION` 用 `agent_runtime::LOG_VERSION`（运行时从内核重新导出的那一个；`agent-std` 不直接依赖内核，不另写一个常量）。`first` 是这一批第一条的 seq。键的先后由 `JsonlLine` 的字段顺序定（`v`、`first`、`events`），事件按 `Event` 自己的序列化。

例子（一批两条，`seq` 1、2）：

```text
{"v":1,"first":1,"events":[{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}},{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}]}
```

`jsonl_line.rs` 是公开模块（`agent_std::store::jsonl_line`），六个公开函数和一个类型（签名见 {#jsonl-stubs}）：

| 函数 | 做什么 |
|---|---|
| `log_file(dir, id)` | `dir.join(format!("{}.jsonl", id.0))` |
| `lock_file(dir, id)` | `dir.join(format!("{}.lock", id.0))` |
| `blob_dir(dir, id)` | `dir.join(format!("{}.blobs", id.0))` |
| `encode_line(first, events)` | 上面那一行的字节，含结尾的 `\n` |
| `scan(bytes)` | 扫描整个日志，见 {#jsonl-scan} |
| `sha256_hex(bytes)` | `sha2::Sha256` 的结果写成 64 位小写十六进制 |

### 1.4 扫描：坏行和半行 {#jsonl-scan}

`scan(bytes: &[u8]) -> Result<LogScan, String>`，纯函数，不碰文件。`LogScan{events, last_seq, valid_len}`：全部事件（按文件里的顺序）、最后一条的 seq（没有事件是 0）、完整的行一共占多少字节。

1. 找最后一个 `\n`。它后面还有字节 → 那是半行（断电或进程被杀时留下的不完整结尾）：不解析、不算数，`valid_len` = 最后一个 `\n` 的下标加 1（一个 `\n` 都没有时是 0）。没有半行时 `valid_len` = `bytes.len()`。
2. 把 `valid_len` 以内的字节按 `\n` 切成行，从 1 数行号 `n`。`want` 从 1 开始。每一行依次查，第一处不过就返回 `Err(<下表的原文>)`：

| 情况 | `Err` 的原文 |
|---|---|
| 这一行是空的 | `line <n> is empty` |
| `serde_json::from_slice::<JsonlLine>` 失败 | `line <n> is not a valid log line: <serde_json 错误的 to_string()>` |
| `events` 是空的 | `line <n> has no events` |
| `first != want` | `line <n>: expected first = <want>, found <first>` |
| 第 `i` 个事件（从 0 数）的 `seq != first + i` | `line <n>: event <i> has seq <seq>, expected <first + i>` |

3. 每行过了以后 `want` = 这一行最后一条的 seq 加 1，事件接到 `events` 后面。
4. 不查 `v`（版本闸在 `read` 第 4 步，{#jsonl-log}）。
5. 例子（`L1`、`L2` 是两条合格的行，各带 seq 1 和 seq 2，`L1` 有 100 字节）：

| 输入 | 结果 |
|---|---|
| 空 | `Ok{events: [], last_seq: 0, valid_len: 0}` |
| `L1\n` | `Ok{events: [seq 1], last_seq: 1, valid_len: 101}` |
| `L1\nL2\n` | `Ok{events: [seq 1, seq 2], last_seq: 2, valid_len: 202}` |
| `L1\n{"v":1,"fi`（半行） | `Ok{events: [seq 1], last_seq: 1, valid_len: 101}` |
| `{"v":1`（只有半行） | `Ok{events: [], last_seq: 0, valid_len: 0}` |
| `L1\n\nL2\n` | `Err("line 2 is empty")` |
| `L1\nxyz\nL2\n` | `Err("line 2 is not a valid log line: ` 开头 |
| `L2\n`（第一行从 2 开始） | `Err("line 1: expected first = 1, found 2")` |
| `{"v":1,"first":1,"events":[]}\n` | `Err("line 1 has no events")` |
| 一行 `first` 是 1、事件 seq 是 1 和 3 | `Err("line 1: event 1 has seq 3, expected 2")` |

Store 把 `Err(s)` 换成 `Corrupt{message: "session <id>: <s>"}`。

### 1.5 建、追加、读、列 {#jsonl-log}

`jsonl_log.rs` 的四个包内函数（签名见 {#jsonl-stubs}）。IO 出错一律 `Io{message: "<那个文件的 os::display_path>: <io::Error 的 to_string()>"}`，下面不再逐条写。

`create(store, id)`
1. {#jsonl-ids} 第 1 条。
2. `os::create_private_dir(&store.dir)`。
3. 用 `tokio::fs::OpenOptions::new().write(true).create_new(true)` 建 `<id>.jsonl`。已存在（`ErrorKind::AlreadyExists`）→ `Exists{id}`。
4. `os::sync_dir(&store.dir)`（新建文件之后同步目录，D2；Windows 上什么都不做）。

截半行只在 `lock` 里做（{#lock}）。

`append(store, id, expected, batch)`
1. {#jsonl-ids} 第 1、2 条。
2. 取 `tail`：`store.tails` 里有这个会话（本进程拿着它的写锁，{#lock}）就用它；没有 → `Locked{id}`，什么都不写，也不读、不截日志。理由：本进程没拿锁时，别的进程可能正拿着锁写，这时把结尾当半行截掉会截坏它正在写的那一行。`traits.rs` 里 `Store::append` 的文档仍写“没拿着锁就调，行为不保证”：返回 `Locked` 是本实现的做法，`MemStore` 照旧不查锁。
3. 核对，照 `traits.rs` 里 `Store::append` 的文档：
   - `expected != tail` → `Conflict{expected, actual: tail}`。
   - `batch` 第 `i` 个的 `seq` 不等于 `expected + 1 + i`（加法溢出也算）→ `Conflict{expected, actual: tail}`。
   - `batch` 是空的 → `Ok(())`，什么都不写。
4. `line = encode_line(batch[0].seq, batch)`。再用读日志时同一个解析器、同一个类型试读一遍：`serde_json::from_slice::<JsonlLine>(&line)` 失败 → 不写文件，返回 `Io{message: "the line is nested too deeply to store"}`（和 `scan` 同一个上限：存不进去的行读不回来，不进日志）。
5. 用 `OpenOptions::new().read(true).append(true)` 打开日志（读 + 追加，D2），记下 `before = metadata().len()`。
6. `write_all(&line)`，再 `flush()`，再 `sync_data()`。`write_all` 返回 `Ok` 只说明数据交给了后台线程，`flush` 才会把后台写的错误报出来。整批一次写完，所以一批要么都在、要么都不在（N12）。
7. 第 6 步出错：先从 `tails` 里去掉这个会话（之后同一把锁上的 `append` 都是 `Locked{id}`；运行时在 `append` 失败后本来就停下这个会话）；再试着恢复原样（`OpenOptions::new().write(true)` 打开、`set_len(before)`、`sync_data()`，这一步的错误不管）；返回 `Io`。没恢复成功的半行由下一次 `lock` 截掉（{#lock} 第 4 步）。
8. 成功：把 `tails` 里这个会话改成 `batch` 最后一条的 seq。
9. 事件原样存，不查 `v`。

`read(store, id, from)`
1. {#jsonl-ids} 第 1 条；`tokio::fs::read` 整个日志，不存在 → `NotFound{id}`。
2. `scan`；`Err(s)` → `Corrupt{message: "session <id>: <s>"}`。半行不算数，也不截（读的人不拿锁）。
3. 第一条事件是 `SessionStarted` 时核对会话 ID：`session` 和文件名里的编号不一致 → `Corrupt{message: "session <id>: first event is for session <事件里的编号>"}`；第一条不是 `SessionStarted` 不核对。核对在按 `from` 过滤之前做。
4. 留下 `seq >= from` 的事件（`from` 是 0 或 1 都是从头）。
5. 版本闸（S6）：留下的事件按顺序，第一条 `v > agent_runtime::LOG_VERSION` 的 → `UnsupportedLogVersion{v}`。
6. 返回。

`list(store)`
1. `tokio::fs::read_dir(&store.dir)`；目录不存在 → `Ok(空列表)`。
2. 每一项：名字不是合法 UTF-8、不以 `.jsonl` 结尾、去掉后缀后 `is_session_id` 为假的，跳过。
3. 打开日志只读到第一个换行（最多 1048576 字节，超了 → `Corrupt{message: "session <id>: first line is longer than 1048576 bytes"}`），用 `scan` 对第一行的规则解析这一行：文件是空的、或者第一行还没写完（没有换行）→ 跳过不列；第一行不合法 → `Corrupt{message: "session <id>: <s>"}`；第一条是 `SessionStarted` 时核对会话 ID，和文件名不一致 → `Corrupt{message: "session <id>: first event is for session <事件里的编号>"}`；后面的行坏了 `list` 不再发现，照常列出，由 `read` 报。
4. 第一条用 `SessionMeta::from_first_event`；`None` → `Corrupt{message: "session <id>: first event is not SessionStarted"}`（和 `MemStore` 同一句）。
5. 按 `(started_at_ms, id)` 升序返回。

### 1.6 四个文件的桩 {#jsonl-stubs}

`jsonl.rs`（冻结，原文在 {#jsonl} 开头）：`JsonlStore` 有五个 `pub(crate)` 字段 `dir: PathBuf`、`blob_max_bytes: u64`、`blob_session_max_bytes: u64`、`tails: Arc<Mutex<HashMap<String, Seq>>>`（本进程拿着写锁的会话 → 日志里最后一条的 seq，锁守卫丢掉时去掉，{#lock}）、`blob_usage: Arc<Mutex<HashMap<String, Arc<jsonl_blobs::BlobUsage>>>>`（每个会话一个 `BlobUsage`，里面一把异步锁守着已用量 `Option<u64>`，{#blobs} 第 5、6 步）；`new` 只是赋值（`tails`、`blob_usage` 都是空表）；`impl Store` 的七个方法各一行转调：`create` → `jsonl_log::create(self, id)`，`lock` → `jsonl_lock::lock(self, id)`，`append` → `jsonl_log::append(self, id, expected, batch)`，`read` → `jsonl_log::read(self, id, from)`，`list` → `jsonl_log::list(self)`，`put_blob` → `jsonl_blobs::put(self, id, bytes, meta)`，`get_blob` → `jsonl_blobs::get(self, id, r, range)`，都是 `.await` 后原样返回。

`jsonl_line.rs`（`pub mod`，函数体 `todo!()`）：

<!-- include: crates/agent-std/src/store/jsonl_line.rs -->
```rust
//! jsonl 日志的文件名、行的编码、扫描（STD3、D2、N12）：纯函数，不碰文件。
//!
//! 内容块 hash 的格式检查用 `agent_runtime::is_blob_hash`，本包不另写一份。

use std::path::{Path, PathBuf};

use agent_runtime::{Event, Seq, SessionId};

/// 扫描整个日志的结果（spec `08-std-store-env.md#jsonl-scan`）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LogScan {
    /// 全部事件，按文件里的顺序。
    pub events: Vec<Event>,
    /// 最后一条的 seq；没有事件是 0。
    pub last_seq: Seq,
    /// 完整的行一共占多少字节（结尾的半行不算）。
    pub valid_len: u64,
}

/// 会话的日志文件：`dir.join(format!("{}.jsonl", id.0))`。
pub fn log_file(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 会话的锁文件：`dir.join(format!("{}.lock", id.0))`。
pub fn lock_file(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 会话的内容块目录：`dir.join(format!("{}.blobs", id.0))`。
pub fn blob_dir(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 一批事件编码成的一行：`serde_json::to_vec(&JsonlLine{v: LOG_VERSION, first, events})` 再接一个 `\n`；`first` 是这一批
/// 第一条的 seq。`LOG_VERSION` 是 `agent_runtime::LOG_VERSION`（运行时从内核重新导出的那一个；本包不直接依赖内核，不另写
/// 一个常量）。
pub fn encode_line(first: Seq, events: &[Event]) -> Vec<u8> {
    let _ = (first, events);
    todo!()
}

/// 扫描整个日志（spec `08-std-store-env.md#jsonl-scan`）：结尾的半行不解析、不算数；完整的行里第一处不合格（空行、解析失败、
/// 没有事件、`first` 或事件的 seq 不连续）返回 `Err(原文)`，原文见 spec。不查 `v`。
pub fn scan(bytes: &[u8]) -> Result<LogScan, String> {
    let _ = bytes;
    todo!()
}

/// `sha2::Sha256` 的结果写成 64 位小写十六进制（D1）。
pub fn sha256_hex(bytes: &[u8]) -> String {
    let _ = bytes;
    todo!()
}
```

`jsonl_log.rs`（`mod`，四个函数 `create`、`append`、`read`、`list`，函数体 `todo!()`）：

<!-- include: crates/agent-std/src/store/jsonl_log.rs -->
```rust
//! jsonl 日志的建、追加、读、列（STD3、D2、R13、S6）。步骤和错误原文见 spec `08-std-store-env.md#jsonl-log`。

use agent_runtime::{Event, Seq, SessionId, SessionMeta, StoreError};

use super::jsonl::JsonlStore;

/// 建会话的日志文件（4.1 `create`、D2）：编号查 G12；会话目录不存在就建；文件已存在是 `Exists{id}`；新建后同步目录。
pub(crate) async fn create(store: &JsonlStore, id: &SessionId) -> Result<(), StoreError> {
    let _ = (store, id);
    todo!()
}

/// 追加一批（4.1 `append`、R13、D2）：一批拼成一行、一次 `write_all`、一次 `sync_data`，要么都在要么都不在。
///
/// 本进程没拿着这个会话的写锁（`store.tails` 里没有它）时返回 `Locked{id}`，什么都不写；`expected` 和 `tails` 里记的最后
/// 一条对不上、或 `batch` 的 seq 不连续是 `Conflict`。不截半行：截半行只在 `lock` 里做（`jsonl_lock.rs`）。
pub(crate) async fn append(
    store: &JsonlStore,
    id: &SessionId,
    expected: Seq,
    batch: &[Event],
) -> Result<(), StoreError> {
    let _ = (store, id, expected, batch);
    todo!()
}

/// 读 `seq >= from` 的事件（4.1 `read`、S6 版本闸）：不拿锁，结尾的半行不算数也不截；坏行是 `Corrupt`。
pub(crate) async fn read(
    store: &JsonlStore,
    id: &SessionId,
    from: Seq,
) -> Result<Vec<Event>, StoreError> {
    let _ = (store, id, from);
    todo!()
}

/// 列出会话目录里的全部会话（4.1 `list`）：按 `(started_at_ms, id)` 升序；没有事件的不列；目录不存在是空列表。
pub(crate) async fn list(store: &JsonlStore) -> Result<Vec<SessionMeta>, StoreError> {
    let _ = store;
    todo!()
}
```

`jsonl_lock.rs`（`mod`，只有 `lock` 一个桩，函数体 `todo!()`；私有函数 `recover` 和锁守卫 `LockGuard` 骨架里没有，由写锁那张卡 P1-S43 自己写，步骤见 {#lock}）：

<!-- include: crates/agent-std/src/store/jsonl_lock.rs -->
```rust
//! jsonl 存储的写锁（RT11、D2）：锁在日志旁边的锁文件 `<会话目录>/<会话编号>.lock` 上。步骤见 spec
//! `08-std-store-env.md#lock`。

use agent_runtime::{SessionId, StoreError, WriterLock};

use super::jsonl::JsonlStore;

/// 上锁（4.1 `lock`、RT11）：读写方式打开锁文件、`File::try_lock`，别人拿着是 `Locked{id}`；拿到锁后截掉日志结尾的半行
/// （本文件的私有函数 `recover`，由这张卡写），把最后一条的 seq 记进 `store.tails`。返回的守卫丢掉时从 `tails` 去掉这个会话、放锁；锁文件不删。
pub(crate) async fn lock(store: &JsonlStore, id: &SessionId) -> Result<WriterLock, StoreError> {
    let _ = (store, id);
    todo!()
}
```

`jsonl_blobs.rs`（`mod`，函数体 `todo!()`）：

<!-- include: crates/agent-std/src/store/jsonl_blobs.rs -->
```rust
//! jsonl 存储的内容块（D1、SEC12、G12）：按会话放在 `<会话目录>/<会话编号>.blobs/<sha256>`。步骤见 spec
//! `08-std-store-env.md#blobs`。

use std::ops::Range;

use agent_runtime::{BlobMeta, BlobRead, BlobRef, SessionId, StoreError};

use super::jsonl::JsonlStore;

/// 存一块内容（4.1 `put_blob`、D1）：临时文件 → 落盘 → 改名 → 同步目录；超了单块上限是 `BlobTooLarge`、超了总量上限是
/// `BlobQuota`，什么都不存；查的顺序见 `Store::put_blob`（SEC12）。
pub(crate) async fn put(
    store: &JsonlStore,
    id: &SessionId,
    bytes: &[u8],
    meta: BlobMeta,
) -> Result<BlobRef, StoreError> {
    let _ = (store, id, bytes, meta);
    todo!()
}

/// 读一块内容（4.1 `get_blob`、D1、G12）：读的时候核对 sha256，缺了或对不上读成 `Gone(NotKept)`；hash 格式不对是
/// `BadBlobHash{hash}`。
pub(crate) async fn get(
    store: &JsonlStore,
    id: &SessionId,
    r: &BlobRef,
    range: Option<Range<u64>>,
) -> Result<BlobRead, StoreError> {
    let _ = (store, id, r, range);
    todo!()
}
```

## 2 写锁 {#lock}

结论：锁在日志旁边的锁文件 `<dir>/<id>.lock` 上，用标准库的 `File::try_lock`；拿不到是 `Locked{id}`。拿到锁时截掉日志结尾的半行（本文件的私有函数 `recover`）。进程死了操作系统自动放锁，锁文件留着不删。

`jsonl_lock::lock(store, id)`：
1. {#jsonl-ids} 第 1、2 条（日志不存在 → `NotFound{id}`）。
2. 用 `std::fs::OpenOptions::new().read(true).write(true).create(true)` 打开 `<dir>/<id>.lock`。必须是读写方式：Windows 上只用追加方式打开的文件上不了锁。出错 → `Io`。
3. `file.try_lock()`：
   - `Ok(())` → 拿到。
   - `Err(TryLockError::WouldBlock)` → `Locked{id}`（文件随即丢掉）。
   - `Err(TryLockError::Error(e))` → `Io{message: "<锁文件的 os::display_path>: <e>"}`。
4. `recover(store, id)`（本文件的私有函数，见下）：截掉半行，拿到最后一条的 seq。出错（`Corrupt`、`Io`）→ 丢掉文件（放锁），原样返回错误。
5. `store.tails` 里记下 `id → last_seq`。
6. 返回 `WriterLock::new(Box::new(LockGuard{file, tails: store.tails 的克隆, id}))`。`LockGuard` 的 `Drop`：从 `tails` 去掉这个会话；`let _ = self.file.unlock();`（显式解锁，出错不管）；`file` 随之关掉。显式解锁的理由：Windows 上只关文件、不解锁时，锁由系统稍后解开（`LockFileEx` 的文档：多久取决于当时的系统资源），同一个进程里紧接着重新 `open` 这个会话可能拿到一次不该有的 `Locked`。

`async fn recover(store: &JsonlStore, id: &SessionId) -> Result<Seq, StoreError>`（`jsonl_lock.rs` 里的私有函数，只在上面第 4 步、拿到锁之后调；别处不截半行）。IO 出错一律 `Io{message: "<日志文件的 os::display_path>: <io::Error 的 to_string()>"}`，和 {#jsonl-log} 一样：
1. `tokio::fs::read` 整个日志。
2. `scan`；`Err(s)` → `Corrupt{message: "session <id>: <s>"}`。
3. 文件长度大于 `valid_len`（有半行）→ 用 `OpenOptions::new().write(true)` 打开，`set_len(valid_len)`，`sync_data()`。
4. 返回 `last_seq`。

规矩：
- 不锁日志本身。理由：Windows 的文件锁是强制的，锁住日志以后别的句柄（列会话、读日志）连读都读不了。
- 锁是按打开的文件算的：同一个进程里两个 `JsonlStore`（或同一个 `JsonlStore` 的两次 `lock`）抢同一个会话，也只有一个拿到。`list`、`read` 不拿锁。
- `append` 只认 `tails`：本进程（这个 `JsonlStore`）没拿着这个会话的锁就是 `Locked{id}`（{#jsonl-log} 的 `append` 第 2 步）。截半行只在这里的第 4 步做。
- 进程退出（含被杀）时操作系统放锁，不会有残留；锁文件留着，下一次 `lock` 照常拿到。Windows 上被杀的进程来不及自己解锁，它的锁由系统稍后解开，不一定在进程结束的那一刻：别的进程紧跟着 `lock` 可能还拿到一次 `Locked`（命令行退出码 7），隔一会儿再试就行。测试里“杀掉进程之后再拿锁、再开会话”的地方都按这个写：拿到 `Locked` 每 100 毫秒再试一次，最多 50 次。
- `Locked{id}` 只是变体；给人看的英文原文和命令行退出码 7 归 `12-errors.md`、`11-cli.md`。
- 已知限制：网络文件系统上锁可能不起作用（`doctor` 的锁探测会报 `warn`）。

## 3 内容块 {#blobs}

结论：内容块按会话放在 `<dir>/<id>.blobs/<sha256>`。写入顺序是临时文件 → 落盘 → 改名 → 目录落盘，之后才由调用方落引用它的事件。读的时候核对 sha256，缺了或对不上是 `Gone(NotKept)`。

`jsonl_blobs::put(store, id, bytes, meta)`，查的顺序照 `traits.rs` 里 `Store::put_blob` 的文档，第一个不过的就是结果，什么都不存：
1. {#jsonl-ids} 第 1 条：`BadSessionId`。
2. {#jsonl-ids} 第 2 条：`NotFound`。
3. `bytes.len() > store.blob_max_bytes` → `BlobTooLarge{limit: blob_max_bytes}`。
4. `hash = sha256_hex(bytes)`，`target = blob_dir/<hash>`。
5. `target` 已经存在时，读出来核 sha256：对得上就返回引用，不写，不占量；对不上就照第 8 到 11 步覆盖，已用量减去旧文件的长度、加上新的长度。
6. 每个会话一把异步锁，从查额度到写完都拿着；已用量记在内存里，第一次用时扫一遍（`blob_dir` 不存在算 0），之后每写成一个就记下新的用量。开始写盘之前先把已用量清成“还没扫过”（中途 future 被丢掉时下一次会重新扫目录，不会少算），写完才记下新的用量。查额度：已用量（`target` 已经存在但对不上时先减去旧文件的长度）再加 `bytes.len()`，大于 `store.blob_session_max_bytes` → `BlobQuota{limit: blob_session_max_bytes}`。
7. `blob_dir` 不存在：`os::create_private_dir(blob_dir)`，再 `os::sync_dir(&store.dir)`。
8. 临时文件 `blob_dir/.tmp-<hash>-<std::process::id()>-<序号>`（序号是进程内递增的 `AtomicU64`）：`create_new` 打开、`write_all(bytes)`、`flush()`、`sync_all()`。
9. `os::rename_replace(临时文件, target)`（Windows 上被别的进程占着时按 10、20、40、80、160 毫秒重试）。
10. `os::sync_dir(blob_dir)`。
11. 第 8–10 步出错：删掉临时文件（错误不管），返回 `Io`。
12. 返回 `BlobRef{hash, len: bytes.len(), media_type: meta.media_type}`。

`jsonl_blobs::get(store, id, r, range)`，顺序和 `MemStore` 一样：
1. {#jsonl-ids} 第 1 条：`BadSessionId`。
2. `!is_blob_hash(&r.hash)` → `BadBlobHash{hash: r.hash}`。
3. {#jsonl-ids} 第 2 条：`NotFound`。
4. 读 `blob_dir/<r.hash>` 整个文件；不存在 → `Ok(Gone(NotKept))`；别的错 → `Io`。
5. `sha256_hex(内容) != r.hash` → `Ok(Gone(NotKept))`。
6. `range`：`None` 是整块；`Some(a..b)` 两端都截到长度以内，`a >= b` 读出空内容。
7. `Ok(Bytes(那一段))`。

`blob:<hash>` 引用：给模型看的文字里写成 `blob:` 加 64 位小写十六进制（运行时的写法见 `05-runtime-driver.md#model` 第 3 步）。read 工具去掉前缀后交给 `Blobs::get`，格式不对是 `BadBlobHash`；`Blobs::get` 只认本会话日志里引用过的内容块（`handles.rs`），没引用过、缺了、对不上都是 `Gone(NotKept)`。

## 4 路径解析 {#env-path}

结论：`LocalEnv::new` 先把根目录、只读根换成真实路径并查能不能用、找到 shell；`resolve` 按七步把路径换成真实路径再按路径段比根目录。符号链接可以走，只看真实路径落在哪。

<!-- include: crates/agent-std/src/env/local.rs -->
```rust
//! 本地执行环境 `local`（STD2）：根目录 + 起进程。
//!
//! 这里只有字段、`new`、`root`、`resolve`；`exec` 转调 `local_exec`，`read`、`write`、`metadata`、`read_dir` 转调
//! `local_files`。

use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use async_trait::async_trait;

use agent_runtime::{
    Access, CancelToken, DirEntry, Env, EnvError, ExecSpec, ExecStatus, FileMeta, OutputSink,
};

/// 本地 Env（STD2）：只读根见 G5；子进程环境变量用白名单（G11）；超时或取消整组杀（D5）；写文件是原子的，bash 记住当前目录（D12）；输出采集时封顶（G14）。
#[allow(
    dead_code,
    reason = "骨架：new、resolve、local_exec 补上之后读这些字段"
)]
pub struct LocalEnv {
    /// 会话根目录，真实路径。
    pub(crate) root: PathBuf,
    /// 只读根，真实路径（G5）。
    pub(crate) ro_roots: Vec<PathBuf>,
    /// `[env.local] pass_env`（G11）。
    pub(crate) pass_env: Vec<String>,
    /// shell 的绝对路径（`os::find_shell` 找到的）。
    pub(crate) shell: PathBuf,
    /// 采集输出时留头的字节数（G14）。
    pub(crate) capture_head_bytes: u64,
    /// 采集输出时留尾的字节数（G14）。
    pub(crate) capture_tail_bytes: u64,
    /// 记住的当前目录（D12），初值是根目录。
    pub(crate) cwd: Mutex<PathBuf>,
}

impl LocalEnv {
    /// 新建：`root` 是会话根目录，`ro_roots` 是只读根（G5），`pass_env` 是 `[env.local] pass_env`（G11），`shell` 是
    /// `[env.local] shell`（原样交给 `os::find_shell`），
    /// `capture_head_bytes`、`capture_tail_bytes` 是 `[limits]` 里采集输出时留头、留尾的字节数（G14、SEC12）。根目录不能用就报错，不降级（R14）。
    /// 找不到 shell 是 `EnvError::Unavailable`：配置了却找不到，说明用 `os::CONFIGURED_SHELL_NOT_FOUND`；没配置也找不到，
    /// 用 `os::no_shell_message()`。
    pub fn new(
        root: PathBuf,
        ro_roots: Vec<PathBuf>,
        pass_env: Vec<String>,
        shell: Option<String>,
        capture_head_bytes: u64,
        capture_tail_bytes: u64,
    ) -> Result<LocalEnv, EnvError> {
        let _ = (
            root,
            ro_roots,
            pass_env,
            shell,
            capture_head_bytes,
            capture_tail_bytes,
        );
        todo!()
    }
}

#[async_trait]
impl Env for LocalEnv {
    /// 会话根目录（4.1、3.3）。
    fn root(&self) -> &Path {
        todo!()
    }

    /// 规范化路径；出了根目录报错，只读根且 `access = Read` 除外（R14、G5）。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError> {
        let _ = (path, access);
        todo!()
    }

    /// 起子进程（STD2、G11、D5、D12、G14）。
    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        super::local_exec::exec(self, spec, out, cancel).await
    }

    /// 读文件，`range` 有值时只读这一段（4.1 `read`）。
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        super::local_files::read(path, range).await
    }

    /// 原子地写文件：缺的上级目录建好，临时文件 + 改名（D12）。
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
        super::local_files::write(path, bytes).await
    }

    /// 查文件信息，不跟符号链接（4.1 `metadata`、G14）。
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        super::local_files::metadata(path).await
    }

    /// 列目录，按名字排序（4.1 `read_dir`）。
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        super::local_files::read_dir(path).await
    }
}
```

### 4.1 建本地 Env {#env-new}

`LocalEnv::new(root, ro_roots, pass_env, shell, capture_head_bytes, capture_tail_bytes)`，按顺序，第一个不过的就是结果：

| 步 | 做什么 | 不过时的 `EnvError::Unavailable{message}` |
|---|---|---|
| 1 | `real = os::real_path(&root)` | `cannot use the session root <os::display_path(root)>: <io::Error 的 to_string()>` |
| 2 | `real` 是目录：`std::fs::metadata(&real)`，成功再看 `is_dir()` | 取元数据出错：`cannot use the session root <os::display_path(root)>: <io::Error 的 to_string()>`（和第 1 步同一句）；不是目录：`the session root is not a directory: <os::display_path(root)>` |
| 3 | `os::root_problem(&real)` | 它给的原文（Windows 上是 `os::ROOT_NOT_LOCAL`：`the session root must be on a local drive and need no \\?\ prefix (no network shares or very long paths)`） |
| 4 | 每个只读根：`real = os::real_path_or_new(r)`（不存在或是文件都照收，不查是不是目录）；`os::root_problem(&real)` | `os::real_path_or_new` 出错：`cannot use the read-only root <os::display_path(r)>: <io::Error 的 to_string()>`；`os::root_problem` 的原文 |
| 5 | `shell = os::find_shell(shell.as_deref())` | 配置了 `shell`：`os::CONFIGURED_SHELL_NOT_FOUND` 的原文 `the shell set in [env.local] shell was not found; use a program name that is on PATH or an absolute path`；没配置：`os::no_shell_message()`（Unix `no shell found; install bash, or set [env.local] shell in the config file`；Windows `no shell found; install Git for Windows (https://gitforwindows.org), or set [env.local] shell in the config file`） |

成功：字段存真实路径的根目录、真实路径的只读根、`pass_env`、shell 的绝对路径、两个采集上限、记住的当前目录（`cwd`）初值是根目录、`program_dir` 初值是 `None`。`root()` 返回真实路径的根目录。

`LocalEnv::with_program_dir(mut self, dir: Option<PathBuf>) -> LocalEnv` 只把 `program_dir` 存成 `dir`，不检查目录在不在：第一次用的人还没有全局目录，会话照样要能开。

`LocalEnv` 的八个 `pub(crate)` 字段：`root: PathBuf`、`ro_roots: Vec<PathBuf>`、`pass_env: Vec<String>`、`shell: PathBuf`、`capture_head_bytes: u64`、`capture_tail_bytes: u64`、`cwd: std::sync::Mutex<PathBuf>`、`program_dir: Option<PathBuf>`。`impl Env for LocalEnv` 写全七个方法（`Env` 没有默认实现，`04-runtime-contracts.md#env`）：`root`、`resolve` 由 P1-S44 写；`exec` 一行转调 `local_exec::exec(self, spec, out, cancel).await`，函数体归 P1-S46；`read`、`write`、`metadata`、`read_dir` 各一行转调 `local_files` 的同名函数（`local_files::read(path, range).await`、`local_files::write(path, bytes).await`、`local_files::metadata(path).await`、`local_files::read_dir(path).await`），四个函数体都归 P1-S45。转调的那几行骨架里已经写好。

### 4.2 resolve 的七步 {#env-resolve}

`resolve(path: &str, access)`，错误里的 `path` 一律是传进来的原文：

1. `text = os::expand_home(path, std::env::home_dir().as_deref()).unwrap_or_else(|| path.to_string())`：正好是 `~` 或以 `~/` 开头（Windows 上也认 `~\`）时把 `~` 换成主目录，别的写法、没有主目录或主目录不是 UTF-8 就用 `path` 原文。后面各步都用 `text`，包括 `path_problem`。
2. `p = os::user_path(text)`（Windows 上把 Git Bash 写法 `/c/x` 换成 `C:\x`；Unix 上原样）。
3. `os::path_problem(text)` 给了原文 `m` → `Io{message: "<path>: <m>"}`（Unix 上总是没有）。
4. `p` 是相对路径 → `full = self.root.join(p)`；绝对路径 → `full = p`。空串和 `.` 就是根目录。
5. `real = os::real_path_or_new(&full)`：还不存在的路径取最深的、已经存在的那一段的真实路径，后面各段原样接上。出错：`ErrorKind::NotFound`（例如悬空的符号链接）→ `NotFound{path}`；别的（例如不存在的那几段里有 `..`）→ `Io{message: "<path>: <io::Error 的 to_string()>"}`。
6. `os::real_path_problem(&real)` 给了原文 `m` → `Io{message: "<path>: <m>"}`（Unix 上总是没有）。
7. 按路径段比（`/work2` 不在 `/work` 下面；读只读根和根目录用 `os::path_starts_with`，两边的前缀写法可以不一样）：
   - `Write`：`os::path_starts_with` 成立，或者和只读根逐段比不分大小写（两段各自的 `to_string_lossy().to_uppercase()` 相等）成立，都算落在只读根下面（含只读根本身）→ `ReadOnly{path}`。
   - `Read`：和每个只读根逐段严格比（`os::path_starts_with`）；落在某个只读根下面（含只读根本身）→ `Ok(real)`。
   - 都没落在只读根下面：落在根目录下面（含根目录本身，按 `os::path_starts_with`）→ `Ok(real)`；都不是 → `OutsideRoot{path}`。
   只读根放在根目录里面时，只读根优先（写的时候不分大小写的比较也算对上）。

Windows 上第 3 步拒绝的原文（`os.rs` 的常量，逐字）：

| 常量 | 原文 | 例子 |
|---|---|---|
| `PATH_DOUBLE_SEPARATOR` | `device paths and network shares (paths that start with two slashes or backslashes) are not allowed` | `//server/share/x`、`\\?\C:\x` |
| `PATH_DRIVE_RELATIVE` | `a drive letter and colon must be followed by a slash or backslash, as in C:/dir (not C: or C:dir)` | `C:foo` |
| `PATH_ROOT_RELATIVE` | `the path starts with one slash or backslash but has no drive letter; write C:/dir or /c/dir` | `/tmp/x`、`\Windows` |
| `NAME_FORBIDDEN_CHAR` | `the name contains a character that Windows does not allow: < > : " \| ? * / \` | `src/a:b` |
| `NAME_CONTROL_CHAR` | `the name contains a control character` | 名字里有 `\u{1}` |
| `NAME_TRAILING_DOT_OR_SPACE` | `the name ends with a dot or a space` | `src/a.rs.` |
| `NAME_DEVICE` | `the name is a reserved Windows device name` | `src/con.txt` |

（`NAME_FORBIDDEN_CHAR` 的原文里那一竖是字符 `|`，表格里写成 `\|`。）

### 4.3 例子表 {#env-path-table}

测试的布局：`<T>` = `os::real_path(<std::env::temp_dir() 下新建的目录>)`；`<R>` = `<T>/root`。建好：`<R>/src/a.rs`、`<T>/root2/f.txt`、`<T>/ro/doc.md`、`<T>/outside.txt`。只在 Unix 上另建四个符号链接：`<R>/link_out → <T>/outside.txt`、`<R>/link_in → <R>/src`、`<R>/dangling → <T>/nope`（`<T>/nope` 不存在）、`<R>/ro_link → <T>/ro`。Env 是 `LocalEnv::new(<T>/root, vec![<T>/ro], vec![], None, 1048576, 1048576)`。期望里的路径用 `PathBuf::join` 拼（Windows 上分隔符是 `\`）。

| # | 输入 | access | 系统 | 结果 |
|---|---|---|---|---|
| 1 | `src/a.rs` | Read | 全部 | `Ok(<R>/src/a.rs)` |
| 2 | `src/a.rs` | Write | 全部 | `Ok(<R>/src/a.rs)` |
| 3 | `./src/../src/a.rs` | Read | 全部 | `Ok(<R>/src/a.rs)` |
| 4 | `src/new/b.rs`（`new` 和 `b.rs` 都还不存在） | Write | 全部 | `Ok(<R>/src/new/b.rs)` |
| 5 | 空串 | Read | 全部 | `Ok(<R>)` |
| 6 | `.` | Read | 全部 | `Ok(<R>)` |
| 7 | `<R>/src/a.rs`（绝对路径） | Read | 全部 | `Ok(<R>/src/a.rs)` |
| 8 | `..` | Read | 全部 | `OutsideRoot{path: ".."}` |
| 9 | `../outside.txt` | Read | 全部 | `OutsideRoot{path: "../outside.txt"}` |
| 10 | `src/../../outside.txt` | Read | 全部 | `OutsideRoot{path: "src/../../outside.txt"}` |
| 11 | `<T>/outside.txt`（绝对路径） | Read | 全部 | `OutsideRoot{path: <输入原文>}` |
| 12 | `<T>/root2/f.txt`（名字以 `root` 开头的兄弟目录） | Read | 全部 | `OutsideRoot{path: <输入原文>}` |
| 13 | `<T>/ro/doc.md` | Read | 全部 | `Ok(<T>/ro/doc.md)` |
| 14 | `<T>/ro/doc.md` | Write | 全部 | `ReadOnly{path: <输入原文>}` |
| 15 | `<T>/ro/new.md`（还不存在） | Write | 全部 | `ReadOnly{path: <输入原文>}` |
| 16 | `../ro/doc.md` | Read | 全部 | `Ok(<T>/ro/doc.md)` |
| 17 | `src/missing/../a.rs` | Read | Unix | `Io{message: "src/missing/../a.rs: the path goes up with .. from a directory that does not exist"}` |
| 18 | `src/missing/../a.rs` | Read | Windows | `Ok(<R>/src/a.rs)`（Windows 按字面消掉 `..`） |
| 19 | `link_out` | Read | Unix | `OutsideRoot{path: "link_out"}` |
| 20 | `link_in/a.rs` | Write | Unix | `Ok(<R>/src/a.rs)` |
| 21 | `dangling` | Write | Unix | `NotFound{path: "dangling"}` |
| 22 | `dangling/x.txt` | Write | Unix | `NotFound{path: "dangling/x.txt"}` |
| 23 | `ro_link/doc.md` | Read | Unix | `Ok(<T>/ro/doc.md)` |
| 24 | `ro_link/doc.md` | Write | Unix | `ReadOnly{path: "ro_link/doc.md"}` |
| 25 | `src/a.rs.` | Write | Unix | `Ok(<R>/src/a.rs.)`（Unix 上是普通名字） |
| 26 | `src/a.rs.` | Write | Windows | `Io{message: "src/a.rs.: the name ends with a dot or a space"}` |
| 27 | `src/con.txt` | Write | Windows | `Io{message: "src/con.txt: the name is a reserved Windows device name"}` |
| 28 | `src/a:b` | Write | Windows | `Io{message: "src/a:b: ` 加 `NAME_FORBIDDEN_CHAR` 的原文 `"}` |
| 29 | `C:foo` | Read | Windows | `Io{message: "C:foo: ` 加 `PATH_DRIVE_RELATIVE` 的原文 `"}` |
| 30 | `//server/share/x` | Read | Windows | `Io{message: "//server/share/x: ` 加 `PATH_DOUBLE_SEPARATOR` 的原文 `"}` |
| 31 | `/tmp/x` | Read | Windows | `Io{message: "/tmp/x: ` 加 `PATH_ROOT_RELATIVE` 的原文 `"}` |
| 32 | `<R>` 的 Git Bash 写法加 `/src/a.rs`（`/` + 小写盘符 + 其余部分，`\` 换成 `/`） | Read | Windows | `Ok(<R>/src/a.rs)` |
| 33 | `SRC/A.RS` | Read | Windows | `Ok(<R>/src/a.rs)`（真实路径取盘上的大小写） |
| 34 | `~/openagent-no-such-file.txt` | Write | 全部 | `OutsideRoot{path: "~/openagent-no-such-file.txt"}`（`~` 换成主目录，主目录在根目录外；根目录下没有名叫 `~` 的东西） |

“全部”的行放在 `tests/env_local_path.rs`；只在一个系统上成立的行放在 `tests/os_env_local_path.rs`，用 `#[cfg(unix)]`、`#[cfg(windows)]` 分开（X26 允许 `os_*.rs` 写 `cfg`）。

## 5 文件读写 {#env-files}

结论：`LocalEnv` 的 `read`、`write`、`metadata`、`read_dir` 各一行转调 `env/local_files.rs` 里的同名函数；四个函数都是 `pub(crate) async fn`，都归 P1-S45，步骤和错误换算都在本节。`Env` 没有默认实现（`04-runtime-contracts.md#env`），本地磁盘的读写只有这一份。`path` 是 `resolve` 过的真实路径，这里不再查根目录。`write` 先建缺的上级目录，再写临时文件、落盘、保住权限、改名、同步目录（D12）。

`Env::write` 的约定是“缺的上级目录要建好”，每个实现都一样（`04-runtime-contracts.md#env`）。`write` 工具靠它建目录（`Env` 没有单独建目录的方法）。

<!-- include: crates/agent-std/src/env/local_files.rs -->
```rust
//! 本地 Env 的四个文件方法（4.1、D12）：`LocalEnv` 的 `read`、`write`、`metadata`、`read_dir` 各一行转调这里。步骤和
//! 错误换算见 spec `08-std-store-env.md#env-files`。`path` 是 `Env::resolve` 解析过的规范路径（R14），这里不再查根目录。

use std::ops::Range;
use std::path::Path;

use agent_runtime::{DirEntry, EnvError, FileMeta};

/// 读文件，`range` 有值时只读这一段（字节偏移，左闭右开）；超出文件末尾的部分不读（4.1 `read`）。
pub(crate) async fn read(path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
    let _ = (path, range);
    todo!()
}

/// 原子地写文件（4.1 `write`、D12）：缺的上级目录建好（`Env::write` 的约定），再写临时文件、落盘、保住目标原有的权限、
/// 改名、同步目录；出错时删掉临时文件。`path` 是 `resolve` 过的真实路径。
pub(crate) async fn write(path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
    let _ = (path, bytes);
    todo!()
}

/// 查文件信息，不跟符号链接（4.1 `metadata`、G14）。
pub(crate) async fn metadata(path: &Path) -> Result<FileMeta, EnvError> {
    let _ = path;
    todo!()
}

/// 列目录，按名字排序（4.1 `read_dir`）。
pub(crate) async fn read_dir(path: &Path) -> Result<Vec<DirEntry>, EnvError> {
    let _ = path;
    todo!()
}
```

错误换算（四个函数共用）：`io::ErrorKind::NotFound` → `NotFound{path: <path.to_string_lossy()>}`；别的 → `Io{message: "<path.to_string_lossy()>: <io::Error 的 to_string()>"}`。`<path>` 在 `read` 第 2 步的固定文字里也是 `to_string_lossy()`。

`local_files::read(path, range)`
1. `tokio::fs::metadata(path)`（跟符号链接）。出错按上面的“错误换算”。
2. 不是普通文件（`is_file()` 为假）→ `Io{message: "not a regular file: <path>"}`。
3. `range` 是 `None` → 读整个文件。
4. `range` 是 `Some(a..b)`：`a >= b` 或 `a >= 文件长度` → 返回空。否则从偏移 `a` 读到 `min(b, 文件长度)`，返回这一段。

`local_files::write(path, bytes)`
1. `parent = path.parent()`；没有 → `Io{message: "<path>: the path has no parent directory"}`。
2. `tokio::fs::create_dir_all(parent)`（缺的上级目录建好，`Env::write` 的约定；照 pi 的 write；新建的目录用默认权限）。
3. 临时文件 `parent/.<文件名>.openagent-tmp-<std::process::id()>-<序号>`（序号是进程内递增的 `AtomicU64`）：`create_new` 打开、`write_all(bytes)`、`sync_all()`。
4. 目标已存在：把它的权限（`metadata(path).permissions()`）设到临时文件上，保住可执行位和只读位。
5. `os::rename_replace(临时文件, path)`。
6. `os::sync_dir(parent)`。
7. 第 3–6 步出错：删掉临时文件（错误不管），按错误换算返回。

`local_files::metadata(path)`
1. `tokio::fs::symlink_metadata(path)`（不跟符号链接）。
2. `kind`：是符号链接 → `Symlink`；是目录 → `Dir`；是普通文件 → `File`；别的 → `Other`。`len` = `metadata.len()`。
3. 出错按“错误换算”。

`local_files::read_dir(path)`
1. `tokio::fs::read_dir(path)`，逐项取。
2. `name` = `file_name()` 的 `to_string_lossy()`；`kind` 用这一项的 `file_type()`（不跟符号链接），换算同 `metadata` 第 2 步。
3. 按 `name` 的字节序升序排好返回。不含 `.`、`..`。
4. 出错按“错误换算”。

## 6 起进程 {#env-exec}

结论：`Shell` 命令用 `LocalEnv::new` 找到的 shell 的绝对路径加 `-c` 起，`Program` 先 `os::find_program`。子进程放进新的进程组（Unix）或作业对象（Windows），环境变量只给白名单。输出边读边交给 `out`（不丢，有背压），超时、取消之后不再等接收方，同时采集：留头 `capture_head_bytes`、留尾 `capture_tail_bytes`（默认各 1048576 字节），中间丢掉，记总字节数。领头的进程一退出命令就算结束，组里剩下的一并杀掉；超时、取消、任务被丢掉时也整组杀。

<!-- include: crates/agent-std/src/env/local_exec.rs -->
```rust
//! 本地 Env 的起进程（STD2、G11、D5、D12、G14）：找程序、环境变量白名单、边读边交输出并采集、超时、取消、记住当前目录。
//! 步骤见 spec `08-std-store-env.md#env-exec`。

use agent_runtime::{CancelToken, EnvError, ExecSpec, ExecStatus, OutputSink};

use super::local::LocalEnv;

/// 起一条命令并等它结束（4.1 `exec`）：`Shell` 命令用 `env.shell` 加 `-c` 起，`Program` 先 `os::find_program` 找到绝对
/// 路径；经 `os_spawn::spawn_tree` 起成一棵进程树，领头的进程一退出就整组杀掉；超时、取消也整组杀。
pub(crate) async fn exec(
    env: &LocalEnv,
    spec: ExecSpec,
    out: OutputSink,
    cancel: CancelToken,
) -> Result<ExecStatus, EnvError> {
    let _ = (env, spec, out, cancel);
    todo!()
}
```

`local_exec::exec(env, spec, out, cancel)`：

1. 工作目录：
   - `spec.cwd` 是 `Some(c)` → `env.resolve(&c, Access::Read)`，错误原样返回（`OutsideRoot` 等）。
   - `None` 且是 `ExecCommand::Program`、`env.program_dir` 是 `Some(dir)` → `dir` 原样用（不调用 `resolve`）。
   - 其余 `None` → 记住的当前目录（`env.cwd` 的克隆）。`ExecCommand::Shell` 不看 `program_dir`。
   - 这个目录不是已存在的目录 → `Spawn{message: "the working directory does not exist: <os::display_path(目录)>"}`。
2. 起什么：
   - `Shell{command}` → 程序是 `env.shell`，参数是 `["-c", <包好的命令>]`。起命令前先用 `OpenOptions::new().write(true).create_new(true)` 建探针文件：探针文件 = `std::env::temp_dir()` 下的 `openagent-cwd-<std::process::id()>-<序号>`（序号是进程内递增的 `AtomicU64`）；`AlreadyExists` 就换下一个序号再试，最多试 100 次；别的错误或试满 100 次都给 `None`，拿不到探针（这次不记目录），包好的命令就是 `command` 原文。拿到探针文件时，包好的命令是三段用 `\n` 连起来：
     1. `__oa_cwd_file='<探针文件>'`：写成 `os::display_path` 的文字，文字里的每个 `'` 换成 `'\''`。
     2. `trap '<os::shell_cwd_probe()> > "$__oa_cwd_file" 2>/dev/null' EXIT`（Unix 上是 `trap 'pwd -P > "$__oa_cwd_file" 2>/dev/null' EXIT`）。
     3. `command` 原文。
     
     理由：`EXIT` 的 trap 在命令自己 `exit` 时也跑，shell 的退出码不变；目录写进文件，不混进输出；先 `create_new` 建好，别人预先在临时目录放的符号链接就撞上 `AlreadyExists`，不会顺着链接覆盖用户文件。
   - `Program{program, args}` → `Path::new(&program)` 不止一段又不是绝对路径（`tools/npx`、`./run.sh`）时先接在 `env.program_dir` 后面（有值时），没有值才接在 `env.root` 后面；再 `os::find_program(<名字>, std::env::var_os("PATH").as_deref(), std::env::var_os("PATHEXT").as_deref())`；`None` → `Spawn{message: "program not found: <program>"}`。参数是 `args` 原样。
3. 环境变量：`std::env::vars_os()` 里名字是合法 UTF-8、且 `os::env_allowed(名字, <env.pass_env 加 spec.pass_env>)` 为真的，原样传；别的一律不传（先清空再设）。
4. `os_spawn::spawn_tree(程序, 参数, 目录, 环境变量)`；出错 → 先删掉探针文件（有的话，错误不管），再给 `Spawn{message: "<程序的 os::display_path>: <io::Error 的 to_string()>"}`。
5. 标准输入：`spec.stdin` 是 `None` → 立刻关掉子进程的 stdin（空输入）。是 `Some(rx)` → 另起一个任务，把收到的每段 `write_all` 加 `flush` 进 stdin；`rx` 关了（发送端都丢了）就关 stdin；写失败就停。
6. 同时做下面几件事（`tokio::select!` 循环，`biased`：取消和截止时间那两支排在前面），直到领头的进程结束或被杀（`spec.timeout_ms` 是 `Some(t)` 时，截止时间在起进程前算一次 `Instant::now() + t 毫秒`，收到输出不重置它）：
   - 读 stdout、stderr，每次最多 8192 字节。读到的一段交给 `out.output(Stdout 或 Stderr, 这段)`（满了就等），同时等取消和截止时间：交给接收方了、取消到了、截止时间到了，哪一边先到按哪一边；这段不论哪一边先到都进采集（等发送被打断时只是不再交给接收方）。
   - 等领头的进程（`ProcessTree::wait_leader`，只等它，不等整组）。
   - 截止时间或取消到了（不论是在等的哪一支里到的，数据块那一支也算）：先对领头进程做一次非阻塞的 `try_wait`（`wait_leader` 加 0 毫秒超时）。已经退出 → 用它的真实退出码，`timed_out` 和 `cancelled` 都是 false；还没退出 → 记下是 `timed_out` 还是 `cancelled`，`kill_tree()`，结束循环。
7. 领头的进程结束以后：
   - `kill_tree()`（组里还活着的一并杀掉，已经没有进程也不算错）；领头的还没退出（超时、取消杀掉的那两支）→ 最多等 `KILL_WAIT_MS`（1000 毫秒）等它退出（回收它），过了就不等了。
   - 再把两个管道排空：
     - 命令自己退出（没超时、没取消）：已经读到的块全部送给接收方，不设时限（接收方慢也等，不丢）；等下一块（含等管道 EOF）的时间累计最多 1000 毫秒（`PIPE_DRAIN_TIMEOUT_MS`），每次从剩余预算 `budget` 里减掉这次真正等了多久，交给接收方花的时间不算进 `budget`；预算减到 0 以后，已经在通道里的块照样取到（`timeout(0, recv)` 先看一眼通道），取不到就停。排空阶段最多再收 1 MiB（`DRAIN_MAX_BYTES` = 1048576 字节；上限是收完当前这一块以后才看的，所以最多多收最后一块、不到 8 KiB）：领头进程退出的那一刻，它写过、还没收到的最多是通道 64 块乘 8 KiB（512 KiB），加两条管道和两个读缓冲，不到 700 KiB，所以命令自己的输出不会被截；这一条防的是逃出去的进程不停地写，每次都不用等。两个上限任一个到了就停，不报错。这段等待同时等 `cancel.cancelled()`，取消到了就转成下一小条。
     - 超时或取消之后（含上面取消到了转过来的）：不再等接收方，每块都进采集（`total_bytes` 照算），给接收方只试送一次（`biased`，`out.output` 排在第一支，和立即就绪的空 future 放在同一个 `select!` 里），送不进就不送；整个排空最多等 1000 毫秒。
   - 停掉第 5 步的任务。
8. 采集（按到达顺序，两路合在一起）：`total_bytes` 加上这段的长度；先往 `head` 里放，放满 `capture_head_bytes` 为止；剩下的放进 `tail`，`tail` 只留最后 `capture_tail_bytes` 字节（前面的丢掉）。总量没超过 `capture_head_bytes` 时 `tail` 是空的。
9. 退出码：`timed_out` 或 `cancelled` → `None`；否则 `ExitStatus::code()`（被信号杀掉时没有）。
10. 只对 `Shell` 命令，记住当前目录（D12）：读探针文件、随即删掉。先用 `symlink_metadata` 看（不打开，管道和符号链接在这一步就退掉），再打开探针文件、对已打开的那个文件再看一次 `metadata`，必须是普通文件（不是符号链接、管道等）而且不超过 131072 字节，读也最多读 131072 字节（多读一个字节判断有没有超），不满足就当作没有内容；文件不在、不是普通文件、超过 131072 字节或是空的（命令被杀、命令自己改了 `trap`）→ 记住的目录不变，探针文件照样删掉（探针路径被换成目录时 `remove_file` 删不掉，就留着）。有内容：去掉结尾的 `\n`、`\r\n`，`os::user_path` 后 `os::real_path`；成功且落在根目录下面（按段比）→ 记下它；否则（出了根目录、取不到）→ 记成根目录。Windows 上长路径目录带 `\\?\` 前缀，比不中根目录（带前缀的目录不能当子进程的工作目录），退回根目录。只记在内存里，进程重启后回到根目录。
11. 返回 `Ok(ExecStatus{code, timed_out, cancelled, output: Captured{head, tail, total_bytes}})`。

环境变量白名单（`os::env_allowed`；结尾是 `*` 的按前缀比）：

| 系统 | 名字（Unix 分大小写，Windows 不分） |
|---|---|
| Unix（`UNIX_ENV`） | `PATH` `HOME` `LANG` `LC_*` `TERM` `TMPDIR` `USER` `SHELL` `HTTP_PROXY` `HTTPS_PROXY` `ALL_PROXY` `NO_PROXY` `http_proxy` `https_proxy` `all_proxy` `no_proxy` |
| Windows（`WINDOWS_ENV`） | `PATH` `PATHEXT` `SystemRoot` `SystemDrive` `windir` `ComSpec` `TEMP` `TMP` `USERPROFILE` `HOMEDRIVE` `HOMEPATH` `APPDATA` `LOCALAPPDATA` `ProgramData` `ProgramFiles` `ProgramFiles(x86)` `ProgramW6432` `CommonProgramFiles` `CommonProgramFiles(x86)` `CommonProgramW6432` `NUMBER_OF_PROCESSORS` `PROCESSOR_ARCHITECTURE` `OS` `USERNAME` `USERDOMAIN` `COMPUTERNAME` `HOME` `LANG` `LC_*` `TERM` `HTTP_PROXY` `HTTPS_PROXY` `ALL_PROXY` `NO_PROXY` |
| 两个系统都加 | `[env.local] pass_env` 列的名字、`ExecSpec.pass_env` 列的名字（按名字整个比） |

采集超了之后的标记：Env 只交结构（`Captured{head, tail, total_bytes}`），不往字节里加标记。拼成给人看的文字时（bash 工具，`09-std-tools.md#bash`）：`tail` 是空的 → 只有 `head`；否则 `omitted = total_bytes - head 的长度 - tail 的长度`，`omitted` 是 0 就直接接上，大于 0 就在中间放一行，逐字：

```text
[output capture limit: <omitted> of <total_bytes> bytes omitted]
```

前后各一个 `\n`，两个数都是十进制。

已知缺口：子进程自己 `setsid`（或在 Windows 上脱离作业对象）就逃出了整组杀（`docs/02-architecture.md` 第 9 节）；命令结束后不留后台进程（Phase 1 不支持）；中文 Windows 上写 GBK 的程序输出会成乱码（按 UTF-8 解，解不了的换成替换字符，由调用方做）；用户命令自己设了 `EXIT` trap（盖掉了探针的那个）时记不住目录，记住的目录不变（第 10 步）；进程死在中途留下的临时文件不自动清（内容块的 `.tmp-*`，{#jsonl-layout}；写文件的 `.<文件名>.openagent-tmp-*`，{#env-files}；记目录的探针 `openagent-cwd-*`）；`EnvError` 没有“路径写法不合法”一类，Windows 拒绝的写法和 `..` 的错误都用 `Io` 表达（{#env-resolve}）。

### 6.1 os_spawn：一棵进程树 {#env-spawn}

`env/os_spawn.rs` 是本包唯一能写 `cfg` 的文件（X26）。

结论：一个自己的类型 `ProcessTree`，丢掉时整组杀。找程序在 `local_exec.rs`（它要接根目录、要用 shell 的路径），`spawn_tree` 收到的已经是绝对路径。

<!-- include: crates/agent-std/src/env/os_spawn.rs -->
```rust
//! 本地执行环境起子进程的地方（STD2、D5）。归卡，骨架里是 `todo!()`。本包只有这个文件能写 `cfg`（X26）。
//!
//! - 找程序在 `local_exec`（它要接根目录、要用 shell 的路径），`spawn_tree` 收到的 `program` 已经是绝对路径。
//! - 用 `process-wrap` 把子进程放进一个新的进程组（Unix）或一个作业对象（Windows），取消、超时时结束整棵进程树（D5）。
//!   Unix 上给进程组发信号；Windows 没有温和的信号，直接结束整个作业对象。
//! - `process-wrap` 在 Unix 上“丢掉就杀”只杀直接的子进程，孙进程还活着：这里自己包一层（`ProcessTree`），任何路径（正常
//!   结束、取消、超时、所在的任务被中止）下都整组杀掉。
//! - shell 一退出，这条命令就算结束；组里（作业对象里）还活着的进程一并杀掉，只等领头的进程，不等整组退出。
//! - `process-wrap` 的类型按系统分，调用处要带 `cfg`，所以这些代码只写在这个文件里（X26）。

use std::ffi::OsString;
use std::path::Path;

use process_wrap::tokio::ChildWrapper;

/// 一棵进程树：领头的进程加它的进程组（Unix）或作业对象（Windows）（STD2、D5）。丢掉时整组杀掉。
pub struct ProcessTree {
    /// process-wrap 包过一层的子进程。
    #[allow(dead_code, reason = "骨架：下面几个方法补上之后读它")]
    child: Box<dyn ChildWrapper>,
}

impl ProcessTree {
    /// 取走领头进程的标准输入；已经取走过是 `None`。
    pub fn take_stdin(&mut self) -> Option<tokio::process::ChildStdin> {
        todo!()
    }

    /// 取走领头进程的标准输出；已经取走过是 `None`。
    pub fn take_stdout(&mut self) -> Option<tokio::process::ChildStdout> {
        todo!()
    }

    /// 取走领头进程的标准错误；已经取走过是 `None`。
    pub fn take_stderr(&mut self) -> Option<tokio::process::ChildStderr> {
        todo!()
    }

    /// 只等领头的进程；再调返回同一个结果。
    pub async fn wait_leader(&mut self) -> std::io::Result<std::process::ExitStatus> {
        todo!()
    }

    /// 整组杀掉；组里已经没有进程或杀不了都不报错。
    pub fn kill_tree(&mut self) {
        todo!()
    }
}

impl Drop for ProcessTree {
    /// 整组杀掉（`kill_tree`）：process-wrap 的 kill-on-drop 只杀直接的子进程，孙进程活着。
    fn drop(&mut self) {
        self.kill_tree()
    }
}

/// 起一棵进程树（STD2、D5）：`program` 已经是绝对路径（`local_exec` 找好）；`args` 原样交给它；工作目录是 `cwd`；环境变量只有
/// `env` 里的（调用方已经按 G11 的白名单挑好）；标准输入、输出、错误都是管道。
pub fn spawn_tree(
    program: &Path,
    args: &[String],
    cwd: &Path,
    env: &[(OsString, OsString)],
) -> std::io::Result<ProcessTree> {
    let _ = (program, args, cwd, env);
    todo!()
}
```

做法（process-wrap 11.1.0，特性 `tokio1`、`process-group`、`job-object`、`kill-on-drop`；照本机源码核过）：
1. `CommandWrap::with_new(program, |c| { c.args(args).current_dir(cwd).env_clear().envs(env).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).kill_on_drop(true); })`。
2. Unix：`.wrap(ProcessGroup::leader())`；Windows：先 `.wrap(KillOnDrop)` 再 `.wrap(JobObject)`。`KillOnDrop` 不实现 `wrap_child`，只有 `JobObject` 会包一层，`inner_mut()` 还是 tokio 的 `Child`。
3. `.spawn()` 得到 `Box<dyn ChildWrapper>`，放进 `ProcessTree`。
4. `wait_leader`：`child.inner_mut().wait()`。只包了一层，`inner_mut()` 就是 tokio 的 `Child`，等的只是领头的进程。不用 `child.wait()`：`ProcessGroupChild::wait` 会接着等整组（`waitpid(-pgid)`），`JobObjectChild::wait` 会等作业对象空了。
5. `kill_tree`：`child.start_kill()`，结果不管。Unix 上是给进程组发 `SIGKILL`（`killpg`）；Windows 上是 `TerminateJobObject`（Windows 没有温和的信号）。
6. `Drop`：调 `kill_tree`。理由：process-wrap 的 `KillOnDrop` 只杀直接的子进程，孙进程活着；Windows 上作业对象的句柄关掉时会结束整个作业（`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`），靠的是 `KillOnDrop` 这个包装：`JobObject` 包一层时看到有 `KillOnDrop` 才给作业对象设这个标志。
7. 不许用 `unsafe`（工作区 `unsafe_code = "forbid"`），所以不用 `try_inner_child_mut`。

## 7 测试的共同规矩 {#store-env-tests}

每张卡的测试都要守：
1. 临时目录：在 `std::env::temp_dir()` 下自己建一个名字不重的目录（名字带进程号和纳秒），丢掉时连里面一起删（照 `crates/agent-runtime/tests/os_selfcheck.rs` 的 `TempDir`）。不写死 `/tmp`、`/home`、盘符。比较路径前先过 `agent_runtime::os::real_path`。
2. 不用 `cfg` 关掉或跳过测试；只在一个系统上成立的放进 `tests/os_*.rs`（0700、符号链接只在 Unix 上断言）。
3. shell 命令只用 `echo printf cat sleep exit true false pwd cd mkdir`，只经 `ExecCommand::Shell` 交给 Env。比较输出前去掉 `\r`。
4. 不调 `set_var`、`remove_var`；要变的值当参数传，或只设在子进程上。
5. 调 Store 套件的测试用 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]`；测超时用 `#[tokio::test(start_paused = true)]` 加 `agent_runtime::guarded` 的 `limit`。
6. 用了带脚本的假件就在结尾断言脚本用完（`remaining() == 0`）或断言调用次数。
7. 不绑固定端口。
