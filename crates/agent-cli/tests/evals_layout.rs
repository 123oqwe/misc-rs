use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

/// 仓库根下的 `evals/` 目录（R1-17，第 1 节）。
fn evals_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../evals")
}

/// `evals/basic/` 目录。
fn basic_dir() -> PathBuf {
    evals_root().join("basic")
}

/// `evals/scenarios/` 目录。
fn scenarios_dir() -> PathBuf {
    evals_root().join("scenarios")
}

/// 读文件的全部文字，去掉 `\r`。
fn read_stripped(path: &Path) -> String {
    fs::read_to_string(path).unwrap().replace('\r', "")
}

/// 给出 root 下的题目目录名，按名字排序。
fn task_dirs_in(root: &Path) -> Vec<String> {
    let mut names: Vec<String> = fs::read_dir(root)
        .unwrap()
        .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
        .filter(|name| root.join(name).is_dir())
        .collect();
    names.sort();
    names
}

/// `evals/basic/` 下的题目目录名，按名字排序。
fn task_dirs() -> Vec<String> {
    task_dirs_in(&basic_dir())
}

/// 20 道题的名字，按名字排序。
const TASKS: [&str; 20] = [
    "append-line",
    "count-lines",
    "create-hello",
    "csv-column",
    "delete-file",
    "edit-settings",
    "find-largest",
    "fix-python-bug",
    "fix-typo",
    "grep-errors",
    "json-field",
    "make-dirs",
    "python-function",
    "read-answer",
    "rename-file",
    "replace-word",
    "shell-script",
    "sort-names",
    "sum-numbers",
    "unique-lines",
];

/// 有 `files/` 目录的 16 道题。
const WITH_FILES: [&str; 16] = [
    "read-answer",
    "count-lines",
    "replace-word",
    "append-line",
    "sort-names",
    "fix-typo",
    "json-field",
    "sum-numbers",
    "rename-file",
    "delete-file",
    "find-largest",
    "fix-python-bug",
    "csv-column",
    "unique-lines",
    "grep-errors",
    "edit-settings",
];

/// 目录下（递归，含子目录）有没有至少一个文件。
fn has_file_recursive(dir: &Path) -> bool {
    let Ok(entries) = fs::read_dir(dir) else {
        return false;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        if path.is_file() {
            return true;
        }
        if path.is_dir() && has_file_recursive(&path) {
            return true;
        }
    }
    false
}

/// 检查一个题目目录的 `task.md`：一行、以换行结尾、第一个字符不是空白。
fn assert_task_md_one_line(path: &Path, label: &str) {
    let text = read_stripped(path);
    assert!(!text.is_empty(), "{label}: task.md is empty");
    assert!(
        text.ends_with('\n'),
        "{label}: task.md must end with one newline"
    );
    let line = &text[..text.len() - 1];
    assert!(
        !line.contains('\n'),
        "{label}: task.md has more than one line"
    );
    assert!(!line.is_empty(), "{label}: task.md is a single empty line");
    let first = line.chars().next().unwrap();
    assert!(
        !first.is_whitespace(),
        "{label}: task.md starts with whitespace"
    );
}

/// 检查一个题目目录的 `check.sh`：头两行固定，且不含 `/tmp`、`curl`、`wget`。
fn assert_check_sh(path: &Path, label: &str) {
    let text = read_stripped(path);
    assert!(
        text.starts_with("#!/bin/sh\nset -e\n"),
        "{label}: check.sh wrong header"
    );
    assert!(!text.contains("/tmp"), "{label}: check.sh contains /tmp");
    assert!(!text.contains("curl"), "{label}: check.sh contains curl");
    assert!(!text.contains("wget"), "{label}: check.sh contains wget");
}

/// 检查题目目录的条目只有 `task.md`、`check.sh`、`files`，且前两个一定在。
fn assert_task_entries(dir: &Path, label: &str) -> Vec<String> {
    let mut entries: Vec<String> = fs::read_dir(dir)
        .unwrap()
        .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
        .collect();
    entries.sort();
    for entry in &entries {
        assert!(
            entry == "task.md" || entry == "check.sh" || entry == "files",
            "{label}: unexpected entry {entry:?}"
        );
    }
    assert!(
        entries.iter().any(|e| e == "task.md"),
        "{label}: no task.md"
    );
    assert!(
        entries.iter().any(|e| e == "check.sh"),
        "{label}: no check.sh"
    );
    entries
}

