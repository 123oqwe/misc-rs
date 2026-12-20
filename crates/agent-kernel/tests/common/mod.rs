//! 测试公共件：向量运行器、golden 日志检查、差异函数。
//!
//! 数据在 `tests/data/`：`vectors/*.json` 和 `golden/v1/*.jsonl`。
//! 运行器不在第一条失败处停：把所有失败收集起来，最后一次 `panic!`，消息里列全。

#![allow(dead_code)]

use std::collections::BTreeSet;
use std::fs;
use std::io::ErrorKind;

use agent_kernel::prelude::{Deserialize, Serialize};
use agent_kernel::{
    decide, evolve, status, truncate, view, Block, Effect, Event, EventBody, Input, Reject, State,
    Step, ToolOutcome, TruncateLimits, TruncateMode,
};
use serde_json::{json, Value};

/// 测试数据的根目录。
pub const DATA: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data");

/// 检查的严格程度。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    /// 能反序列化就行（运行器用）。
    Read,
    /// 还要读了再写和原值相等，且不许出现内核不认识的种类（`Unknown`）。
    Strict,
}

/// decide 向量的期望：原样的 JSON，比的时候按值比。
pub enum Expect {
    /// 接受。
    Accepted {
        /// 期望的事件（JSON 数组）。
        events: Value,
        /// 期望的 effect（JSON 数组）。
        effects: Value,
    },
    /// 拒绝：期望的拒绝码。
    Rejected(Value),
}

/// 读好的一条 decide 向量。
pub struct DecideVector {
    /// 先折叠进状态的事件。
    pub given: Vec<Event>,
    /// 要 decide 的输入。
    pub input: Input,
    /// decide 的时间。
    pub now_ms: u64,
    /// 期望。
    pub expect: Expect,
}

/// 读好的一条 evolve 向量。
pub struct EvolveVector {
    /// 要折叠的事件。
    pub given: Vec<Event>,
    /// 期望的状态（原样的 JSON）。
    pub expect_state: Value,
}

/// 读好的一条 view 向量。
pub struct ViewVector {
    /// 日志。
    pub given: Vec<Event>,
    /// 视图截到哪条 seq。
    pub upto: u64,
    /// 期望的视图（原样的 JSON 数组）。
    pub expect_view: Value,
}

/// 读好的一条 truncate 向量。
pub struct TruncateVector {
    /// 要截断的文字。
    pub text: String,
    /// 上限。
    pub limits: TruncateLimits,
    /// 截断方式。
    pub mode: TruncateMode,
    /// 期望的结果（原样的 JSON：`{text, truncated}`）。
    pub expect: Value,
}

// ---------- 运行器 ----------

/// 跑 `vectors/<file>` 里的 decide 向量。
pub fn run_decide_vectors(file: &str) {
    run_vectors(file, check_decide);
}

/// 跑 `vectors/<file>` 里的 evolve 向量。
pub fn run_evolve_vectors(file: &str) {
    run_vectors(file, check_evolve);
}

/// 跑 `vectors/<file>` 里的 view 向量。
pub fn run_view_vectors(file: &str) {
    run_vectors(file, check_view);
}

/// 跑 `vectors/<file>` 里的 truncate 向量。
pub fn run_truncate_vectors(file: &str) {
    run_vectors(file, check_truncate);
}

