//! 模拟测试（3.10）：固定种子的随机输入 × 崩溃点，逐步查 I1–I14。

mod common;

use std::collections::{BTreeMap, BTreeSet};

use agent_kernel::{
    conflicts, decide, evolve, view, Block, CallDecision, CallId, CallInfo, CallState, Compaction,
    Concurrency, Decision, Effect, EffectClass, Event, EventBody, FailClass, GateItem, GateOutcome,
    InboundDraft, Input, InterruptCause, Labels, Limits, Names, Origin, Phase, ResultStatus,
    ResumeCause, Seq, SessionId, State, Step, StopCause, StopReason, StopWhy, SuspendReason,
    ToolOutcome, Usage, ViewEntry, LOG_VERSION,
};
use common::{fold, list_data, read_log, read_text};
use serde_json::{json, Value};

/// SplitMix64，照 spec `{#sim}`。
struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: u64) -> u64 {
        self.next() % n
    }
    fn chance(&mut self, pct: u64) -> bool {
        self.below(100) < pct
    }
}

/// 用量 `u(c)`。
fn usage(c: u64) -> Usage {
    Usage {
        model: "m".into(),
        served_by: "m".into(),
        input_tokens: 10,
        output_tokens: 5,
        cache_read: 0,
        cache_write: 0,
        context_used: 15,
        context_window: 1000,
        cost_micros: c,
        call: None,
    }
}

/// 一个 `Text` 块。
fn text(s: &str) -> Block {
    Block::Text { text: s.into() }
}

/// 事件里 `ToolStarted` 的调用。
fn tool_started(event: &Event) -> Option<&CallId> {
    match &event.body {
        EventBody::ToolStarted { call, .. } => Some(call),
        _ => None,
    }
}

/// 事件里 `ToolResult` 的调用。
fn tool_result(event: &Event) -> Option<&CallId> {
    match &event.body {
        EventBody::ToolResult { call, .. } => Some(call),
        _ => None,
    }
}

/// 内容里的 `ToolCall` 编号，按内容里的顺序。
fn tool_call_ids(content: &[Block]) -> Vec<CallId> {
    content
        .iter()
        .filter_map(|block| match block {
            Block::ToolCall { id, .. } => Some(id.clone()),
            _ => None,
        })
        .collect()
}

/// 批里 `Running` 的调用。
fn running_calls(state: &State) -> Vec<CallId> {
    state
        .batch
        .as_ref()
        .map(|b| {
            b.calls
                .iter()
                .filter(|c| c.state == CallState::Running)
                .map(|c| c.id.clone())
                .collect()
        })
        .unwrap_or_default()
}

/// 批里 `Pending` 的调用。
fn pending_calls(state: &State) -> Vec<CallId> {
    state
        .batch
        .as_ref()
        .map(|b| {
            b.calls
                .iter()
                .filter(|c| c.state == CallState::Pending)
                .map(|c| c.id.clone())
                .collect()
        })
        .unwrap_or_default()
}

/// 回报带着的用量（`ModelDone` 一定带，别的看 `usage`）。
fn input_usage_cost(input: &Input) -> Option<u64> {
    match input {
        Input::ModelDone { usage, .. } => Some(usage.cost_micros),
        Input::Prepared { usage, .. }
        | Input::PrepareFailed { usage, .. }
        | Input::ModelFailed { usage, .. }
        | Input::ToolDone { usage, .. } => usage.as_ref().map(|u| u.cost_micros),
        _ => None,
    }
}

/// 事件里的 `InterruptCause` 去掉出错文字（I6）。
fn interrupt_to_stop(cause: &InterruptCause) -> StopCause {
    match cause {
        InterruptCause::Cancelled => StopCause::Cancelled,
        InterruptCause::Crashed => StopCause::Crashed,
        InterruptCause::Failed { class, .. } => StopCause::Failed { class: *class },
    }
}

/// `a` 是不是 `b` 的前缀。
fn is_prefix(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Array(x), Value::Array(y)) => {
            x.len() <= y.len() && x.iter().zip(y.iter()).all(|(p, q)| p == q)
        }
        _ => a == b,
    }
}

/// I6 的占位替换：把一个块换成只留种类的最小形式。
fn replace_block(block: &Value) -> Value {
    if block.get("type").and_then(Value::as_str) == Some("ToolCall") {
        json!({
            "type": "ToolCall",
            "id": block.get("id").cloned().unwrap_or(Value::Null),
            "name": block.get("name").cloned().unwrap_or(Value::Null),
            "args": Value::Null,
        })
    } else {
        json!({"type": "Gone", "reason": "Erased"})
    }
}

/// I6 的占位替换：把一条事件换成只留种类的最小形式。
fn replace_event(event: &Event) -> Event {
    let mut value = serde_json::to_value(event).unwrap();
    {
        let body = value
            .get_mut("body")
            .and_then(Value::as_object_mut)
            .unwrap();
        for key in ["content", "summary"] {
            if let Some(blocks) = body.get_mut(key).and_then(Value::as_array_mut) {
                for block in blocks.iter_mut() {
                    *block = replace_block(block);
                }
            }
        }
        if body.get("type").and_then(Value::as_str) == Some("Custom") {
            body.insert("data".into(), Value::Null);
        }
    }
    if let Some(message) = value.pointer_mut("/body/reason/cause/message") {
        *message = Value::String(String::new());
    }
    serde_json::from_value(value).unwrap()
}

/// I6：占位替换后折叠出的状态不变，对三个固定输入 `decide` 结果不变。
fn i6_verify(log: &[Event], now_ms: u64) -> Result<(), String> {
    let replaced: Vec<Event> = log.iter().map(replace_event).collect();
    let a = fold(log);
    let b = fold(&replaced);
    if a != b {
        return Err("占位替换后折叠出的状态不同".into());
    }
    let inputs = [
        Input::Recover,
        Input::Resume {
            cause: ResumeCause::Continue,
        },
        Input::Cancel {
            mode: agent_kernel::CancelMode::Now,
        },
    ];
    for input in inputs {
        let r1 = decide(&a, input.clone(), now_ms);
        let r2 = decide(&b, input.clone(), now_ms);
        if r1 != r2 {
            return Err("占位替换后 decide 结果不同".into());
        }
    }
    Ok(())
}