/// 第二套评测 12 道题的名字，按名字排序。
const SCENARIOS: [&str; 12] = [
    "collect-todos",
    "edit-one-section",
    "extract-module",
    "fix-then-test",
    "long-instructions",
    "merge-config",
    "missing-input",
    "multi-turn-constraint",
    "preserve-format",
    "rename-function",
    "retry-after-error",
    "sum-csv-columns",
];

/// 有 `files/` 的 11 道题（multi-turn-constraint 没有输入文件）。
const SCENARIO_WITH_FILES: [&str; 11] = [
    "collect-todos",
    "edit-one-section",
    "extract-module",
    "fix-then-test",
    "long-instructions",
    "merge-config",
    "missing-input",
    "preserve-format",
    "rename-function",
    "retry-after-error",
    "sum-csv-columns",
];

#[test]
fn twenty_tasks() {
    assert_eq!(task_dirs(), TASKS);
}

#[test]
fn scenarios_layout() {
    assert_eq!(task_dirs_in(&scenarios_dir()), SCENARIOS);
    let mut with_files: Vec<&str> = Vec::new();
    for name in SCENARIOS {
        let dir = scenarios_dir().join(name);
        let label = format!("scenario {name}");
        let entries = assert_task_entries(&dir, &label);
        if entries.iter().any(|e| e == "files") {
            with_files.push(name);
            assert!(
                has_file_recursive(&dir.join("files")),
                "scenario {name}: files/ has no file"
            );
        }
        assert_task_md_one_line(&dir.join("task.md"), &label);
        assert_check_sh(&dir.join("check.sh"), &label);
    }
    let mut expected: Vec<&str> = SCENARIO_WITH_FILES.to_vec();
    expected.sort();
    with_files.sort();
    assert_eq!(with_files, expected);
}

#[test]
fn task_dir_entries() {
    let mut with_files: Vec<&str> = Vec::new();
    for name in TASKS {
        let dir = basic_dir().join(name);
        let entries = assert_task_entries(&dir, &format!("task {name}"));
        if entries.iter().any(|e| e == "files") {
            with_files.push(name);
        }
    }
    let mut expected: Vec<&str> = WITH_FILES.to_vec();
    expected.sort();
    with_files.sort();
    assert_eq!(with_files, expected);

    for &name in &with_files {
        let files_dir = basic_dir().join(name).join("files");
        assert!(
            has_file_recursive(&files_dir),
            "task {name}: files/ has no file"
        );
    }

    let read_answer_files = basic_dir().join("read-answer").join("files");
    let first_level: Vec<String> = fs::read_dir(&read_answer_files)
        .unwrap()
        .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
        .collect();
    assert_eq!(first_level, vec!["notes".to_string()]);
    assert!(
        read_answer_files.join("notes").join("answer.txt").is_file(),
        "read-answer: files/notes/answer.txt missing"
    );

    for &name in &with_files {
        if name == "read-answer" {
            continue;
        }
        let files_dir = basic_dir().join(name).join("files");
        let has_first_level_file = fs::read_dir(&files_dir)
            .unwrap()
            .any(|entry| entry.unwrap().path().is_file());
        assert!(
            has_first_level_file,
            "task {name}: files/ first level has no file"
        );
    }
}

#[test]
fn task_md_one_line() {
    for name in TASKS {
        let label = format!("task {name}");
        assert_task_md_one_line(&basic_dir().join(name).join("task.md"), &label);
    }
}

#[test]
fn check_sh_header() {
    for name in TASKS {
        let label = format!("task {name}");
        assert_check_sh(&basic_dir().join(name).join("check.sh"), &label);
    }
}

