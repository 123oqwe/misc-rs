"""从参考模型收集样本，给 gen_vectors.py、gen_tables.py 用。

做法：从会话开始做有界广度搜索（驱动和 explore.py 一样）。每个状态上试两类输入：
  真实输入：调用方能随时发的（Send、Resume、Cancel、Recover、CustomEmit），和在途 effect 的各种回报
            （包括已过期的回报）；
  合成输入：运行时按规矩不会发、但内核必须能拒绝的（没有在途 effect 时的 Prepared、ModelDone、Gated、ToolDone 等，
            覆盖不对的 Gated，不在跑的调用的 ToolDone）；带用量和不带用量的各一份（过期的带用量回报走 U）。
每次 decide 的结果按（输入行、阶段列、走过的分支）归桶；每桶留一个样本：真实的优先，其次日志短的（广度搜索先到的就短）。
另外记下 evolve 每个分支、view 每条规则第一次出现时的日志。

结果是确定的：同样的代码跑两次得到同样的样本。
"""
from __future__ import annotations

import os
import sys
import time
from collections import deque
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore as X  # noqa: E402
import kernel_model as K  # noqa: E402

# 广度搜索的字母表：结果种类全开（随机运行那一套），上限都是 1，只留两轮模型调用。
CORPUS_CAPS = dict(send=2, rounds=2, co=1, transient=1, pfail=1, badcut=1, inject=1, crash=1, graceful=1, now=1,
                   end=1, budget=1, stale=1, custom=1, maxtok=1, mcancel=1, compact=1, three=0)
# 语料用的上限比探索器的小：两步或 60 的花费就预算停，浅层就能看到 Stopped{Budget} 和 K3 的两个预算分支。
CORPUS_LIMITS = {'max_steps': 2, 'max_cost_micros': 60}
CALLER_ROWS = {'Send', 'Resume{Continue}', 'Resume{Approval}', 'Resume{Budget}', 'Cancel{Graceful}', 'Cancel{Now}',
               'Cancel{End}', 'Recover', 'CustomEmit'}
GHOST_CALL = 'c99_0'


def synth_inputs(sim):
    """合成输入：(输入, 是否算真实)。调用方的输入任何时候都算真实；运行时的回报不对应在途 effect 时算合成。"""
    s = sim.st
    out = []
    asks = list(s.batch[2]) if s.batch is not None else []
    of = s.phase[1] if s.phase[0] == 'AwaitApproval' else max(
        [e['seq'] for e in sim.log if e['body'].get('type') == 'Suspended'
         and e['body']['reason']['type'] == 'Approval'] or [1])
    approve_all = [{'call': c, 'decision': {'type': 'Approve'}} for c in asks]
    out.append(({'type': 'Resume', 'cause': {'type': 'Approval', 'of': of, 'decisions': approve_all}}, True))
    out.append(({'type': 'Resume', 'cause': {'type': 'Approval', 'of': of, 'decisions': approve_all[:-1]}}, True))
    out.append(({'type': 'Resume', 'cause': {'type': 'Approval', 'of': of + 1000, 'decisions': approve_all}}, True))
    lim = {'max_steps': (s.limits[0] or 0) + 2, 'max_cost_micros': (s.limits[1] or 0) + 200}
    out.append(({'type': 'Resume', 'cause': {'type': 'Budget', 'limits': lim}}, True))
    out.append(({'type': 'Resume', 'cause': {'type': 'Budget', 'limits': K.limits_json(s.limits)}}, True))
    out.append(({'type': 'Resume', 'cause': {'type': 'Continue'}}, True))
    for m in ('Graceful', 'Now', 'End'):
        out.append(({'type': 'Cancel', 'mode': m}, True))
    out.append(({'type': 'Recover'}, True))
    out.append(({'type': 'CustomEmit', 'owner': 'ext', 'kind': 'k', 'data': {}}, True))
    out.append((X.send_input(), True))
    out.append((X.send_input('r1'), True))
    out.append((X.send_input('r2'), True))
    for ep in (s.epoch, s.epoch + 1000):
        out.append(({'type': 'Prepared', 'epoch': ep, 'force': False, 'injected': []}, False))
        out.append(({'type': 'Prepared', 'epoch': ep, 'force': False, 'injected': [],
                     'usage': X.usage(X.EXTRA_COST)}, False))
        out.append(({'type': 'PrepareFailed', 'epoch': ep, 'message': 'hook failed'}, False))
        out.append(({'type': 'PrepareFailed', 'epoch': ep, 'message': 'hook failed',
                     'usage': X.usage(X.EXTRA_COST)}, False))
        out.append(({'type': 'ModelDone', 'epoch': ep, 'upto': s.last_seq, 'content': X.ANSWER, 'stop': 'EndTurn',
                     'usage': X.usage(X.MODEL_COST), 'model': 'm', 'served_by': 'm', 'labels': []}, False))
        out.append(({'type': 'ModelFailed', 'epoch': ep, 'class': 'Transient', 'message': 'model error'}, False))
        out.append(({'type': 'ModelFailed', 'epoch': ep, 'class': 'Transient', 'message': 'model error',
                     'usage': X.usage(X.FAIL_COST)}, False))
        pend = K.calls_in(s, 'Pending')
        out.append(({'type': 'Gated', 'epoch': ep, 'outcomes': [{'call': c, 'outcome': X.gate_outcome('AS')}
                                                                 for c in pend]}, False))
    pend = K.calls_in(s, 'Pending')
    out.append(({'type': 'Gated', 'epoch': s.epoch, 'outcomes': [{'call': c, 'outcome': X.gate_outcome('AS')}
                                                                  for c in pend + [GHOST_CALL]]}, False))
    running = K.calls_in(s, 'Running')
    out.append(({'type': 'ToolDone', 'call': GHOST_CALL, 'outcome': {'type': 'Ok', 'content': [], 'labels': []}},
                False))
    out.append(({'type': 'ToolDone', 'call': GHOST_CALL, 'outcome': {'type': 'Ok', 'content': [], 'labels': []},
                 'usage': X.usage(X.EXTRA_COST)}, False))
    for c in running:
        out.append(({'type': 'ToolDone', 'call': c, 'outcome': {'type': 'Ok', 'content': [], 'labels': []}}, False))
    return out


