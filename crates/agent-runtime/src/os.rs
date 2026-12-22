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