/// 检查 `golden/v1/<name>.jsonl`：读写一致、seq 连续；折叠后的状态、视图、对外状态和 `<name>.expect.json` 一致。
pub fn run_golden(name: &str) {
    let log_rel = format!("golden/v1/{name}.jsonl");
    let expect_rel = format!("golden/v1/{name}.expect.json");
    let text = read_text(&log_rel).unwrap_or_else(|err| panic!("{err}"));
    let (log, mut failures) = read_log(&log_rel, &text);
    if log.is_empty() {
        failures.push(format!("{log_rel}：没有事件"));
    }
    let expect = read_text(&expect_rel).and_then(|text| {
        serde_json::from_str::<Value>(&text)
            .map_err(|err| format!("{expect_rel} 不是合法 JSON：{err}"))
    });
    match expect {
        Err(err) => failures.push(err),
        Ok(expect) => {
            let state = fold(&log);
            match expect.get("state") {
                Some(want) => compare(&mut failures, "state", want, &state),
                None => failures.push(format!("{expect_rel}：缺少 state")),
            }
            match (expect.get("view"), expect.get("upto")) {
                (Some(want), Some(upto)) => match upto.as_u64() {
                    Some(upto) => compare(&mut failures, "view", want, &view(&log, upto)),
                    None => failures.push(format!("{expect_rel}：upto 应为非负整数，实际 {upto}")),
                },
                (Some(_), None) | (None, Some(_)) => {
                    failures.push(format!("{expect_rel}：view 和 upto 要一起给"));
                }
                (None, None) => failures.push(format!("{expect_rel}：缺少 view 和 upto")),
            }
            match expect.get("status") {
                Some(want) => compare(&mut failures, "status", want, &status(&state)),
                None => failures.push(format!("{expect_rel}：缺少 status")),
            }
        }
    }
    finish(&log_rel, failures);
}

/// 列出 `tests/data/<sub>` 下扩展名为 `ext`（不带点）的文件名，排序。目录不存在返回空。
pub fn list_data(sub: &str, ext: &str) -> Vec<String> {
    let dir = format!("{DATA}/{sub}");
    let entries = match fs::read_dir(&dir) {
        Ok(entries) => entries,
        Err(err) if err.kind() == ErrorKind::NotFound => return Vec::new(),
        Err(err) => panic!("读不了目录 {dir}：{err}"),
    };
    let mut names = Vec::new();
    for entry in entries {
        let path = entry
            .unwrap_or_else(|err| panic!("读不了目录 {dir}：{err}"))
            .path();
        if path.is_file() && path.extension().is_some_and(|found| found == ext) {
            if let Some(name) = path.file_name().and_then(|name| name.to_str()) {
                names.push(name.to_string());
            }
        }
    }
    names.sort();
    names
}

/// 两个值相等返回 None；不等时给出第一处不同的路径（例如 `events[1].body.stop`）和那里的期望、实际，各一行。
pub fn diff(root: &str, expected: &Value, actual: &Value) -> Option<String> {
    let mut path = String::from(root);
    let (want, got) = first_diff(&mut path, Some(expected), Some(actual))?;
    let shown = if path.is_empty() {
        "（根）"
    } else {
        path.as_str()
    };
    Some(format!(
        "在 {shown} 不同\n    期望: {}\n    实际: {}",
        show(want),
        show(got)
    ))
}

// ---------- 读数据 ----------

/// 读 `tests/data/<rel>` 的全文。
pub fn read_text(rel: &str) -> Result<String, String> {
    let path = format!("{DATA}/{rel}");
    fs::read_to_string(&path).map_err(|err| format!("读不了 {path}：{err}"))
}

/// 读一个向量文件（相对 `tests/data/`）：JSON 数组，或 `{"vectors": [...]}`。空也算错。
pub fn load_vectors(rel: &str) -> Result<Vec<Value>, String> {
    let text = read_text(rel)?;
    let doc: Value =
        serde_json::from_str(&text).map_err(|err| format!("{rel} 不是合法 JSON：{err}"))?;
    let list = match doc {
        Value::Array(items) => items,
        Value::Object(mut map) => match map.remove("vectors") {
            Some(Value::Array(items)) => items,
            _ => return Err(format!("{rel}：对象里要有 vectors 数组")),
        },
        _ => return Err(format!("{rel}：应为数组或 {{\"vectors\": [...]}}")),
    };
    if list.is_empty() {
        return Err(format!("{rel}：没有向量"));
    }
    Ok(list)
}

/// 失败消息里的向量名：`name`，有 `rule` 就带上；没有名字用序号。
pub fn vector_label(raw: &Value, index: usize) -> String {
    let name = raw
        .get("name")
        .and_then(Value::as_str)
        .map_or_else(|| format!("#{index}"), String::from);
    match raw.get("rule").and_then(Value::as_str) {
        Some(rule) => format!("{name}（{rule}）"),
        None => name,
    }
}