class LimitWorld(X.World):
    """explore.World，只是会话开始时的上限可以指定；不试随机运行另加的三种 Prepare 回报（extra_rnd）。"""
    extra_rnd = False

    def __init__(self, limits, caps=None, **kw):
        super().__init__(caps or X.CAPS_RAND, **kw)
        self.limits = limits

    def initial(self):
        ev = K.envelope(1, X.T0_MS, K.session_started('s1', '/work', X.NAMES, self.limits))
        sim = super().initial()
        sim.st = K.evolve(K.State(), ev)
        sim.log = (ev,)
        return sim

    def actions(self, sim, rnd=False):
        out = super().actions(sim, rnd)
        if sim.env[X.CI['compact']] < self.caps['compact']:
            for j, (kind, fx, _ab, _cur) in enumerate(sim.infl):
                if kind == 'P' and fx['cuts']:
                    out.append(('P', j, 'cut20'))
        return out

    def make_input(self, sim, act):
        if act[0] == 'P' and act[2] == 'cut20':
            j = act[1]
            if j >= len(sim.infl) or sim.infl[j][0] != 'P':
                return None
            fx = sim.infl[j][1]
            if not fx['cuts']:
                return None
            return ({'type': 'Prepared', 'epoch': fx['epoch'], 'force': fx['force'], 'injected': [],
                     'compaction': {'upto': fx['cuts'][-1], 'summary': X.SUMMARY, 'labels': []},
                     'usage': X.usage(20)}, j, 'compact')
        return super().make_input(sim, act)


class Corpus:
    def __init__(self):
        self.buckets = {}       # (row, col, path) -> sample
        self.evolve = {}        # 标签组合（一条事件的全部 evolve 标签）-> (日志前缀, 改了的字段)
        self.evolve_fields = {}  # 标签组合 -> 见到改过的字段（并集）
        self.view = {}          # 视图标签组合 -> 日志
        self.states = 0
        self.decides = 0
        self.stop = ''

    def offer(self, sim, inp, step, real):
        self.decides += 1
        row = K.input_row(inp)
        col = K.phase_col(sim.st.phase)
        key = (row, col, step.path)
        old = self.buckets.get(key)
        if old is not None and (old['real'] or not real):
            return
        self.buckets[key] = {'log': sim.log, 'inp': inp, 'now': X.T0_MS + sim.t, 'real': real, 'row': row,
                             'col': col, 'path': step.path, 'ok': step.ok, 'reason': step.reason,
                             'events': step.events, 'effects': step.effects, 'rule': step.rule}

    def offer_events(self, prev_state, prev_log, events):
        s = prev_state
        log = prev_log
        for e in events:
            notes = []
            n = K.evolve(s, e, notes)
            log = log + (e,)
            key = tuple(notes)
            a, b = s.to_json(), n.to_json()
            changed = tuple(f for f in K.FIELDS if a.get(f) != b.get(f))
            self.evolve_fields.setdefault(key, set()).update(changed)
            if key not in self.evolve:
                self.evolve[key] = log
            s = n

    def offer_view(self, log, upto):
        notes = []
        K.view(log, upto, notes)
        key = tuple(sorted(notes))
        if key not in self.view:
            self.view[key] = (log, upto)


