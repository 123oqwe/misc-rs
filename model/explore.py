#!/usr/bin/env python3
"""kernel_model.py 的穷举器：模拟运行时的驱动，每一步查不变量。

驱动（照 `docs/02-architecture.md` 第 3 节和 R10）：decide -> 落盘 -> 折叠 evolve -> effect 进在途。
  - 在途的事以任意顺序、任意允许的结果回来；每个 effect 恰好回一次（R10），被 Abort 的也回。
  - 调用方任何时候都能 Send / Resume / Cancel（被拒的输入不改任何东西）。
  - 崩溃 = 丢掉全部在途 + 从日志重放 + Recover。

搜索
  (a) 有界广度搜索（字母表有上限，见 CAPS_BFS），给最短轨迹，并用反向可达性查 I13；
      被状态数上限截住、没展开的状态，按固定种子抽一批做“收尾抽查”（见 drain）；
  (b) 带种子的随机运行（CAPS_RAND），找到的违规用 ddmin 缩短。

资源限制（写死在脚本里）：单进程；不用 multiprocessing；每 2000 个状态查一次自己的内存（resource.getrusage），
超过 --mem-mb（默认 700）就保存进度并退出（退出码 3）；整次运行墙上时间不超过 --max-seconds（默认 570 秒）。
启动方式：taskpolicy -b nice -n 19 python3 -I explore.py [--quick]

退出码：0 没有违规；1 有违规或卡死；3 因内存上限提前退出。
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import random
import resource
import sys
import time
from array import array
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kernel_model as K  # noqa: E402

T0_MS = 1_700_000_000_000
NAMES = {'model': 'm', 'env': 'local', 'compactor': 'summary', 'tools': ['read', 'edit'], 'extensions': [],
         'profile': 'default'}
LIMITS = {'max_steps': 3, 'max_cost_micros': 100}
MODEL_COST = 35        # 每次模型回答的花费
EXTRA_COST = 30        # 压缩、工具（子 agent）报的花费
FAIL_COST = 5          # 模型失败时已花的

CAP_KEYS = ('send', 'rounds', 'co', 'transient', 'pfail', 'badcut', 'inject', 'crash', 'graceful', 'now',
            'end', 'budget', 'stale', 'custom', 'maxtok', 'mcancel', 'compact', 'three')
CI = {k: i for i, k in enumerate(CAP_KEYS)}
CAPS_BFS = dict(send=2, rounds=2, co=1, transient=1, pfail=1, badcut=1, inject=1, crash=1, graceful=1, now=1,
                end=1, budget=1, stale=1, custom=0, maxtok=0, mcancel=0, compact=2, three=0)
CAPS_QUICK = dict(CAPS_BFS, rounds=1, inject=0, pfail=0, transient=0)
CAPS_DEEP = dict(send=1, rounds=2, co=1, transient=0, pfail=0, badcut=0, inject=0, crash=1, graceful=1, now=1,
                 end=0, budget=1, stale=1, custom=0, maxtok=0, mcancel=0, compact=1, three=0)
# 广度搜索的两种字母表：wide = 结果种类全、深度浅；deep = 每轮两个调用、闸门只答放行/要问，换更深的完整深度。
PROFILES = {
    'wide': dict(caps=CAPS_BFS, gate_opts=('AS', 'AX', 'Ask', 'Deny'), done_ns=(1, 2)),
    'deep': dict(caps=CAPS_DEEP, gate_opts=('AS', 'AX', 'Ask'), done_ns=(2,)),
    'quick': dict(caps=CAPS_QUICK, gate_opts=('AS', 'AX', 'Ask', 'Deny'), done_ns=(1, 2)),
}
CAPS_RAND = dict(send=4, rounds=4, co=2, transient=2, pfail=2, badcut=2, inject=2, crash=3, graceful=2, now=2,
                 end=1, budget=3, stale=2, custom=2, maxtok=2, mcancel=1, compact=4, three=2)

CHECKS = {
    'I1': '没有落盘的 ToolStarted 就发了 Exec',
    'I2': '一个调用开始了两次',
    'I3': '恢复后已开始没结果的调用没有恰好一条 Unknown，或又被执行',
    'I4': '一次批准生效两次，或旧的 susp_seq 被接受',
    'I5': '增量折叠 != 从头重放，或 decide 改了状态 / 草稿状态 != 折叠结果',
    'I6': '把内容换成占位符（含出错信息）后状态变了',
    'I7': '这次调模型的视图不是上次的视图加新内容（压缩那一次除外）',
    'I8': 'seq 不连续',
    'I9': '调模型时上一条助手消息的调用没有恰好一条结果',
    'I10': '停着（Suspended/Ended 之后、Resumed 之前）还发了新的 Prepare、CallModel、Gate 或 Exec（Abort 不算）',
    'I11': 'Compacted.upto 不是当时的合法切点',
    'I12': '发给模型的视图以助手消息结尾，或有调用没结果的助手消息',
    'I13': '不靠 Cancel 和崩溃走不到 Idle / 等批准 / 预算停 / 出错停 / Ended（卡死，反向可达性）',
    'I14': '会话没 Ended 时，带用量的回报没有恰好落一条 Usage（影子合计 != state.cost_micros，或这一步落的 Usage 条数不对）',
    'ONE_RESULT': '一个调用两条结果',
    'RID': '一个 request_id 落了两条 Inbound',
    'STALE': '过期的回报（被更新的同类 effect 或改 epoch 的事件取代）被接受（按 U 只落一条 Usage 的除外）',
    'CONFLICT': '两个冲突的调用同时在跑（W）',
    'WAVE_ORDER': '前面的调用还没结果、也不在同一波，就开了后面的（W）',
    'BUDGET': '步数用完还调模型，或预算超了还开新的一步（K3）',
    'END': 'Ended 之后还有输入被接受',
    'HANG': '内核在等一个不会来的东西（没有在途的事能让它往前走）',
    'IDLE_WORK': '回到 Idle 时还有没回答的输入或没收尾的调用',
    'V_HIDDEN': '日志里的 Inbound 不在发给模型的视图里',
    'REPLAY': '崩溃后从头重放的状态和崩溃前的状态不一样',
    'GATE_CALLS': 'Gate.calls 不是这一批全部 Pending 的调用',
    'EPOCH_OF': '阶段是 Stopped{Budget} 或 Stopped{Interrupted} 时，log[epoch] 不是让它停下的那条 Suspended',
    'GRANT': 'ToolStarted.grant 不对：日志里批准过的调用不是 Approval、没批准过的不是 Rule，或 reason 不是 Gated 的 Allow{reason}',
}


# ---------------------------------------------------------------------------------------------- 内容和输入的构造
def usage(cost):
    return {'model': 'm', 'served_by': 'm', 'input_tokens': 10, 'output_tokens': 5, 'cache_read': 0,
            'cache_write': 0, 'context_used': 15, 'context_window': 1000, 'cost_micros': cost}


USER_TEXT = [{'type': 'Text', 'text': 'u'}]
INJ_TEXT = [{'type': 'Text', 'text': 'inj'}]
ANSWER = [{'type': 'Text', 'text': 'a'}]
SUMMARY = [{'type': 'Text', 'text': 'sum'}]


def tool_call(k, raw=False):
    if raw:
        return {'type': 'ToolCall', 'id': f'p{k}', 'name': 't', 'args': None, 'raw': '{"x'}
    return {'type': 'ToolCall', 'id': f'p{k}', 'name': 't', 'args': {}}


def conc_json(code):
    return {'S': {'type': 'Shared'}, 'X': {'type': 'Exclusive'}, 'K': {'type': 'Keyed', 'key': 'k'}}[code]


def gate_outcome(code, approved=False):
    """模拟闸门执行器的结果。approved：调用在 Gate.approved 里，钩子汇总是 Ask、执行器改成 Allow，
    reason 填这一次钩子汇总出的 Ask 理由串，不去日志里找上一次的（R11 第 3 步），也就是 'ask'。"""
    if code in ('AS', 'AX', 'AK'):
        eff = 'ReadOnly' if code == 'AS' else 'LocalWrite'
        return {'type': 'Allow', 'info': {'concurrency': conc_json(code[1]), 'effect': eff, 'paths': [],
                                          'summary': 's'}, 'reason': 'ask' if approved else 'ok'}
    if code == 'Ask':
        return {'type': 'Ask', 'reason': 'ask', 'summary': 's'}
    if code == 'Deny':
        return {'type': 'Deny', 'reason': 'no'}
    return {'type': 'Invalid', 'error': 'bad'}


def tool_done(log, call, v):
    """模拟运行时造的 ToolDone。VW8：批准时改过参数的调用，落盘前加那句话，三种结果都加：Ok、Error 在 content
    最前面加一个 Text 块；Unknown{note} 加在 note 最前面，后面跟 \n 再接原来的说明（原来是空的就只有这一句）。
    v='UnknownEmpty' 是说明为空的 Unknown（只给向量用）。"""
    if v in ('Ok', 'OkUsage'):
        outcome = {'type': 'Ok', 'content': [{'type': 'Text', 'text': 'r'}], 'labels': []}
    elif v == 'Error':
        outcome = {'type': 'Error', 'content': [{'type': 'Text', 'text': 'e'}]}
    else:
        outcome = {'type': 'Unknown', 'note': '' if v == 'UnknownEmpty' else 'lost'}
    pre = edited_prefix(log, call)
    if pre is not None:
        if outcome['type'] == 'Unknown':
            outcome['note'] = pre + '\n' + outcome['note'] if outcome['note'] else pre
        else:
            outcome['content'] = [{'type': 'Text', 'text': pre}] + outcome['content']
    d = {'type': 'ToolDone', 'call': call, 'outcome': outcome}
    if v == 'OkUsage':
        d['usage'] = usage(EXTRA_COST)
    return d


def send_input(rid=None):
    d = {'type': 'Send', 'inbound': {'origin': {'type': 'User'}, 'content': USER_TEXT, 'labels': []}}
    if rid is not None:
        d['request_id'] = rid
    return d


def conc_code(c):
    if c['type'] == 'Keyed':
        return 'K:' + c['key']
    return c['type'][0]


def conflict_codes(a, b):
    if a == 'E' or b == 'E':
        return True
    return a.startswith('K:') and a == b


def is_epoch_event(body):
    t = body.get('type')
    if t == 'Suspended':
        return body['reason']['type'] != 'Paused'
    return t in ('Resumed', 'SessionStarted', 'Ended')


# ---------------------------------------------------------------------------------------------- 检查用的独立算法
def legal_cut_from_log(log, u, prev_comp):
    """I11：不看内核状态，只凭日志判 u 是不是合法切点（N44）。"""
    if u <= prev_comp or u < 1 or u > len(log):
        return False
    ev = log[u - 1]
    b = ev['body']
    t = b.get('type')
    ams = [e for e in log[:u] if e['body'].get('type') == 'AssistantMessage']
    if not ams:
        return False
    am = ams[-1]
    if t == 'AssistantMessage':
        if K.tool_call_ids(b['content']):
            return False
    elif t == 'ToolResult':
        ids = K.tool_call_ids(am['body']['content'])
        if b['call'] not in ids:
            return False
        rs = [e['seq'] for e in log[:u] if e['body'].get('type') == 'ToolResult' and e['body']['call'] in ids]
        if len(rs) != len(ids) or max(rs) != u:
            return False
    else:
        return False
    upto = am['body']['upto']
    return all(e['seq'] <= upto for e in log[:u] if e['body'].get('type') == 'Inbound')


def pairing_errors(items):
    """I9 / I12：每个调用后面紧跟它的结果；视图不以助手消息结尾。"""
    errs = []
    for i, it in enumerate(items):
        if it['type'] == 'Assistant':
            ids = K.tool_call_ids(it['content'])
            for j, c in enumerate(ids):
                nxt = items[i + 1 + j] if i + 1 + j < len(items) else None
                if nxt is None or nxt['type'] != 'ToolResult' or nxt['call'] != c:
                    errs.append(('I9', f'A{it["seq"]} 的调用 {c} 后面不是它的结果'))
                    break
    if items and items[-1]['type'] == 'Assistant':
        errs.append(('I12', f'视图以 A{items[-1]["seq"]} 结尾'))
    return errs


def edited_prefix(log, call):
    """VW8：这个调用批准时改过参数，就返回运行时要加在结果内容最前面的那句话；否则 None。
    <json> 是 serde_json::to_string 的紧凑写法（serde_json 默认的 Map 按键名排序）。"""
    for e in log:
        b = e['body']
        if b.get('type') == 'Resumed' and b['cause']['type'] == 'Approval':
            for d in b['cause'].get('decisions', ()):
                if d['call'] == call and d['decision']['type'] == 'Approve' and 'edited_args' in d['decision']:
                    args = json.dumps(d['decision']['edited_args'], ensure_ascii=False, separators=(',', ':'),
                                      sort_keys=True)
                    return f'[The approver changed the arguments to: {args}]'
    return None


def report_usage(inp):
    """带用量的回报的用量（I14、U）；别的输入是 None。ModelDone 一定带。"""
    if inp['type'] in K.U_INPUTS:
        return inp.get('usage')
    return None


def epoch_of_error(st, log):
    """3.6：阶段是 Stopped{Budget} 或 Stopped{Interrupted} 时，log[epoch] 就是让它停下的那条 Suspended。"""
    p = st.phase
    if p[0] != 'Stopped' or p[1][0] == 'Paused':
        return None
    if not 1 <= st.epoch <= len(log):
        return f'epoch {st.epoch} 不在日志里'
    b = log[st.epoch - 1]['body']
    if (b.get('type') != 'Suspended' or b['reason']['type'] not in ('Budget', 'Interrupted')
            or K.why_of(b['reason']) != p[1]):
        return f'log[{st.epoch}] 是 {b.get("type")}，不是让它停下的 Suspended（阶段 {K.phase_col(p)}）'
    later = [e['seq'] for e in log[st.epoch:] if e['body'].get('type') == 'Suspended']
    if later:
        return f'epoch {st.epoch} 之后还有 Suspended {later}'
    return None


def strip_content(ev):
    """I6：把“内容”（3.11）换成占位符，出错信息也换掉；状态必须完全不变（不排除任何字段）。"""
    def blocks(bs):
        out = []
        for blk in bs:
            t = blk.get('type')
            if t == 'Text':
                out.append({'type': 'Text', 'text': ''})
            elif t == 'ToolCall':
                out.append({'type': 'ToolCall', 'id': blk['id'], 'name': blk['name'], 'args': None})
            elif t == 'Thinking':
                out.append({'type': 'Thinking', 'text': '', 'provider': blk['provider']})
            elif t == 'Opaque':
                out.append({'type': 'Opaque', 'provider': blk['provider'], 'data': None})
            else:
                out.append({'type': 'Gone', 'reason': 'Erased'})
        return out
    b = dict(ev['body'])
    t = b.get('type')
    if 'content' in b:
        b['content'] = blocks(b['content'])
    if t == 'Compacted':
        b['summary'] = []
    if t == 'Custom':
        b['data'] = None
    if t == 'Suspended' and b['reason']['type'] == 'Interrupted' and b['reason']['cause']['type'] == 'Failed':
        c = dict(b['reason']['cause'])
        c['message'] = ''
        b['reason'] = {'type': 'Interrupted', 'cause': c}
    return {'v': ev['v'], 'seq': ev['seq'], 'at_ms': ev['at_ms'], 'body': b}


def i6_check(log):
    a = K.replay(log)
    b = K.replay([strip_content(e) for e in log])
    if a.to_json() != b.to_json():
        return '内容换成占位符后状态不同'
    return None


# ---------------------------------------------------------------------------------------------- 模拟状态
class Sim:
    """一次模拟：内核状态、日志、在途的事、检查用的记录。

    infl：元组，每项是 (kind, effect, aborted, current)，kind 是 P / M / G / X。
      current=False：已被更新的同类 effect（P、M 同类；G 同类）或改 epoch 的事件取代，回报必须被拒
      （带用量的按 U 接受，只落一条 Usage）。
    spent：I14 的影子合计：每个送达时会话没 Ended 的带用量回报，它的 cost_micros 加进去。
    """
    __slots__ = ('st', 'log', 'infl', 'env', 'recov', 'used_appr', 'susp', 'running', 'snap', 't', 'spent')

    def copy(self):
        n = Sim.__new__(Sim)
        for f in Sim.__slots__:
            setattr(n, f, getattr(self, f))
        return n

    def key(self):
        infl = []
        for kind, fx, ab, cur in self.infl:
            if kind == 'P':
                k = (fx['epoch'], fx['force'], tuple(fx['cuts']))
            elif kind == 'M':
                k = (fx['epoch'], fx['upto'])
            elif kind == 'G':
                k = (fx['epoch'], tuple(fx['calls']), tuple(fx['approved']))
            else:
                k = fx['call']
            infl.append((kind, k, ab, cur))
        return (self.st.key(), tuple(sorted(infl)), self.env, self.recov, self.used_appr, self.susp,
                self.running, self.snap, self.spent)


def _add(tup, x):
    return tup if x in tup else tuple(sorted(tup + (x,)))


_ACTS = {}


def _act(*a):
    """动作元组去重共用，省内存。"""
    return _ACTS.setdefault(a, a)


class World:
    # 随机运行另外试的三种 Prepare 回报（带注入的强制压缩没结果、带注入的切点不合法、不带用量的 PrepareFailed）。
    # 语料（corpus.py）关掉它们：它们不产生新的桶，只会挤掉更深处的真实样本。
    extra_rnd = True

    def __init__(self, caps, gate_opts=('AS', 'AX', 'Ask', 'Deny'), done_ns=(1, 2)):
        self.caps = caps
        self.gate_opts = gate_opts
        self.done_ns = done_ns

    def initial(self):
        ev = K.envelope(1, T0_MS, K.session_started('s1', '/work', NAMES, LIMITS))
        sim = Sim()
        sim.st = K.evolve(K.State(), ev)
        sim.log = (ev,)
        sim.infl = ()
        sim.env = bytes(len(CAP_KEYS))
        sim.recov = ()
        sim.used_appr = ()
        sim.susp = ()
        sim.running = ()
        sim.snap = None
        sim.t = 1
        sim.spent = 0
        return sim

    def env(self, sim, k):
        return sim.env[CI[k]]

    # ------------------------------------------------------------------ 可做的动作
    def actions(self, sim, rnd=False):
        c = self.caps
        s = sim.st
        ph = s.phase
        e = sim.env
        a = []
        if e[CI['send']] < c['send']:
            a.append(_act('send', 'u'))
            a.append(_act('send', 'r1'))
        a.append(_act('cont',))
        if ph[0] == 'AwaitApproval':
            asks = s.batch[2] if s.batch is not None else ()
            a.append(_act('appr', 'yes'))
            a.append(_act('appr', 'no'))
            if len(asks) >= 2:
                a.append(_act('appr', 'firstno'))
            if rnd:
                a.append(_act('appr', 'edit'))
                a.append(_act('appr', 'partial'))
        if sim.used_appr and e[CI['stale']] < c['stale']:
            a.append(_act('appr', 'stale'))
        if ph[0] == 'Stopped' and ph[1][0] == 'Budget':
            if e[CI['budget']] < c['budget']:
                a.append(_act('budget', 'raise'))
            if rnd:
                a.append(_act('budget', 'same'))
        if e[CI['graceful']] < c['graceful']:
            a.append(_act('cancel', 'Graceful'))
        if e[CI['now']] < c['now']:
            a.append(_act('cancel', 'Now'))
        if e[CI['end']] < c['end']:
            a.append(_act('cancel', 'End'))
        if e[CI['custom']] < c['custom']:
            a.append(_act('custom',))
        for j, (kind, fx, aborted, _cur) in enumerate(sim.infl):
            if kind == 'P':
                cuts = fx['cuts']
                if fx['force']:
                    a.append(_act('P', j, 'none'))
                    if rnd and self.extra_rnd and e[CI['inject']] < c['inject']:
                        a.append(_act('P', j, 'none_inject'))
                    if cuts:
                        a.append(_act('P', j, 'cut_last'))
                        if rnd and len(cuts) > 1:
                            a.append(_act('P', j, 'cut_first'))
                else:
                    a.append(_act('P', j, 'plain'))
                    if cuts and e[CI['compact']] < c['compact']:
                        a.append(_act('P', j, 'cut_last'))
                        if rnd and len(cuts) > 1:
                            a.append(_act('P', j, 'cut_first'))
                    if e[CI['inject']] < c['inject']:
                        a.append(_act('P', j, 'inject'))
                if e[CI['badcut']] < c['badcut'] and self._bad_cut(sim) is not None:
                    a.append(_act('P', j, 'cut_bad'))
                    if rnd and self.extra_rnd and e[CI['inject']] < c['inject']:
                        a.append(_act('P', j, 'cut_bad_inject'))
                if e[CI['pfail']] < c['pfail']:
                    a.append(_act('P', j, 'fail'))
                    if rnd and self.extra_rnd:
                        a.append(_act('P', j, 'fail_nousage'))
            elif kind == 'M':
                a.append(_act('M', j, 'done0'))
                if e[CI['rounds']] < c['rounds']:
                    for nn in self.done_ns:
                        a.append(_act('M', j, f'done{nn}'))
                    if e[CI['three']] < c['three']:
                        a.append(_act('M', j, 'done3'))
                    if e[CI['maxtok']] < c['maxtok']:
                        a.append(_act('M', j, 'maxtok'))
                if e[CI['co']] < c['co']:
                    a.append(_act('M', j, 'overflow'))
                if e[CI['transient']] < c['transient']:
                    a.append(_act('M', j, 'transient'))
                if aborted or e[CI['mcancel']] < c['mcancel']:
                    a.append(_act('M', j, 'cancelled'))
            elif kind == 'G':
                opts = self.gate_opts + (('Invalid', 'AK') if rnd else ())
                approved = set(fx['approved'])
                # 批准过的调用：钩子汇总是 Ask 时执行器按放行算（R11），所以不会再回 Ask。
                per = [tuple(o for o in opts if not (o == 'Ask' and call in approved)) for call in fx['calls']]
                for outs in itertools.product(*per):
                    a.append(_act('G', j, outs))
            else:
                a.append(_act('X', j, 'Ok'))
                a.append(_act('X', j, 'Unknown'))
                if rnd:
                    a.append(_act('X', j, 'Error'))
                    a.append(_act('X', j, 'OkUsage'))
        if e[CI['crash']] < c['crash']:
            a.append(_act('crash',))
        return a

    def _bad_cut(self, sim):
        s = sim.st
        cand = [x for x in range(s.compacted_upto + 1, s.last_seq + 1) if x not in s.cuts]
        return cand[-1] if cand else None

    # ------------------------------------------------------------------ 动作 -> 输入
    def make_input(self, sim, act):
        """返回 (输入, 在途记录的下标或 None, 要加的上限计数)。动作不适用时返回 None。"""
        s = sim.st
        a0 = act[0]
        if a0 == 'send':
            return send_input('r1' if act[1] == 'r1' else None), None, 'send'
        if a0 == 'cont':
            return {'type': 'Resume', 'cause': {'type': 'Continue'}}, None, None
        if a0 == 'appr':
            pat = act[1]
            if pat == 'stale':
                of = max(sim.used_appr)
                ev = sim.log[of - 1]
                asks = [x['call'] for x in ev['body']['reason']['asks']]
                dec = [{'call': cc, 'decision': {'type': 'Approve'}} for cc in asks]
                return {'type': 'Resume', 'cause': {'type': 'Approval', 'of': of, 'decisions': dec}}, None, 'stale'
            if s.phase[0] != 'AwaitApproval':
                return None
            asks = list(s.batch[2]) if s.batch is not None else []
            if pat == 'yes':
                dec = [{'call': cc, 'decision': {'type': 'Approve'}} for cc in asks]
            elif pat == 'no':
                dec = [{'call': cc, 'decision': {'type': 'Reject', 'note': '不行'}} for cc in asks]
            elif pat == 'firstno':
                dec = [{'call': cc, 'decision': ({'type': 'Reject'} if i == 0 else {'type': 'Approve'})}
                       for i, cc in enumerate(asks)]
            elif pat == 'edit':
                dec = [{'call': cc, 'decision': ({'type': 'Approve', 'edited_args': {'x': 1}} if i == 0
                                                 else {'type': 'Approve'})} for i, cc in enumerate(asks)]
            else:
                dec = [{'call': cc, 'decision': {'type': 'Approve'}} for cc in asks[:-1]]
            return {'type': 'Resume', 'cause': {'type': 'Approval', 'of': s.phase[1], 'decisions': dec}}, None, None
        if a0 == 'budget':
            if act[1] == 'raise':
                lim = {'max_steps': (s.limits[0] or 0) + 2, 'max_cost_micros': (s.limits[1] or 0) + 200}
                return {'type': 'Resume', 'cause': {'type': 'Budget', 'limits': lim}}, None, 'budget'
            return {'type': 'Resume', 'cause': {'type': 'Budget', 'limits': K.limits_json(s.limits)}}, None, None
        if a0 == 'cancel':
            return {'type': 'Cancel', 'mode': act[1]}, None, {'Graceful': 'graceful', 'Now': 'now', 'End': 'end'}[act[1]]
        if a0 == 'custom':
            return {'type': 'CustomEmit', 'owner': 'ext', 'kind': 'k', 'data': {}}, None, 'custom'
        j = act[1]
        if j >= len(sim.infl) or sim.infl[j][0] != a0:
            return None
        kind, fx, _ab, _cur = sim.infl[j]
        v = act[2]
        if kind == 'P':
            base = {'type': 'Prepared', 'epoch': fx['epoch'], 'force': fx['force'], 'injected': []}
            inj = [{'origin': {'type': 'Extension', 'name': 'ext'}, 'content': INJ_TEXT, 'labels': []}]
            if v in ('plain', 'none'):
                return base, j, None
            if v == 'none_inject':
                # 强制压缩没给结果，但压缩器花了钱、钩子 1 注入了一条：T2 第 3 种，用量落，注入丢掉。
                base['injected'] = inj
                base['usage'] = usage(EXTRA_COST)
                return base, j, 'inject'
            if v in ('cut_last', 'cut_first'):
                up = fx['cuts'][-1] if v == 'cut_last' else fx['cuts'][0]
                base['compaction'] = {'upto': up, 'summary': SUMMARY, 'labels': []}
                base['usage'] = usage(EXTRA_COST)
                return base, j, 'compact'
            if v in ('cut_bad', 'cut_bad_inject'):
                up = self._bad_cut(sim)
                if up is None:
                    return None
                base['compaction'] = {'upto': up, 'summary': SUMMARY, 'labels': []}
                base['usage'] = usage(EXTRA_COST)
                if v == 'cut_bad_inject':
                    base['injected'] = inj
                return base, j, 'badcut'
            if v == 'inject':
                base['injected'] = inj
                return base, j, 'inject'
            d = {'type': 'PrepareFailed', 'epoch': fx['epoch'], 'message': 'hook failed'}
            if v == 'fail':
                # 压缩器已经花了钱、之后钩子 1 失败：用量放进 PrepareFailed.usage。
                d['usage'] = usage(EXTRA_COST)
            return d, j, 'pfail'
        if kind == 'M':
            if v.startswith('done') or v == 'maxtok':
                n = 1 if v == 'maxtok' else int(v[4:])
                content = ANSWER + [tool_call(i, raw=(v == 'maxtok')) for i in range(n)]
                stop = 'MaxTokens' if v == 'maxtok' else ('ToolUse' if n else 'EndTurn')
                cap = None if n == 0 else ('maxtok' if v == 'maxtok' else ('three' if n == 3 else 'rounds'))
                return ({'type': 'ModelDone', 'epoch': fx['epoch'], 'upto': fx['upto'], 'content': content,
                         'stop': stop, 'usage': usage(MODEL_COST), 'model': 'm', 'served_by': 'm', 'labels': []},
                        j, cap)
            cls = {'overflow': 'ContextOverflow', 'transient': 'Transient', 'cancelled': 'Cancelled'}[v]
            cap = {'overflow': 'co', 'transient': 'transient', 'cancelled': 'mcancel'}[v]
            d = {'type': 'ModelFailed', 'epoch': fx['epoch'], 'class': cls, 'message': 'model error'}
            if v == 'overflow':
                d['usage'] = usage(FAIL_COST)
            return d, j, cap
        if kind == 'G':
            outs = v
            if len(outs) != len(fx['calls']):
                return None
            appr = set(fx['approved'])
            return ({'type': 'Gated', 'epoch': fx['epoch'],
                     'outcomes': [{'call': cc, 'outcome': gate_outcome(o, cc in appr)}
                                  for cc, o in zip(fx['calls'], outs)]},
                    j, None)
        return tool_done(sim.log, fx['call'], v), j, None

    # ------------------------------------------------------------------ 一步
    def step(self, sim, act):
        """返回 (新模拟或 None（动作不适用，或调用方的输入被拒：什么都不变）, 违规列表, info)。"""
        if act[0] == 'crash':
            return self._crash(sim)
        made = self.make_input(sim, act)
        if made is None:
            return None, [], None
        inp, j, cap = made
        new = sim.copy()
        rec = None
        if j is not None:
            rec = sim.infl[j]
            new.infl = sim.infl[:j] + sim.infl[j + 1:]
        if cap is not None and j is not None:
            new.env = self._inc(new.env, cap)
        return self._apply(sim, new, inp, rec, cap if j is None else None)

    @staticmethod
    def _inc(env, k):
        e = bytearray(env)
        e[CI[k]] += 1
        return bytes(e)

    def _apply(self, sim, new, inp, rec, caller_cap):
        viols = []
        s = sim.st
        kb = s.key()
        now = T0_MS + sim.t
        step = K.decide(s, inp, now)
        if s.key() != kb:
            viols.append(('I5', 'decide 改了输入的状态'))
        info = {'inp': inp, 'ok': step.ok, 'reason': step.reason, 'events': step.events, 'effects': step.effects,
                'path': step.path, 'rule': step.rule}
        new.t = sim.t + 1
        u = report_usage(inp)
        counted = u is not None and s.phase != K.ENDED      # I14：送达时会话没 Ended 的带用量回报
        if not step.ok:
            if counted:
                viols.append(('I14', f'带用量的 {inp["type"]} 被拒（{step.reason}），用量没落'))
            if rec is None:
                return None, viols, info
            h = self.hang(new)
            if h and not self.hang(sim):
                viols.append(('HANG', h + f'（{inp["type"]} 被拒：{step.reason}）'))
            return new, viols, info
        if caller_cap is not None:
            new.env = self._inc(new.env, caller_cap)
        if s.phase == K.ENDED:
            viols.append(('END', f'{inp["type"]} 在 Ended 之后被接受'))
        only_usage = (len(step.events) == 1 and step.events[0]['body'].get('type') == 'Usage' and not step.effects)
        if rec is not None and rec[0] in ('P', 'M', 'G') and not rec[3] and (step.events or step.effects) \
                and not (u is not None and only_usage):
            viols.append(('STALE', f'过期的 {rec[0]} 回报被接受（{inp["type"]}）'))
        # I14：这一步落的 Usage 条数；影子合计
        n_usage = sum(1 for e in step.events if e['body'].get('type') == 'Usage')
        if n_usage != (1 if counted else 0):
            viols.append(('I14', f'{inp["type"]} 落了 {n_usage} 条 Usage（应为 {1 if counted else 0}）'))
        if counted:
            new.spent = min(sim.spent + u['cost_micros'], K.U64_MAX)
        # K1 / I5：草稿状态 = 从输入状态折叠这些事件；I8：seq 连续
        st2 = s
        for i, e in enumerate(step.events):
            if e['seq'] != len(sim.log) + 1 + i:
                viols.append(('I8', f'事件 seq {e["seq"]}，日志长 {len(sim.log)}'))
                break
            st2 = K.evolve(st2, e)
        if st2.key() != step.draft.key():
            viols.append(('I5', '草稿状态和折叠结果不同'))
        new.st = st2
        new.log = sim.log + tuple(step.events)
        # 事件层面的检查
        infl = list(new.infl)
        done_before = None
        for idx, e in enumerate(step.events):
            b = e['body']
            t = b.get('type')
            if t == 'ToolStarted':
                c = b['call']
                prior = new.log[:len(sim.log) + idx]
                if any(x['body'].get('type') == 'ToolStarted' and x['body']['call'] == c for x in prior):
                    viols.append(('I2', f'{c} 开始了两次'))
                # GRANT：只凭日志和这次 Gated 判（不看内核状态）
                was_approved = any(x['body'].get('type') == 'Resumed' and x['body']['cause']['type'] == 'Approval'
                                   and any(d['call'] == c and d['decision']['type'] == 'Approve'
                                           for d in x['body']['cause'].get('decisions', ()))
                                   for x in prior)
                want_by = {'type': 'Approval'} if was_approved else {'type': 'Rule'}
                allow = [o['outcome'] for o in inp.get('outcomes', ()) if o['call'] == c
                         and o['outcome']['type'] == 'Allow'] if inp['type'] == 'Gated' else []
                if b['grant']['by'] != want_by or not allow or b['grant']['reason'] != allow[0]['reason']:
                    viols.append(('GRANT', f'{c} 的 grant {b["grant"]}，应为 by={want_by["type"]}、'
                                           f'reason={allow[0]["reason"] if allow else "（不是 Gated 放行的）"}'))
                if new.susp:
                    viols.append(('I10', f'停着（{new.susp}）还落 ToolStarted {c}'))
                if done_before is None:
                    done_before = {x['body']['call'] for x in new.log if x['body'].get('type') == 'ToolResult'}
                started_now = {x['body']['call'] for x in step.events if x['body'].get('type') == 'ToolStarted'}
                ids = [i for i, _ in K.batch_calls(s)]
                if c in ids:
                    for prev in ids[:ids.index(c)]:
                        if prev not in done_before and prev not in started_now:
                            viols.append(('WAVE_ORDER', f'{c} 开始时前面的 {prev} 没结果也不在同一波'))
            elif t == 'ToolResult':
                c = b['call']
                prior = new.log[:len(sim.log) + idx]
                if any(x['body'].get('type') == 'ToolResult' and x['body']['call'] == c for x in prior):
                    viols.append(('ONE_RESULT', f'{c} 第二条结果'))
                new.running = tuple(r for r in new.running if r[0] != c)
            elif t == 'Inbound':
                rid = b.get('request_id')
                if rid is not None and any(x['body'].get('type') == 'Inbound' and x['body'].get('request_id') == rid
                                           for x in sim.log):
                    viols.append(('RID', f'request_id {rid} 落了两次'))
            elif t == 'Suspended':
                rt = b['reason']['type']
                tag = ('A', e['seq']) if rt == 'Approval' else (rt[0],)
                new.susp = _add(new.susp, tag)
            elif t == 'Resumed':
                if b['cause']['type'] == 'Approval':
                    of = b['cause']['of']
                    if of in new.used_appr:
                        viols.append(('I4', f'批准 {of} 用了两次'))
                    last = max((x['seq'] for x in new.log[:len(sim.log) + idx]
                                if x['body'].get('type') == 'Suspended' and x['body']['reason']['type'] == 'Approval'),
                               default=None)
                    if of != last:
                        viols.append(('I4', f'批准 {of} 不是最近一次（{last}）'))
                    new.used_appr = _add(new.used_appr, of)
                new.susp = tuple(x for x in new.susp if x == ('E',))
            elif t == 'Ended':
                new.susp = _add(new.susp, ('E',))
            elif t == 'Compacted':
                prior = new.log[:len(sim.log) + idx]
                prev_comp = max((x['body']['upto'] for x in prior if x['body'].get('type') == 'Compacted'), default=0)
                if not legal_cut_from_log(prior, b['upto'], prev_comp):
                    viols.append(('I11', f'Compacted.upto={b["upto"]} 不是合法切点'))
            if is_epoch_event(b):
                infl = [(k, fx, ab, False if k in ('P', 'M', 'G') else cur) for k, fx, ab, cur in infl]
        # 恢复（I3）
        if inp['type'] == 'Recover':
            was_running = K.calls_in(s, 'Running')
            for c in was_running:
                n = sum(1 for e in step.events if e['body'].get('type') == 'ToolResult' and e['body']['call'] == c
                        and e['body']['status'] == 'Unknown')
                if n != 1:
                    viols.append(('I3', f'{c} 恢复时有 {n} 条 Unknown'))
            for c in was_running:
                new.recov = _add(new.recov, c)
        # 要做的事
        gate_conc = {}
        if inp['type'] == 'Gated':
            for o in inp['outcomes']:
                if o['outcome']['type'] == 'Allow':
                    gate_conc[o['call']] = conc_code(o['outcome']['info']['concurrency'])
        for fx in step.effects:
            k = fx['type']
            if k == 'Exec':
                c = fx['call']
                if not any(x['body'].get('type') == 'ToolStarted' and x['body']['call'] == c for x in new.log):
                    viols.append(('I1', f'Exec {c} 之前没有 ToolStarted'))
                if c in new.recov:
                    viols.append(('I3', f'{c} 恢复后又被执行'))
                if new.susp:
                    viols.append(('I10', f'停着（{new.susp}）还发 Exec {c}'))
                mine = gate_conc.get(c, 'E')
                for other, oc in new.running:
                    if conflict_codes(mine, oc):
                        viols.append(('CONFLICT', f'{c}({mine}) 和 {other}({oc}) 同时在跑'))
                new.running = tuple(sorted(new.running + ((c, mine),)))
                infl.append(('X', fx, False, True))
            elif k == 'Prepare':
                if not fx['force']:
                    if K.over_budget(new.st.steps, new.st.cost_micros, new.st.limits) is not None:
                        viols.append(('BUDGET', f'预算超了还开新的一步（steps {new.st.steps}，cost {new.st.cost_micros}）'))
                if new.susp:
                    viols.append(('I10', f'停着（{new.susp}）还发 Prepare'))
                infl = [(kk, f2, ab, False if kk in ('P', 'M') else cur) for kk, f2, ab, cur in infl]
                infl.append(('P', fx, False, True))
            elif k == 'CallModel':
                st = new.st
                if st.limits[0] is not None and st.steps >= st.limits[0]:
                    viols.append(('BUDGET', f'steps {st.steps} ≥ max_steps {st.limits[0]} 还调模型'))
                if new.susp:
                    viols.append(('I10', f'停着（{new.susp}）还发 CallModel'))
                if fx['upto'] != st.last_seq:
                    viols.append(('I12', f'CallModel.upto {fx["upto"]} 不是最后一条 {st.last_seq}'))
                v = K.view(new.log, fx['upto'])
                viols.extend(pairing_errors(v))
                base = st.compacted_upto
                shown = {it['seq'] for it in v if it['type'] == 'Inbound'}
                hidden = [e['seq'] for e in new.log if e['body'].get('type') == 'Inbound' and e['seq'] > base
                          and e['seq'] <= fx['upto'] and e['seq'] not in shown]
                if hidden:
                    viols.append(('V_HIDDEN', f'Inbound {hidden} 不在视图里'))
                ab = view_code(v)
                if sim.snap is not None and sim.snap[0] == base:
                    prev = sim.snap[1]
                    if not (ab == prev or ab.startswith(prev + ',')):
                        viols.append(('I7', f'上次 [{prev}]，这次 [{ab}]'))
                new.snap = (base, ab)
                infl = [(kk, f2, a2, False if kk in ('P', 'M') else cur) for kk, f2, a2, cur in infl]
                infl.append(('M', fx, False, True))
            elif k == 'Gate':
                if new.susp:
                    viols.append(('I10', f'停着（{new.susp}）还发 Gate'))
                if fx['calls'] != K.calls_in(new.st, 'Pending'):
                    viols.append(('GATE_CALLS', f'Gate.calls {fx["calls"]} 不是全部 Pending'))
                infl = [(kk, f2, a2, False if kk == 'G' else cur) for kk, f2, a2, cur in infl]
                infl.append(('G', fx, False, True))
            elif k == 'Abort':
                infl = [(kk, f2, True, cur) for kk, f2, _a, cur in infl]
        new.infl = tuple(infl)
        if new.st.cost_micros != new.spent:
            viols.append(('I14', f'影子合计 {new.spent} != cost_micros {new.st.cost_micros}'))
        eo = epoch_of_error(new.st, new.log)
        if eo:
            viols.append(('EPOCH_OF', eo))
        # 回到 Idle
        if new.st.phase == K.IDLE and s.phase != K.IDLE:
            probs = []
            if new.st.batch is not None:
                probs.append('批没收尾')
            if K.owed(new.st):
                probs.append('还欠一次模型调用')
            v = K.view(new.log, new.st.last_seq)
            if v and not (v[-1]['type'] == 'Summary' or (v[-1]['type'] == 'Assistant'
                                                          and not K.tool_call_ids(v[-1]['content']))):
                probs.append(f'视图最后一条是 {v[-1]["type"]}')
            if probs:
                viols.append(('IDLE_WORK', '；'.join(probs)))
        h = self.hang(new)
        if h:
            viols.append(('HANG', h))
        return new, viols, info

    def _crash(self, sim):
        new = sim.copy()
        new.env = self._inc(sim.env, 'crash')
        new.infl = ()
        new.running = ()
        viols = []
        rep = K.replay(new.log)
        if rep.to_json() != sim.st.to_json():
            viols.append(('REPLAY', '崩溃后重放的状态不同'))
        r6 = i6_check(new.log)
        if r6 is not None:
            viols.append(('I6', r6))
        if rep.cost_micros != new.spent:
            viols.append(('I14', f'重放后 cost_micros {rep.cost_micros} != 影子合计 {new.spent}'))
        new.st = rep
        n2, v2, info = self._apply(new, new.copy(), {'type': 'Recover'}, None, None)
        if n2 is None:
            new.t = sim.t + 1
            return new, viols + v2, info
        return n2, viols + v2, info

    def hang(self, sim):
        s = sim.st
        ph = s.phase
        cur = [(k, fx) for k, fx, ab, c in sim.infl]
        xs = {fx['call'] for k, fx in cur if k == 'X'}
        for c in K.calls_in(s, 'Running'):
            if c not in xs:
                return f'{c} 是 Running，但没有在途的 Exec'
        if ph == K.MODEL:
            if not any(k in ('P', 'M') and fx['epoch'] == s.epoch for k, fx in cur):
                return 'Model 阶段没有当前 epoch 的 Prepare/CallModel 在途'
        elif ph == K.EXEC:
            if s.batch is None:
                return 'Exec 阶段没有批'
            if not K.calls_in(s, 'Running') and not any(k == 'G' and fx['epoch'] == s.epoch for k, fx in cur):
                return 'Exec 阶段没有 Running，也没有当前 epoch 的 Gate 在途'
        return None


def is_good(st):
    """I13 的终点：Idle、等批准、预算停、出错停；Ended 算终点（只有 Cancel{End} 到得了）。"""
    p = st.phase
    if p in (K.IDLE, K.ENDED) or p[0] == 'AwaitApproval':
        return True
    if p[0] == 'Stopped':
        w = p[1]
        return w[0] == 'Budget' or (w[0] == 'Interrupted' and w[1][0] == 'Failed')
    return False


def view_code(items):
    """视图的骨架，写成短字符串（省内存）：S<upto>、U<seq>、A<seq>、R<seq>，逗号分开。"""
    out = []
    for it in items:
        t = it['type']
        out.append(('S' + str(it['upto'])) if t == 'Summary' else (t[0] + str(it['seq'])))
    return ','.join(out)


# ---------------------------------------------------------------------------------------------- 打印
def fmt_view(ab):
    out = []
    for it in ab:
        if it[0] == 'A':
            out.append(f'A{it[1]}' + (f'[{",".join(it[2])}]' if it[2] else ''))
        elif it[0] == 'R':
            out.append(f'R:{it[1]}')
        else:
            out.append(f'{it[0]}{it[1]}')
    return '[' + ' '.join(out) + ']'


def fmt_event(e):
    b = e['body']
    t = b.get('type')
    x = ''
    if t == 'Inbound':
        x = '(' + b['origin']['type'] + (',rid' if b.get('request_id') else '') + ')'
    elif t == 'AssistantMessage':
        ids = K.tool_call_ids(b['content'])
        x = f'({",".join(ids)};upto={b["upto"]})'
    elif t in ('ToolStarted',):
        x = f'({b["call"]})'
    elif t == 'ToolResult':
        x = f'({b["call"]}={b["status"]})'
    elif t == 'Suspended':
        r = b['reason']
        x = '(' + r['type']
        if r['type'] == 'Interrupted':
            x += ':' + r['cause']['type'] + (':' + r['cause']['class'] if r['cause']['type'] == 'Failed' else '')
        elif r['type'] == 'Budget':
            x += ':' + r['kind']
        elif r['type'] == 'Approval':
            x += ':' + ','.join(a['call'] for a in r['asks'])
        x += ')'
    elif t == 'Resumed':
        x = '(' + b['cause']['type'] + ')'
    elif t == 'Compacted':
        x = f'(upto={b["upto"]})'
    return f'{e["seq"]}:{t}{x}'


def fmt_effect(fx):
    k = fx['type']
    if k == 'Exec':
        return f'Exec({fx["call"]})'
    if k == 'Gate':
        return f'Gate({",".join(fx["calls"])}' + (f';approved={",".join(fx["approved"])}' if fx['approved'] else '') + f';e{fx["epoch"]})'
    if k == 'Prepare':
        return f'Prepare(e{fx["epoch"]}' + (',force' if fx['force'] else '') + f',cuts={fx["cuts"]})'
    if k == 'CallModel':
        return f'CallModel(e{fx["epoch"]},upto={fx["upto"]})'
    return k


def fmt_input(inp):
    t = inp['type']
    if t == 'Resume':
        c = inp['cause']
        if c['type'] == 'Approval':
            return f'Resume{{Approval of={c["of"]} ' + ','.join(
                f'{d["call"]}:{d["decision"]["type"]}' for d in c['decisions']) + '}'
        return 'Resume{' + c['type'] + '}'
    if t == 'Cancel':
        return 'Cancel{' + inp['mode'] + '}'
    if t == 'Send':
        return 'Send' + ('{rid}' if inp.get('request_id') else '')
    if t == 'Prepared':
        x = f'e{inp["epoch"]}' + (',force' if inp['force'] else '')
        if inp.get('compaction'):
            x += f',compact upto={inp["compaction"]["upto"]}'
        if inp.get('injected'):
            x += ',inject'
        return f'Prepared{{{x}}}'
    if t == 'ModelDone':
        return f'ModelDone{{e{inp["epoch"]},{len(K.tool_call_ids(inp["content"]))} calls,{inp["stop"]}}}'
    if t == 'ModelFailed':
        return f'ModelFailed{{e{inp["epoch"]},{inp["class"]}}}'
    if t == 'Gated':
        return f'Gated{{e{inp["epoch"]},' + ' '.join(
            f'{o["call"]}={o["outcome"]["type"]}' + (('/' + o['outcome']['info']['concurrency']['type'][0])
                                                     if o['outcome']['type'] == 'Allow' else '')
            for o in inp['outcomes']) + '}'
    if t == 'ToolDone':
        return f'ToolDone{{{inp["call"]}={inp["outcome"]["type"]}}}'
    if t == 'PrepareFailed':
        return f'PrepareFailed{{e{inp["epoch"]}}}'
    return t


def render_trace(world, actions):
    sim = world.initial()
    lines = ['  0. 1:SessionStarted(max_steps=3,max_cost=100)']
    for i, a in enumerate(actions, 1):
        new, viols, info = world.step(sim, a)
        if info is None:
            lines.append(f'  {i}. {a} 不适用')
            continue
        pre = '崩溃 -> 重放 -> ' if a[0] == 'crash' else ''
        if not info['ok']:
            res = '拒绝 ' + str(info['reason'])
        else:
            res = '-> ' + (' '.join(fmt_event(e) for e in info['events']) or '无事件')
            if info['effects']:
                res += ' | ' + ' '.join(fmt_effect(f) for f in info['effects'])
        cur = new if new is not None else sim
        lines.append(f'  {i}. {pre}{fmt_input(info["inp"])} {res}   [{K.phase_col(cur.st.phase)}]')
        if new is not None:
            sim = new
    return '\n'.join(lines)


# ---------------------------------------------------------------------------------------------- 资源
class Budget:
    def __init__(self, max_seconds, mem_mb):
        self.t0 = time.time()
        self.max_seconds = max_seconds
        self.mem_bytes = mem_mb * 1024 * 1024
        self.mem_hit = False

    def elapsed(self):
        return time.time() - self.t0

    def left(self):
        return self.max_seconds - self.elapsed()

    def rss(self):
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return r if sys.platform == 'darwin' else r * 1024

    def mem_ok(self):
        if self.rss() > self.mem_bytes:
            self.mem_hit = True
            return False
        return True


# ---------------------------------------------------------------------------------------------- 广度搜索
def bfs(world, max_states, max_depth, seconds, budget, i6_every=50, sample=0, sample_seed=1):
    t0 = time.time()
    init = world.initial()
    ids = {hash(init.key()): 0}
    parent = array('q', [-1])
    pact = [None]
    depth = array('i', [0])
    good = bytearray([1 if is_good(init.st) else 0])
    expd = bytearray()
    next_mem = 2000
    estart = array('q')
    elist = array('q')
    sigs = [None]
    sims = {0: init}
    frontier = deque([0])
    first = {}
    counts = {}
    max_d = 0
    stop_reason = 'complete'
    expanded = 0
    replay_checked = 0
    while frontier:
        if len(parent) >= max_states:
            stop_reason = 'state cap'
            break
        if time.time() - t0 > seconds or budget.left() < 30:
            stop_reason = 'time cap'
            break
        if len(parent) >= next_mem:
            next_mem += 2000
            if not budget.mem_ok():
                stop_reason = 'memory cap'
                break
        sid = frontier.popleft()
        sim = sims.pop(sid)
        if sid != expanded:
            raise AssertionError('BFS order broken')
        estart.append(len(elist))
        expanded += 1
        d = depth[sid]
        if sid % i6_every == 0:
            replay_checked += 1
            if K.replay(sim.log).to_json() != sim.st.to_json():
                counts['REPLAY'] = counts.get('REPLAY', 0) + 1
                first.setdefault('REPLAY', (sid, None, '增量折叠 != 从头重放'))
            r6 = i6_check(sim.log)
            if r6 is not None:
                counts['I6'] = counts.get('I6', 0) + 1
                first.setdefault('I6', (sid, None, r6))
        if d >= max_depth:
            expd.append(0)
            continue
        expd.append(1)
        for a in world.actions(sim):
            new, viols, info = world.step(sim, a)
            if new is None:
                continue
            for tag, detail in viols:
                counts[tag] = counts.get(tag, 0) + 1
                if tag not in first:
                    first[tag] = (sid, a, detail)
            h = hash(new.key())
            nid = ids.get(h)
            if nid is None:
                nid = len(parent)
                ids[h] = nid
                parent.append(sid)
                pact.append(a)
                depth.append(d + 1)
                good.append(1 if is_good(new.st) else 0)
                max_d = max(max_d, d + 1)
                sims[nid] = new
                frontier.append(nid)
            if a[0] not in ('cancel', 'crash'):
                elist.append(nid)
    n = len(parent)
    samp = drain_sample(world, sims, depth, sample, sample_seed, budget) if sample and sims else None
    sims.clear()

    def path(i):
        out = []
        while i > 0:
            out.append(pact[i])
            i = parent[i]
        return out[::-1]

    # I13：反向可达性。没展开的状态按“能到”算（乐观）。
    ok = bytearray(n)
    for i in range(n):
        if good[i] or i >= expanded or not expd[i]:
            ok[i] = 1
    indeg = array('q', [0]) * (n + 1)
    for j in elist:
        indeg[j + 1] += 1
    for i in range(n):
        indeg[i + 1] += indeg[i]
    rev = array('q', [0]) * len(elist)
    fill = array('q', indeg)
    for i in range(expanded):
        lo = estart[i]
        hi = estart[i + 1] if i + 1 < expanded else len(elist)
        for p in range(lo, hi):
            j = elist[p]
            rev[fill[j]] = i
            fill[j] += 1
    del fill
    q = deque(i for i in range(n) if ok[i])
    while q:
        j = q.popleft()
        for p in range(indeg[j], indeg[j + 1]):
            i = rev[p]
            if not ok[i]:
                ok[i] = 1
                q.append(i)
    stuck = [i for i in range(expanded) if not ok[i]]
    stuck_traces = []
    seen_sig = set()
    for i in sorted(stuck, key=lambda i: depth[i]):
        acts = path(i)
        s2 = world.initial()
        for a in acts:
            s3, _v, _i = world.step(s2, a)
            if s3 is not None:
                s2 = s3
        sg = (K.phase_col(s2.st.phase), tuple(sorted({st for _, st in K.batch_calls(s2.st)})),
              tuple(sorted({k for k, *_ in s2.infl})))
        if sg in seen_sig:
            continue
        seen_sig.add(sg)
        stuck_traces.append((sg, acts))
        if len(stuck_traces) >= 8:
            break
    return dict(states=n, expanded=expanded, max_depth=max_d, stop_reason=stop_reason, edges=len(elist),
                seconds=round(time.time() - t0, 1), stuck=len(stuck), stuck_traces=stuck_traces,
                counts=counts, first={t: (path(v[0]) + ([v[1]] if v[1] is not None else []), v[2])
                                      for t, v in first.items()},
                replay_checked=replay_checked, full_depth=full_depth(depth, expanded, n), sample=samp)


# ---------------------------------------------------------------------------------------------- 收尾抽查（I13 的边界）
CALLER_STOPS = (('Paused',), ('Interrupted', ('Cancelled',)), ('Interrupted', ('Crashed',)))


def normal_result(world, sim, j):
    """在途的第 j 件事按“正常结果”回来：Prepare -> 不压缩直接调模型（force 的有切点就切最后一个，没有就不压）；
    CallModel -> 不带调用的回答；Gate -> 全部 Allow（Shared）；Exec -> Ok。"""
    kind, fx, _ab, _cur = sim.infl[j]
    if kind == 'P':
        return ('P', j, 'cut_last' if fx['force'] and fx['cuts'] else ('none' if fx['force'] else 'plain'))
    if kind == 'M':
        return ('M', j, 'done0')
    if kind == 'G':
        return ('G', j, tuple('AS' for _ in fx['calls']))
    return ('X', j, 'Ok')


def drain(world, sim, max_steps=200):
    """只让在途的事按正常结果回来（先发出的先回），不发调用方输入，直到走到好状态或没有在途的事。
    返回 (结果, 步数, 违规列表, 末状态)。结果：good / caller_stop（停在 Paused、Cancelled、Crashed，在途的事都回来了，
    只有调用方的 Resume 能让它走）/ stuck（别的地方停住）/ too_long。"""
    viols = []
    for k in range(max_steps):
        if is_good(sim.st):
            return 'good', k, viols, sim
        if not sim.infl:
            p = sim.st.phase
            return ('caller_stop' if p[0] == 'Stopped' and p[1] in CALLER_STOPS else 'stuck'), k, viols, sim
        new, v, _info = world.step(sim, normal_result(world, sim, 0))
        viols.extend(v)
        if new is None:
            return 'stuck', k, viols, sim
        sim = new
    return 'too_long', max_steps, viols, sim


def drain_sample(world, sims, depth, k, seed, budget):
    """从没展开的状态里按固定种子抽 k 个做 drain。调用方停的（caller_stop）再发一次 Resume{Continue}、接着 drain，
    单独记数（这一步超出“不发调用方输入”；续上之后要能走到好状态，N111）。"""
    t0 = time.time()
    ids = sorted(sims)
    pick = sorted(random.Random(seed).sample(ids, min(k, len(ids))))
    res = {'pool': len(ids), 'sampled': len(pick), 'depths': {}, 'outcome': {}, 'max_drain_steps': 0,
           'after_resume': {}, 'violations': {}, 'first': {}, 'examples': {}}
    for sid in pick:
        if budget.left() < 40:
            res['stopped_early'] = True
            break
        d = depth[sid]
        res['depths'][d] = res['depths'].get(d, 0) + 1
        out, steps, viols, end = drain(world, sims[sid])
        res['outcome'][out] = res['outcome'].get(out, 0) + 1
        res['max_drain_steps'] = max(res['max_drain_steps'], steps)
        if out != 'good' and out not in res['examples']:
            res['examples'][out] = {'sid': sid, 'phase': K.phase_col(end.st.phase)}
        for tag, detail in viols:
            res['violations'][tag] = res['violations'].get(tag, 0) + 1
            res['first'].setdefault(tag, detail)
        if out == 'caller_stop':
            new, v, info = world.step(end, ('cont',))
            out2 = 'resume_rejected'
            if new is not None:
                out2, _s, v2, _e = drain(world, new)
                v = v + v2
            res['after_resume'][out2] = res['after_resume'].get(out2, 0) + 1
            for tag, detail in v:
                res['violations'][tag] = res['violations'].get(tag, 0) + 1
                res['first'].setdefault(tag, detail)
    res['depths'] = dict(sorted(res['depths'].items()))
    res['seconds'] = round(time.time() - t0, 1)
    return res


def full_depth(depth, expanded, n):
    """所有深度 ≤ d 的状态都展开过的最大 d（这些深度上的每个输入序列都查过）。"""
    if expanded >= n:
        return max(depth) if n else 0
    return depth[expanded] - 1 if expanded < n else 0


# ---------------------------------------------------------------------------------------------- 随机运行
WEIGHT = {'P': 4.0, 'M': 4.0, 'G': 4.0, 'X': 4.0, 'crash': 0.15, 'cancel': 0.4}


def random_run(world, rng, length, on_step=None):
    """一次带种子的随机运行。on_step(动作前的模拟, 已改变状态的步数, info) 给 gen_vectors.py 抽向量用。"""
    sim = world.initial()
    acts = []
    found = []
    depth = 0
    for _ in range(length):
        cand = world.actions(sim, rnd=True)
        if not cand:
            break
        gsize = {}
        for a in cand:
            if a[0] == 'G':
                gsize[a[1]] = gsize.get(a[1], 0) + 1
        w = [WEIGHT.get(a[0], 1.0) / (gsize[a[1]] if a[0] == 'G' else 1) for a in cand]
        a = rng.choices(cand, weights=w)[0]
        new, viols, info = world.step(sim, a)
        acts.append(a)
        for tag, detail in viols:
            found.append((tag, detail, list(acts)))
        if on_step is not None and info is not None:
            on_step(sim, depth, info)
        if new is not None:
            sim = new
            depth += 1
    if K.replay(sim.log).to_json() != sim.st.to_json():
        found.append(('REPLAY', '运行结束时增量折叠 != 从头重放', list(acts)))
    r6 = i6_check(sim.log)
    if r6 is not None:
        found.append(('I6', r6, list(acts)))
    return found, sim


def reproduces(world, acts, tag):
    sim = world.initial()
    for a in acts:
        new, viols, info = world.step(sim, a)
        if any(t == tag for t, _ in viols):
            return True
        if new is not None:
            sim = new
    return False


def minimise(world, acts, tag, deadline):
    acts = list(acts)
    n = 2
    while len(acts) >= 2 and time.time() < deadline:
        chunk = max(1, len(acts) // n)
        removed = False
        for i in range(0, len(acts), chunk):
            cand = acts[:i] + acts[i + chunk:]
            if cand and reproduces(world, cand, tag):
                acts = cand
                n = max(n - 1, 2)
                removed = True
                break
        if not removed:
            if chunk == 1:
                break
            n = min(len(acts), n * 2)
    return acts


def run_random(world, runs, length, seed0, seconds, budget):
    t0 = time.time()
    first, counts = {}, {}
    events = 0
    done = 0
    for sd in range(seed0, seed0 + runs):
        if time.time() - t0 > seconds or budget.left() < 20:
            break
        if done % 500 == 0 and not budget.mem_ok():
            break
        rng = random.Random(sd)
        found, sim = random_run(world, rng, rng.randint(10, length))
        events += len(sim.log)
        done += 1
        seen = set()
        for tag, detail, acts in found:
            if tag in seen:
                continue
            seen.add(tag)
            counts[tag] = counts.get(tag, 0) + 1
            if tag not in first or len(acts) < len(first[tag][1]):
                first[tag] = (detail, acts, sd)
    return dict(runs=done, events=events, seconds=round(time.time() - t0, 1), counts=counts, first=first)


# ---------------------------------------------------------------------------------------------- main
def main():
    raise RuntimeError("gate-model-bad")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--quick', action='store_true', help='小预算冒烟')
    ap.add_argument('--profiles', default='wide,deep', help='广度搜索的字母表，逗号分开（wide、deep、quick）')
    ap.add_argument('--bfs-states', default='300000,300000', help='每个字母表的状态上限，逗号分开')
    ap.add_argument('--bfs-depth', type=int, default=60)
    ap.add_argument('--bfs-seconds', default='170,170', help='每个字母表的秒数上限，逗号分开')
    ap.add_argument('--runs', type=int, default=1_000_000, help='随机运行次数上限（按时间截断）')
    ap.add_argument('--length', type=int, default=70)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--sample', type=int, default=2000, help='每个字母表从没展开的状态里抽多少个做收尾抽查')
    ap.add_argument('--sample-seed', type=int, default=1)
    ap.add_argument('--max-seconds', type=int, default=570, help='整次运行的墙上时间上限')
    ap.add_argument('--mem-mb', type=int, default=700)
    ap.add_argument('--json', default=None, help='结果写到这个文件')
    args = ap.parse_args()
    budget = Budget(args.max_seconds, args.mem_mb)
    profiles = [p for p in args.profiles.split(',') if p]
    states = [int(x) for x in args.bfs_states.split(',')]
    secs = [int(x) for x in args.bfs_seconds.split(',')]
    if args.quick:
        profiles, states, secs, args.runs, args.sample = ['quick'], [30_000], [60], 400, 200
    out_path = args.json or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         'results_quick.json' if args.quick else 'results_full.json')
    result = {'args': vars(args), 'profiles': {p: {k: (list(v) if isinstance(v, tuple) else v)
                                                   for k, v in PROFILES[p].items()} for p in profiles},
              'caps_rand': CAPS_RAND, 'limits': LIMITS, 'bfs': {}, 'stuck': []}
    viol = {}
    stuck_total = 0
    for i, prof in enumerate(profiles):
        wb = World(**PROFILES[prof])
        b = bfs(wb, states[min(i, len(states) - 1)], args.bfs_depth, secs[min(i, len(secs) - 1)], budget,
                sample=args.sample, sample_seed=args.sample_seed)
        stuck_total += b['stuck']
        print(f'BFS[{prof}]：{b["states"]} 个状态，展开 {b["expanded"]}，最深 {b["max_depth"]}，'
              f'完整到深度 {b["full_depth"]}，停因 {b["stop_reason"]}，{b["seconds"]} 秒；卡死状态（I13）{b["stuck"]} 个；'
              f'重放和 I6 抽查 {b["replay_checked"]} 次；峰值内存 {round(budget.rss() / 1048576)}MB', flush=True)
        sp = b['sample']
        if sp is not None:
            print(f'  收尾抽查：从 {sp["pool"]} 个没展开的状态里抽 {sp["sampled"]} 个（深度 {sp["depths"]}），'
                  f'结果 {sp["outcome"]}，最长 {sp["max_drain_steps"]} 步；调用方停的再发 Resume{{Continue}}：'
                  f'{sp["after_resume"]}；违规 {sp["violations"] or "无"}；{sp["seconds"]} 秒', flush=True)
            for t, c in sp['violations'].items():
                viol.setdefault(t, {'source': f'BFS[{prof}] 收尾抽查', 'detail': sp['first'][t], 'length': 0,
                                    'trace': '', 'sample_hits': c})
            if sp['outcome'].get('stuck') or sp['outcome'].get('too_long') or \
                    sp['after_resume'].get('stuck') or sp['after_resume'].get('too_long'):
                viol.setdefault('SAMPLE_STUCK', {'source': f'BFS[{prof}] 收尾抽查', 'detail': repr(sp['examples']),
                                                 'length': 0, 'trace': ''})
        result['bfs'][prof] = {k: v for k, v in b.items() if k not in ('first', 'stuck_traces')}
        result['bfs'][prof]['rss_mb'] = round(budget.rss() / 1048576)
        for t, (acts, detail) in b['first'].items():
            if t not in viol:
                viol[t] = {'source': f'BFS[{prof}]（字母表上限内最短）', 'detail': detail, 'length': len(acts),
                           'trace': render_trace(wb, acts), 'bfs_hits': b['counts'].get(t, 0)}
        result['stuck'] += [{'profile': prof, 'signature': repr(sg), 'length': len(acts),
                             'trace': render_trace(wb, acts)} for sg, acts in b['stuck_traces']]
        del b
        if budget.mem_hit:
            result['aborted'] = 'memory'
            _write(out_path, result, viol)
            print(f'内存超过 {args.mem_mb}MB，已保存进度到 {out_path}，退出', flush=True)
            sys.exit(3)
    wr = World(CAPS_RAND)
    r = run_random(wr, args.runs, args.length, args.seed, max(0, budget.left() - 45), budget)
    print(f'随机运行：{r["runs"]} 次（长 10–{args.length}），落盘事件 {r["events"]} 条，{r["seconds"]} 秒', flush=True)
    result['random'] = {k: v for k, v in r.items() if k != 'first'}
    for t, (detail, acts, sd) in r['first'].items():
        acts2 = minimise(wr, acts, t, time.time() + min(20, max(1, budget.left() - 15)))
        v = viol.setdefault(t, {'source': f'随机种子 {sd}，ddmin 缩短', 'detail': detail, 'length': len(acts2),
                                'trace': render_trace(wr, acts2)})
        v['random_runs_hit'] = r['counts'].get(t, 0)
    result['seconds'] = round(budget.elapsed(), 1)
    result['rss_mb'] = round(budget.rss() / 1048576)
    if budget.mem_hit:
        result['aborted'] = 'memory'
    _write(out_path, result, viol)
    for t in sorted(viol):
        v = viol[t]
        print(f'\n[{t}] {CHECKS.get(t, "")}\n  {v["detail"]}\n  来源：{v["source"]}\n{v["trace"]}')
    for s in result['stuck']:
        print(f'\n[I13 卡死] {s["signature"]}（{s["length"]} 步）\n{s["trace"]}')
    print(f'\n合计：违规种类 {len(viol)}：{", ".join(sorted(viol)) or "无"}；卡死状态 {stuck_total}；'
          f'用时 {result["seconds"]} 秒；峰值内存 {result["rss_mb"]}MB；结果 {out_path}')
    if budget.mem_hit:
        sys.exit(3)
    sys.exit(1 if viol or stuck_total else 0)


def _write(path, result, viol):
    result['violations'] = viol
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