/// 读一份 jsonl 日志：每行是一条事件或一批事件（数组），空行跳过。
/// 每条事件要读了再写和原行一致、不是 `Unknown`；seq 从 1 起连续。返回读出的事件和全部问题。
pub fn read_log(label: &str, text: &str) -> (Vec<Event>, Vec<String>) {
    let mut events = Vec::new();
    let mut problems = Vec::new();
    let mut next_seq: u64 = 1;
    for (index, line) in text.lines().enumerate() {
        let line_no = index.saturating_add(1);
        if line.trim().is_empty() {
            continue;
        }
        let value: Value = match serde_json::from_str(line) {
            Ok(value) => value,
            Err(err) => {
                problems.push(format!("{label}:{line_no}：不是合法 JSON：{err}"));
                continue;
            }
        };
        let (items, batch) = match value {
            Value::Array(items) => (items, true),
            object @ Value::Object(_) => (vec![object], false),
            other => {
                problems.push(format!(
                    "{label}:{line_no}：应为事件或事件数组，实际 {other}"
                ));
                continue;
            }
        };
        for (i, item) in items.iter().enumerate() {
            let path = if batch {
                format!("{label}:{line_no}[{i}]")
            } else {
                format!("{label}:{line_no}")
            };
            match read_event(Mode::Strict, &path, item) {
                Ok(event) => {
                    if event.seq != next_seq {
                        problems.push(format!("{path}：seq 应为 {next_seq}，实际 {}", event.seq));
                    }
                    next_seq = event.seq.saturating_add(1);
                    events.push(event);
                }
                Err(err) => problems.push(err),
            }
        }
    }
    (events, problems)
}

/// 读一条 decide 向量：`{name, rule, given, input, now_ms, expect}`。出错时返回这条向量的全部问题。
pub fn parse_decide(mode: Mode, raw: &Value) -> Result<DecideVector, Vec<String>> {
    let mut errors = Vec::new();
    text_field(raw, "name", &mut errors);
    text_field(raw, "rule", &mut errors);
    let given = list(raw, "", "given", &mut errors, |path, item| {
        read_event(mode, path, item)
    });
    let input = field(raw, "", "input", &mut errors)
        .and_then(|value| keep(read_input(mode, "input", value), &mut errors));
    let now_ms = u64_field(raw, "now_ms", &mut errors);
    let expect = parse_expect(mode, raw, &mut errors);
    match (given, input, now_ms, expect) {
        (Some(given), Some(input), Some(now_ms), Some(expect)) if errors.is_empty() => {
            Ok(DecideVector {
                given,
                input,
                now_ms,
                expect,
            })
        }
        _ => Err(errors),
    }
}

/// 读一条 evolve 向量：`{name, given, expect_state}`。Strict 下 `expect_state` 也要能读成 `State` 且读写一致。
pub fn parse_evolve(mode: Mode, raw: &Value) -> Result<EvolveVector, Vec<String>> {
    let mut errors = Vec::new();
    text_field(raw, "name", &mut errors);
    let given = list(raw, "", "given", &mut errors, |path, item| {
        read_event(mode, path, item)
    });
    let expect_state = field(raw, "", "expect_state", &mut errors).cloned();
    if let (Mode::Strict, Some(state)) = (mode, &expect_state) {
        keep(read::<State>(mode, "expect_state", state), &mut errors);
    }
    match (given, expect_state) {
        (Some(given), Some(expect_state)) if errors.is_empty() => Ok(EvolveVector {
            given,
            expect_state,
        }),
        _ => Err(errors),
    }
}