#[test]
fn run_sh_usage() {
    let text = read_stripped(&evals_root().join("run.sh"));
    assert!(
        text.starts_with("#!/bin/sh\n"),
        "run.sh must start with #!/bin/sh"
    );
    assert!(
        text.lines()
            .any(|line| line == r#"  echo "usage: evals/run.sh <suite>" >&2"#),
        "run.sh missing the usage line"
    );
    assert!(
        text.contains(r#"echo "total $passed/$total""#),
        "run.sh missing the total line"
    );
}

#[test]
fn run_sh_writes_jsonl_fields() {
    let text = read_stripped(&evals_root().join("run.sh"));
    for needle in [
        r#""task""#,
        r#""agent""#,
        r#""run""#,
        r#""exit""#,
        r#""timed_out""#,
        r#""check""#,
        r#""seconds""#,
        r#""cost_micros""#,
        r#""model_calls""#,
        r#""tool_calls""#,
        r#""input_tokens""#,
        r#""output_tokens""#,
        r#""provider_error""#,
        r#""outside_changes""#,
        r#""outside_paths""#,
    ] {
        assert!(text.contains(needle), "run.sh missing {needle}");
    }
}

#[test]
fn allowed_changes_lists_every_task() {
    let text = read_stripped(&evals_root().join("allowed_changes.txt"));
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(lines.len(), 32);
    for (line, task) in lines.iter().take(20).zip(TASKS) {
        let mut words = line.split_whitespace();
        assert_eq!(words.next(), Some(task), "first word of {line:?}");
        assert!(words.next().is_some(), "line {line:?} has no file");
    }
    for (line, task) in lines.iter().skip(20).zip(SCENARIOS) {
        let mut words = line.split_whitespace();
        assert_eq!(words.next(), Some(task), "first word of {line:?}");
        assert!(words.next().is_some(), "line {line:?} has no file");
    }
}

#[test]
fn run_sh_agents() {
    let text = read_stripped(&evals_root().join("run.sh"));
    for needle in [
        "for name in $agent; do",
        r#"case "$name" in"#,
        "openagent|pi|none) ;;",
        "--profile evals",
        r#"printf 'default = "allow"\n'"#,
        "--provider deepseek",
        "--tools read,bash,edit,write",
        "PI_OFFLINE=1",
        "model=${EVAL_MODEL:-deepseek-flash}",
        "runs=${EVAL_RUNS:-3}",
    ] {
        assert!(text.contains(needle), "run.sh missing {needle:?}");
    }
}

fn find_python() -> PathBuf {
    for name in ["python3", "python"] {
        let found = agent_runtime::os::find_program(
            name,
            std::env::var_os("PATH").as_deref(),
            std::env::var_os("PATHEXT").as_deref(),
        );
        if let Some(path) = found {
            let ok = Command::new(&path)
                .args([
                    "-c",
                    "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)",
                ])
                .output()
                .map(|out| out.status.success())
                .unwrap_or(false);
            if ok {
                return path;
            }
        }
    }
    panic!("install Python 3 to run this test");
}

#[test]
fn report_gate_rules() {
    let python = find_python();
    let report = evals_root().join("report.py");
    let fixtures = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures");
    let ok_file = fixtures.join("evals_gate_ok.jsonl");
    let ok = Command::new(&python)
        .arg("-I")
        .arg(&report)
        .arg("--gate")
        .arg(&ok_file)
        .output()
        .expect("run report.py");
    assert!(ok.status.success(), "evals_gate_ok should exit 0: {ok:?}");
    let cases = [
        ("evals_gate_pi_zero.jsonl", "pi passed no task"),
        ("evals_gate_unequal_runs.jsonl", "run counts differ"),
        ("evals_gate_check_error.jsonl", "check error"),
        ("evals_gate_provider_errors.jsonl", "invalid run"),
        ("evals_gate_below_ratio.jsonl", "below 90%"),
    ];
    for (name, needle) in cases {
        let file = fixtures.join(name);
        let out = Command::new(&python)
            .arg("-I")
            .arg(&report)
            .arg("--gate")
            .arg(&file)
            .output()
            .expect("run report.py");
        assert_eq!(out.status.code(), Some(1), "{name}: {out:?}");
        let mut text = String::from_utf8_lossy(&out.stdout).into_owned();
        text.push_str(&String::from_utf8_lossy(&out.stderr));
        assert!(
            text.contains(needle),
            "{name}: missing {needle:?} in {text}"
        );
    }
}