/// 一次模拟运行。
struct Sim {
    seed: u64,
    rng: Rng,
    log: Vec<Event>,
    state: State,
    inflight: Vec<(Effect, bool)>,
    now: u64,
    step_no: u64,
    shadow_cost: u64,
    had_cancel: bool,
    had_crash: bool,
    crashes: u32,
    recovered: BTreeSet<CallId>,
    approved_ofs: BTreeSet<Seq>,
    prev_call_model: Option<(Seq, Value)>,
    concurrency: BTreeMap<CallId, Concurrency>,
    force_crash: Option<bool>,
}

impl Sim {
    fn new(seed: u64) -> Sim {
        Sim {
            seed,
            rng: Rng(seed),
            log: Vec::new(),
            state: State::new(),
            inflight: Vec::new(),
            now: 1_700_000_000_000,
            step_no: 0,
            shadow_cost: 0,
            had_cancel: false,
            had_crash: false,
            crashes: 0,
            recovered: BTreeSet::new(),
            approved_ofs: BTreeSet::new(),
            prev_call_model: None,
            concurrency: BTreeMap::new(),
            force_crash: None,
        }
    }

    fn check(&self, ok: bool, name: &str, desc: impl Into<String>) {
        if !ok {
            panic!(
                "seed {} step {}: {}: {}",
                self.seed,
                self.step_no,
                name,
                desc.into()
            );
        }
    }

    /// 一次运行：造第一条事件，走随机步，收尾，做 I6。
    fn run(&mut self) {
        // 模拟器每次运行都设了有限的步数和花费上限，对应 I13 里「设了步数上限就在有限步内停稳」那一句。
        let limits = Limits {
            max_steps: Some(2 + self.rng.below(4) as u32),
            max_cost_micros: Some(50 + self.rng.below(200)),
        };
        let names = Names {
            model: "m".into(),
            effort: None,
            env: "local".into(),
            compactor: "summary".into(),
            tools: vec!["read".into(), "edit".into()],
            extensions: Vec::new(),
            profile: "default".into(),
            role: None,
        };
        let first = Event {
            v: LOG_VERSION,
            seq: 1,
            at_ms: self.now,
            body: EventBody::SessionStarted {
                session: SessionId("s1".into()),
                root: "/work".into(),
                names,
                limits,
                labels: Labels::new(),
            },
        };
        self.log.push(first.clone());
        self.state = evolve(State::new(), &first);

        let steps = 10 + self.rng.below(61);
        for i in 0..steps {
            self.step_no = i + 1;
            if !self.inflight.is_empty() && self.rng.chance(60) {
                let idx = self.rng.below(self.inflight.len() as u64) as usize;
                let (effect, aborted) = self.inflight.remove(idx);
                let (input, requeue) = self.make_reply(&effect, aborted);
                self.step(input, true);
                if requeue {
                    self.inflight.push((effect, aborted));
                }
            } else if self.crashes < 3 && self.rng.chance(4) {
                self.crash();
            } else {
                let input = self.make_caller_input();
                self.step(input, true);
            }
        }
        self.finish_run();
        self.i6_check();
    }

    /// 走一步：`decide` 一次，逐步检查，抽崩溃点，落盘并放 effect。返回落盘的事件。
    fn step(&mut self, input: Input, allow_crash: bool) -> Vec<Event> {
        self.now += 1;
        let before = self.state.clone();
        let decided = decide(&self.state, input.clone(), self.now);
        let again = decide(&self.state, input.clone(), self.now);
        self.check(decided == again, "I5", "同一输入 decide 两次结果不同");
        self.check(self.state == before, "I5", "decide 改了状态");

        let (events, effects) = match &decided {
            Step::Accepted { events, effects } => (events.clone(), effects.clone()),
            Step::Rejected(_) => (Vec::new(), Vec::new()),
        };
        let mut log2 = self.log.clone();
        log2.extend(events.iter().cloned());
        let state2 = events.iter().fold(before.clone(), evolve);

        self.record_concurrency(&input);
        self.record_approval(&input, &before, &decided);
        self.check_step(&before, &input, &decided, &events, &effects, &log2, &state2);

        if events.is_empty() && effects.is_empty() {
            return Vec::new();
        }
        if allow_crash {
            if let Some(after_write) = self.force_crash.take() {
                if !after_write {
                    self.crash();
                    return Vec::new();
                }
                self.log = log2;
                self.state = state2;
                self.commit_approval(&input, &decided);
                self.post_write(&before, &input);
                self.crash();
                return Vec::new();
            }
            let r = self.rng.below(100);
            if r < 3 {
                self.crash();
                return Vec::new();
            }
            if r < 6 {
                self.log = log2;
                self.state = state2;
                self.commit_approval(&input, &decided);
                self.post_write(&before, &input);
                self.crash();
                return Vec::new();
            }
        }
        self.log = log2;
        self.state = state2;
        self.commit_approval(&input, &decided);
        self.post_write(&before, &input);
        self.apply_effects(&effects);
        events
    }