/// 读一条 view 向量：`{name, given, upto, expect_view}`。
pub fn parse_view(mode: Mode, raw: &Value) -> Result<ViewVector, Vec<String>> {
    let mut errors = Vec::new();
    text_field(raw, "name", &mut errors);
    let given = list(raw, "", "given", &mut errors, |path, item| {
        read_event(mode, path, item)
    });
    let upto = u64_field(raw, "upto", &mut errors);
    let expect_view = field(raw, "", "expect_view", &mut errors).cloned();
    if let Some(listed) = &expect_view {
        if !listed.is_array() {
            errors.push(format!("expect_view：应为数组，实际 {listed}"));
        }
    }
    match (given, upto, expect_view) {
        (Some(given), Some(upto), Some(expect_view)) if errors.is_empty() => Ok(ViewVector {
            given,
            upto,
            expect_view,
        }),
        _ => Err(errors),
    }
}

/// 读一条 truncate 向量：`{name, text, limits, mode, expect}`，`expect` 是 `{text, truncated}`。
pub fn parse_truncate(mode: Mode, raw: &Value) -> Result<TruncateVector, Vec<String>> {
    let mut errors = Vec::new();
    text_field(raw, "name", &mut errors);
    let text = text_field(raw, "text", &mut errors);
    let limits = field(raw, "", "limits", &mut errors)
        .and_then(|value| keep(read::<TruncateLimits>(mode, "limits", value), &mut errors));
    let how = field(raw, "", "mode", &mut errors)
        .and_then(|value| keep(read::<TruncateMode>(mode, "mode", value), &mut errors));
    let expect = field(raw, "", "expect", &mut errors).cloned();
    if let Some(expect) = &expect {
        let shaped = expect.get("text").is_some_and(Value::is_string)
            && expect.get("truncated").is_some_and(Value::is_boolean);
        if !shaped {
            errors.push(format!(
                "expect：应为 {{text: 字符串, truncated: 布尔}}，实际 {expect}"
            ));
        }
    }
    match (text, limits, how, expect) {
        (Some(text), Some(limits), Some(how), Some(expect)) if errors.is_empty() => {
            Ok(TruncateVector {
                text,
                limits,
                mode: how,
                expect,
            })
        }
        _ => Err(errors),
    }
}

/// 把 `value` 读成 `T`；Strict 下再写回去和原值比。出错信息带路径。
pub fn read<T>(mode: Mode, path: &str, value: &Value) -> Result<T, String>
where
    T: for<'de> Deserialize<'de> + Serialize,
{
    let parsed: T = serde_json::from_value(value.clone())
        .map_err(|err| format!("{path}：读不成 {}：{err}", short_type::<T>()))?;
    if mode == Mode::Strict {
        let back = to_json(&parsed).map_err(|err| format!("{path}：{err}"))?;
        if let Some(found) = diff(path, value, &back) {
            return Err(format!("读了再写和原值不一样，{found}"));
        }
    }
    Ok(parsed)
}

/// 读一条事件；Strict 下事件种类和其中的块都不许是 `Unknown`。
pub fn read_event(mode: Mode, path: &str, value: &Value) -> Result<Event, String> {
    let event: Event = read(mode, path, value)?;
    if mode == Mode::Strict {
        if let Some(what) = unknown_in_event(&event) {
            return Err(format!("{path}：{what}"));
        }
    }
    Ok(event)
}

/// 读一条输入；Strict 下其中的块都不许是 `Unknown`。
pub fn read_input(mode: Mode, path: &str, value: &Value) -> Result<Input, String> {
    let input: Input = read(mode, path, value)?;
    if mode == Mode::Strict {
        if let Some(what) = unknown_in_input(&input) {
            return Err(format!("{path}：{what}"));
        }
    }
    Ok(input)
}

/// 从空状态起把事件逐条折叠进去。
pub fn fold(events: &[Event]) -> State {
    events.iter().fold(State::new(), evolve)
}

/// 有失败就一次 `panic!`，列出全部。
pub fn finish(label: &str, failures: Vec<String>) {
    if !failures.is_empty() {
        panic!(
            "{label}：{} 处不通过\n{}",
            failures.len(),
            failures.join("\n")
        );
    }
}

// ---------- 内部 ----------

