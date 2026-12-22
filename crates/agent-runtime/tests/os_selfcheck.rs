//! `agent_runtime::os` 的自测（X26、G16、R14、G7、G11、D2、D12）：三个系统上都跑。
//!
//! 纯函数（Windows 路径的写法和检查、名字检查、找 shell 的顺序、`PATHEXT`、环境变量白名单、改名重试的判断）在每个系统上
//! 都按表测，所以 Windows 的逻辑在 macOS、Linux 上也有测试。碰真文件的测试都在 `std::env::temp_dir()` 下自己建的目录里做，
//! 测完删掉，不碰真的主目录。不改进程的环境变量和当前目录。
//!
//! 没有测试被 `cfg` 关掉：只在某个系统上有意义的测试，在别的系统上一开头就返回，并写明原因。要 `std::os::unix` 的几个
//! 小工具按系统各写一份（这个文件名是 `os_*.rs`，X26 允许）。

use std::collections::{BTreeMap, BTreeSet};
use std::ffi::{OsStr, OsString};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

use agent_runtime::os::{
    create_private_dir, dir_private_problem, display_path, env_allowed, env_allowed_in,
    expand_home, find_program, find_shell, find_windows_shell, global_dir_from,
    is_windows_device_name, msys_to_windows, name_problem, no_shell_message, path_problem,
    path_strip_prefix, program_candidates, real_path, real_path_or_new, real_path_problem,
    rename_replace, root_problem, shell_cwd_probe, sync_dir, user_path, windows_display_path,
    windows_name_problem, windows_path_problem, windows_real_path_problem,
    windows_rename_should_retry, windows_root_problem, DIR_NOT_PRIVATE, HOME_NOT_ABSOLUTE,
    HOME_NOT_FOUND, NAME_CONTROL_CHAR, NAME_DEVICE, NAME_FORBIDDEN_CHAR,
    NAME_TRAILING_DOT_OR_SPACE, NO_SHELL_UNIX, NO_SHELL_WINDOWS, PATH_DOUBLE_SEPARATOR,
    PATH_DRIVE_RELATIVE, PATH_ROOT_RELATIVE, ROOT_NOT_LOCAL, UNIX_ENV, WINDOWS_ENV,
};

// ───────────────────────────── 小工具 ─────────────────────────────

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录：在 `std::env::temp_dir()` 下建一个名字不重的目录，丢掉时连里面的东西一起删。
struct TempDir {
    /// 目录的路径。
    path: PathBuf,
}

impl TempDir {
    /// 新建一个空目录；`label` 拼进名字，出问题时好认。
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "os-selfcheck-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    /// 目录的路径。
    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    /// 连里面的东西一起删；删不掉不管。
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

/// 本系统上一个程序文件的名字：Windows 上带 `.exe`。
fn program_file_name(stem: &str) -> String {
    if cfg!(windows) {
        format!("{stem}.exe")
    } else {
        stem.to_string()
    }
}

/// 写一个“程序”：内容随便，Unix 上给执行位。
fn write_program(path: &Path) {
    fs::write(path, b"#!/bin/sh\n").expect("write the program file");
    make_executable(path);
}

/// Unix：权限改成 0755。
#[cfg(unix)]
fn make_executable(path: &Path) {
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).expect("set mode 0755");
}

/// Windows：能不能执行看扩展名，不用改什么。
#[cfg(windows)]
fn make_executable(_path: &Path) {}

/// Unix：权限位的后 9 位。
#[cfg(unix)]
fn mode_of(path: &Path) -> u32 {
    fs::metadata(path)
        .expect("read metadata")
        .permissions()
        .mode()
        & 0o777
}

/// Windows：没有权限位。用到它的测试在 Windows 上一开头就返回，调不到这里。
#[cfg(windows)]
fn mode_of(_path: &Path) -> u32 {
    unreachable!("only called on Unix")
}

/// Unix：权限位改成 `mode`。
#[cfg(unix)]
fn set_mode(path: &Path, mode: u32) {
    fs::set_permissions(path, fs::Permissions::from_mode(mode)).expect("set the mode");
}

/// Windows：没有权限位。用到它的测试在 Windows 上一开头就返回，调不到这里。
#[cfg(windows)]
fn set_mode(_path: &Path, _mode: u32) {
    unreachable!("only called on Unix")
}

/// Unix：建一个指向 `target` 的符号链接 `link`（`target` 可以不存在）。
#[cfg(unix)]
fn symlink(target: &Path, link: &Path) {
    std::os::unix::fs::symlink(target, link).expect("create the symlink");
}

/// Windows：建符号链接要特权。用到它的测试在 Windows 上一开头就返回，调不到这里。
#[cfg(windows)]
fn symlink(_target: &Path, _link: &Path) {
    unreachable!("only called on Unix")
}

/// 一串路径文字变成 `PathBuf` 的列表。
fn paths(texts: &[&str]) -> Vec<PathBuf> {
    texts.iter().map(PathBuf::from).collect()
}

/// 假的 Windows 机器：有哪些环境变量、哪些文件在。
struct FakeWindows {
    /// 环境变量。
    vars: BTreeMap<&'static str, &'static str>,
    /// 在的文件（完整路径文字）。
    files: BTreeSet<&'static str>,
}