    /// 逐步检查（I1–I14）。
    #[allow(
        clippy::too_many_arguments,
        reason = "参数一一对应 spec 逐步检查表要看的输入、前后状态、事件、effect 和写完的日志"
    )]
    fn check_step(
        &self,
        before: &State,
        input: &Input,
        decided: &Step,
        events: &[Event],
        effects: &[Effect],
        log2: &[Event],
        state2: &State,
    ) {
        if matches!(&before.phase, Phase::Ended) {
            self.check(
                matches!(decided, Step::Rejected(agent_kernel::Reject::Ended)),
                "END",
                "Ended 后应拒 Ended",
            );
        }

        for (expected, event) in (before.last_seq + 1..).zip(events.iter()) {
            self.check(
                event.seq == expected,
                "I8",
                format!("seq 应为 {expected}，实际 {}", event.seq),
            );
            self.check(event.v == LOG_VERSION, "I8", "v 不是 LOG_VERSION");
            self.check(event.at_ms == self.now, "I8", "at_ms 不是 now");
        }

        for effect in effects {
            if let Effect::Exec { call } = effect {
                let started = log2.iter().any(|e| tool_started(e) == Some(call));
                self.check(started, "I1", format!("Exec {call:?} 之前没有 ToolStarted"));
            }
        }

        let mut started: BTreeSet<&CallId> = self.log.iter().filter_map(tool_started).collect();
        for event in events {
            if let EventBody::ToolStarted { call, .. } = &event.body {
                self.check(
                    !started.contains(call),
                    "I2",
                    format!("调用 {call:?} 开始两次"),
                );
                started.insert(call);
            }
        }

        let mut results: BTreeSet<&CallId> = self.log.iter().filter_map(tool_result).collect();
        for event in events {
            if let EventBody::ToolResult { call, .. } = &event.body {
                self.check(
                    !results.contains(call),
                    "ONE_RESULT",
                    format!("调用 {call:?} 有两条结果"),
                );
                results.insert(call);
            }
        }

        for effect in effects {
            if let Effect::Exec { call } = effect {
                self.check(
                    !self.recovered.contains(call),
                    "I3",
                    "恢复后的调用又发 Exec",
                );
            }
        }
        for event in events {
            if let EventBody::ToolStarted { call, .. } = &event.body {
                self.check(
                    !self.recovered.contains(call),
                    "I3",
                    "恢复后的调用又 ToolStarted",
                );
            }
        }

        let mut stopped = matches!(
            &before.phase,
            Phase::AwaitApproval { .. } | Phase::Stopped { .. } | Phase::Ended
        );
        for event in events {
            match &event.body {
                EventBody::Suspended { .. } | EventBody::Ended {} => stopped = true,
                EventBody::Resumed { .. } => stopped = false,
                EventBody::ToolStarted { .. } => {
                    self.check(!stopped, "I10", "停着时落了 ToolStarted");
                }
                _ => {}
            }
        }
        if stopped {
            for effect in effects {
                self.check(
                    matches!(effect, Effect::Abort),
                    "I10",
                    "停着时发了非 Abort 的 effect",
                );
            }
        }

        let before_not_ended = !matches!(&before.phase, Phase::Ended);
        if let Some(cost) = input_usage_cost(input).filter(|_| before_not_ended) {
            self.check(
                matches!(decided, Step::Accepted { .. }),
                "I14",
                "带用量的回报被拒绝",
            );
            let usages: Vec<&Usage> = events
                .iter()
                .filter_map(|e| match &e.body {
                    EventBody::Usage(u) => Some(u),
                    _ => None,
                })
                .collect();
            self.check(usages.len() == 1, "I14", "应恰好一条 Usage");
            if let Some(u) = usages.first() {
                self.check(u.cost_micros == cost, "I14", "Usage.cost 不等于输入");
                if let Input::ToolDone { call, .. } = input {
                    self.check(
                        u.call.as_ref() == Some(call),
                        "I14",
                        "ToolDone 的 Usage.call 不对",
                    );
                }
            }
        } else {
            let has_usage = events
                .iter()
                .any(|e| matches!(&e.body, EventBody::Usage(_)));
            self.check(!has_usage, "I14", "非用量输入不应落 Usage");
        }

        let mut last_inbound: Seq = 0;
        let mut last_upto: Seq = 0;
        let mut open: Vec<CallId> = Vec::new();
        let mut cuts: BTreeSet<Seq> = BTreeSet::new();
        for event in log2 {
            match &event.body {
                EventBody::Inbound { .. } => last_inbound = event.seq,
                EventBody::AssistantMessage { content, upto, .. } => {
                    last_upto = *upto;
                    let ids = tool_call_ids(content);
                    if ids.is_empty() {
                        if last_inbound <= *upto {
                            cuts.insert(event.seq);
                        }
                    } else {
                        open = ids;
                    }
                }
                EventBody::ToolResult { call, .. } => {
                    let was_open = !open.is_empty();
                    open.retain(|c| c != call);
                    if was_open && open.is_empty() && last_inbound <= last_upto {
                        cuts.insert(event.seq);
                    }
                }
                EventBody::Compacted { upto, .. } => {
                    self.check(
                        cuts.contains(upto),
                        "I11",
                        format!("压缩切点 {upto} 不在合法切点里"),
                    );
                    cuts.retain(|s| *s > *upto);
                }
                _ => {}
            }
        }

        let mut seen: BTreeSet<&str> = BTreeSet::new();
        for event in log2 {
            if let EventBody::Inbound {
                request_id: Some(rid),
                ..
            } = &event.body
            {
                self.check(!seen.contains(rid.as_str()), "RID", "request_id 出现两次");
                seen.insert(rid.as_str());
            }
        }

        for effect in effects {
            if let Effect::Gate { calls, .. } = effect {
                let pending = pending_calls(state2);
                self.check(
                    calls == &pending,
                    "GATE_CALLS",
                    "Gate.calls 不等于 Pending 调用",
                );
            }
        }

        let running = running_calls(state2);
        for (i, a) in running.iter().enumerate() {
            for b in &running[i + 1..] {
                if let (Some(ca), Some(cb)) = (self.concurrency.get(a), self.concurrency.get(b)) {
                    self.check(!conflicts(ca, cb), "CONFLICT", "运行中的调用互相冲突");
                }
            }
        }

        if let Phase::Stopped { why } = &state2.phase {
            let relevant = matches!(why, StopWhy::Budget { .. } | StopWhy::Interrupted { .. });
            if relevant {
                let found = log2.iter().find(|e| e.seq == state2.epoch);
                match found {
                    Some(Event {
                        body: EventBody::Suspended { reason },
                        ..
                    }) => {
                        let ok = match (reason, why) {
                            (SuspendReason::Budget { kind: k }, StopWhy::Budget { kind: k2 }) => {
                                k == k2
                            }
                            (
                                SuspendReason::Interrupted { cause },
                                StopWhy::Interrupted { cause: c2 },
                            ) => interrupt_to_stop(cause) == *c2,
                            _ => false,
                        };
                        self.check(ok, "EPOCH_OF", "Suspended 的原因对不上");
                    }
                    _ => self.check(false, "EPOCH_OF", "epoch 处不是 Suspended"),
                }
            }
        }
    }

    /// 写日志之后：折叠比对（I5）和影子用量（I14）。
    fn post_write(&mut self, before: &State, input: &Input) {
        let folded = fold(&self.log);
        self.check(folded == self.state, "I5", "fold 不等于逐条 evolve 的状态");
        if let Some(cost) =
            input_usage_cost(input).filter(|_| !matches!(&before.phase, Phase::Ended))
        {
            self.shadow_cost = self.shadow_cost.saturating_add(cost);
        }
        self.check(
            self.state.cost_micros == self.shadow_cost,
            "I14",
            "影子合计不等于 state.cost_micros",
        );
    }

    /// 放 effect；`CallModel` 进 inflight 前查 I12、I9、I7。
    fn apply_effects(&mut self, effects: &[Effect]) {
        for effect in effects {
            match effect {
                Effect::Abort => {
                    for (_, aborted) in &mut self.inflight {
                        *aborted = true;
                    }
                }
                Effect::CallModel { upto, .. } => {
                    self.check_call_model(*upto);
                    self.inflight.push((effect.clone(), false));
                }
                _ => self.inflight.push((effect.clone(), false)),
            }
        }
    }

    fn check_call_model(&mut self, upto: Seq) {
        let last_seq = self.log.last().map(|e| e.seq).unwrap_or(0);
        self.check(
            upto == last_seq,
            "I12",
            format!("upto {upto} 不是日志最后一条 seq {last_seq}"),
        );
        let v = serde_json::to_value(view(&self.log, upto)).unwrap();
        if let Some(last) = v.as_array().and_then(|a| a.last()) {
            self.check(
                last.get("type").and_then(Value::as_str) != Some("Assistant"),
                "I12",
                "视图以 Assistant 结尾",
            );
        }
        let entries = v.as_array().unwrap();
        for (i, entry) in entries.iter().enumerate() {
            if entry.get("type").and_then(Value::as_str) == Some("Assistant") {
                let ids: Vec<String> = entry
                    .get("content")
                    .and_then(Value::as_array)
                    .map(|blocks| {
                        blocks
                            .iter()
                            .filter(|b| b.get("type").and_then(Value::as_str) == Some("ToolCall"))
                            .filter_map(|b| b.get("id").and_then(Value::as_str).map(str::to_string))
                            .collect()
                    })
                    .unwrap_or_default();
                for (k, id) in ids.iter().enumerate() {
                    match entries.get(i + 1 + k) {
                        Some(result) => {
                            self.check(
                                result.get("type").and_then(Value::as_str) == Some("ToolResult"),
                                "I9",
                                "Assistant 后面不是 ToolResult",
                            );
                            self.check(
                                result.get("call").and_then(Value::as_str) == Some(id.as_str()),
                                "I9",
                                "ToolResult 的 call 顺序不符",
                            );
                        }
                        None => self.check(false, "I9", "Assistant 的工具调用缺少结果"),
                    }
                }
            }
        }
        if let Some((p, pv)) = &self.prev_call_model {
            let between = self.log.iter().any(
                |e| matches!(&e.body, EventBody::Compacted { .. } if e.seq > *p && e.seq <= upto),
            );
            if !between {
                self.check(is_prefix(pv, &v), "I7", "视图不是上一次的前缀");
            }
        }
        self.prev_call_model = Some((upto, v));
    }

    /// 记下 Gated 里 Allow 的并发类别。
    fn record_concurrency(&mut self, input: &Input) {
        if let Input::Gated { outcomes, .. } = input {
            for item in outcomes {
                if let GateOutcome::Allow { info, .. } = &item.outcome {
                    self.concurrency
                        .insert(item.call.clone(), info.concurrency.clone());
                }
            }
        }
    }

    /// I4：被接受的批准 `of` 是当前 susp_seq，且没被接受过。
    fn record_approval(&mut self, input: &Input, before: &State, decided: &Step) {
        let Input::Resume {
            cause: ResumeCause::Approval { of, .. },
        } = input
        else {
            return;
        };
        if !matches!(decided, Step::Accepted { .. }) {
            return;
        }
        self.check(
            matches!(&before.phase, Phase::AwaitApproval { susp_seq } if susp_seq == of),
            "I4",
            "被接受的 of 不等于当前 susp_seq",
        );
        self.check(!self.approved_ofs.contains(of), "I4", "of 被重复批准");
    }

    /// 落盘之后才把被接受的 `of` 记进 `approved_ofs`；P0 不记。
    fn commit_approval(&mut self, input: &Input, decided: &Step) {
        let Input::Resume {
            cause: ResumeCause::Approval { of, .. },
        } = input
        else {
            return;
        };
        if !matches!(decided, Step::Accepted { .. }) {
            return;
        }
        self.approved_ofs.insert(*of);
    }

    /// 从 golden 的 `approval_exec` 前 5 条起步，批准时强制在落盘前或落盘后崩溃，再重答一次。
    fn replay_approval_after_crash(commit_first: bool) {
        const REL: &str = "golden/v1/approval_exec.jsonl";
        let text = read_text(REL).unwrap_or_else(|err| panic!("{err}"));
        let (log, problems) = read_log(REL, &text);
        if !problems.is_empty() {
            panic!("{REL}: {}", problems.join("\n"));
        }
        let mut sim = Sim::new(1);
        sim.log = log.into_iter().take(5).collect();
        sim.state = fold(&sim.log);
        sim.now = 1_700_000_000_100;
        sim.shadow_cost = sim.state.cost_micros;
        let approval = Input::Resume {
            cause: ResumeCause::Approval {
                of: 5,
                decisions: vec![CallDecision {
                    call: CallId("c3_0".into()),
                    decision: Decision::Approve { edited_args: None },
                }],
            },
        };
        sim.force_crash = Some(commit_first);
        sim.step(approval.clone(), true);
        let second = sim.step(approval, false);
        if commit_first {
            assert!(second.is_empty());
            assert_eq!(sim.approved_ofs, BTreeSet::from([5]));
        } else {
            assert!(!second.is_empty());
        }
    }

    /// 崩溃（P0、P1、P2 共用）：折叠比对、`Recover` 一步、查 I3、做 I6。
    fn crash(&mut self) {
        self.had_crash = true;
        self.crashes += 1;
        self.inflight.clear();
        let folded = fold(&self.log);
        self.check(
            folded == self.state,
            "I5",
            "崩溃后 fold 不等于逐条 evolve 的状态",
        );
        self.state = folded;
        let running = running_calls(&self.state);
        let events = self.step(Input::Recover, false);
        let unknown: Vec<&CallId> = events
            .iter()
            .filter_map(|e| match &e.body {
                EventBody::ToolResult {
                    call,
                    status: ResultStatus::Unknown,
                    ..
                } => Some(call),
                _ => None,
            })
            .collect();
        self.check(
            unknown.len() == running.len(),
            "I3",
            "恢复后 Unknown 结果的条数不对",
        );
        for call in &running {
            let count = unknown.iter().filter(|c| c.0 == call.0).count();
            self.check(
                count == 1,
                "I3",
                format!("调用 {call:?} 恢复后应恰好一条 Unknown 结果"),
            );
            self.recovered.insert(call.clone());
        }
        self.i6_check();
    }

    /// 回报怎么造；返回 `(输入, 是否要把 effect 放回 inflight)`。
    fn make_reply(&mut self, effect: &Effect, aborted: bool) -> (Input, bool) {
        match effect {
            Effect::Prepare { epoch, force, cuts } => {
                if self.rng.chance(85) {
                    let compaction = if *force {
                        cuts.last().map(|upto| Compaction {
                            upto: *upto,
                            summary: vec![text("sum")],
                            labels: Labels::new(),
                        })
                    } else if self.rng.chance(15) {
                        let upto = if cuts.is_empty() || self.rng.chance(10) {
                            0
                        } else {
                            cuts[self.rng.below(cuts.len() as u64) as usize]
                        };
                        Some(Compaction {
                            upto,
                            summary: vec![text("sum")],
                            labels: Labels::new(),
                        })
                    } else {
                        None
                    };
                    let injected = if self.rng.chance(15) {
                        vec![InboundDraft {
                            origin: Origin::Extension { name: "ext".into() },
                            content: vec![text("inj")],
                            labels: Labels::new(),
                        }]
                    } else {
                        Vec::new()
                    };
                    let usage = if compaction.is_some() || self.rng.chance(20) {
                        Some(usage(1 + self.rng.below(10)))
                    } else {
                        None
                    };
                    (
                        Input::Prepared {
                            epoch: *epoch,
                            force: *force,
                            injected,
                            compaction,
                            usage,
                        },
                        false,
                    )
                } else {
                    let usage = if self.rng.chance(50) {
                        Some(usage(1 + self.rng.below(10)))
                    } else {
                        None
                    };
                    (
                        Input::PrepareFailed {
                            epoch: *epoch,
                            message: "hook failed".into(),
                            usage,
                        },
                        false,
                    )
                }
            }
            Effect::CallModel { epoch, upto } => {
                let ok = if aborted {
                    self.rng.chance(50)
                } else {
                    self.rng.chance(80)
                };
                if ok {
                    let k = match self.rng.below(100) {
                        0..=49 => 0,
                        50..=79 => 1,
                        80..=94 => 2,
                        _ => 3,
                    };
                    let mut content = vec![text("a")];
                    for i in 0..k {
                        content.push(Block::ToolCall {
                            id: CallId(format!("p{i}")),
                            name: "t".into(),
                            args: json!({}),
                            raw: None,
                        });
                    }
                    let stop = if k > 0 {
                        StopReason::ToolUse
                    } else {
                        StopReason::EndTurn
                    };
                    (
                        Input::ModelDone {
                            epoch: *epoch,
                            upto: *upto,
                            content,
                            stop,
                            usage: usage(1 + self.rng.below(30)),
                            model: "m".into(),
                            served_by: "m".into(),
                            labels: Labels::new(),
                        },
                        false,
                    )
                } else {
                    let class = if aborted {
                        FailClass::Cancelled
                    } else {
                        match self.rng.below(100) {
                            0..=39 => FailClass::ContextOverflow,
                            40..=79 => FailClass::Transient,
                            80..=84 => FailClass::Overloaded,
                            85..=89 => FailClass::Auth,
                            90..=94 => FailClass::Invalid,
                            _ => FailClass::Refused,
                        }
                    };
                    let usage = if self.rng.chance(50) {
                        Some(usage(1 + self.rng.below(10)))
                    } else {
                        None
                    };
                    (
                        Input::ModelFailed {
                            epoch: *epoch,
                            class,
                            message: "model error".into(),
                            usage,
                        },
                        false,
                    )
                }
            }
            Effect::Gate {
                epoch,
                calls,
                approved,
            } => {
                let mut outcomes: Vec<GateItem> = calls
                    .iter()
                    .map(|call| GateItem {
                        call: call.clone(),
                        outcome: self.random_gate_outcome(false),
                    })
                    .collect();
                for item in &mut outcomes {
                    if approved.contains(&item.call)
                        && matches!(&item.outcome, GateOutcome::Ask { .. })
                    {
                        item.outcome = GateOutcome::Allow {
                            info: CallInfo {
                                concurrency: self.random_concurrency(),
                                effect: EffectClass::ReadOnly,
                                paths: Vec::new(),
                                summary: "s".into(),
                            },
                            reason: "ask".into(),
                        };
                    }
                }
                if self.rng.chance(50) {
                    outcomes.reverse();
                }
                let mut requeue = false;
                if self.rng.chance(5) && !outcomes.is_empty() {
                    let first = outcomes[0].clone();
                    outcomes.push(first);
                    requeue = true;
                }
                (
                    Input::Gated {
                        epoch: *epoch,
                        outcomes,
                    },
                    requeue,
                )
            }
            Effect::Exec { call } => {
                let usage = if self.rng.chance(20) {
                    Some(usage(1 + self.rng.below(5)))
                } else {
                    None
                };
                let outcome = if aborted && self.rng.chance(50) {
                    ToolOutcome::Unknown {
                        note: String::new(),
                    }
                } else {
                    match self.rng.below(100) {
                        0..=69 => ToolOutcome::Ok {
                            content: vec![text("r")],
                            labels: Labels::new(),
                        },
                        70..=84 => ToolOutcome::Error {
                            content: vec![text("e")],
                        },
                        _ => ToolOutcome::Unknown {
                            note: "lost".into(),
                        },
                    }
                };
                (
                    Input::ToolDone {
                        call: call.clone(),
                        outcome,
                        usage,
                    },
                    false,
                )
            }
            Effect::Abort => unreachable!("Abort 不进 inflight"),
        }
    }

    /// 闸门的一个结论。
    fn random_gate_outcome(&mut self, approved: bool) -> GateOutcome {
        match self.rng.below(100) {
            0..=54 => {
                let concurrency = self.random_concurrency();
                GateOutcome::Allow {
                    info: CallInfo {
                        concurrency,
                        effect: EffectClass::ReadOnly,
                        paths: Vec::new(),
                        summary: "s".into(),
                    },
                    reason: if approved { "ask" } else { "ok" }.into(),
                }
            }
            55..=64 => GateOutcome::Deny {
                reason: "no".into(),
            },
            65..=89 => GateOutcome::Ask {
                reason: "ask".into(),
                summary: "s".into(),
            },
            _ => GateOutcome::Invalid {
                error: "bad".into(),
            },
        }
    }

    fn random_concurrency(&mut self) -> Concurrency {
        match self.rng.below(100) {
            0..=49 => Concurrency::Shared,
            50..=79 => Concurrency::Exclusive,
            _ => Concurrency::Keyed { key: "k".into() },
        }
    }

    /// 调用方输入怎么造。
    fn make_caller_input(&mut self) -> Input {
        match self.rng.below(100) {
            0..=34 => {
                let request_id = if self.rng.chance(50) {
                    None
                } else {
                    Some(format!("r{}", 1 + self.rng.below(3)))
                };
                Input::Send {
                    inbound: InboundDraft {
                        origin: Origin::User,
                        content: vec![text("u")],
                        labels: Labels::new(),
                    },
                    request_id,
                }
            }
            35..=49 => Input::Resume {
                cause: ResumeCause::Continue,
            },
            50..=59 => {
                let limits = if self.rng.chance(25) {
                    self.state.limits.clone()
                } else {
                    Limits {
                        max_steps: Some(self.state.steps + 1 + self.rng.below(3) as u32),
                        max_cost_micros: Some(self.state.cost_micros + 50 + self.rng.below(100)),
                    }
                };
                Input::Resume {
                    cause: ResumeCause::Budget { limits },
                }
            }
            60..=79 => {
                let susp_seq = match &self.state.phase {
                    Phase::AwaitApproval { susp_seq } => Some(*susp_seq),
                    _ => None,
                };
                let of = match susp_seq {
                    Some(susp_seq) => {
                        if self.rng.chance(20) {
                            self.approved_ofs
                                .iter()
                                .next_back()
                                .copied()
                                .unwrap_or_else(|| susp_seq.saturating_sub(1))
                        } else {
                            susp_seq
                        }
                    }
                    None => self.approved_ofs.iter().next_back().copied().unwrap_or(1),
                };
                let asks: Vec<CallId> = self
                    .state
                    .batch
                    .as_ref()
                    .map(|b| b.asks.clone())
                    .unwrap_or_default();
                let mut decisions: Vec<CallDecision> = asks
                    .iter()
                    .map(|call| CallDecision {
                        call: call.clone(),
                        decision: if self.rng.chance(70) {
                            Decision::Approve {
                                edited_args: if self.rng.chance(50) {
                                    Some(json!({"x": 1}))
                                } else {
                                    None
                                },
                            }
                        } else {
                            Decision::Reject {
                                note: if self.rng.chance(50) {
                                    Some("no".into())
                                } else {
                                    None
                                },
                            }
                        },
                    })
                    .collect();
                if self.rng.chance(10) {
                    let _ = decisions.pop();
                }
                Input::Resume {
                    cause: ResumeCause::Approval { of, decisions },
                }
            }
            80..=87 => {
                self.had_cancel = true;
                Input::Cancel {
                    mode: agent_kernel::CancelMode::Graceful,
                }
            }
            88..=95 => {
                self.had_cancel = true;
                Input::Cancel {
                    mode: agent_kernel::CancelMode::Now,
                }
            }
            _ => Input::Cancel {
                mode: agent_kernel::CancelMode::End,
            },
        }
    }

    /// 收尾（I13）：只回在途的事，有限步内停稳。
    /// 模拟器每次运行都设了有限的步数和花费上限，对应 I13 里「设了步数上限就在有限步内停稳」那一句。
    fn normal_reply(&self, effect: &Effect) -> Input {
        match effect {
            Effect::Prepare { epoch, force, cuts } => {
                let compaction = if *force {
                    cuts.last().map(|upto| Compaction {
                        upto: *upto,
                        summary: vec![text("sum")],
                        labels: Labels::new(),
                    })
                } else {
                    None
                };
                Input::Prepared {
                    epoch: *epoch,
                    force: *force,
                    injected: Vec::new(),
                    compaction,
                    usage: None,
                }
            }
            Effect::CallModel { epoch, upto } => Input::ModelDone {
                epoch: *epoch,
                upto: *upto,
                content: vec![text("a")],
                stop: StopReason::EndTurn,
                usage: usage(1),
                model: "m".into(),
                served_by: "m".into(),
                labels: Labels::new(),
            },
            Effect::Gate {
                epoch,
                calls,
                approved,
            } => Input::Gated {
                epoch: *epoch,
                outcomes: calls
                    .iter()
                    .map(|call| GateItem {
                        call: call.clone(),
                        outcome: GateOutcome::Allow {
                            info: CallInfo {
                                concurrency: Concurrency::Shared,
                                effect: EffectClass::ReadOnly,
                                paths: Vec::new(),
                                summary: "s".into(),
                            },
                            reason: if approved.contains(call) { "ask" } else { "ok" }.into(),
                        },
                    })
                    .collect(),
            },
            Effect::Exec { call } => Input::ToolDone {
                call: call.clone(),
                outcome: ToolOutcome::Ok {
                    content: vec![text("r")],
                    labels: Labels::new(),
                },
                usage: None,
            },
            Effect::Abort => unreachable!("Abort 不进 inflight"),
        }
    }

    fn finish_run(&mut self) {
        let mut replies = 0u64;
        let mut resumes = 0u64;
        loop {
            if self.inflight.is_empty() {
                match &self.state.phase {
                    Phase::Idle | Phase::AwaitApproval { .. } | Phase::Ended => return,
                    Phase::Stopped { why } => match why {
                        StopWhy::Budget { .. } => return,
                        StopWhy::Interrupted {
                            cause: StopCause::Failed { .. },
                        } => return,
                        StopWhy::Paused
                        | StopWhy::Interrupted {
                            cause: StopCause::Cancelled | StopCause::Crashed,
                        } => {
                            self.check(
                                self.had_cancel || self.had_crash,
                                "I13",
                                "没有 Cancel、没有崩溃的运行停在被叫停的状态",
                            );
                            self.check(resumes == 0, "I13", "Resume{Continue} 之后没停在好状态");
                            resumes += 1;
                            self.step(
                                Input::Resume {
                                    cause: ResumeCause::Continue,
                                },
                                false,
                            );
                        }
                    },
                    Phase::Model | Phase::Exec => {
                        self.check(false, "I13", "收尾卡在 Model/Exec");
                    }
                }
            } else {
                let (effect, _aborted) = self.inflight.remove(0);
                let input = self.normal_reply(&effect);
                self.step(input, false);
                replies += 1;
                self.check(replies <= 200, "I13", "收尾回报超过 200 次还没停稳");
            }
        }
    }

    fn i6_check(&self) {
        if let Err(desc) = i6_verify(&self.log, self.now + 1) {
            panic!("seed {} step {}: I6: {}", self.seed, self.step_no, desc);
        }
    }
}