/// 逐条跑一个向量文件；文件读不了、形状不对或为空直接失败。
fn run_vectors(file: &str, check: fn(&Value) -> Result<(), String>) {
    let label = format!("vectors/{file}");
    let vectors = load_vectors(&label).unwrap_or_else(|err| panic!("{err}"));
    let failures: Vec<String> = vectors
        .iter()
        .enumerate()
        .filter_map(|(index, raw)| {
            check(raw)
                .err()
                .map(|message| format!("[{}] {message}", vector_label(raw, index)))
        })
        .collect();
    finish(&label, failures);
}

pub fn check_decide(raw: &Value) -> Result<(), String> {
    let vector = parse_decide(Mode::Read, raw).map_err(|errors| errors.join("\n    "))?;
    let state = fold(&vector.given);
    match (vector.expect, decide(&state, vector.input, vector.now_ms)) {
        (
            Expect::Accepted { events, effects },
            Step::Accepted {
                events: got_events,
                effects: got_effects,
            },
        ) => {
            let problems: Vec<String> = [
                diff("events", &events, &to_json(&got_events)?),
                diff("effects", &effects, &to_json(&got_effects)?),
            ]
            .into_iter()
            .flatten()
            .collect();
            if problems.is_empty() {
                Ok(())
            } else {
                Err(problems.join("\n"))
            }
        }
        (Expect::Rejected(code), Step::Rejected(reject)) => {
            diff("rejected", &code, &to_json(&reject)?).map_or(Ok(()), Err)
        }
        (Expect::Accepted { .. }, Step::Rejected(reject)) => Err(format!(
            "期望接受，实际拒绝\n    期望: accepted\n    实际: rejected {}",
            to_json(&reject)?
        )),
        (Expect::Rejected(code), Step::Accepted { events, effects }) => Err(format!(
            "期望拒绝，实际接受\n    期望: rejected {code}\n    实际: accepted，{} 条事件、{} 个 effect",
            events.len(),
            effects.len()
        )),
    }
}

pub fn check_evolve(raw: &Value) -> Result<(), String> {
    let vector = parse_evolve(Mode::Read, raw).map_err(|errors| errors.join("\n    "))?;
    let state = fold(&vector.given);
    diff("state", &vector.expect_state, &to_json(&state)?).map_or(Ok(()), Err)
}

/// 每条向量先用整段日志算一遍。`given` 里有 seq 不超过 `upto` 的 `Compacted` 时，再用后缀算一遍：后缀从 seq 等于
/// `k + 1` 的那条起（`k` 是最后一条这样的 `Compacted` 的 `upto`）。两遍都必须等于 `expect_view`。
pub fn check_view(raw: &Value) -> Result<(), String> {
    let vector = parse_view(Mode::Read, raw).map_err(|errors| errors.join("\n    "))?;
    let entries = view(&vector.given, vector.upto);
    if let Some(found) = diff("view", &vector.expect_view, &to_json(&entries)?) {
        return Err(found);
    }
    let compacted = vector
        .given
        .iter()
        .rev()
        .find_map(|event| match &event.body {
            EventBody::Compacted { upto, .. } if event.seq <= vector.upto => Some(*upto),
            _ => None,
        });
    let Some(k) = compacted else {
        return Ok(());
    };
    let first = k.saturating_add(1);
    let Some(start) = vector.given.iter().position(|event| event.seq == first) else {
        return Err(format!("given 里没有 seq 为 {first} 的事件，取不出后缀"));
    };
    let entries = view(&vector.given[start..], vector.upto);
    let root = format!("view（后缀从 seq {first} 起）");
    diff(&root, &vector.expect_view, &to_json(&entries)?).map_or(Ok(()), Err)
}

pub fn check_truncate(raw: &Value) -> Result<(), String> {
    let vector = parse_truncate(Mode::Read, raw).map_err(|errors| errors.join("\n    "))?;
    let got = truncate(&vector.text, &vector.limits, vector.mode);
    let actual = json!({"text": got.text, "truncated": got.truncated});
    diff("truncate", &vector.expect, &actual).map_or(Ok(()), Err)
}

