# 02a 内核参考模型

## 参考模型原文 {#model}

结论：`model/kernel_model.py` 是内核规则的可执行版本（Python，只用标准库），向量（含 `vectors/view.json`、`vectors/truncate.json`）和两张生成的表都由它产出；规则的文字和它对不上时，以向量和 golden 日志为先、它其次、`02-kernel-rules.md` 的文字最后，执行模型停下上报，不自己挑一个。

- 每条规则一个函数，名字和 Rust 文件一一对应，例如 `t5_gated` ↔ `src/decide/gated.rs`，`k3_step`、`k4_advance` ↔ `src/decide/common.rs`，`evolve` ↔ `src/evolve.rs`，`view` ↔ `src/view.rs`，`truncate` ↔ `src/truncate.rs`，`wave`、`conflicts` ↔ `src/wave.rs`，`status` ↔ `src/status.rs`。
- 代码里标 `CHOICE` 的地方，是架构基线没逐字写出、模型照一种读法定下的；读法的清单在 `model/README.md`。
- 生成向量和表的命令写在 `model/README.md`；执行模型不跑它们，也不改 `model/` 下的任何文件。

<!-- include: model/kernel_model.py -->
```python
#!/usr/bin/env python3
"""OpenAgent 内核的可执行参考模型（`docs/02-architecture.md` 第 3 节）。

只用 python3 标准库。只有一种模式：照第 3 节写。

和 Rust 的对应（一条规则一个函数，函数名和 Rust 文件一一对应）
  evolve                 crates/agent-kernel/src/evolve.rs        evolve
  status                 crates/agent-kernel/src/status.rs        status
  Tx                     crates/agent-kernel/src/tx.rs            Tx（K1）
  k3_step, k4_advance    crates/agent-kernel/src/decide/common.rs step, advance
  t1_send                decide/send.rs        send
  t2_prepared            decide/prepared.rs    prepared
  t2b_prepare_failed     decide/prepared.rs    prepare_failed
  t3_model_done          decide/model.rs       model_done
  t4_model_failed        decide/model.rs       model_failed
  t5_gated               decide/gated.rs       gated
  t6_resume_approval     decide/approval.rs    resume_approval
  t7_tool_done           decide/tool_done.rs   tool_done
  t9_cancel_graceful     decide/cancel.rs      cancel_graceful
  t10_cancel_now         decide/cancel.rs      cancel_now
  t11_cancel_end         decide/cancel.rs      cancel_end
  t12_resume_continue    decide/resume.rs      resume_continue
  t13_resume_budget      decide/resume.rs      resume_budget
  t14_recover            decide/recover.rs     recover
  t15_custom_emit        decide/custom.rs      custom_emit
  decide                 decide/mod.rs         decide（分派）
  u_stale_usage          decide/mod.rs         分派之后的规则 U
  wave, conflicts        wave.rs
  view                   view.rs
  truncate               truncate.rs

JSON 形状
  事件、输入、要做的事、视图条目、状态都用 Rust 类型的 serde 形状（S1–S6）：带数据的枚举是
  {"type": "变体名", 其余字段}；只有单元变体的枚举是字符串（例外：GrantBy 写成
  {"type": "Rule"} 或 {"type": "Approval"}）；Option 为空就不写；Vec 和 Labels 总是写。
  事件信封 {"v": 1, "seq", "at_ms", "body"}。拒绝原因是字符串。

第 3 节没逐字写出、模型照一种读法写的地方，都在 README.md 的“模型的读法”一节，代码里标 CHOICE。
"""
from __future__ import annotations

LOG_VERSION = 1
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1

REJECTS = ('Ended', 'StaleApproval', 'BadDecisions', 'NotAwaitingApproval', 'NothingToResume',
           'NothingRunning', 'AlreadyStopped', 'NeedBudget', 'Stale', 'Unexpected')

# T2：内核自己写进事件的两句出错文字（英文，逐字）。
MSG_BAD_CUT = 'compaction cut {upto} is not a legal cut'
MSG_FORCE_NO_COMPACTION = 'context overflow: compaction produced no result'

# 规则 U 管的五种回报（运行时给的、带用量的）。
U_INPUTS = ('Prepared', 'PrepareFailed', 'ModelDone', 'ModelFailed', 'ToolDone')

# ---------------------------------------------------------------------------------------------- 阶段
# 内部表示：元组，可以哈希。to_json 时换成 Rust 的 serde 形状。
IDLE = ('Idle',)
MODEL = ('Model',)
EXEC = ('Exec',)
ENDED = ('Ended',)
WHY_PAUSED = ('Paused',)
PAUSED = ('Stopped', WHY_PAUSED)

COLUMNS = ('Idle', 'Model', 'AwaitApproval', 'Exec', 'Stopped{Paused}', 'Stopped{Budget}',
           'Stopped{Interrupted}', 'Ended')


def cause_of(c):
    """事件里的 InterruptCause 的 JSON -> 状态里的 StopCause 元组（3.6：去掉 Failed 的 message）。"""
    if c['type'] == 'Failed':
        return ('Failed', c['class'])
    return (c['type'],)


def cause_json(c):
    """StopCause 元组 -> JSON：Cancelled | Crashed | Failed{class}。"""
    if c[0] == 'Failed':
        return {'type': 'Failed', 'class': c[1]}
    return {'type': c[0]}


def why_of(reason):
    """Suspended.reason（Paused / Budget / Interrupted）的 JSON -> StopWhy 元组。"""
    t = reason['type']
    if t == 'Paused':
        return WHY_PAUSED
    if t == 'Budget':
        return ('Budget', reason['kind'])
    return ('Interrupted', cause_of(reason['cause']))


def why_json(w):
    if w[0] == 'Paused':
        return {'type': 'Paused'}
    if w[0] == 'Budget':
        return {'type': 'Budget', 'kind': w[1]}
    return {'type': 'Interrupted', 'cause': cause_json(w[1])}


def phase_json(p):
    if p[0] == 'AwaitApproval':
        return {'type': 'AwaitApproval', 'susp_seq': p[1]}
    if p[0] == 'Stopped':
        return {'type': 'Stopped', 'why': why_json(p[1])}
    return {'type': p[0]}


def phase_col(p):
    """“输入 × 阶段”表的列名：Stopped 按 Paused / Budget / Interrupted 分开。"""
    if p[0] == 'Stopped':
        return 'Stopped{' + p[1][0] + '}'
    return p[0]


def limits_tuple(lim):
    return (lim.get('max_steps'), lim.get('max_cost_micros'))


def limits_json(t):
    d = {}
    if t[0] is not None:
        d['max_steps'] = t[0]
    if t[1] is not None:
        d['max_cost_micros'] = t[1]
    return d


def labels_norm(labels):
    """Labels 是 BTreeSet<String>：去重、升序。"""
    return sorted(set(labels or ()))


# ---------------------------------------------------------------------------------------------- 状态（3.6）
FIELDS = ('last_seq', 'session', 'names', 'limits', 'phase', 'epoch', 'steps', 'cost_micros',
          'last_inbound', 'last_msg', 'last_upto', 'last_result', 'batch', 'cuts', 'compacted_upto',
          'compacted_this_step', 'request_ids')

NAMES_DEFAULT = {'model': '', 'env': '', 'compactor': '', 'tools': [], 'extensions': [], 'profile': ''}


class State:
    """3.6 的状态。字段都是不可变的值，浅拷贝就是全拷贝。

    batch = None 或 (msg, calls, asks, approved)：
      calls    = 元组，每项是 (id, 'Pending'|'Running'|'Done')，按模型给的顺序
      asks     = 调用 id 的元组
      approved = 调用 id 的元组
    phase 见上面的元组表示。limits = (max_steps 或 None, max_cost_micros 或 None)。
    """
    __slots__ = FIELDS

    def __init__(self):
        self.last_seq = 0
        self.session = ''
        self.names = NAMES_DEFAULT
        self.limits = (None, None)
        self.phase = IDLE
        self.epoch = 0
        self.steps = 0
        self.cost_micros = 0
        self.last_inbound = 0
        self.last_msg = 0
        self.last_upto = 0
        self.last_result = 0
        self.batch = None
        self.cuts = ()
        self.compacted_upto = 0
        self.compacted_this_step = False
        self.request_ids = frozenset()

    def copy(self):
        n = State.__new__(State)
        for f in FIELDS:
            setattr(n, f, getattr(self, f))
        return n

    def key(self):
        """用来去重的键（names 只在 SessionStarted 里设一次，不放进键）。"""
        return (self.last_seq, self.session, self.limits, self.phase, self.epoch, self.steps,
                self.cost_micros, self.last_inbound, self.last_msg, self.last_upto, self.last_result,
                self.batch, self.cuts, self.compacted_upto, self.compacted_this_step, self.request_ids)

    def to_json(self):
        """Rust `State` 的 serde 形状（字段顺序照 state.rs）。"""
        d = {
            'last_seq': self.last_seq,
            'session': self.session,
            'names': self.names,
            'limits': limits_json(self.limits),
            'phase': phase_json(self.phase),
            'epoch': self.epoch,
            'steps': self.steps,
            'cost_micros': self.cost_micros,
            'last_inbound': self.last_inbound,
            'last_msg': self.last_msg,
            'last_upto': self.last_upto,
            'last_result': self.last_result,
        }
        if self.batch is not None:
            msg, calls, asks, approved = self.batch
            d['batch'] = {'msg': msg, 'calls': [{'id': i, 'state': st} for i, st in calls],
                          'asks': list(asks), 'approved': list(approved)}
        d['cuts'] = list(self.cuts)
        d['compacted_upto'] = self.compacted_upto
        d['compacted_this_step'] = self.compacted_this_step
        d['request_ids'] = sorted(self.request_ids)
        return d


def owed(s):
    """3.6：欠一次模型调用 = last_inbound > last_upto 或 last_result > last_msg。"""
    return s.last_inbound > s.last_upto or s.last_result > s.last_msg


def resting(s):
    """3.6：批没收尾 -> Exec；否则 owed -> Model；否则 Idle。"""
    if s.batch is not None:
        return EXEC
    if owed(s):
        return MODEL
    return IDLE


def batch_calls(s):
    return s.batch[1] if s.batch is not None else ()


def calls_in(s, state):
    return [i for i, st in batch_calls(s) if st == state]


def tool_call_ids(content):
    return [b['id'] for b in content if isinstance(b, dict) and b.get('type') == 'ToolCall']


def over_budget(steps, cost, limits):
    """K3 的预算判断。先查步数再查花费（CHOICE：两种都超时报 Steps）。返回 None / 'Steps' / 'Cost'。"""
    ms, mc = limits
    if ms is not None and steps >= ms:
        return 'Steps'
    if mc is not None and cost >= mc:
        return 'Cost'
    return None


def _note(notes, label):
    if notes is not None:
        notes.append(label)


# ---------------------------------------------------------------------------------------------- evolve（3.6 的表）
def evolve(s, ev, notes=None):
    """把一条事件折叠进状态。全函数：不认识的事件只推进 last_seq。不改 s，返回新状态。"""
    n = s.copy()
    seq = ev['seq']
    b = ev['body']
    t = b.get('type') if isinstance(b, dict) else None
    n.last_seq = seq
    if t == 'SessionStarted':
        _note(notes, 'E.SessionStarted')
        n.session = b['session']
        n.names = b['names']
        n.limits = limits_tuple(b['limits'])
        n.phase = IDLE
        n.epoch = seq
    elif t == 'Inbound':
        _note(notes, 'E.Inbound')
        n.last_inbound = seq
        rid = b.get('request_id')
        if rid is not None:
            _note(notes, 'E.Inbound.rid')
            n.request_ids = n.request_ids | {rid}
        if s.phase == IDLE:
            _note(notes, 'E.Inbound.idle')
            n.phase = MODEL
    elif t == 'AssistantMessage':
        _note(notes, 'E.AM')
        n.steps = min(n.steps + 1, U32_MAX)
        n.last_msg = seq
        n.last_upto = b['upto']
        n.compacted_this_step = False
        ids = tool_call_ids(b.get('content', ()))
        if ids:
            _note(notes, 'E.AM.batch')
            n.batch = (seq, tuple((i, 'Pending') for i in ids), (), ())
        elif n.last_inbound <= b['upto']:
            _note(notes, 'E.AM.cut')
            n.cuts = n.cuts + (seq,)
        if s.phase == MODEL:
            _note(notes, 'E.AM.resting')
            n.phase = resting(n)
        elif s.phase[0] == 'Stopped':
            _note(notes, 'E.AM.stopped')
    elif t == 'ToolStarted':
        _note(notes, 'E.ToolStarted')
        if n.batch is not None:
            msg, calls, asks, approved = n.batch
            n.batch = (msg, tuple((i, 'Running' if i == b['call'] else st) for i, st in calls), asks, approved)
    elif t == 'ToolResult':
        _note(notes, 'E.ToolResult')
        n.last_result = seq
        if n.batch is not None:
            msg, calls, asks, approved = n.batch
            calls = tuple((i, 'Done' if i == b['call'] else st) for i, st in calls)
            if all(st == 'Done' for _, st in calls):
                _note(notes, 'E.ToolResult.close')
                n.batch = None
                if n.last_inbound <= n.last_upto:
                    _note(notes, 'E.ToolResult.cut')
                    n.cuts = n.cuts + (seq,)
            else:
                n.batch = (msg, calls, asks, approved)
        if s.phase == EXEC and n.batch is None:
            _note(notes, 'E.ToolResult.model')
            n.phase = MODEL
    elif t == 'Suspended':
        r = b['reason']
        rt = r['type']
        if rt == 'Approval':
            _note(notes, 'E.Suspended.Approval')
            n.phase = ('AwaitApproval', seq)
            if n.batch is not None:
                msg, calls, _asks, approved = n.batch
                n.batch = (msg, calls, tuple(a['call'] for a in r.get('asks', ())), approved)
            n.epoch = seq
            n.compacted_this_step = False
        elif rt == 'Paused':
            _note(notes, 'E.Suspended.Paused')
            n.phase = PAUSED
        else:
            _note(notes, 'E.Suspended.' + rt)
            n.phase = ('Stopped', why_of(r))
            n.epoch = seq
            n.compacted_this_step = False
    elif t == 'Resumed':
        c = b['cause']
        ct = c['type']
        if ct == 'Approval':
            _note(notes, 'E.Resumed.Approval')
            if n.batch is not None:
                msg, calls, _asks, approved = n.batch
                yes = {d['call'] for d in c.get('decisions', ()) if d['decision']['type'] == 'Approve'}
                # CHOICE：approved 按调用在批里的顺序追加，不按 decisions 的顺序。
                add = tuple(i for i, _ in calls if i in yes and i not in approved)
                n.batch = (msg, calls, (), approved + add)
            n.epoch = seq
            n.phase = EXEC
        elif ct == 'Continue':
            _note(notes, 'E.Resumed.Continue')
            n.epoch = seq
            n.phase = resting(n)
        else:
            _note(notes, 'E.Resumed.Budget')
            n.limits = limits_tuple(c['limits'])
            n.epoch = seq
            n.phase = resting(n)
    elif t == 'Compacted':
        _note(notes, 'E.Compacted')
        n.compacted_upto = b['upto']
        n.cuts = tuple(x for x in n.cuts if x > b['upto'])
        n.compacted_this_step = True
    elif t == 'Usage':
        _note(notes, 'E.Usage')
        n.cost_micros = min(n.cost_micros + b['cost_micros'], U64_MAX)
    elif t == 'Custom':
        _note(notes, 'E.Custom')
    elif t == 'Ended':
        _note(notes, 'E.Ended')
        n.phase = ENDED
    else:
        _note(notes, 'E.Unknown')
    return n


def replay(log):
    s = State()
    for e in log:
        s = evolve(s, e)
    return s


# ---------------------------------------------------------------------------------------------- 对外状态（3.3、3.6）
def status(s):
    """对外状态（Rust `Status` 的 serde 形状），只看阶段；Interrupted 的 of = epoch。"""
    p = s.phase
    if p == IDLE:
        return {'type': 'Idle'}
    if p == MODEL or p == EXEC:
        return {'type': 'Running'}
    if p == ENDED:
        return {'type': 'Ended'}
    if p[0] == 'AwaitApproval':
        return {'type': 'Suspended', 'reason': {'type': 'Approval', 'of': p[1]}}
    w = p[1]
    if w[0] == 'Paused':
        return {'type': 'Suspended', 'reason': {'type': 'Paused'}}
    if w[0] == 'Budget':
        return {'type': 'Suspended', 'reason': {'type': 'Budget', 'kind': w[1]}}
    return {'type': 'Interrupted', 'cause': cause_json(w[1]), 'of': s.epoch}


# ---------------------------------------------------------------------------------------------- 事件体的构造
def usage_body(u, call=None):
    d = {'type': 'Usage', 'model': u['model'], 'served_by': u['served_by'],
         'input_tokens': u['input_tokens'], 'output_tokens': u['output_tokens'],
         'cache_read': u['cache_read'], 'cache_write': u['cache_write'],
         'context_used': u['context_used'], 'context_window': u['context_window'],
         'cost_micros': u['cost_micros']}
    c = call if call is not None else u.get('call')
    if c is not None:
        d['call'] = c
    return d


def inbound_body(draft, request_id=None):
    d = {'type': 'Inbound', 'origin': draft['origin'], 'content': list(draft.get('content', ())),
         'labels': labels_norm(draft.get('labels'))}
    if request_id is not None:
        d['request_id'] = request_id
    return d


def text(t):
    return [{'type': 'Text', 'text': t}]


def suspended(reason):
    return {'type': 'Suspended', 'reason': reason}


def interrupted(cause):
    return suspended({'type': 'Interrupted', 'cause': cause})


def failed(cls, message):
    return interrupted({'type': 'Failed', 'class': cls, 'message': message})


def tool_result(call, status, content=(), labels=()):
    return {'type': 'ToolResult', 'call': call, 'status': status, 'content': list(content),
            'labels': labels_norm(labels)}


def session_started(session='s1', root='/work', names=None, limits=None, labels=()):
    return {'type': 'SessionStarted', 'session': session, 'root': root,
            'names': names if names is not None else dict(NAMES_DEFAULT),
            'limits': limits_json(limits_tuple(limits or {})), 'labels': labels_norm(labels)}


def envelope(seq, at_ms, body):
    return {'v': LOG_VERSION, 'seq': seq, 'at_ms': at_ms, 'body': body}


# ---------------------------------------------------------------------------------------------- decide（K1）
class Rejected(Exception):
    def __init__(self, reason, label):
        assert reason in REJECTS, reason
        super().__init__(reason)
        self.reason = reason
        self.label = label


class Tx:
    """K1 的小工具：一边产生事件（分配 seq、填 at_ms）一边在草稿状态上折叠 evolve；规则只读草稿。"""
    __slots__ = ('st', 'now', 'events', 'effects', 'path')

    def __init__(self, state, now_ms):
        self.st = state
        self.now = now_ms
        self.events = []
        self.effects = []
        self.path = []

    def state(self):
        return self.st

    def emit(self, body):
        ev = envelope(self.st.last_seq + 1, self.now, body)
        self.st = evolve(self.st, ev)
        self.events.append(ev)

    def effect(self, fx):
        self.effects.append(fx)

    def note(self, label):
        if label not in self.path:
            self.path.append(label)

    def reject(self, reason, label):
        raise Rejected(reason, label)


class Step:
    """decide 的结果。ok=True：events、effects；ok=False：reason。path 是走过的分支（给表和覆盖用）。"""
    __slots__ = ('ok', 'reason', 'events', 'effects', 'draft', 'path', 'rule')

    def __init__(self, ok, reason=None, events=(), effects=(), draft=None, path=(), rule=''):
        self.ok = ok
        self.reason = reason
        self.events = list(events)
        self.effects = list(effects)
        self.draft = draft
        self.path = tuple(path)
        self.rule = rule

    def expect_json(self):
        if self.ok:
            return {'accepted': {'events': self.events, 'effects': self.effects}}
        return {'rejected': self.reason}


def _not_ended(tx, rule):
    """decide/mod.rs 只做分派，所以每条规则第一步自己查 Ended（T11、T16）。"""
    if tx.state().phase == ENDED:
        tx.reject('Ended', rule + '.ended')


# K3
def k3_step(tx):
    s = tx.state()
    kind = over_budget(s.steps, s.cost_micros, s.limits)
    if kind == 'Steps':
        tx.note('K3.budget_steps')
        tx.emit(suspended({'type': 'Budget', 'kind': 'Steps'}))
    elif kind == 'Cost':
        tx.note('K3.budget_cost')
        tx.emit(suspended({'type': 'Budget', 'kind': 'Cost'}))
    else:
        tx.note('K3.prepare')
        tx.effect({'type': 'Prepare', 'epoch': s.epoch, 'force': False, 'cuts': list(s.cuts)})


# K4
def k4_advance(tx):
    s = tx.state()
    if s.batch is not None:
        if calls_in(s, 'Running'):
            tx.note('K4.wait')
            return
        tx.note('K4.gate')
        tx.effect({'type': 'Gate', 'epoch': s.epoch, 'calls': calls_in(s, 'Pending'),
                   'approved': list(s.batch[3])})
        return
    if owed(s):
        tx.note('K4.step')
        k3_step(tx)
    else:
        tx.note('K4.idle')


# W
def conflicts(a, b):
    """W 的冲突规则：Exclusive 和谁都冲突；两个 Keyed 键相同才冲突；Shared 和谁都不冲突。"""
    if a['type'] == 'Exclusive' or b['type'] == 'Exclusive':
        return True
    if a['type'] == 'Keyed' and b['type'] == 'Keyed':
        return a['key'] == b['key']
    return False


def wave(concs):
    """W：从头取尽量长的一段互不冲突的，返回长度。"""
    n = 0
    for i, c in enumerate(concs):
        if any(conflicts(c, p) for p in concs[:i]):
            break
        n += 1
    return n


# T1
def t1_send(tx, inbound, request_id):
    _not_ended(tx, 'T1')
    s = tx.state()
    if request_id is not None and request_id in s.request_ids:
        tx.note('T1.dup')
        return
    was_idle = s.phase == IDLE
    tx.note('T1.inbound')
    tx.emit(inbound_body(inbound, request_id))
    if was_idle:
        tx.note('T1.idle')
        k3_step(tx)
    else:
        tx.note('T1.queued')


# T2
def t2_prepared(tx, epoch, force, injected, compaction, usage):
    _not_ended(tx, 'T2')
    s = tx.state()
    if s.phase != MODEL:
        tx.reject('Stale', 'T2.stale_phase')
    if epoch != s.epoch:
        tx.reject('Stale', 'T2.stale_epoch')
    # 1. 用量先落（有的话）。
    if usage is not None:
        tx.note('T2.usage')
        tx.emit(usage_body(usage))
    # 2. 切点不合法：落 Failed{Prepare}，到此为止；注入的消息和压缩结果都丢掉。
    if compaction is not None and compaction['upto'] not in s.cuts:
        tx.note('T2.bad_cut')
        tx.emit(failed('Prepare', MSG_BAD_CUT.format(upto=compaction['upto'])))
        return
    # 3. force=true 却没带压缩结果：落 Failed{ContextOverflow}，到此为止；注入的消息丢掉。
    if force and compaction is None:
        tx.note('T2.force_no_compaction')
        tx.emit(failed('ContextOverflow', MSG_FORCE_NO_COMPACTION))
        return
    # 4. Compacted（有的话）、注入的 Inbound，发 CallModel。
    if compaction is not None:
        tx.note('T2.compacted')
        tx.emit({'type': 'Compacted', 'upto': compaction['upto'],
                 'summary': list(compaction.get('summary', ())),
                 'labels': labels_norm(compaction.get('labels'))})
    for d in injected:
        tx.note('T2.injected')
        tx.emit(inbound_body(d))
    s = tx.state()
    if s.limits[1] is not None and s.cost_micros >= s.limits[1]:
        tx.note('T2.budget_cost')
        tx.emit(suspended({'type': 'Budget', 'kind': 'Cost'}))
        return
    tx.note('T2.call_model')
    s = tx.state()
    tx.effect({'type': 'CallModel', 'epoch': s.epoch, 'upto': s.last_seq})


# T2b
def t2b_prepare_failed(tx, epoch, message, usage):
    _not_ended(tx, 'T2b')
    s = tx.state()
    if s.phase != MODEL:
        tx.reject('Stale', 'T2b.stale_phase')
    if epoch != s.epoch:
        tx.reject('Stale', 'T2b.stale_epoch')
    if usage is not None:
        tx.note('T2b.usage')
        tx.emit(usage_body(usage))
    tx.note('T2b.failed')
    tx.emit(failed('Prepare', message))


def assign_call_ids(content, am_seq):
    """3.1：CallId = c<助手消息的 seq>_<序号>，序号是第几个 ToolCall 块（从 0 起）。厂商的编号不存。"""
    out, ids, k = [], [], 0
    for blk in content:
        if isinstance(blk, dict) and blk.get('type') == 'ToolCall':
            cid = f'c{am_seq}_{k}'
            k += 1
            nb = dict(blk)
            nb['id'] = cid
            out.append(nb)
            ids.append(cid)
        else:
            out.append(blk)
    return out, ids


# T3
def t3_model_done(tx, epoch, upto, content, stop, usage, model, served_by, labels):
    _not_ended(tx, 'T3')
    s = tx.state()
    paused = s.phase == PAUSED
    if s.phase != MODEL and not paused:
        tx.reject('Stale', 'T3.stale_phase')
    if epoch != s.epoch:
        tx.reject('Stale', 'T3.stale_epoch')
    if not owed(s):
        tx.reject('Stale', 'T3.not_owed')
    content2, ids = assign_call_ids(content, s.last_seq + 1)
    tx.note('T3.record')
    tx.emit({'type': 'AssistantMessage', 'content': content2, 'stop': stop, 'model': model,
             'upto': upto, 'labels': labels_norm(labels)})
    tx.emit(usage_body(usage))
    if paused:
        tx.note('T3.paused')
        return
    if ids:
        tx.note('T3.tools')
        tx.effect({'type': 'Gate', 'epoch': tx.state().epoch, 'calls': ids, 'approved': []})
    elif owed(tx.state()):
        tx.note('T3.owed')
        k3_step(tx)
    else:
        tx.note('T3.idle')


# T4
def t4_model_failed(tx, epoch, cls, message, usage):
    _not_ended(tx, 'T4')
    s = tx.state()
    if s.phase != MODEL:
        tx.reject('Stale', 'T4.stale_phase')
    if epoch != s.epoch:
        tx.reject('Stale', 'T4.stale_epoch')
    if usage is not None:
        tx.note('T4.usage')
        tx.emit(usage_body(usage))
    s = tx.state()
    if cls == 'ContextOverflow':
        if not s.compacted_this_step:
            tx.note('T4.force')
            tx.effect({'type': 'Prepare', 'epoch': s.epoch, 'force': True, 'cuts': list(s.cuts)})
        else:
            tx.note('T4.overflow')
            tx.emit(failed('ContextOverflow', message))
    elif cls == 'Cancelled':
        tx.note('T4.cancelled')
        tx.emit(interrupted({'type': 'Cancelled'}))
    else:
        tx.note('T4.failed')
        tx.emit(failed(cls, message))


# T5
def t5_gated(tx, epoch, outcomes):
    _not_ended(tx, 'T5')
    s = tx.state()
    if s.phase != EXEC:
        tx.reject('Stale', 'T5.stale_phase')
    if epoch != s.epoch:
        tx.reject('Stale', 'T5.stale_epoch')
    pending = calls_in(s, 'Pending')
    got = [o['call'] for o in outcomes]
    # CHOICE：“正好覆盖” = 集合相等且没有重复；outcomes 的先后不管，一律按批里的顺序处理。
    if len(got) != len(set(got)) or set(got) != set(pending):
        tx.reject('Unexpected', 'T5.cover')
    by_call = {o['call']: o['outcome'] for o in outcomes}
    for c in pending:
        o = by_call[c]
        if o['type'] == 'Invalid':
            tx.note('T5.invalid')
            tx.emit(tool_result(c, 'Error', text(o['error'])))
        elif o['type'] == 'Deny':
            tx.note('T5.deny')
            tx.emit(tool_result(c, 'Denied', text(o['reason'])))
    asks = [{'call': c, 'reason': by_call[c]['reason'], 'summary': by_call[c]['summary']}
            for c in pending if by_call[c]['type'] == 'Ask']
    if asks:
        tx.note('T5.ask')
        tx.emit(suspended({'type': 'Approval', 'asks': asks}))
        return
    allowed = [(c, by_call[c]) for c in pending if by_call[c]['type'] == 'Allow']
    if allowed:
        n = wave([o['info']['concurrency'] for _, o in allowed])
        tx.note('T5.wave')
        first = allowed[:n]
        approved = s.batch[3]
        for c, o in first:
            # grant：在 batch.approved 里是 Approval（不带 of，是哪一次批准从日志看），否则 Rule；
            # reason 都取 Gated 里这个调用的 Allow{reason}。
            by = {'type': 'Approval'} if c in approved else {'type': 'Rule'}
            tx.emit({'type': 'ToolStarted', 'call': c, 'grant': {'by': by, 'reason': o['reason']}})
        for c, _ in first:
            tx.effect({'type': 'Exec', 'call': c})
        return
    tx.note('T5.none_left')
    k4_advance(tx)


# T6
def t6_resume_approval(tx, of, decisions):
    _not_ended(tx, 'T6')
    s = tx.state()
    if s.phase[0] != 'AwaitApproval':
        tx.reject('NotAwaitingApproval', 'T6.not_awaiting')
    if of != s.phase[1]:
        tx.reject('StaleApproval', 'T6.stale')
    asks = s.batch[2] if s.batch is not None else ()
    got = [d['call'] for d in decisions]
    if len(got) != len(set(got)) or set(got) != set(asks):
        tx.reject('BadDecisions', 'T6.bad_decisions')
    tx.note('T6.resumed')
    tx.emit({'type': 'Resumed', 'cause': {'type': 'Approval', 'of': of, 'decisions': list(decisions)}})
    by_call = {d['call']: d['decision'] for d in decisions}
    # CHOICE：被否的按调用在批里的顺序落；结果内容是 note（没有 note 就是空）。
    for c, _ in batch_calls(s):
        dcs = by_call.get(c)
        if dcs is not None and dcs['type'] == 'Reject':
            tx.note('T6.denied')
            note = dcs.get('note')
            tx.emit(tool_result(c, 'Denied', text(note) if note is not None else ()))
    k4_advance(tx)


# T7
def t7_tool_done(tx, call, outcome, usage):
    _not_ended(tx, 'T7')
    s = tx.state()
    if (call, 'Running') not in batch_calls(s):
        tx.reject('Stale', 'T7.stale')
    was_exec = s.phase == EXEC        # 看落事件之前的阶段：收尾那条结果会让草稿变成 Model
    if usage is not None:
        tx.note('T7.usage')
        tx.emit(usage_body(usage, call=call))
    tx.note('T7.result')
    ot = outcome['type']
    if ot == 'Ok':
        tx.emit(tool_result(call, 'Ok', outcome.get('content', ()), outcome.get('labels')))
    elif ot == 'Error':
        tx.emit(tool_result(call, 'Error', outcome.get('content', ())))
    else:
        tx.emit(tool_result(call, 'Unknown', text(outcome['note'])))
    if was_exec:
        tx.note('T7.exec')
        k4_advance(tx)
    else:
        tx.note('T7.stopped')


# T9
def t9_cancel_graceful(tx):
    _not_ended(tx, 'T9')
    p = tx.state().phase
    if p == MODEL or p == EXEC:
        tx.note('T9.paused')
        tx.emit(suspended({'type': 'Paused'}))
    elif p == IDLE or p[0] == 'AwaitApproval':
        tx.reject('NothingRunning', 'T9.nothing_running')
    else:
        tx.reject('AlreadyStopped', 'T9.already_stopped')


# T10
def t10_cancel_now(tx):
    _not_ended(tx, 'T10')
    s = tx.state()
    p = s.phase
    if p == MODEL or p == EXEC or p == PAUSED:
        for c in calls_in(s, 'Pending'):
            tx.note('T10.skipped')
            tx.emit(tool_result(c, 'Skipped'))
        tx.note('T10.cancelled')
        tx.emit(interrupted({'type': 'Cancelled'}))
        tx.effect({'type': 'Abort'})
    elif p == IDLE or p[0] == 'AwaitApproval':
        tx.reject('NothingRunning', 'T10.nothing_running')
    else:
        tx.reject('AlreadyStopped', 'T10.already_stopped')


# T11
def t11_cancel_end(tx):
    _not_ended(tx, 'T11')
    s = tx.state()
    # CHOICE：按调用在批里的顺序一趟走完：Pending 落 Skipped，Running 落 Unknown（内容都为空）。
    for c, st in batch_calls(s):
        if st == 'Pending':
            tx.note('T11.skipped')
            tx.emit(tool_result(c, 'Skipped'))
        elif st == 'Running':
            tx.note('T11.unknown')
            tx.emit(tool_result(c, 'Unknown'))
    tx.note('T11.end')
    tx.emit({'type': 'Ended'})
    tx.effect({'type': 'Abort'})


# T12
def t12_resume_continue(tx):
    _not_ended(tx, 'T12')
    p = tx.state().phase
    if p[0] == 'Stopped':
        if p[1][0] == 'Budget':
            tx.reject('NeedBudget', 'T12.need_budget')
        tx.note('T12.resumed')
        tx.emit({'type': 'Resumed', 'cause': {'type': 'Continue'}})
        k4_advance(tx)
    else:
        tx.reject('NothingToResume', 'T12.nothing')


# T13
def t13_resume_budget(tx, limits):
    _not_ended(tx, 'T13')
    s = tx.state()
    if not (s.phase[0] == 'Stopped' and s.phase[1][0] == 'Budget'):
        tx.reject('NothingToResume', 'T13.nothing')
    if over_budget(s.steps, s.cost_micros, limits_tuple(limits)) is not None:
        tx.reject('NeedBudget', 'T13.need_budget')
    tx.note('T13.resumed')
    tx.emit({'type': 'Resumed', 'cause': {'type': 'Budget', 'limits': limits_json(limits_tuple(limits))}})
    k4_advance(tx)


# T14
def t14_recover(tx):
    _not_ended(tx, 'T14')
    s = tx.state()
    was = s.phase
    for c in calls_in(s, 'Running'):
        tx.note('T14.unknown')
        tx.emit(tool_result(c, 'Unknown'))
    if was == MODEL or was == EXEC:
        tx.note('T14.crashed')
        tx.emit(interrupted({'type': 'Crashed'}))
    else:
        tx.note('T14.quiet')


# T15
def t15_custom_emit(tx, owner, kind, data):
    _not_ended(tx, 'T15')
    tx.note('T15.custom')
    tx.emit({'type': 'Custom', 'owner': owner, 'kind': kind, 'data': data})


# U（decide/mod.rs，分派之后）
def u_stale_usage(state, inp, now_ms):
    """规则 U：U_INPUTS 里的回报被规则以 Stale 拒绝、而它带着用量时调用（ModelDone 一定带，别的是有值）。
    带用量：返回一个只落了一条 Usage（ToolDone 的带 call）、不发事的 Tx；不带：返回 None（照旧 Stale）。
    Usage 不动阶段和 epoch。"""
    u = inp.get('usage')
    if u is None:
        return None
    tx = Tx(state, now_ms)
    tx.note('U.usage')
    tx.emit(usage_body(u, call=inp['call'] if inp['type'] == 'ToolDone' else None))
    return tx


def input_row(inp):
    """“输入 × 阶段”表的行名（11 种输入，Resume、Cancel 按子类分行）。"""
    t = inp['type']
    if t == 'Resume':
        return 'Resume{' + inp['cause']['type'] + '}'
    if t == 'Cancel':
        return 'Cancel{' + inp['mode'] + '}'
    return t


ROW_RULE = {
    'Send': 'T1', 'Prepared': 'T2', 'PrepareFailed': 'T2b', 'ModelDone': 'T3', 'ModelFailed': 'T4',
    'Gated': 'T5', 'Resume{Approval}': 'T6', 'ToolDone': 'T7', 'Cancel{Graceful}': 'T9',
    'Cancel{Now}': 'T10', 'Cancel{End}': 'T11', 'Resume{Continue}': 'T12', 'Resume{Budget}': 'T13',
    'Recover': 'T14', 'CustomEmit': 'T15',
}
ROWS = ('Send', 'Resume{Continue}', 'Resume{Approval}', 'Resume{Budget}', 'Cancel{Graceful}', 'Cancel{Now}',
        'Cancel{End}', 'Recover', 'Prepared', 'PrepareFailed', 'ModelDone', 'ModelFailed', 'Gated',
        'ToolDone', 'CustomEmit')


def decide(state, inp, now_ms):
    """内核唯一的决定函数：只读 state，不改它。返回 Step。"""
    tx = Tx(state, now_ms)
    t = inp['type']
    row = input_row(inp)
    try:
        if t == 'Send':
            t1_send(tx, inp['inbound'], inp.get('request_id'))
        elif t == 'Resume':
            c = inp['cause']
            if c['type'] == 'Approval':
                t6_resume_approval(tx, c['of'], c.get('decisions', []))
            elif c['type'] == 'Continue':
                t12_resume_continue(tx)
            else:
                t13_resume_budget(tx, c['limits'])
        elif t == 'Cancel':
            m = inp['mode']
            if m == 'Graceful':
                t9_cancel_graceful(tx)
            elif m == 'Now':
                t10_cancel_now(tx)
            else:
                t11_cancel_end(tx)
        elif t == 'Recover':
            t14_recover(tx)
        elif t == 'Prepared':
            t2_prepared(tx, inp['epoch'], inp['force'], inp.get('injected', []), inp.get('compaction'),
                        inp.get('usage'))
        elif t == 'PrepareFailed':
            t2b_prepare_failed(tx, inp['epoch'], inp['message'], inp.get('usage'))
        elif t == 'ModelDone':
            t3_model_done(tx, inp['epoch'], inp['upto'], inp.get('content', []), inp['stop'], inp['usage'],
                          inp['model'], inp['served_by'], inp.get('labels', []))
        elif t == 'ModelFailed':
            t4_model_failed(tx, inp['epoch'], inp['class'], inp['message'], inp.get('usage'))
        elif t == 'Gated':
            t5_gated(tx, inp['epoch'], inp.get('outcomes', []))
        elif t == 'ToolDone':
            t7_tool_done(tx, inp['call'], inp['outcome'], inp.get('usage'))
        elif t == 'CustomEmit':
            t15_custom_emit(tx, inp['owner'], inp['kind'], inp['data'])
        else:
            raise ValueError(f'unknown input type {t!r}')
    except Rejected as r:
        if tx.events or tx.effects:
            raise AssertionError(f'model bug: {r.label} rejected after producing output')
        path = tuple(tx.path) + (r.label,)
        if r.reason == 'Stale' and t in U_INPUTS:
            ut = u_stale_usage(state, inp, now_ms)
            if ut is not None:
                return Step(True, events=ut.events, effects=ut.effects, draft=ut.st, path=path + tuple(ut.path),
                            rule='U')
        return Step(False, reason=r.reason, path=path, rule=ROW_RULE[row])
    return Step(True, events=tx.events, effects=tx.effects, draft=tx.st, path=tuple(tx.path), rule=ROW_RULE[row])


# ---------------------------------------------------------------------------------------------- 分支说明
# 每个分支标签：(规则, 说明, 是否“有的话才有”的可选事件)。表和覆盖统计都用它；代码里每个 tx.note 都要在这里。
BRANCHES = {
    'K3.prepare': ('K3', '没超预算：发 Prepare{epoch, force=false, cuts}', False),
    'K3.budget_steps': ('K3', 'steps ≥ max_steps：落 Suspended{Budget{Steps}}', False),
    'K3.budget_cost': ('K3', 'cost_micros ≥ max_cost_micros：落 Suspended{Budget{Cost}}', False),
    'K4.wait': ('K4', '批没收尾、有 Running：什么都不发，等它们回来', False),
    'K4.gate': ('K4', '批没收尾、没有 Running：发 Gate{epoch, 所有 Pending, approved}', False),
    'K4.step': ('K4', '批已收尾、owed：走 K3', False),
    'K4.idle': ('K4', '批已收尾、不 owed：回 Idle，不发事', False),
    'T1.ended': ('T1', '已结束', False),
    'T1.dup': ('T1', 'request_id 见过：接受，不落事件', False),
    'T1.inbound': ('T1', '落 Inbound', False),
    'T1.idle': ('T1', '之前是 Idle：接着走 K3', False),
    'T1.queued': ('T1', '之前不是 Idle：只落这一条', False),
    'T2.ended': ('T2', '已结束', False),
    'T2.stale_phase': ('T2', '阶段不是 Model', False),
    'T2.stale_epoch': ('T2', 'epoch 对不上', False),
    'T2.usage': ('T2', '带了用量：先落 Usage', True),
    'T2.bad_cut': ('T2', 'compaction.upto 不在 cuts 里：落 Suspended{Interrupted{Failed{Prepare, "compaction cut <upto> is not a legal cut"}}}，到此为止；注入的消息和压缩结果丢掉', False),
    'T2.force_no_compaction': ('T2', 'force=true 却没带压缩结果：落 Suspended{Interrupted{Failed{ContextOverflow, "context overflow: compaction produced no result"}}}，到此为止，不调模型；注入的消息丢掉', False),
    'T2.compacted': ('T2', '带了压缩结果：落 Compacted', True),
    'T2.injected': ('T2', '有注入：每条落一个 Inbound', True),
    'T2.budget_cost': ('T2', 'limits 里有花费上限且 cost_micros ≥ 它：落 Suspended{Budget{Cost}}，不发 CallModel', False),
    'T2.call_model': ('T2', '发 CallModel{epoch, upto=此刻最后一条 seq}', False),
    'T2b.ended': ('T2b', '已结束', False),
    'T2b.stale_phase': ('T2b', '阶段不是 Model', False),
    'T2b.stale_epoch': ('T2b', 'epoch 对不上', False),
    'T2b.usage': ('T2b', '带了用量：先落 Usage', True),
    'T2b.failed': ('T2b', '落 Suspended{Interrupted{Failed{Prepare, message}}}', False),
    'T3.ended': ('T3', '已结束', False),
    'T3.stale_phase': ('T3', '阶段不是 Model 也不是 Stopped{Paused}', False),
    'T3.stale_epoch': ('T3', 'epoch 对不上', False),
    'T3.not_owed': ('T3', '不 owed', False),
    'T3.record': ('T3', '落 AssistantMessage（分配 CallId）和 Usage', False),
    'T3.paused': ('T3', '之前是 Stopped{Paused}：到此为止', False),
    'T3.tools': ('T3', '有 ToolCall 块：发 Gate{epoch, 全部调用, approved=[]}', False),
    'T3.owed': ('T3', '没有 ToolCall、仍 owed：走 K3', False),
    'T3.idle': ('T3', '没有 ToolCall、不 owed：回 Idle', False),
    'T4.ended': ('T4', '已结束', False),
    'T4.stale_phase': ('T4', '阶段不是 Model', False),
    'T4.stale_epoch': ('T4', 'epoch 对不上', False),
    'T4.usage': ('T4', '带了用量：落 Usage', True),
    'T4.force': ('T4', 'ContextOverflow 且这一步没压缩过：发 Prepare{epoch, force=true, cuts}', False),
    'T4.overflow': ('T4', 'ContextOverflow 且已压缩过：落 Suspended{Interrupted{Failed{ContextOverflow}}}', False),
    'T4.cancelled': ('T4', 'Cancelled：落 Suspended{Interrupted{Cancelled}}', False),
    'T4.failed': ('T4', '其余：落 Suspended{Interrupted{Failed{class, message}}}', False),
    'T5.ended': ('T5', '已结束', False),
    'T5.stale_phase': ('T5', '阶段不是 Exec', False),
    'T5.stale_epoch': ('T5', 'epoch 对不上', False),
    'T5.cover': ('T5', 'outcomes 没正好覆盖所有 Pending', False),
    'T5.invalid': ('T5', 'Invalid：落 ToolResult{Error}', True),
    'T5.deny': ('T5', 'Deny：落 ToolResult{Denied}', True),
    'T5.ask': ('T5', '剩下的有 Ask：落 Suspended{Approval{asks}}，什么都不开始', False),
    'T5.wave': ('T5', '没有 Ask、有放行：按 W 取第一波，落 ToolStarted（grant.by：在 batch.approved 里是 Approval，否则 Rule；reason 取 Allow{reason}），发 Exec', False),
    'T5.none_left': ('T5', '一个都不剩：走 K4', False),
    'T6.ended': ('T6', '已结束', False),
    'T6.not_awaiting': ('T6', '不在 AwaitApproval', False),
    'T6.stale': ('T6', 'of 不等于当前 susp_seq', False),
    'T6.bad_decisions': ('T6', 'decisions 没正好覆盖 asks', False),
    'T6.resumed': ('T6', '落 Resumed{Approval}', False),
    'T6.denied': ('T6', '被否的：每个落 ToolResult{Denied}', True),
    'T7.ended': ('T7', '已结束', False),
    'T7.stale': ('T7', '该调用不是 Running', False),
    'T7.usage': ('T7', '带了用量：落 Usage{call}', True),
    'T7.result': ('T7', '落 ToolResult', False),
    'T7.exec': ('T7', '之前是 Exec：走 K4', False),
    'T7.stopped': ('T7', '之前不是 Exec（停着）：只落结果，不发事', False),
    'T9.ended': ('T9', '已结束', False),
    'T9.paused': ('T9', 'Model 或 Exec：落 Suspended{Paused}，不发事', False),
    'T9.nothing_running': ('T9', 'Idle 或 AwaitApproval', False),
    'T9.already_stopped': ('T9', '已停', False),
    'T10.ended': ('T10', '已结束', False),
    'T10.skipped': ('T10', '每个 Pending 落 ToolResult{Skipped}', True),
    'T10.cancelled': ('T10', 'Model、Exec 或 Stopped{Paused}：落 Suspended{Interrupted{Cancelled}}，发 Abort', False),
    'T10.nothing_running': ('T10', 'Idle 或 AwaitApproval', False),
    'T10.already_stopped': ('T10', 'Stopped{Budget} 或 Stopped{Interrupted}', False),
    'T11.ended': ('T11', '已结束', False),
    'T11.skipped': ('T11', '每个 Pending 落 ToolResult{Skipped}', True),
    'T11.unknown': ('T11', '每个 Running 落 ToolResult{Unknown}', True),
    'T11.end': ('T11', '落 Ended，发 Abort', False),
    'T12.ended': ('T12', '已结束', False),
    'T12.need_budget': ('T12', 'Stopped{Budget}', False),
    'T12.nothing': ('T12', '没停（含 AwaitApproval）', False),
    'T12.resumed': ('T12', 'Stopped{Paused} 或 Stopped{Interrupted}：落 Resumed{Continue}，走 K4', False),
    'T13.ended': ('T13', '已结束', False),
    'T13.nothing': ('T13', '不在 Stopped{Budget}', False),
    'T13.need_budget': ('T13', '新上限还是不够走一步', False),
    'T13.resumed': ('T13', '落 Resumed{Budget}，走 K4', False),
    'T14.ended': ('T14', '已结束', False),
    'T14.unknown': ('T14', '每个 Running 落 ToolResult{Unknown}', True),
    'T14.crashed': ('T14', '之前是 Model 或 Exec：落 Suspended{Interrupted{Crashed}}', False),
    'T14.quiet': ('T14', '之前不是 Model、Exec：不落 Suspended', False),
    'T15.ended': ('T15', '已结束', False),
    'T15.custom': ('T15', '落 Custom', False),
    'U.usage': ('U', '被规则以 Stale 拒绝、且带用量：改为接受，只落一条 Usage（ToolDone 的带 call），不发事，阶段和 epoch 不动', False),
}

EVOLVE_BRANCHES = {
    'E.SessionStarted': '填 session、names、limits；phase=Idle；epoch=seq',
    'E.Inbound': 'last_inbound=seq',
    'E.Inbound.rid': '带 request_id：记进 request_ids',
    'E.Inbound.idle': 'phase 是 Idle：变 Model',
    'E.AM': 'steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false',
    'E.AM.batch': '有 ToolCall 块：开一批（msg=seq，都 Pending，asks、approved 为空）',
    'E.AM.cut': '没有 ToolCall 且 last_inbound ≤ upto：seq 加进 cuts',
    'E.AM.resting': 'phase 是 Model：变 resting()',
    'E.AM.stopped': 'phase 是 Stopped：不动',
    'E.ToolStarted': '该调用 Running',
    'E.ToolResult': '该调用 Done；last_result=seq',
    'E.ToolResult.close': '这一批全 Done：收尾（batch=None）',
    'E.ToolResult.cut': '收尾且 last_inbound ≤ last_upto：seq 加进 cuts',
    'E.ToolResult.model': 'phase 是 Exec 且批已收尾：变 Model',
    'E.Suspended.Approval': 'phase=AwaitApproval{seq}；记 asks；epoch=seq；compacted_this_step=false',
    'E.Suspended.Paused': 'phase=Stopped{Paused}；不动 epoch',
    'E.Suspended.Budget': 'phase=Stopped{Budget{kind}}；epoch=seq；compacted_this_step=false',
    'E.Suspended.Interrupted': 'phase=Stopped{Interrupted{cause 去掉 message}}（StopCause）；epoch=seq；compacted_this_step=false',
    'E.Resumed.Approval': '批准的调用按批里的顺序追加进 approved；清 asks；epoch=seq；phase=Exec',
    'E.Resumed.Continue': 'epoch=seq；phase=resting()',
    'E.Resumed.Budget': 'limits 换成新的；epoch=seq；phase=resting()',
    'E.Compacted': 'compacted_upto=upto；cuts 只留大于 upto 的；compacted_this_step=true',
    'E.Usage': 'cost_micros += cost_micros（饱和加）',
    'E.Custom': '只推进 last_seq',
    'E.Unknown': '只推进 last_seq',
    'E.Ended': 'phase=Ended',
}


# ---------------------------------------------------------------------------------------------- 视图（VW1–VW7）
def _view_inbound(e):
    b = e['body']
    return {'type': 'Inbound', 'seq': e['seq'], 'origin': b['origin'], 'content': b.get('content', [])}


def view(log, upto, notes=None):
    """发给模型的视图，截到 upto（含）。

    log 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 k + 1，
    k 是这段里 seq 不超过 upto 的最后一条 Compacted 的 upto（这条 Compacted 必须在这段里）。
    段里没有 seq 不超过 upto 的 Compacted 时，这段必须从 seq 1 起。两种给法算出的视图相同：view 只读 seq 大于 k
    的事件和这条 Compacted 本身（VW1）。实现不许把下标当 seq 用（log[i].seq 不一定是 i + 1）。
    view 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。

    VW1 从最近一次 Compacted 开始：先是摘要，再是 seq 大于它的 upto 的事件（Compacted 本身不进）。
    VW2 Inbound 是用户一侧的消息，带 origin。
    VW3 带调用的助手消息后面紧跟每个调用的结果，按调用顺序；没有结果的调用跳过（只在批没收尾时出现）。
        结果只出现在它的助手消息下面；助手消息已被压缩掉的结果不出现。
    VW4 seq 落在（助手消息的 upto，区间终点]里的 Inbound 排在这批结果之后（没有调用就排在助手消息之后）。
        区间终点：有调用且批已收尾 = 这批最后一条结果的 seq；有调用但批没收尾 = 视图的 upto；
        没有调用 = 助手消息自己的 seq。一条 Inbound 落在几个区间里时归 seq 最小的那条助手消息。
    VW5 其余事件不进视图。
    """
    evs = [e for e in log if e['seq'] <= upto]
    base = 0
    comp = None
    for e in evs:
        if e['body'].get('type') == 'Compacted':
            comp = e
    out = []
    if comp is not None:
        base = comp['body']['upto']
        _note(notes, 'VW1.summary')
        out.append({'type': 'Summary', 'upto': base, 'summary': comp['body'].get('summary', [])})
    live = [e for e in evs if e['seq'] > base and e['body'].get('type') != 'Compacted']
    results = {}
    for e in live:
        b = e['body']
        if b.get('type') == 'ToolResult' and b['call'] not in results:
            results[b['call']] = e
    ams = [e for e in live if e['body'].get('type') == 'AssistantMessage']
    inbounds = [e for e in live if e['body'].get('type') == 'Inbound']
    deferred = {}
    owner = {}
    for am in ams:
        ids = tool_call_ids(am['body'].get('content', ()))
        lo = am['body']['upto']
        if ids:
            got = [results[c]['seq'] for c in ids if c in results]
            hi = max(got) if len(got) == len(ids) else upto
        else:
            hi = am['seq']
        for ib in inbounds:
            if lo < ib['seq'] <= hi and ib['seq'] not in owner:
                owner[ib['seq']] = am['seq']
                deferred.setdefault(am['seq'], []).append(ib)
    for e in live:
        t = e['body'].get('type')
        if t == 'Inbound':
            if e['seq'] not in owner:
                out.append(_view_inbound(e))
        elif t == 'AssistantMessage':
            out.append({'type': 'Assistant', 'seq': e['seq'], 'content': e['body'].get('content', [])})
            ids = tool_call_ids(e['body'].get('content', ()))
            if ids:
                rs = [results[c] for c in ids if c in results]
                if len(rs) < len(ids):
                    _note(notes, 'VW3.incomplete')
                if [r['seq'] for r in rs] != sorted(r['seq'] for r in rs):
                    _note(notes, 'VW3.reorder')
                for r in rs:
                    rb = r['body']
                    out.append({'type': 'ToolResult', 'seq': r['seq'], 'call': rb['call'],
                                'status': rb['status'], 'content': rb.get('content', [])})
            dl = deferred.get(e['seq'], ())
            if dl:
                _note(notes, 'VW4.after_batch' if ids else 'VW4.after_answer')
            for ib in dl:
                out.append(_view_inbound(ib))
        elif t == 'ToolResult':
            pass
        else:
            _note(notes, 'VW5.skip')
    return out


def view_abstract(items):
    """视图的骨架（种类和 seq），给探索器比较用。"""
    out = []
    for it in items:
        t = it['type']
        if t == 'Summary':
            out.append(('S', it['upto']))
        elif t == 'Inbound':
            out.append(('U', it['seq']))
        elif t == 'Assistant':
            out.append(('A', it['seq'], tuple(tool_call_ids(it['content']))))
        else:
            out.append(('R', it['call']))
    return tuple(out)


# ---------------------------------------------------------------------------------------------- 截断（03 的 {#truncate-steps}）
TRUNCATE_MARK = '[output truncated: {omitted} of {total} bytes omitted]'

# 截断走的分支（给向量的覆盖检查用）。
TRUNCATE_BRANCHES = (
    'TR.fits',          # 第 2 步：行数、字节数都没超，不截
    'TR.head.lines',    # 第 4 步：头取了整行
    'TR.head.prefix',   # 第 4 步：一整行都取不了，头取第一行的前缀
    'TR.tail.lines',    # 第 5 步：尾取了整行
    'TR.tail.suffix',   # 第 5 步：一整行都取不了，尾取最后一行的后缀
    'TR.newline',       # 第 8 步：头不空且不以 \n 结尾，补一个 \n
)


def _split_inclusive(data):
    """str::split_inclusive('\\n') 的字节版：每行带着自己的 \\n，最后一行可以没有；空的没有行。"""
    out = []
    start = 0
    while start < len(data):
        i = data.find(b'\n', start)
        end = len(data) if i < 0 else i + 1
        out.append(data[start:end])
        start = end
    return out


def _is_char_boundary(data, i):
    """str::is_char_boundary：0、末尾，或这个字节不是 UTF-8 的后续字节（10xxxxxx）。"""
    return i == 0 or i == len(data) or (0 <= i < len(data) and (data[i] & 0xC0) != 0x80)


def truncate(text, limits, mode='HeadTail', notes=None):
    """过长的工具输出留头留尾（03-kernel-view.md 的 {#truncate-steps}，第 1–8 步逐条照写）。

    text 是 str；limits 是 {'max_lines', 'max_bytes'}（TruncateLimits 的 JSON 形状）；返回 Truncated 的 JSON 形状
    {'text', 'truncated'}。按 UTF-8 字节算，只在字符边界上切。
    """
    if mode != 'HeadTail':
        raise ValueError(f'不认识的截断方式：{mode}')
    max_lines, max_bytes = limits['max_lines'], limits['max_bytes']
    data = text.encode('utf-8')
    # 1
    total_bytes = len(data)
    lines = _split_inclusive(data)
    total_lines = len(lines)
    # 2
    if total_lines <= max_lines and total_bytes <= max_bytes:
        _note(notes, 'TR.fits')
        return {'text': text, 'truncated': False}
    # 3
    head_lines = max_lines // 2
    tail_lines = max_lines - head_lines
    head_bytes = max_bytes // 2
    tail_bytes = max_bytes - head_bytes
    # 4
    head = b''
    h = 0
    for ln in lines:
        if h < head_lines and len(head) + len(ln) <= head_bytes:
            head += ln
            h += 1
        else:
            break
    used = h
    if h:
        _note(notes, 'TR.head.lines')
    elif head_lines > 0:
        first = lines[0]
        n = min(head_bytes, len(first))
        while not _is_char_boundary(first, n):
            n -= 1
        head = first[:n]
        used = 1
        _note(notes, 'TR.head.prefix')
    # 5
    taken = []
    tb = 0
    for ln in reversed(lines):
        if len(taken) < tail_lines and used + len(taken) < total_lines and tb + len(ln) <= tail_bytes:
            taken.append(ln)
            tb += len(ln)
        else:
            break
    tail = b''.join(reversed(taken))
    if taken:
        _note(notes, 'TR.tail.lines')
    elif tail_lines > 0:
        last = lines[-1]
        n = max(len(last) - tail_bytes, 0)
        while not _is_char_boundary(last, n):
            n += 1
        tail = last[n:]
        _note(notes, 'TR.tail.suffix')
    # 6、7
    omitted = total_bytes - len(head) - len(tail)
    mark = TRUNCATE_MARK.format(omitted=omitted, total=total_bytes).encode('utf-8')
    # 8
    out = head
    if head and not head.endswith(b'\n'):
        out += b'\n'
        _note(notes, 'TR.newline')
    out += mark
    if tail:
        out += b'\n' + tail
    return {'text': out.decode('utf-8'), 'truncated': True}
```