#[test]
fn sim_fixed_seeds() {
    for seed in 1u64..=300 {
        let mut sim = Sim::new(seed);
        sim.run();
    }
}

/// F06 的回归种子：修之前步骤 6 落盘前崩溃、步骤 9 正常重答时 panic「of 被重复批准」，修之后过。
#[test]
fn sim_seed_407() {
    Sim::new(407).run();
}

#[test]
fn approval_crash_before_commit_is_not_duplicate() {
    Sim::replay_approval_after_crash(false);
}

#[test]
fn approval_crash_after_commit_is_rejected() {
    Sim::replay_approval_after_crash(true);
}

#[test]
fn i6_golden_placeholders() {
    for name in list_data("golden/v1", "jsonl") {
        let rel = format!("golden/v1/{name}");
        let text = read_text(&rel).unwrap_or_else(|err| panic!("{err}"));
        let (log, problems) = read_log(&rel, &text);
        if !problems.is_empty() {
            panic!("{name}: {}", problems.join("\n"));
        }
        if let Err(desc) = i6_verify(&log, 1_700_000_000_000) {
            panic!("{name}: I6: {desc}");
        }
    }
}

/// 优化前的 `view`（3.8 的 VW1–VW7）：从 `view.rs` 原样复制，用来对照优化后的输出。
fn old_view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>> {
    let evs: Vec<&Event> = log.iter().filter(|event| event.seq <= upto).collect();
    let mut base: Seq = 0;
    let mut summary_entry = None;
    for event in evs.iter().rev() {
        if let EventBody::Compacted {
            upto: compacted_upto,
            summary,
            ..
        } = &event.body
        {
            base = *compacted_upto;
            summary_entry = Some(ViewEntry::Summary {
                upto: *compacted_upto,
                summary,
            });
            break;
        }
    }
    let live: Vec<&Event> = evs
        .into_iter()
        .filter(|event| event.seq > base && !matches!(event.body, EventBody::Compacted { .. }))
        .collect();
    let mut results: BTreeMap<&CallId, &Event> = BTreeMap::new();
    for event in &live {
        if let EventBody::ToolResult { call, .. } = &event.body {
            results.entry(call).or_insert(event);
        }
    }
    let mut owner: BTreeMap<Seq, Seq> = BTreeMap::new();
    for event in &live {
        let EventBody::AssistantMessage {
            content, upto: lo, ..
        } = &event.body
        else {
            continue;
        };
        let mut ids: Vec<&CallId> = Vec::new();
        for block in content {
            if let Block::ToolCall { id, .. } = block {
                ids.push(id);
            }
        }
        let hi = if ids.is_empty() {
            event.seq
        } else if ids.iter().all(|id| results.contains_key(id)) {
            ids.iter()
                .filter_map(|id| results.get(id).map(|result| result.seq))
                .max()
                .unwrap_or(event.seq)
        } else {
            upto
        };
        for inbound in &live {
            if let EventBody::Inbound { .. } = &inbound.body {
                if *lo < inbound.seq && inbound.seq <= hi && !owner.contains_key(&inbound.seq) {
                    owner.insert(inbound.seq, event.seq);
                }
            }
        }
    }
    let mut entries = Vec::new();
    if let Some(summary) = summary_entry {
        entries.push(summary);
    }
    for event in &live {
        match &event.body {
            EventBody::Inbound {
                origin, content, ..
            } => {
                if !owner.contains_key(&event.seq) {
                    entries.push(ViewEntry::Inbound {
                        seq: event.seq,
                        origin,
                        content,
                    });
                }
            }
            EventBody::AssistantMessage { content, .. } => {
                entries.push(ViewEntry::Assistant {
                    seq: event.seq,
                    content,
                });
                for block in content {
                    if let Block::ToolCall { id, .. } = block {
                        if let Some(result) = results.get(&id) {
                            if let EventBody::ToolResult {
                                status, content, ..
                            } = &result.body
                            {
                                entries.push(ViewEntry::ToolResult {
                                    seq: result.seq,
                                    call: id,
                                    status: *status,
                                    content,
                                });
                            }
                        }
                    }
                }
                for inbound in &live {
                    if owner.get(&inbound.seq) == Some(&event.seq) {
                        if let EventBody::Inbound {
                            origin, content, ..
                        } = &inbound.body
                        {
                            entries.push(ViewEntry::Inbound {
                                seq: inbound.seq,
                                origin,
                                content,
                            });
                        }
                    }
                }
            }
            EventBody::SessionStarted { .. }
            | EventBody::ToolStarted { .. }
            | EventBody::ToolResult { .. }
            | EventBody::Suspended { .. }
            | EventBody::Resumed { .. }
            | EventBody::Compacted { .. }
            | EventBody::Usage(_)
            | EventBody::Custom { .. }
            | EventBody::Ended {}
            | EventBody::Unknown(_) => {}
        }
    }
    entries
}