/// decide 向量的 `expect`：正好有 `accepted{events, effects}` 和 `rejected` 中的一个。
fn parse_expect(mode: Mode, raw: &Value, errors: &mut Vec<String>) -> Option<Expect> {
    let expect = field(raw, "", "expect", errors)?;
    match (expect.get("accepted"), expect.get("rejected")) {
        (Some(accepted), None) => {
            let parent = "expect.accepted";
            let events = list(accepted, parent, "events", errors, |path, item| {
                read_event(mode, path, item)
            });
            let effects = list(accepted, parent, "effects", errors, |path, item| {
                read::<Effect>(mode, path, item)
            });
            events.zip(effects)?;
            Some(Expect::Accepted {
                events: accepted.get("events")?.clone(),
                effects: accepted.get("effects")?.clone(),
            })
        }
        (None, Some(code)) => {
            keep(read::<Reject>(mode, "expect.rejected", code), errors)?;
            Some(Expect::Rejected(code.clone()))
        }
        (Some(_), Some(_)) | (None, None) => {
            errors.push(format!(
                "expect：应正好有 accepted 和 rejected 中的一个，实际 {expect}"
            ));
            None
        }
    }
}

/// 取 `raw` 的一个字段；没有就记一条错。
fn field<'a>(
    raw: &'a Value,
    parent: &str,
    key: &str,
    errors: &mut Vec<String>,
) -> Option<&'a Value> {
    let found = raw.get(key);
    if found.is_none() {
        errors.push(format!("{}：缺这个字段", join(parent, key)));
    }
    found
}

/// 取一个字符串字段。
fn text_field(raw: &Value, key: &str, errors: &mut Vec<String>) -> Option<String> {
    let value = field(raw, "", key, errors)?;
    let text = value.as_str().map(String::from);
    if text.is_none() {
        errors.push(format!("{key}：应为字符串，实际 {value}"));
    }
    text
}

/// 取一个非负整数字段。
fn u64_field(raw: &Value, key: &str, errors: &mut Vec<String>) -> Option<u64> {
    let value = field(raw, "", key, errors)?;
    let number = value.as_u64();
    if number.is_none() {
        errors.push(format!("{key}：应为非负整数，实际 {value}"));
    }
    number
}

/// 取一个数组字段，逐个用 `reader` 读；有一个读不了就返回 None（问题全记下）。
fn list<T>(
    raw: &Value,
    parent: &str,
    key: &str,
    errors: &mut Vec<String>,
    reader: impl Fn(&str, &Value) -> Result<T, String>,
) -> Option<Vec<T>> {
    let path = join(parent, key);
    let value = field(raw, parent, key, errors)?;
    let Some(items) = value.as_array() else {
        errors.push(format!("{path}：应为数组，实际 {value}"));
        return None;
    };
    let mut out = Vec::new();
    let mut ok = true;
    for (index, item) in items.iter().enumerate() {
        match reader(&format!("{path}[{index}]"), item) {
            Ok(parsed) => out.push(parsed),
            Err(err) => {
                errors.push(err);
                ok = false;
            }
        }
    }
    ok.then_some(out)
}

/// `Ok` 取出来；`Err` 记下，返回 None。
fn keep<T>(result: Result<T, String>, errors: &mut Vec<String>) -> Option<T> {
    match result {
        Ok(value) => Some(value),
        Err(err) => {
            errors.push(err);
            None
        }
    }
}

fn join(parent: &str, key: &str) -> String {
    if parent.is_empty() {
        key.to_string()
    } else {
        format!("{parent}.{key}")
    }
}

fn to_json<T: Serialize>(value: &T) -> Result<Value, String> {
    serde_json::to_value(value).map_err(|err| format!("写不成 JSON：{err}"))
}

/// 把实际值写成 JSON，和期望比；不同就记一条。
fn compare<T: Serialize>(failures: &mut Vec<String>, root: &str, want: &Value, actual: &T) {
    match to_json(actual) {
        Ok(got) => failures.extend(diff(root, want, &got)),
        Err(err) => failures.push(format!("{root}：{err}")),
    }
}