def collect(max_states=100_000, seconds=400, caps=None, verbose=False):
    """广度搜索收集样本（max_states 是见到的状态数上限）。返回 Corpus。"""
    t0 = time.time()
    world = LimitWorld(CORPUS_LIMITS, caps or CORPUS_CAPS, gate_opts=('AS', 'AX', 'Ask', 'Deny'), done_ns=(1, 2))
    c = Corpus()
    init = world.initial()
    seen = {init.key()}
    q = deque([init])
    c.offer_events(K.State(), (), init.log)
    mem = X.Budget(seconds, 700)
    c.stop = 'complete'
    while q:
        if len(seen) >= max_states:
            c.stop = 'state cap'
            break
        if time.time() - t0 > seconds:
            c.stop = 'time cap'
            break
        if c.states % 2000 == 0 and not mem.mem_ok():
            c.stop = 'memory cap'
            break
        sim = q.popleft()
        c.states += 1
        c.offer_view(sim.log, sim.st.last_seq)
        for inp, real in synth_inputs(sim):
            step = K.decide(sim.st, inp, X.T0_MS + sim.t)
            c.offer(sim, inp, step, real)
        for a in world.actions(sim, rnd=True):
            new, _viols, info = world.step(sim, a)
            if info is None:
                continue
            step = SimpleNamespace(**info)
            c.offer(sim, info['inp'], step, True)
            if new is None or not step.ok:
                if new is not None:
                    k = new.key()
                    if k not in seen:
                        seen.add(k)
                        q.append(new)
                continue
            c.offer_events(sim.st, sim.log, step.events)
            for fx in step.effects:
                if fx['type'] == 'CallModel':
                    c.offer_view(new.log, fx['upto'])
            k = new.key()
            if k not in seen:
                seen.add(k)
                q.append(new)
    if verbose:
        print(f'语料：展开 {c.states} 个状态（见到 {len(seen)}，停因 {c.stop}），{c.decides} 次 decide，'
              f'{len(c.buckets)} 个桶，{round(time.time() - t0, 1)} 秒，峰值内存 {round(mem.rss() / 1048576)}MB',
              file=sys.stderr)
    return c


def resolve(sim, a):
    """脚本里的动作可以不写在途下标：('P', None, v) 取第一条没过期的；('X', 'c3_0', v) 按调用找；
    ('M', 'stale', v) 取第一条过期的。"""
    if a[0] not in ('P', 'M', 'G', 'X') or isinstance(a[1], int):
        return a
    k, sel, v = a
    if sel is None:
        j = find(sim, k, lambda fx, ab, cur: cur)
    elif sel == 'stale':
        j = find(sim, k, lambda fx, ab, cur: not cur)
    else:
        j = find(sim, k, lambda fx, ab, cur: fx.get('call') == sel)
    return (k, j, v)


def run_actions(world, actions, start=None):
    """按动作序列驱动，返回 (最后的模拟, 每一步的 info)。动作不适用时报错（脚本写错了）。"""
    sim = start or world.initial()
    infos = []
    for a in actions:
        a = resolve(sim, a)
        new, viols, info = world.step(sim, a)
        if info is None:
            raise ValueError(f'动作不适用：{a}；当前阶段 {K.phase_col(sim.st.phase)}；在途 {[r[0] for r in sim.infl]}')
        if viols:
            raise AssertionError(f'脚本触发了违规：{viols}')
        infos.append(info)
        if new is not None:
            sim = new
    return sim, infos


def find(sim, kind, pred=None):
    """在途记录里找第一条 kind 类、满足 pred 的下标。"""
    for j, (k, fx, ab, cur) in enumerate(sim.infl):
        if k == kind and (pred is None or pred(fx, ab, cur)):
            return j
    raise ValueError(f'没有在途的 {kind}')