/// 一条日志的全部对照点：最后一条的 seq，加上每条 `AssistantMessage` 的 seq。
fn view_uptos(log: &[Event]) -> Vec<Seq> {
    let mut uptos = vec![log.last().map_or(0, |event| event.seq)];
    for event in log {
        if matches!(event.body, EventBody::AssistantMessage { .. }) {
            uptos.push(event.seq);
        }
    }
    uptos
}

/// 长日志的对照点：最后一条的 seq，加上从第 1 条起每隔 100 条 `AssistantMessage` 取一个的 seq。
fn sampled_view_uptos(log: &[Event]) -> Vec<Seq> {
    let mut uptos = vec![log.last().map_or(0, |event| event.seq)];
    let assistants: Vec<Seq> = log
        .iter()
        .filter(|event| matches!(event.body, EventBody::AssistantMessage { .. }))
        .map(|event| event.seq)
        .collect();
    for (i, seq) in assistants.iter().enumerate() {
        if i.is_multiple_of(100) {
            uptos.push(*seq);
        }
    }
    uptos
}

/// 在各个 `upto` 上对照 `view` 和 `old_view`。
fn assert_view_matches_old(log: &[Event], uptos: &[Seq], label: &str) {
    for &upto in uptos {
        assert_eq!(
            view(log, upto),
            old_view(log, upto),
            "{label}: view differs from old_view at upto {upto}"
        );
    }
}