fn short_type<T>() -> &'static str {
    let full = std::any::type_name::<T>();
    full.rsplit("::").next().unwrap_or(full)
}

fn show(value: Option<&Value>) -> String {
    match value {
        Some(value) => value.to_string(),
        None => String::from("（没有）"),
    }
}

/// 找第一处不同；`path` 一路追加，返回时停在那一处。对象按键名排序找。
fn first_diff<'a>(
    path: &mut String,
    expected: Option<&'a Value>,
    actual: Option<&'a Value>,
) -> Option<(Option<&'a Value>, Option<&'a Value>)> {
    match (expected, actual) {
        (Some(Value::Object(want)), Some(Value::Object(got))) => {
            let keys: BTreeSet<&String> = want.keys().chain(got.keys()).collect();
            for key in keys {
                let mark = path.len();
                if !path.is_empty() {
                    path.push('.');
                }
                path.push_str(key);
                if let Some(found) = first_diff(path, want.get(key), got.get(key)) {
                    return Some(found);
                }
                path.truncate(mark);
            }
            None
        }
        (Some(Value::Array(want)), Some(Value::Array(got))) => {
            for index in 0..want.len().max(got.len()) {
                let mark = path.len();
                path.push_str(&format!("[{index}]"));
                if let Some(found) = first_diff(path, want.get(index), got.get(index)) {
                    return Some(found);
                }
                path.truncate(mark);
            }
            None
        }
        _ if expected == actual => None,
        _ => Some((expected, actual)),
    }
}

/// 事件里内核不认识的种类：事件体或其中的块是 `Unknown`。
fn unknown_in_event(event: &Event) -> Option<String> {
    match &event.body {
        EventBody::Unknown(raw) => Some(format!("内核不认识的事件种类 {}", kind_of(raw))),
        EventBody::Inbound { content, .. }
        | EventBody::AssistantMessage { content, .. }
        | EventBody::ToolResult { content, .. } => unknown_block(content),
        EventBody::Compacted { summary, .. } => unknown_block(summary),
        EventBody::SessionStarted { .. }
        | EventBody::ToolStarted { .. }
        | EventBody::Suspended { .. }
        | EventBody::Resumed { .. }
        | EventBody::Usage(_)
        | EventBody::Custom { .. }
        | EventBody::Ended {} => None,
    }
}

/// 输入里内核不认识的块。
fn unknown_in_input(input: &Input) -> Option<String> {
    match input {
        Input::Send { inbound, .. } => unknown_block(&inbound.content),
        Input::Prepared {
            injected,
            compaction,
            ..
        } => injected
            .iter()
            .find_map(|draft| unknown_block(&draft.content))
            .or_else(|| {
                compaction
                    .as_ref()
                    .and_then(|done| unknown_block(&done.summary))
            }),
        Input::ModelDone { content, .. } => unknown_block(content),
        Input::ToolDone { outcome, .. } => match outcome {
            ToolOutcome::Ok { content, .. } | ToolOutcome::Error { content } => {
                unknown_block(content)
            }
            ToolOutcome::Unknown { .. } => None,
        },
        Input::Resume { .. }
        | Input::Cancel { .. }
        | Input::Recover
        | Input::PrepareFailed { .. }
        | Input::ModelFailed { .. }
        | Input::Gated { .. }
        | Input::CustomEmit { .. } => None,
    }
}

fn unknown_block(blocks: &[Block]) -> Option<String> {
    blocks
        .iter()
        .enumerate()
        .find_map(|(index, block)| match block {
            Block::Unknown(raw) => Some(format!(
                "第 {index} 个块是内核不认识的块种类 {}",
                kind_of(raw)
            )),
            Block::Text { .. }
            | Block::Image { .. }
            | Block::ToolCall { .. }
            | Block::Thinking { .. }
            | Block::Ref { .. }
            | Block::Gone { .. }
            | Block::Opaque { .. } => None,
        })
}

fn kind_of(raw: &Value) -> String {
    match raw.get("type") {
        Some(kind) => kind.to_string(),
        None => String::from("（没有 type）"),
    }
}