/// 造一台假的 Windows 机器。
fn windows_machine(vars: &[(&'static str, &'static str)], files: &[&'static str]) -> FakeWindows {
    FakeWindows {
        vars: vars.iter().copied().collect(),
        files: files.iter().copied().collect(),
    }
}

/// 在假机器上跑 `find_windows_shell`，结果写成文字。
fn shell_on(machine: &FakeWindows, configured: Option<&str>) -> Option<String> {
    find_windows_shell(
        configured,
        |name| machine.vars.get(name).map(OsString::from),
        |path| machine.files.contains(&*path.to_string_lossy()),
    )
    .map(|shell| shell.to_string_lossy().into_owned())
}

/// 装在 `C:\Program Files\Git` 的 Git for Windows 的 bash。
const PROGRAM_FILES_BASH: &str = r"C:\Program Files\Git\bin\bash.exe";

// ───────────────────────────── 全局目录 ─────────────────────────────

#[test]
fn global_dir_is_open_agent_home_when_it_is_an_absolute_path() {
    let dir = std::env::temp_dir().join("oa-home");
    let got = global_dir_from(
        Some(dir.clone().into_os_string()),
        Some(std::env::temp_dir()),
    );
    assert_eq!(got, Ok(dir));
}

#[test]
fn global_dir_refuses_a_relative_open_agent_home() {
    let got = global_dir_from(
        Some(OsString::from("relative/oa-home")),
        Some(std::env::temp_dir()),
    );
    assert_eq!(
        got.map_err(|error| error.message),
        Err(HOME_NOT_ABSOLUTE.to_string())
    );
}

#[test]
fn global_dir_treats_an_empty_open_agent_home_as_unset() {
    let home = std::env::temp_dir();
    assert_eq!(
        global_dir_from(Some(OsString::new()), Some(home.clone())),
        Ok(home.join(".open-agent"))
    );
}

#[test]
fn global_dir_is_dot_open_agent_under_home_without_open_agent_home() {
    let home = std::env::temp_dir();
    assert_eq!(
        global_dir_from(None, Some(home.clone())),
        Ok(home.join(".open-agent"))
    );
}

#[test]
fn global_dir_without_a_usable_home_is_an_error() {
    for home in [
        None,
        Some(PathBuf::new()),
        Some(PathBuf::from("relative-home")),
    ] {
        let got = global_dir_from(None, home.clone());
        assert_eq!(
            got.map_err(|error| error.message),
            Err(HOME_NOT_FOUND.to_string()),
            "home {home:?}"
        );
    }
}

// ───────────────────────────── 私有目录 ─────────────────────────────

#[test]
fn create_private_dir_creates_missing_parents_and_accepts_an_existing_directory() {
    let tmp = TempDir::new("private");
    let dir = tmp.path().join("outer").join("inner");
    create_private_dir(&dir).expect("create the directories");
    assert!(dir.is_dir());
    create_private_dir(&dir).expect("an existing directory is fine");
}

#[test]
fn create_private_dir_gives_every_new_directory_mode_0700() {
    if cfg!(windows) {
        // Windows 上没有权限位（靠用户目录自带的访问控制），这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("mode");
    let outer = tmp.path().join("outer");
    let inner = outer.join("inner");
    create_private_dir(&inner).expect("create the directories");
    assert_eq!(mode_of(&outer), 0o700);
    assert_eq!(mode_of(&inner), 0o700);
}

#[test]
fn create_private_dir_leaves_an_existing_directory_alone() {
    if cfg!(windows) {
        // Windows 上没有权限位，这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("existing");
    let outer = tmp.path().join("outer");
    fs::create_dir(&outer).expect("create the outer directory");
    set_mode(&outer, 0o755);
    create_private_dir(&outer.join("inner")).expect("create the inner directory");
    assert_eq!(mode_of(&outer), 0o755);
    assert_eq!(mode_of(&outer.join("inner")), 0o700);
}

#[test]
fn dir_private_problem_reports_group_or_other_permission_bits_on_unix_only() {
    let tmp = TempDir::new("private-bits");
    let dir = tmp.path().join("d");
    create_private_dir(&dir).expect("create the directory");
    let missing = tmp.path().join("missing");
    if cfg!(windows) {
        // Windows 上不看权限，总是 `None`，不存在的目录也一样。
        assert_eq!(
            dir_private_problem(&dir).expect("never an error on Windows"),
            None
        );
        assert_eq!(
            dir_private_problem(&missing).expect("never an error on Windows"),
            None
        );
        return;
    }
    assert_eq!(dir_private_problem(&dir).expect("read the mode"), None);
    for mode in [0o750, 0o705, 0o701, 0o710, 0o720, 0o702, 0o777] {
        set_mode(&dir, mode);
        assert_eq!(
            dir_private_problem(&dir).expect("read the mode"),
            Some(DIR_NOT_PRIVATE),
            "mode {mode:o}"
        );
    }
    set_mode(&dir, 0o700);
    assert_eq!(dir_private_problem(&dir).expect("read the mode"), None);
    let error = dir_private_problem(&missing).expect_err("the directory does not exist");
    assert_eq!(error.kind(), io::ErrorKind::NotFound);
}

// ───────────────────────────── 真实路径 ─────────────────────────────

#[test]
fn real_path_of_a_missing_file_is_an_error() {
    let tmp = TempDir::new("missing");
    assert!(real_path(&tmp.path().join("missing")).is_err());
}

#[test]
fn real_path_resolves_dot_dot() {
    let tmp = TempDir::new("dotdot");
    fs::create_dir(tmp.path().join("sub")).expect("create sub");
    fs::write(tmp.path().join("f.txt"), b"x").expect("write f.txt");
    let through = tmp.path().join("sub").join("..").join("f.txt");
    assert_eq!(
        real_path(&through).expect("real path"),
        real_path(&tmp.path().join("f.txt")).expect("real path")
    );
}

#[test]
fn real_path_of_a_symlink_is_the_real_path_of_its_target() {
    if cfg!(windows) {
        // Windows 上建符号链接要特权，这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("symlink");
    let target = tmp.path().join("target.txt");
    let link = tmp.path().join("link.txt");
    fs::write(&target, b"x").expect("write the target");
    symlink(&target, &link);
    assert_eq!(
        real_path(&link).expect("real path of the link"),
        real_path(&target).expect("real path of the target")
    );
}

#[test]
fn real_path_of_another_case_spelling_matches_on_a_case_insensitive_filesystem() {
    let tmp = TempDir::new("case");
    let stored = tmp.path().join("a");
    fs::write(&stored, b"x").expect("write a");
    let other = tmp.path().join("A");
    if !other.exists() {
        // 分大小写的文件系统：`A` 是另一个（不存在的）文件，这条没什么可查的。
        return;
    }
    assert_eq!(
        real_path(&other).expect("real path of A"),
        real_path(&stored).expect("real path of a")
    );
}

#[test]
fn real_path_on_windows_has_no_verbatim_prefix_for_an_ordinary_path() {
    if !cfg!(windows) {
        // 只有 Windows 有 `\\?\` 前缀，这条只在 Windows 上查。
        return;
    }
    let tmp = TempDir::new("verbatim");
    let got = real_path(tmp.path()).expect("real path");
    assert!(!got.to_string_lossy().starts_with(r"\\?\"), "{got:?}");
}

#[test]
fn real_path_or_new_refuses_a_relative_path() {
    let error = real_path_or_new(Path::new("relative/new.txt")).expect_err("a relative path");
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
}

#[test]
fn real_path_or_new_of_an_existing_path_is_its_real_path() {
    let tmp = TempDir::new("or-new-existing");
    let sub = tmp.path().join("sub");
    fs::create_dir(&sub).expect("create sub");
    fs::write(sub.join("f.txt"), b"x").expect("write f.txt");
    for path in [
        tmp.path().to_path_buf(),
        sub.clone(),
        sub.join("f.txt"),
        sub.join("..").join("sub").join("f.txt"),
    ] {
        let want = real_path(&path).expect("real path");
        assert_eq!(
            real_path_or_new(&path).expect("real path or new"),
            want,
            "{path:?}"
        );
    }
}

#[test]
fn real_path_or_new_appends_the_missing_segments_to_the_real_path_of_the_longest_existing_part() {
    let tmp = TempDir::new("or-new-missing");
    let sub = tmp.path().join("sub");
    fs::create_dir(&sub).expect("create sub");
    let real_sub = real_path(&sub).expect("real path of sub");
    let cases = [
        (sub.join("new.txt"), real_sub.join("new.txt")),
        (
            sub.join("a").join("b.txt"),
            real_sub.join("a").join("b.txt"),
        ),
        (
            sub.join(".").join("a").join(".").join("b.txt"),
            real_sub.join("a").join("b.txt"),
        ),
        (
            sub.join("..").join("sub").join("new.txt"),
            real_sub.join("new.txt"),
        ),
    ];
    for (path, want) in cases {
        assert_eq!(
            real_path_or_new(&path).expect("real path or new"),
            want,
            "{path:?}"
        );
    }
}

#[test]
fn real_path_or_new_refuses_dot_dot_inside_a_missing_directory() {
    if cfg!(windows) {
        // Windows 解析路径时按字面消掉 `..`，`missing\..` 就是上一级，不报错；这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("or-new-dotdot");
    let path = tmp.path().join("missing").join("..").join("x.txt");
    let error = real_path_or_new(&path).expect_err("`..` under a missing directory");
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
}

#[test]
fn real_path_or_new_refuses_a_dangling_symlink() {
    if cfg!(windows) {
        // Windows 上建符号链接要特权，这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("or-new-dangling");
    let link = tmp.path().join("link");
    symlink(&tmp.path().join("missing-target"), &link);
    for path in [
        link.clone(),
        link.join("new.txt"),
        link.join("a").join("b.txt"),
    ] {
        let error = real_path_or_new(&path).expect_err("a dangling symlink");
        assert_eq!(error.kind(), io::ErrorKind::NotFound, "{path:?}");
    }
}

#[test]
fn real_path_or_new_follows_a_symlink_in_the_existing_part() {
    if cfg!(windows) {
        // Windows 上建符号链接要特权，这条只在 Unix 上查。
        return;
    }
    let tmp = TempDir::new("or-new-link");
    let target = tmp.path().join("target");
    fs::create_dir(&target).expect("create the target directory");
    let link = tmp.path().join("link");
    symlink(&target, &link);
    let real_target = real_path(&target).expect("real path of the target");
    assert_eq!(
        real_path_or_new(&link.join("new.txt")).expect("through the link"),
        real_target.join("new.txt")
    );
    assert_eq!(
        real_path_or_new(&link.join("a").join("b")).expect("through the link"),
        real_target.join("a").join("b")
    );
}

// ───────────────────────────── 会话根目录、真实路径的复查 ─────────────────────────────

#[test]
fn windows_root_problem_accepts_only_a_local_drive_path_without_the_verbatim_prefix() {
    for text in [r"C:\work", r"C:\", r"d:\a\b", "C:/work"] {
        assert_eq!(windows_root_problem(text), None, "{text:?}");
    }
    let refused = [
        r"\\?\C:\work",
        r"\\?\UNC\server\share\work",
        r"\\server\share\work",
        r"\\localhost\c$\work",
        r"\\?\Volume{b75e2c83-0000-0000-0000-602f00000000}\work",
        r"\\.\C:\work",
        "C:",
        "C:work",
        r"\work",
        "/tmp/work",
        "relative",
        "",
    ];
    for text in refused {
        assert_eq!(windows_root_problem(text), Some(ROOT_NOT_LOCAL), "{text:?}");
    }
}

#[test]
fn root_problem_applies_the_windows_rule_only_on_windows() {
    let tmp = TempDir::new("root");
    let real = real_path(tmp.path()).expect("real path of the temporary directory");
    assert_eq!(root_problem(&real), None, "{real:?}");
    let share = Path::new(r"\\server\share\work");
    assert_eq!(
        root_problem(share),
        if cfg!(windows) {
            Some(ROOT_NOT_LOCAL)
        } else {
            None
        }
    );
}

#[test]
fn windows_real_path_problem_needs_a_drive_and_checks_every_segment() {
    let long = format!(r"\\?\C:\{}\{}", "a".repeat(200), "b".repeat(200));
    for text in [
        r"C:\a\b",
        r"\\?\C:\a\b",
        r"C:\",
        r"\\?\C:\",
        "C:/a/b",
        long.as_str(),
    ] {
        assert_eq!(windows_real_path_problem(text), None, "{text:?}");
    }
    let cases = [
        (r"\\?\UNC\server\share\x", PATH_DOUBLE_SEPARATOR),
        (r"\\server\share\x", PATH_DOUBLE_SEPARATOR),
        (
            r"\\?\Volume{b75e2c83-0000-0000-0000-602f00000000}\x",
            PATH_DOUBLE_SEPARATOR,
        ),
        (
            r"\\?\GLOBALROOT\Device\HarddiskVolumeShadowCopy1\x",
            PATH_DOUBLE_SEPARATOR,
        ),
        (r"\\.\C:\x", PATH_DOUBLE_SEPARATOR),
        (r"relative\x", PATH_DOUBLE_SEPARATOR),
        (r"\x", PATH_DOUBLE_SEPARATOR),
        ("C:x", PATH_DOUBLE_SEPARATOR),
        ("", PATH_DOUBLE_SEPARATOR),
        (r"\\?\C:\x\com1", NAME_DEVICE),
        (r"C:\x\com¹", NAME_DEVICE),
        (r"C:\x\lpt0.txt", NAME_DEVICE),
        (r"\\?\C:\x\CONIN$", NAME_DEVICE),
        (r"C:\x\con.tar.gz", NAME_DEVICE),
        (r"\\?\C:\x\secret.txt.", NAME_TRAILING_DOT_OR_SPACE),
        (r"\\?\C:\x\dir \f", NAME_TRAILING_DOT_OR_SPACE),
        (r"\\?\C:\x\..", NAME_TRAILING_DOT_OR_SPACE),
        (r"\\?\C:\x\a:b", NAME_FORBIDDEN_CHAR),
    ];
    for (text, want) in cases {
        assert_eq!(windows_real_path_problem(text), Some(want), "{text:?}");
    }
}

#[test]
fn real_path_problem_applies_the_windows_rule_only_on_windows() {
    let tmp = TempDir::new("real-problem");
    let real = real_path(tmp.path()).expect("real path of the temporary directory");
    assert_eq!(real_path_problem(&real), None, "{real:?}");
    let device = Path::new(r"C:\x\com¹");
    assert_eq!(
        real_path_problem(device),
        if cfg!(windows) {
            Some(NAME_DEVICE)
        } else {
            None
        }
    );
}

// ───────────────────────────── 路径的写法 ─────────────────────────────

#[test]
fn windows_display_path_drops_the_verbatim_prefix_and_uses_forward_slashes() {
    let cases = [
        (r"C:\a\b", "C:/a/b"),
        (r"\\?\C:\a\b", "C:/a/b"),
        (r"\\?\C:", "C:"),
        (r"\\?\UNC\server\share\a", "//server/share/a"),
        (r"\\?\unc\server\share", "//server/share"),
        (r"\\server\share\a", "//server/share/a"),
        (r"\\?\Volume{0a1b}\a", "//?/Volume{0a1b}/a"),
        ("C:/already/forward", "C:/already/forward"),
        (r"relative\x.txt", "relative/x.txt"),
        ("", ""),
    ];
    for (input, want) in cases {
        assert_eq!(windows_display_path(input), want, "{input:?}");
    }
}

#[test]
fn display_path_uses_the_running_systems_rule() {
    let want = if cfg!(windows) { "C:/a/b" } else { r"C:\a\b" };
    assert_eq!(display_path(Path::new(r"C:\a\b")), want);
    assert_eq!(display_path(Path::new("plain")), "plain");
}

#[test]
fn path_strip_prefix_cases() {
    assert_eq!(
        path_strip_prefix(Path::new("work/src/a.rs"), Path::new("work")),
        Some(PathBuf::from("src/a.rs"))
    );
    assert_eq!(
        path_strip_prefix(Path::new("work"), Path::new("work")),
        Some(PathBuf::new())
    );
    assert_eq!(
        path_strip_prefix(Path::new("other/a.rs"), Path::new("work")),
        None
    );
    assert_eq!(
        path_strip_prefix(Path::new("work2/a.rs"), Path::new("work")),
        None
    );
    if cfg!(windows) {
        assert_eq!(
            path_strip_prefix(Path::new(r"\\?\C:\a\b"), Path::new(r"C:\a")),
            Some(PathBuf::from("b"))
        );
        assert_eq!(
            path_strip_prefix(Path::new(r"\\?\UNC\s\h\a"), Path::new(r"\\s\h")),
            Some(PathBuf::from("a"))
        );
    }
}

#[test]
fn msys_to_windows_turns_a_single_letter_first_segment_into_a_drive() {
    let cases: [(&str, Option<&str>); 15] = [
        ("/c", Some(r"C:\")),
        ("/c/", Some(r"C:\")),
        ("/c/Users/x", Some(r"C:\Users\x")),
        ("/D/work/a.txt", Some(r"D:\work\a.txt")),
        ("/c/a//b", Some(r"C:\a\\b")),
        ("/cc/x", None),
        ("/1/x", None),
        ("/é/x", None),
        ("c:", None),
        ("C:/a/b", None),
        (r"C:\a\b", None),
        ("/", None),
        ("//server/share", None),
        ("relative/x", None),
        ("", None),
    ];
    for (input, want) in cases {
        assert_eq!(msys_to_windows(input).as_deref(), want, "{input:?}");
    }
}

#[test]
fn user_path_converts_the_git_bash_spelling_only_on_windows() {
    let want = if cfg!(windows) {
        PathBuf::from(r"C:\Users\x")
    } else {
        PathBuf::from("/c/Users/x")
    };
    assert_eq!(user_path("/c/Users/x"), want);
    for text in ["C:/a/b", r"C:\a\b", "relative/x", "/cc/x"] {
        assert_eq!(user_path(text), PathBuf::from(text), "{text:?}");
    }
}

// ───────────────────────────── Windows 的名字 ─────────────────────────────

#[test]
fn windows_device_names_are_recognised_in_any_case() {
    let mut names: Vec<String> = ["con", "prn", "aux", "nul", "conin$", "conout$"]
        .map(String::from)
        .to_vec();
    for digit in [
        "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "¹", "²", "³",
    ] {
        names.push(format!("com{digit}"));
        names.push(format!("lpt{digit}"));
    }
    assert_eq!(names.len(), 32);
    for name in &names {
        assert!(is_windows_device_name(name), "{name:?}");
        assert!(
            is_windows_device_name(&name.to_uppercase()),
            "{name:?} in upper case"
        );
    }
    assert!(is_windows_device_name("Nul"));
    assert!(is_windows_device_name("cOm1"));
    assert!(is_windows_device_name("CoNiN$"));
    assert!(is_windows_device_name("conOUT$"));
    let not_devices = [
        "",
        "co",
        "com",
        "lpt",
        "com10",
        "lpt10",
        "con1",
        "null",
        "aux-1",
        "nul.txt",
        "com 1",
        "com¹0",
        "comx",
        "conin",
        "conout",
        "con$",
        "conin$1",
        "conout$$",
        "conin$.txt",
    ];
    for name in not_devices {
        assert!(!is_windows_device_name(name), "{name:?}");
    }
}

#[test]
fn windows_name_problem_accepts_ordinary_names() {
    let fine = [
        "a",
        "a.txt",
        ".hidden",
        "a b",
        "x..y",
        "con1",
        "com10",
        "null",
        "aux-1",
        "lpt",
        "naïve.txt",
        "中文.md",
        "conin",
        "conout.txt",
        "conin$1",
        "$conout$",
    ];
    for name in fine {
        assert_eq!(windows_name_problem(name), None, "{name:?}");
    }
}

#[test]
fn windows_name_problem_finds_names_that_windows_would_change_or_refuse() {
    let cases = [
        ("NUL", NAME_DEVICE),
        ("nul.txt", NAME_DEVICE),
        ("COM1.txt", NAME_DEVICE),
        ("Com1.tar.gz", NAME_DEVICE),
        ("com0", NAME_DEVICE),
        ("LPT9", NAME_DEVICE),
        ("lpt¹.log", NAME_DEVICE),
        ("con .txt", NAME_DEVICE),
        ("CONIN$", NAME_DEVICE),
        ("conout$", NAME_DEVICE),
        ("conout$.txt", NAME_DEVICE),
        ("CoNiN$ .log", NAME_DEVICE),
        ("conin$ ", NAME_TRAILING_DOT_OR_SPACE),
        ("nul.", NAME_TRAILING_DOT_OR_SPACE),
        ("a.", NAME_TRAILING_DOT_OR_SPACE),
        ("a ", NAME_TRAILING_DOT_OR_SPACE),
        ("secret.txt.", NAME_TRAILING_DOT_OR_SPACE),
        ("..", NAME_TRAILING_DOT_OR_SPACE),
        ("a:b", NAME_FORBIDDEN_CHAR),
        ("x.txt:stream", NAME_FORBIDDEN_CHAR),
        ("x.txt::$DATA", NAME_FORBIDDEN_CHAR),
        ("a<b", NAME_FORBIDDEN_CHAR),
        ("a>b", NAME_FORBIDDEN_CHAR),
        ("a\"b", NAME_FORBIDDEN_CHAR),
        ("a|b", NAME_FORBIDDEN_CHAR),
        ("a?b", NAME_FORBIDDEN_CHAR),
        ("a*b", NAME_FORBIDDEN_CHAR),
        ("a/b", NAME_FORBIDDEN_CHAR),
        ("a\\b", NAME_FORBIDDEN_CHAR),
        ("a\u{0}b", NAME_CONTROL_CHAR),
        ("tab\there", NAME_CONTROL_CHAR),
        ("line\nbreak", NAME_CONTROL_CHAR),
        ("\u{1f}", NAME_CONTROL_CHAR),
    ];
    for (name, want) in cases {
        assert_eq!(windows_name_problem(name), Some(want), "{name:?}");
    }
}

#[test]
fn windows_path_problem_accepts_relative_drive_and_git_bash_paths() {
    let fine = [
        r"C:\a\b.txt",
        r"C:\",
        "C:/",
        "C:/a/b",
        r"c:\x",
        "z:/",
        r"C:\\a",
        r"C:\a\.\b\..\c",
        r"a\.\b\..\c",
        ".",
        "..",
        "relative/x.txt",
        "",
        "/c",
        "/c/",
        "/c/x",
        "/D/work/a.txt",
    ];
    for path in fine {
        assert_eq!(windows_path_problem(path), None, "{path:?}");
    }
}

#[test]
fn windows_path_problem_refuses_paths_that_start_with_two_separators() {
    let refused = [
        r"\\.\PhysicalDrive0",
        r"\\.\pipe\docker_engine",
        "//./pipe/docker_engine",
        r"\\.\CONIN$",
        r"\\?\PhysicalDrive0",
        r"\\?\pipe\x",
        r"\\?\GLOBALROOT\Device\HarddiskVolumeShadowCopy1\Users\u\.ssh\id_rsa",
        r"\\.\BootPartition\Users\u\secret",
        r"\\.\Volume{b75e2c83-0000-0000-0000-602f00000000}\Users\u\secret",
        r"\\127.0.0.1\c$\Users\u\secret",
        r"\\localhost\C$\Users\u\secret",
        r"\\.\UNC\localhost\c$\Users\u\secret",
        r"\\?\UNC\localhost\c$\Users\u\secret",
        r"\\se<rver\sh:are\x",
        r"\\server\share\a",
        r"\\server\share",
        r"\\?\C:\a\b",
        r"\\?\UNC\server\share\a",
        r"\\.\C:\a",
        r"\\.\NUL",
        "//server/share",
        r"/\.\pipe\x",
        r"\/?/C:/x",
        r"\\",
        "//",
    ];
    for path in refused {
        assert_eq!(
            windows_path_problem(path),
            Some(PATH_DOUBLE_SEPARATOR),
            "{path:?}"
        );
    }
}

#[test]
fn windows_path_problem_refuses_a_drive_without_a_separator() {
    for path in ["C:", "C:foo", r"c:foo\bar", r"C:..\x", "Z:.", "C:x"] {
        assert_eq!(
            windows_path_problem(path),
            Some(PATH_DRIVE_RELATIVE),
            "{path:?}"
        );
    }
}

#[test]
fn windows_path_problem_refuses_one_leading_separator_that_is_not_the_git_bash_spelling() {
    let refused = [
        r"\Windows",
        r"\tmp\x",
        "/tmp/x",
        "/usr/bin/x",
        "/",
        r"\",
        r"\??\C:\x",
        "/cc/x",
        "/C:/x",
        "/1/x",
    ];
    for path in refused {
        assert_eq!(
            windows_path_problem(path),
            Some(PATH_ROOT_RELATIVE),
            "{path:?}"
        );
    }
}

#[test]
fn windows_path_problem_checks_every_component_after_the_drive() {
    let cases = [
        ("C:/a/secret.txt::$DATA", NAME_FORBIDDEN_CHAR),
        (r"C:\a\x.txt:s", NAME_FORBIDDEN_CHAR),
        (r"a\b.\c", NAME_TRAILING_DOT_OR_SPACE),
        (r"a\b \c", NAME_TRAILING_DOT_OR_SPACE),
        (r"a\NUL\c", NAME_DEVICE),
        (r"a\nul.txt", NAME_DEVICE),
        (r"C:\sub.\secret.txt", NAME_TRAILING_DOT_OR_SPACE),
        ("sub./secret.txt", NAME_TRAILING_DOT_OR_SPACE),
        (r"C:\a\CONIN$", NAME_DEVICE),
        ("/c/a/com1", NAME_DEVICE),
        ("a/C:/x", NAME_FORBIDDEN_CHAR),
        ("ab:c", NAME_FORBIDDEN_CHAR),
    ];
    for (path, want) in cases {
        assert_eq!(windows_path_problem(path), Some(want), "{path:?}");
    }
}

#[test]
fn windows_path_problem_gives_the_same_answer_before_and_after_the_git_bash_conversion() {
    for text in ["/c", "/c/x", "/D/work/a.txt", "/c/a/nul.txt", "/c/sub./x"] {
        let converted = msys_to_windows(text).expect("a Git Bash spelling");
        assert_eq!(
            windows_path_problem(text),
            windows_path_problem(&converted),
            "{text:?}"
        );
    }
    assert_eq!(windows_path_problem("/c/x"), None);
    assert_eq!(windows_path_problem("/tmp/x"), Some(PATH_ROOT_RELATIVE));
}

#[test]
fn name_problem_and_path_problem_apply_the_windows_rules_only_on_windows() {
    let on_windows = |want: &'static str| if cfg!(windows) { Some(want) } else { None };
    assert_eq!(name_problem("nul.txt"), on_windows(NAME_DEVICE));
    assert_eq!(
        path_problem("sub./secret.txt"),
        on_windows(NAME_TRAILING_DOT_OR_SPACE)
    );
    assert_eq!(path_problem("/tmp/x"), on_windows(PATH_ROOT_RELATIVE));
    assert_eq!(
        path_problem(r"\\.\pipe\x"),
        on_windows(PATH_DOUBLE_SEPARATOR)
    );
    assert_eq!(path_problem("C:x"), on_windows(PATH_DRIVE_RELATIVE));
    assert_eq!(name_problem("a.txt"), None);
    assert_eq!(path_problem("a/b.txt"), None);
    assert_eq!(path_problem("/c/x"), None);
}

// ───────────────────────────── 找 shell（Windows 的顺序，纯函数） ─────────────────────────────

#[test]
fn windows_shell_uses_the_configured_path_when_it_exists() {
    let machine = windows_machine(
        &[("ProgramFiles", r"C:\Program Files")],
        &[r"C:\tools\bash.exe", PROGRAM_FILES_BASH],
    );
    assert_eq!(
        shell_on(&machine, Some(r"C:\tools\bash.exe")).as_deref(),
        Some(r"C:\tools\bash.exe")
    );
}

#[test]
fn windows_shell_configured_but_missing_is_none_even_with_git_installed() {
    let machine = windows_machine(
        &[("ProgramFiles", r"C:\Program Files")],
        &[PROGRAM_FILES_BASH],
    );
    assert_eq!(shell_on(&machine, Some(r"C:\tools\bash.exe")), None);
    assert_eq!(shell_on(&machine, Some("definitely-not-a-shell-xyz")), None);
}

#[test]
fn windows_shell_accepts_a_configured_git_bash_spelling() {
    let machine = windows_machine(&[], &[r"D:\tools\bash.exe"]);
    assert_eq!(
        shell_on(&machine, Some("/d/tools/bash.exe")).as_deref(),
        Some(r"D:\tools\bash.exe")
    );
}

#[test]
fn windows_shell_looks_up_a_configured_name_on_path_with_pathext() {
    let machine = windows_machine(&[("PATH", r"C:\x;D:\y")], &[r"D:\y\bash.EXE"]);
    assert_eq!(
        shell_on(&machine, Some("bash")).as_deref(),
        Some(r"D:\y\bash.EXE")
    );
    let lower = windows_machine(
        &[("PATH", r"C:\x;D:\y"), ("PATHEXT", ".com;.exe")],
        &[r"D:\y\bash.exe"],
    );
    assert_eq!(
        shell_on(&lower, Some("bash")).as_deref(),
        Some(r"D:\y\bash.exe")
    );
}

#[test]
fn windows_shell_prefers_git_under_program_files() {
    let machine = windows_machine(
        &[
            ("ProgramFiles", r"C:\Program Files"),
            ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            ("LOCALAPPDATA", r"C:\Users\u\AppData\Local"),
            ("PATH", r"D:\msys64\usr\bin"),
        ],
        &[
            PROGRAM_FILES_BASH,
            r"C:\Program Files (x86)\Git\bin\bash.exe",
            r"C:\Users\u\AppData\Local\Programs\Git\bin\bash.exe",
            r"D:\msys64\usr\bin\bash.exe",
        ],
    );
    assert_eq!(
        shell_on(&machine, None).as_deref(),
        Some(PROGRAM_FILES_BASH)
    );
}

#[test]
fn windows_shell_falls_back_to_program_files_x86_then_local_app_data() {
    let vars = [
        ("ProgramFiles", r"C:\Program Files"),
        ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ("LOCALAPPDATA", r"C:\Users\u\AppData\Local"),
    ];
    let x86 = windows_machine(&vars, &[r"C:\Program Files (x86)\Git\bin\bash.exe"]);
    assert_eq!(
        shell_on(&x86, None).as_deref(),
        Some(r"C:\Program Files (x86)\Git\bin\bash.exe")
    );
    let local = windows_machine(
        &vars,
        &[r"C:\Users\u\AppData\Local\Programs\Git\bin\bash.exe"],
    );
    assert_eq!(
        shell_on(&local, None).as_deref(),
        Some(r"C:\Users\u\AppData\Local\Programs\Git\bin\bash.exe")
    );
}

#[test]
fn windows_shell_finds_bash_one_or_two_levels_above_git_on_path() {
    let cmd = windows_machine(
        &[("PATH", r"C:\Windows\System32;D:\Git\cmd")],
        &[
            r"C:\Windows\System32\bash.exe",
            r"D:\Git\cmd\git.exe",
            r"D:\Git\cmd\..\bin\bash.exe",
        ],
    );
    assert_eq!(
        shell_on(&cmd, None).as_deref(),
        Some(r"D:\Git\cmd\..\bin\bash.exe")
    );
    let mingw = windows_machine(
        &[("PATH", r"E:\Git\mingw64\bin")],
        &[
            r"E:\Git\mingw64\bin\git.exe",
            r"E:\Git\mingw64\bin\..\..\bin\bash.exe",
        ],
    );
    assert_eq!(
        shell_on(&mingw, None).as_deref(),
        Some(r"E:\Git\mingw64\bin\..\..\bin\bash.exe")
    );
}

#[test]
fn windows_shell_finds_git_installed_by_scoop() {
    let scoop_set = windows_machine(
        &[("SCOOP", r"D:\scoop"), ("USERPROFILE", r"C:\Users\u")],
        &[
            r"D:\scoop\apps\git\current\bin\bash.exe",
            r"C:\Users\u\scoop\apps\git\current\bin\bash.exe",
        ],
    );
    assert_eq!(
        shell_on(&scoop_set, None).as_deref(),
        Some(r"D:\scoop\apps\git\current\bin\bash.exe")
    );
    let scoop_unset = windows_machine(
        &[("USERPROFILE", r"C:\Users\u")],
        &[r"C:\Users\u\scoop\apps\git\current\bin\bash.exe"],
    );
    assert_eq!(
        shell_on(&scoop_unset, None).as_deref(),
        Some(r"C:\Users\u\scoop\apps\git\current\bin\bash.exe")
    );
}

#[test]
fn windows_shell_skips_wsl_launchers_on_path() {
    let path = r"C:\WINDOWS\system32;c:/windows/Sysnative;C:\Users\u\AppData\Local\Microsoft\WindowsApps;D:\msys64\usr\bin";
    let launchers = [
        r"C:\WINDOWS\system32\bash.exe",
        r"c:/windows/Sysnative\bash.exe",
        r"C:\Users\u\AppData\Local\Microsoft\WindowsApps\bash.exe",
    ];
    let mut files = launchers.to_vec();
    files.push(r"D:\msys64\usr\bin\bash.exe");
    let with_msys = windows_machine(&[("PATH", path)], &files);
    assert_eq!(
        shell_on(&with_msys, None).as_deref(),
        Some(r"D:\msys64\usr\bin\bash.exe")
    );
    let only_launchers = windows_machine(&[("PATH", path)], &launchers);
    assert_eq!(shell_on(&only_launchers, None), None);
}

#[test]
fn windows_shell_splits_path_on_semicolons_outside_quotes() {
    let machine = windows_machine(
        &[("PATH", r#""D:\odd;dir";E:\bin"#)],
        &[r"D:\odd;dir\bash.exe"],
    );
    assert_eq!(
        shell_on(&machine, None).as_deref(),
        Some(r"D:\odd;dir\bash.exe")
    );
}

#[test]
fn windows_shell_ignores_empty_variables() {
    let machine = windows_machine(
        &[
            ("ProgramFiles", ""),
            ("SCOOP", ""),
            ("USERPROFILE", ""),
            ("PATH", ""),
        ],
        &[
            r"\Git\bin\bash.exe",
            r"Git\bin\bash.exe",
            r"\scoop\apps\git\current\bin\bash.exe",
        ],
    );
    assert_eq!(shell_on(&machine, None), None);
}

#[test]
fn windows_shell_with_nothing_installed_is_none() {
    let machine = windows_machine(
        &[
            ("ProgramFiles", r"C:\Program Files"),
            ("PATH", r"C:\Windows\System32"),
            ("USERPROFILE", r"C:\Users\u"),
        ],
        &[r"C:\Windows\System32\bash.exe"],
    );
    assert_eq!(shell_on(&machine, None), None);
}

#[test]
fn windows_shell_configured_as_a_name_skips_wsl_launcher_directories() {
    let machine = windows_machine(
        &[
            ("PATH", r"C:\Windows\System32;D:\Git\bin"),
            ("PATHEXT", ".exe"),
        ],
        &[r"C:\Windows\System32\bash.exe", r"D:\Git\bin\bash.exe"],
    );
    assert_eq!(
        shell_on(&machine, Some("bash")).as_deref(),
        Some(r"D:\Git\bin\bash.exe")
    );
    assert_eq!(
        shell_on(&machine, Some("bash.exe")).as_deref(),
        Some(r"D:\Git\bin\bash.exe")
    );
    let only_wsl = windows_machine(
        &[("PATH", r"C:\Windows\System32"), ("PATHEXT", ".exe")],
        &[r"C:\Windows\System32\bash.exe"],
    );
    assert_eq!(shell_on(&only_wsl, Some("bash")), None);
}

#[test]
fn windows_shell_configured_as_a_relative_path_is_none() {
    let relative = [
        r"tools\bash.exe",
        "tools/bash.exe",
        r".\bash.exe",
        r"\tools\bash.exe",
        "/tools/bash.exe",
        r"C:tools\bash.exe",
    ];
    let mut files = relative.to_vec();
    files.push(PROGRAM_FILES_BASH);
    let machine = windows_machine(
        &[("ProgramFiles", r"C:\Program Files"), ("PATH", r"C:\tools")],
        &files,
    );
    for configured in relative {
        assert_eq!(shell_on(&machine, Some(configured)), None, "{configured:?}");
    }
}

#[test]
fn windows_shell_skips_path_directories_that_are_not_absolute() {
    let machine = windows_machine(
        &[
            ("PATH", r".;bin;\bin;C:bin;Git\cmd;;D:\y"),
            ("PATHEXT", ".exe"),
        ],
        &[
            r".\bash.exe",
            r"bin\bash.exe",
            r"\bin\bash.exe",
            r"C:bin\bash.exe",
            r"Git\cmd\git.exe",
            r"Git\cmd\..\bin\bash.exe",
            r"D:\y\bash.exe",
        ],
    );
    assert_eq!(shell_on(&machine, None).as_deref(), Some(r"D:\y\bash.exe"));
    assert_eq!(
        shell_on(&machine, Some("bash")).as_deref(),
        Some(r"D:\y\bash.exe")
    );
}

#[test]
fn windows_shell_skips_install_locations_that_are_not_absolute() {
    let machine = windows_machine(
        &[
            ("ProgramFiles", "Program Files"),
            ("LOCALAPPDATA", r"\Users\u\AppData\Local"),
            ("SCOOP", "scoop"),
        ],
        &[
            r"Program Files\Git\bin\bash.exe",
            r"\Users\u\AppData\Local\Programs\Git\bin\bash.exe",
            r"scoop\apps\git\current\bin\bash.exe",
        ],
    );
    assert_eq!(shell_on(&machine, None), None);
}

#[test]
fn windows_shell_skips_wsl_launchers_written_with_extra_separators_or_dot_segments() {
    let path = concat!(
        r"C:\Windows\\System32;C:\Windows\.\System32;C://Windows//System32//;",
        r"C:\WINDOWS\.\\system32\.;C:\Users\u\AppData\Local\Microsoft\.\WindowsApps",
    );
    let launchers = [
        r"C:\Windows\\System32\bash.exe",
        r"C:\Windows\.\System32\bash.exe",
        "C://Windows//System32//bash.exe",
        r"C:\WINDOWS\.\\system32\.\bash.exe",
        r"C:\Users\u\AppData\Local\Microsoft\.\WindowsApps\bash.exe",
    ];
    let machine = windows_machine(&[("PATH", path), ("PATHEXT", ".exe")], &launchers);
    assert_eq!(shell_on(&machine, None), None);
    assert_eq!(shell_on(&machine, Some("bash")), None);
}

// ───────────────────────────── 找 shell（这台机器） ─────────────────────────────

#[test]
fn find_shell_finds_a_shell_that_exists_on_this_machine() {
    let shell = find_shell(None).expect("this machine has a shell");
    assert!(shell.is_file(), "{shell:?} is a file");
    assert!(shell.is_absolute(), "{shell:?} is absolute");
}

#[test]
fn find_shell_with_a_configured_shell_that_is_nowhere_is_none() {
    assert_eq!(find_shell(Some("definitely-not-a-shell-xyz")), None);
}

#[test]
fn find_shell_with_a_configured_relative_path_is_none() {
    for configured in ["tools/bash", "./bash", "../bash"] {
        assert_eq!(find_shell(Some(configured)), None, "{configured:?}");
    }
}

#[test]
fn shell_cwd_probe_prints_this_systems_path_form() {
    let want = if cfg!(windows) { "pwd -W" } else { "pwd -P" };
    assert_eq!(shell_cwd_probe(), want);
}

#[test]
fn no_shell_message_says_what_to_install_or_configure_on_this_system() {
    let want = if cfg!(windows) {
        NO_SHELL_WINDOWS
    } else {
        NO_SHELL_UNIX
    };
    assert_eq!(no_shell_message(), want);
    assert!(NO_SHELL_WINDOWS.contains("Git for Windows"));
    for text in [NO_SHELL_UNIX, NO_SHELL_WINDOWS] {
        assert!(text.contains("[env.local] shell"), "{text:?}");
    }
}

// ───────────────────────────── 找程序 ─────────────────────────────

#[test]
fn program_candidates_on_windows_try_each_default_pathext_extension_in_order() {
    let dirs = paths(&[r"C:\a", r"D:\b\"]);
    let want = paths(&[
        r"C:\a\npx.COM",
        r"C:\a\npx.EXE",
        r"C:\a\npx.BAT",
        r"C:\a\npx.CMD",
        r"D:\b\npx.COM",
        r"D:\b\npx.EXE",
        r"D:\b\npx.BAT",
        r"D:\b\npx.CMD",
    ]);
    assert_eq!(program_candidates("npx", &dirs, None, true), want);
    assert_eq!(program_candidates("npx", &dirs, Some(" "), true), want);
}

#[test]
fn program_candidates_on_windows_keep_a_lowercase_pathext_as_given() {
    let dirs = paths(&[r"C:\a"]);
    let want = paths(&[r"C:\a\npx.com", r"C:\a\npx.exe"]);
    assert_eq!(
        program_candidates("npx", &dirs, Some(".com; .exe ;;"), true),
        want
    );
}

#[test]
fn program_candidates_on_windows_try_a_name_with_an_extension_as_is_then_with_each_pathext_extension(
) {
    let dirs = paths(&[r"C:\a", r"D:\b"]);
    let want = paths(&[
        r"C:\a\python3.11",
        r"C:\a\python3.11.COM",
        r"C:\a\python3.11.EXE",
        r"C:\a\python3.11.BAT",
        r"C:\a\python3.11.CMD",
        r"D:\b\python3.11",
        r"D:\b\python3.11.COM",
        r"D:\b\python3.11.EXE",
        r"D:\b\python3.11.BAT",
        r"D:\b\python3.11.CMD",
    ]);
    assert_eq!(program_candidates("python3.11", &dirs, None, true), want);
    let npx = program_candidates("npx.cmd", &paths(&[r"C:\a"]), Some(".exe;.cmd"), true);
    assert_eq!(
        npx,
        paths(&[r"C:\a\npx.cmd", r"C:\a\npx.cmd.exe", r"C:\a\npx.cmd.cmd"])
    );
}

#[test]
fn program_candidates_on_windows_never_try_a_name_without_an_extension_as_is() {
    let dirs = paths(&[r"C:\a"]);
    let npx = program_candidates("npx", &dirs, Some(".exe;.cmd"), true);
    assert_eq!(npx, paths(&[r"C:\a\npx.exe", r"C:\a\npx.cmd"]));
    let dotfile = program_candidates(".tool", &dirs, Some(".exe"), true);
    assert_eq!(dotfile, paths(&[r"C:\a\.tool.exe"]));
    let dotted_dir = program_candidates(r"C:\my.dir\npx", &dirs, Some(".exe"), true);
    assert_eq!(dotted_dir, paths(&[r"C:\my.dir\npx.exe"]));
}

#[test]
fn program_candidates_with_a_path_separator_ignore_path() {
    let dirs = paths(&[r"C:\a"]);
    let npx = program_candidates(r"C:\x\npx", &dirs, Some(".exe;.cmd"), true);
    assert_eq!(npx, paths(&[r"C:\x\npx.exe", r"C:\x\npx.cmd"]));
    let with_extension = program_candidates("C:/x/npx.cmd", &dirs, Some(".exe;.cmd"), true);
    assert_eq!(
        with_extension,
        paths(&["C:/x/npx.cmd", "C:/x/npx.cmd.exe", "C:/x/npx.cmd.cmd"])
    );
    let python = program_candidates(r"C:\x\python3.11", &dirs, Some(".exe"), true);
    assert_eq!(python, paths(&[r"C:\x\python3.11", r"C:\x\python3.11.exe"]));
    let share = program_candidates(r"\\server\share\npx", &dirs, Some(".exe"), true);
    assert_eq!(share, paths(&[r"\\server\share\npx.exe"]));
    let unix_dirs = paths(&["/usr/bin"]);
    assert_eq!(
        program_candidates("/opt/x/tool", &unix_dirs, None, false),
        paths(&["/opt/x/tool"])
    );
}

#[test]
fn program_candidates_for_a_relative_name_with_a_separator_are_empty() {
    let windows_dirs = paths(&[r"C:\a"]);
    for name in [
        r"tools\npx",
        "tools/npx.cmd",
        r".\npx",
        r"\tools\npx",
        "/tools/npx",
        r"C:tools\npx",
    ] {
        assert!(
            program_candidates(name, &windows_dirs, Some(".exe"), true).is_empty(),
            "{name:?}"
        );
    }
    let unix_dirs = paths(&["/usr/bin"]);
    for name in ["./tool", "tools/tool", "../tool"] {
        assert!(
            program_candidates(name, &unix_dirs, None, false).is_empty(),
            "{name:?}"
        );
    }
}

#[test]
fn program_candidates_skip_empty_dot_and_relative_directories() {
    let unix_dirs = paths(&["", ".", "bin", "./bin", r"C:\a", "/usr/bin"]);
    assert_eq!(
        program_candidates("npx", &unix_dirs, None, false),
        paths(&["/usr/bin/npx"])
    );
    let windows_dirs = paths(&[
        "",
        ".",
        "bin",
        r"\bin",
        "/bin",
        "C:bin",
        r"C:\a",
        "D:/b",
        r"\\server\share\bin",
    ]);
    let want = paths(&[
        r"C:\a\npx.exe",
        r"D:/b\npx.exe",
        r"\\server\share\bin\npx.exe",
    ]);
    assert_eq!(
        program_candidates("npx", &windows_dirs, Some(".exe"), true),
        want
    );
}

#[test]
fn program_candidates_on_unix_use_the_name_as_is_in_each_path_directory() {
    let dirs = paths(&["/usr/bin", "", "/bin"]);
    assert_eq!(
        program_candidates("npx", &dirs, Some(".exe"), false),
        paths(&["/usr/bin/npx", "/bin/npx"])
    );
    assert_eq!(
        program_candidates("run.sh", &dirs, None, false),
        paths(&["/usr/bin/run.sh", "/bin/run.sh"])
    );
}

#[test]
fn program_candidates_for_an_empty_name_are_empty() {
    let dirs = paths(&["/usr/bin"]);
    assert!(program_candidates("", &dirs, None, false).is_empty());
    assert!(program_candidates("", &dirs, None, true).is_empty());
}

#[test]
fn find_program_finds_a_program_in_a_path_directory() {
    let tmp = TempDir::new("find");
    let file = tmp.path().join(program_file_name("mytool"));
    write_program(&file);
    let found = find_program(
        "mytool",
        Some(tmp.path().as_os_str()),
        Some(OsStr::new(".exe")),
    );
    assert_eq!(found, Some(file));
}

#[test]
fn find_program_with_a_relative_name_that_has_a_separator_is_none() {
    let tmp = TempDir::new("relative-name");
    write_program(&tmp.path().join(program_file_name("mytool")));
    for name in ["sub/mytool", "./mytool", "../mytool"] {
        assert_eq!(
            find_program(name, Some(tmp.path().as_os_str()), Some(OsStr::new(".exe"))),
            None,
            "{name:?}"
        );
    }
}

#[test]
fn find_program_checks_a_name_with_a_separator_directly() {
    let tmp = TempDir::new("direct");
    let file = tmp.path().join(program_file_name("mytool"));
    write_program(&file);
    let name = file.to_str().expect("the temporary path is UTF-8");
    assert_eq!(find_program(name, None, None), Some(file));
}

#[test]
fn find_program_misses_a_program_that_is_nowhere() {
    let tmp = TempDir::new("nowhere");
    assert_eq!(
        find_program(
            "definitely-not-a-program-xyz",
            Some(tmp.path().as_os_str()),
            None
        ),
        None
    );
    assert_eq!(
        find_program("definitely-not-a-program-xyz", None, None),
        None
    );
}

#[test]
fn find_program_skips_a_file_without_an_execute_bit() {
    if cfg!(windows) {
        // Windows 上没有执行位（能不能执行看扩展名），这条只在 Unix 上查。
        return;
    }
    let first = TempDir::new("noexec");
    let second = TempDir::new("exec");
    let plain = first.path().join("mytool");
    fs::write(&plain, b"#!/bin/sh\n").expect("write the plain file");
    set_mode(&plain, 0o644);
    write_program(&second.path().join("mytool"));
    let path = std::env::join_paths([first.path(), second.path()]).expect("join PATH");
    assert_eq!(
        find_program("mytool", Some(path.as_os_str()), None),
        Some(second.path().join("mytool"))
    );
}

// ───────────────────────────── 子进程的环境变量 ─────────────────────────────

#[test]
fn env_allowed_in_the_unix_list_is_case_sensitive_with_lc_as_a_prefix() {
    let allowed = [
        "PATH",
        "HOME",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "TERM",
        "TMPDIR",
        "USER",
        "SHELL",
        "HTTP_PROXY",
        "https_proxy",
        "ALL_PROXY",
        "no_proxy",
    ];
    for name in allowed {
        assert!(env_allowed_in(name, &[], UNIX_ENV, false), "{name:?}");
    }
    let refused = [
        "Path",
        "path",
        "lc_all",
        "LC",
        "LCALL",
        "SystemRoot",
        "Http_Proxy",
        "AWS_SECRET_ACCESS_KEY",
        "",
    ];
    for name in refused {
        assert!(!env_allowed_in(name, &[], UNIX_ENV, false), "{name:?}");
    }
}

#[test]
fn env_allowed_in_the_windows_list_ignores_case() {
    let allowed = [
        "PATH",
        "Path",
        "path",
        "PATHEXT",
        "SystemRoot",
        "SYSTEMROOT",
        "windir",
        "ComSpec",
        "ProgramFiles(x86)",
        "programfiles(x86)",
        "LC_ALL",
        "lc_all",
        "USERPROFILE",
        "HOME",
        "TERM",
        "https_proxy",
        "No_Proxy",
    ];
    for name in allowed {
        assert!(env_allowed_in(name, &[], WINDOWS_ENV, true), "{name:?}");
    }
    let refused = [
        "TMPDIR",
        "USER",
        "SHELL",
        "ProgramFiles(x86)_X",
        "AWS_SECRET_ACCESS_KEY",
        "",
    ];
    for name in refused {
        assert!(!env_allowed_in(name, &[], WINDOWS_ENV, true), "{name:?}");
    }
}

#[test]
fn env_allowed_in_adds_extra_names_exactly() {
    let extra = vec!["MY_TOKEN".to_string(), "FOO*".to_string()];
    assert!(env_allowed_in("MY_TOKEN", &extra, UNIX_ENV, false));
    assert!(!env_allowed_in("MY_TOKEN2", &extra, UNIX_ENV, false));
    assert!(!env_allowed_in("my_token", &extra, UNIX_ENV, false));
    assert!(env_allowed_in("my_token", &extra, WINDOWS_ENV, true));
    assert!(!env_allowed_in("FOOBAR", &extra, UNIX_ENV, false));
    assert!(env_allowed_in("FOO*", &extra, UNIX_ENV, false));
}

#[test]
fn env_allowed_uses_the_running_systems_list_and_case_rule() {
    assert!(env_allowed("PATH", &[]));
    assert!(env_allowed("HTTPS_PROXY", &[]));
    assert_eq!(env_allowed("SystemRoot", &[]), cfg!(windows));
    assert_eq!(env_allowed("Path", &[]), cfg!(windows));
    assert_eq!(env_allowed("TMPDIR", &[]), !cfg!(windows));
    assert!(!env_allowed("AWS_SECRET_ACCESS_KEY", &[]));
    assert!(env_allowed(
        "AWS_SECRET_ACCESS_KEY",
        &["AWS_SECRET_ACCESS_KEY".to_string()]
    ));
}

// ───────────────────────────── 改名和落盘 ─────────────────────────────

#[test]
fn expand_home_table() {
    let home = Path::new("/h");
    let cases = [
        ("~", Some("/h")),
        ("~/a/b", Some("/h/a/b")),
        ("~x/a", None),
        ("a/~", None),
        ("./~/a", None),
        ("", None),
    ];
    for (index, (input, expected)) in cases.iter().enumerate() {
        assert_eq!(
            expand_home(input, Some(home)),
            expected.map(str::to_string),
            "row {}",
            index + 1
        );
    }
    assert_eq!(expand_home("~/a", None), None);
    if cfg!(windows) {
        assert_eq!(expand_home("~\\a", Some(home)), Some("/h\\a".to_string()));
    }
}

#[test]
fn windows_rename_retries_access_denied_sharing_and_lock_violations_only() {
    for code in [5, 32, 33] {
        assert!(
            windows_rename_should_retry(Some(code), io::ErrorKind::Other),
            "code {code}"
        );
    }
    for code in [2, 3, 17, 80, 183, 1224] {
        assert!(
            !windows_rename_should_retry(Some(code), io::ErrorKind::PermissionDenied),
            "code {code}"
        );
    }
    assert!(windows_rename_should_retry(
        None,
        io::ErrorKind::PermissionDenied
    ));
    assert!(!windows_rename_should_retry(None, io::ErrorKind::NotFound));
}

#[tokio::test]
async fn rename_replace_replaces_an_existing_file() {
    let tmp = TempDir::new("rename");
    let from = tmp.path().join("new.tmp");
    let to = tmp.path().join("file.txt");
    fs::write(&from, b"new").expect("write the new file");
    fs::write(&to, b"old").expect("write the old file");
    rename_replace(&from, &to)
        .await
        .expect("rename over the old file");
    assert_eq!(fs::read(&to).expect("read the result"), b"new");
    assert!(!from.exists());
}

#[tokio::test]
async fn rename_replace_of_a_missing_source_is_not_found() {
    let tmp = TempDir::new("rename-missing");
    let error = rename_replace(&tmp.path().join("missing"), &tmp.path().join("to"))
        .await
        .expect_err("the source does not exist");
    assert_eq!(error.kind(), io::ErrorKind::NotFound);
}

#[tokio::test]
async fn sync_dir_succeeds_on_a_real_directory() {
    let tmp = TempDir::new("sync");
    fs::write(tmp.path().join("f"), b"x").expect("write a file");
    sync_dir(tmp.path()).await.expect("sync the directory");
}