/// 长日志里的一步：`decide` 一次，要求被接受，把事件接进日志并折叠状态，返回发出去的 effect。
fn long_step(state: &mut State, log: &mut Vec<Event>, now: &mut u64, input: Input) -> Vec<Effect> {
    *now += 1;
    match decide(state, input, *now) {
        Step::Accepted { events, effects } => {
            let mut next = state.clone();
            for event in &events {
                next = evolve(next, event);
            }
            *state = next;
            log.extend(events);
            effects
        }
        Step::Rejected(reject) => panic!("长日志的输入被拒：{reject:?}"),
    }
}

/// `Prepared` 要回的 epoch：上一个 `Prepare` effect 带的。
fn prepare_epoch(effects: &[Effect]) -> Seq {
    match effects.first() {
        Some(Effect::Prepare { epoch, .. }) => *epoch,
        other => panic!("期待 Prepare，得到 {other:?}"),
    }
}

/// `ModelDone` 要回的 `(epoch, upto)`：`CallModel` effect 带的。
fn call_model_args(effects: &[Effect]) -> (Seq, Seq) {
    match effects.first() {
        Some(Effect::CallModel { epoch, upto }) => (*epoch, *upto),
        other => panic!("期待 CallModel，得到 {other:?}"),
    }
}

/// 一条文字回答的 `ModelDone`。
fn text_model_done(epoch: Seq, upto: Seq, text_value: &str) -> Input {
    Input::ModelDone {
        epoch,
        upto,
        content: vec![text(text_value)],
        stop: StopReason::EndTurn,
        usage: usage(0),
        model: "m".into(),
        served_by: "m".into(),
        labels: Labels::new(),
    }
}

/// 造一条 2000 轮的长日志（`variant` 只改文字，输入顺序是写死的）。
fn long_log(variant: u64) -> Vec<Event> {
    let started = Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: SessionId("s1".into()),
            root: "/w".into(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    };
    let mut log = vec![started.clone()];
    let mut state = evolve(State::new(), &started);
    let mut now = 1000u64;

    for turn in 0..2000usize {
        let send = Input::Send {
            inbound: InboundDraft {
                origin: Origin::User,
                content: vec![text(&format!("log {variant} turn {turn}"))],
                labels: Labels::new(),
            },
            request_id: None,
        };
        let effects = long_step(&mut state, &mut log, &mut now, send);
        let effects = long_step(
            &mut state,
            &mut log,
            &mut now,
            Input::Prepared {
                epoch: prepare_epoch(&effects),
                force: false,
                injected: Vec::new(),
                compaction: None,
                usage: None,
            },
        );
        let (model_epoch, model_upto) = call_model_args(&effects);
        if (turn + 1).is_multiple_of(10) {
            let effects = long_step(
                &mut state,
                &mut log,
                &mut now,
                Input::ModelDone {
                    epoch: model_epoch,
                    upto: model_upto,
                    content: vec![Block::ToolCall {
                        id: CallId(format!("pre-{variant}-{turn}")),
                        name: "t".into(),
                        args: json!({}),
                        raw: None,
                    }],
                    stop: StopReason::ToolUse,
                    usage: usage(0),
                    model: "m".into(),
                    served_by: "m".into(),
                    labels: Labels::new(),
                },
            );
            let (gate_epoch, gate_calls) = match effects.first() {
                Some(Effect::Gate { epoch, calls, .. }) => (*epoch, calls.clone()),
                other => panic!("期待 Gate，得到 {other:?}"),
            };
            let outcomes = gate_calls
                .iter()
                .map(|call| GateItem {
                    call: call.clone(),
                    outcome: GateOutcome::Allow {
                        info: CallInfo {
                            concurrency: Concurrency::Shared,
                            effect: EffectClass::ReadOnly,
                            paths: Vec::new(),
                            summary: "t".into(),
                        },
                        reason: "ok".into(),
                    },
                })
                .collect();
            let effects = long_step(
                &mut state,
                &mut log,
                &mut now,
                Input::Gated {
                    epoch: gate_epoch,
                    outcomes,
                },
            );
            assert!(
                matches!(effects.as_slice(), [Effect::Exec { .. }]),
                "Gated(Allow) 应发 Exec，得到 {effects:?}"
            );
            let mut last_effects = Vec::new();
            for call in gate_calls {
                last_effects = long_step(
                    &mut state,
                    &mut log,
                    &mut now,
                    Input::ToolDone {
                        call,
                        outcome: ToolOutcome::Ok {
                            content: vec![text("r")],
                            labels: Labels::new(),
                        },
                        usage: None,
                    },
                );
            }
            let effects = long_step(
                &mut state,
                &mut log,
                &mut now,
                Input::Prepared {
                    epoch: prepare_epoch(&last_effects),
                    force: false,
                    injected: Vec::new(),
                    compaction: None,
                    usage: None,
                },
            );
            let (model_epoch, model_upto) = call_model_args(&effects);
            let reply = format!("log {variant} turn {turn} reply");
            long_step(
                &mut state,
                &mut log,
                &mut now,
                text_model_done(model_epoch, model_upto, &reply),
            );
        } else {
            let reply = format!("log {variant} turn {turn} reply");
            long_step(
                &mut state,
                &mut log,
                &mut now,
                text_model_done(model_epoch, model_upto, &reply),
            );
        }
    }
    log
}

#[test]
fn view_matches_old_view() {
    for name in list_data("golden/v1", "jsonl") {
        let rel = format!("golden/v1/{name}");
        let text = read_text(&rel).unwrap_or_else(|err| panic!("{err}"));
        let (log, problems) = read_log(&rel, &text);
        assert!(problems.is_empty(), "{name}: {}", problems.join("\n"));
        assert_view_matches_old(&log, &view_uptos(&log), &name);
    }
    for seed in 1u64..=300 {
        let mut sim = Sim::new(seed);
        sim.run();
        assert_view_matches_old(&sim.log, &view_uptos(&sim.log), &format!("seed {seed}"));
    }
    for variant in 1u64..=3 {
        let log = long_log(variant);
        assert_view_matches_old(
            &log,
            &sampled_view_uptos(&log),
            &format!("long log {variant}"),
        );
    }
}
