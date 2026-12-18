#!/usr/bin/env python3
"""用参考模型生成内核的测试向量。可重复跑，结果确定。

写到 <repo>/crates/agent-kernel/tests/data/vectors/：
  t01_send.json 到 t15_custom_emit.json  每条规则一个文件：语料里这条输入的每个（阶段、分支）一条，外加点名的事故场景
  u_stale_usage.json                    规则 U：过期的带用量回报（按 U 接受的都在这里），外加 U 的边界（不带用量、Ended 之后）
  prd.json                              PRD 里内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4），外形和上面的 decide 向量文件一样
  table.json                            “输入 × 阶段”表每格一条（15 行 × 8 列）
  random.json                           从带种子的随机运行里抽的深层的步（比广度搜索完整展开的层更深），外形和 decide 向量文件一样；
                                        尽量铺满“输入 × 阶段”的格子，接受和拒绝都有，和别的向量文件里重复的（状态、输入）不要
  evolve.json                           evolve 每种分支组合一条：{name, given, expect_state}
  view.json                             view 每种规则组合一条，外加事故场景，最后是 VW6、VW7、VW8 的场景：{name, given, upto, expect_view}
  truncate.json                         truncate：spec 的例子和边界（每个上限正好、少一、多一；多字节、CRLF、没有换行、空串）：
                                        {name, text, limits, mode, expect}

用法：python3 -I gen_vectors.py [--repo 仓库根目录]（默认是脚本所在目录的上一级）
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import corpus as C  # noqa: E402
import explore as X  # noqa: E402
import kernel_model as K  # noqa: E402

# 规则 -> (文件名, 模型函数, Rust 文件)。一条规则一个函数，函数名和 Rust 文件对应。
RULE_FILES = {
    'T1': ('t01_send', 't1_send', 'src/decide/send.rs'),
    'T2': ('t02_prepared', 't2_prepared', 'src/decide/prepared.rs'),
    'T2b': ('t02b_prepare_failed', 't2b_prepare_failed', 'src/decide/prepared.rs'),
    'T3': ('t03_model_done', 't3_model_done', 'src/decide/model.rs'),
    'T4': ('t04_model_failed', 't4_model_failed', 'src/decide/model.rs'),
    'T5': ('t05_gated', 't5_gated', 'src/decide/gated.rs'),
    'T6': ('t06_resume_approval', 't6_resume_approval', 'src/decide/approval.rs'),
    'T7': ('t07_tool_done', 't7_tool_done', 'src/decide/tool_done.rs'),
    'T9': ('t09_cancel_graceful', 't9_cancel_graceful', 'src/decide/cancel.rs'),
    'T10': ('t10_cancel_now', 't10_cancel_now', 'src/decide/cancel.rs'),
    'T11': ('t11_cancel_end', 't11_cancel_end', 'src/decide/cancel.rs'),
    'T12': ('t12_resume_continue', 't12_resume_continue', 'src/decide/resume.rs'),
    'T13': ('t13_resume_budget', 't13_resume_budget', 'src/decide/resume.rs'),
    'T14': ('t14_recover', 't14_recover', 'src/decide/recover.rs'),
    'T15': ('t15_custom_emit', 't15_custom_emit', 'src/decide/custom.rs'),
    'U': ('u_stale_usage', 'u_stale_usage', 'src/decide/mod.rs'),
}
GENERATED_BY = 'model/gen_vectors.py（参考模型 model/kernel_model.py）'
COL_ORDER = {c: i for i, c in enumerate(K.COLUMNS)}
ROW_ORDER = {r: i for i, r in enumerate(K.ROWS)}
LABEL_ORDER = {k: i for i, k in enumerate(K.BRANCHES)}

def tool_done_again(usage):
    """同一个调用第二次回报（它已经 Done）：运行时按规矩不会这样报，合成输入。"""
    def make(sim):
        d = {'type': 'ToolDone', 'call': 'c3_0', 'outcome': {'type': 'Ok', 'content': [{'type': 'Text', 'text': 'r'}],
                                                              'labels': []}}
        if usage:
            d['usage'] = X.usage(X.EXTRA_COST)
        return d
    return make


# 点名的事故场景（评审时提过的）和规则的边界：(放进哪个规则的文件, 名字, 动作序列)。最后一个动作就是向量的输入，
# 前面的动作产生 given；最后一个动作也可以是 ('raw', 函数)，函数从模拟状态造出输入（合成输入）。
# 动作的写法见 explore.World.actions；('P', None, v) 指第一条没过期的在途 Prepare，('X', 'c3_0', v) 按调用找，
# ('M', 'stale', v) 指第一条过期的。
INCIDENTS = [
    ('T4', '事故：上下文超长，先强制压缩',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'overflow')]),
    ('T2', '事故：上下文超长，压缩器没给结果',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'overflow'), ('P', None, 'none')]),
    ('T2', '事故：上下文超长，强制压缩后照常调模型',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'plain'),
      ('M', None, 'overflow'), ('P', None, 'cut_last')]),
    ('T4', '事故：压缩过了还超长，出错停',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'plain'),
      ('M', None, 'overflow'), ('P', None, 'cut_last'), ('M', None, 'overflow')]),
    ('T3', '事故：暂停后模型的回答迟到（照样落下，不过闸门）',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('M', None, 'done1')]),
    ('T12', '事故：暂停时迟到的回答落了，继续后去过闸门',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('M', None, 'done1'), ('cont',)]),
    ('U', '事故：立刻停之后模型的回答迟到（过期；带用量走 U，只落 Usage）',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Now'), ('M', 'stale', 'done1')]),
    ('T4', '事故：立刻停之后被中止的模型调用回 Cancelled（过期，拒绝）',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Now'), ('M', 'stale', 'cancelled')]),
    ('T7', '事故：立刻停之后工具结果迟到（照样落下，不往前走）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('cancel', 'Now'),
      ('X', 'c3_0', 'Ok')]),
    ('T14', '事故：崩溃恢复，工具在跑',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('crash',)]),
    ('T14', '事故：崩溃恢复，在等模型',
     [('send', 'u'), ('P', None, 'plain'), ('crash',)]),
    ('T14', '事故：崩溃恢复，在等批准（不落 Suspended）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('crash',)]),
    ('T6', '事故：过期的批准（用上一次的 susp_seq）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'yes'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'), ('P', None, 'plain'), ('M', None, 'done1'),
      ('G', None, ('Ask',)), ('appr', 'stale')]),
    ('T5', '事故：两个 Exclusive 调用分两波，第一波只开第一个',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AX', 'AX'))]),
    ('T7', '事故：批准时改了参数，工具回 Unknown（运行时把那句话加在 note 最前面，换行后接原来的说明）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'edit'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Unknown')]),
    ('T7', '事故：批准时改了参数，工具回说明为空的 Unknown（note 只有那句话）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'edit'),
      ('G', None, ('AX',)), ('raw', lambda sim: X.tool_done(sim.log, 'c3_0', 'UnknownEmpty'))]),
    ('T7', '事故：第一波收尾，剩下的重新过闸门',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AX', 'AX')),
      ('X', 'c3_0', 'Ok')]),
    ('T5', '事故：第二波前规则变了，改成拒绝',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AX', 'AX')),
      ('X', 'c3_0', 'Ok'), ('G', None, ('Deny',))]),
    ('T5', '事故：第二波前规则变了，改成要问',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AX', 'AX')),
      ('X', 'c3_0', 'Ok'), ('G', None, ('Ask',))]),
    ('T5', '事故：W 只取开头一段互不冲突的：Shared、Exclusive、Shared 只开第一个',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done3'), ('G', None, ('AS', 'AX', 'AS'))]),
    ('T5', '事故：W 取开头一段：两个 Shared 一起开，后面的 Exclusive 等下一波',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done3'), ('G', None, ('AS', 'AS', 'AX'))]),
    ('T5', '事故：两个 Keyed 键相同算冲突，分两波',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AK', 'AK'))]),
    ('T6', '事故：两个调用都批准，带着 approved 一起再过闸门',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('Ask', 'Ask')), ('appr', 'yes')]),
    ('T2', '事故：压缩切点不合法',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'cut_bad')]),
    ('T1', '事故：模型回答时来了新消息（只落 Inbound）',
     [('send', 'u'), ('P', None, 'plain'), ('send', 'u')]),
    ('T3', '事故：模型回答时来了新消息，回答落下后接着走一步',
     [('send', 'u'), ('P', None, 'plain'), ('send', 'u'), ('M', None, 'done0')]),
    ('T1', '事故：工具在跑时来了新消息',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('send', 'u')]),
    ('T1', '事故：重复的 request_id（接受，不落事件）',
     [('send', 'r1'), ('send', 'r1')]),
    # T2 的第 2、3 种情况：用量先落，注入的消息和压缩结果都不落
    ('T2', 'T2 第 2 种：切点不合法（带用量和注入）：先落 Usage，再落 Failed{Prepare}；注入的消息和压缩结果都不落',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'cut_bad_inject')]),
    ('T2', 'T2 第 3 种：强制压缩没给结果（带用量和注入）：先落 Usage，再落 Failed{ContextOverflow}；注入的消息不落',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'overflow'), ('P', None, 'none_inject')]),
    ('T2b', 'PrepareFailed 带用量：先落 Usage，再落 Failed{Prepare}',
     [('send', 'u'), ('P', None, 'fail')]),
    # ToolStarted.grant
    ('T5', 'grant.by = Rule：规则放行的调用',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',))]),
    ('T5', 'grant.by = Approval：批准过的调用再过闸门放行，reason 是闸门给的 Allow{reason}',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'yes'),
      ('G', None, ('AX',))]),
    ('T5', 'grant.by 两种都有：一个批准过（Approval）、一个规则放行（Rule），同一波开始',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('Ask', 'AS')), ('appr', 'yes'),
      ('G', None, ('AS', 'AS'))]),
    # 规则 U：五种回报各一条“带用量、过期”；能不带用量的四种各一条“不带用量、过期”（仍是 Stale）
    ('U', 'U：Prepared 过期、带用量（暂停时压缩器的回报才到）：只落 Usage',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('cancel', 'Graceful'),
      ('P', None, 'cut_last')]),
    ('U', 'U：Prepared 过期、不带用量：仍是 Stale',
     [('send', 'u'), ('cancel', 'Graceful'), ('P', None, 'plain')]),
    ('U', 'U：PrepareFailed 过期、带用量：只落 Usage',
     [('send', 'u'), ('cancel', 'Graceful'), ('P', None, 'fail')]),
    ('U', 'U：PrepareFailed 过期、不带用量：仍是 Stale',
     [('send', 'u'), ('cancel', 'Graceful'), ('P', None, 'fail_nousage')]),
    ('U', 'U：ModelDone 过期（暂停后继续，旧的那次回答才到）：只落 Usage',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('cont',), ('M', 'stale', 'done0')]),
    ('U', 'U：ModelFailed 过期、带用量（暂停时回了 ContextOverflow）：只落 Usage',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('M', None, 'overflow')]),
    ('U', 'U：ModelFailed 过期、不带用量：仍是 Stale',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('M', None, 'transient')]),
    ('U', 'U：ToolDone 过期（同一个调用第二次回报）、带用量：只落 Usage{call}（合成输入）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AS', 'AS')), ('X', 'c3_0', 'Ok'),
      ('raw', tool_done_again(True))]),
    ('U', 'U：ToolDone 过期（同一个调用第二次回报）、不带用量：仍是 Stale（合成输入）',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AS', 'AS')), ('X', 'c3_0', 'Ok'),
      ('raw', tool_done_again(False))]),
    # U 不管 Ended：结束之后到的带用量回报仍是 Ended
    ('U', 'U 的边界：Ended 之后到的 Prepared（带用量）仍是 Ended',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('cancel', 'End'),
      ('P', 'stale', 'cut_last')]),
    ('U', 'U 的边界：Ended 之后到的 PrepareFailed（带用量）仍是 Ended',
     [('send', 'u'), ('cancel', 'End'), ('P', 'stale', 'fail')]),
    ('U', 'U 的边界：Ended 之后到的 ModelDone 仍是 Ended',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'End'), ('M', 'stale', 'done0')]),
    ('U', 'U 的边界：Ended 之后到的 ModelFailed（带用量）仍是 Ended',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'End'), ('M', 'stale', 'overflow')]),
    ('U', 'U 的边界：Ended 之后到的 ToolDone（带用量）仍是 Ended',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('cancel', 'End'),
      ('X', 'c3_0', 'OkUsage')]),
]

def send_text(text):
    def make(sim):
        return {'type': 'Send', 'inbound': {'origin': {'type': 'User'}, 'content': [{'type': 'Text', 'text': text}],
                                            'labels': []}}
    return make


# PRD 里内核能测的四例：(名字, 走哪条规则, 动作序列, 断言(输入前的状态, step))。名字以例的编号开头。
PRD_CASES = [
    ('PROOF-02：工具在跑时崩溃，Recover 落 ToolResult{Unknown} 和 Suspended{Interrupted{Crashed}}，不发 Exec', 'T14',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('crash',)],
     lambda st, step: [e['body']['type'] for e in step.events] == ['ToolResult', 'Suspended']
     and step.events[0]['body']['status'] == 'Unknown'
     and step.events[1]['body']['reason'] == {'type': 'Interrupted', 'cause': {'type': 'Crashed'}}
     and not any(f['type'] == 'Exec' for f in step.effects)),
    ('PROOF-02：崩溃恢复后 Resume{Continue}，发出的事里没有那个调用的 Exec', 'T12',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('crash',), ('cont',)],
     lambda st, step: step.ok and not any(f['type'] == 'Exec' for f in step.effects)),
    ('AUTH-07：用旧的 susp_seq 批准（Resume{Approval{of = 旧的 seq}}）是 StaleApproval', 'T6',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'yes'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'), ('P', None, 'plain'), ('M', None, 'done1'),
      ('G', None, ('Ask',)), ('appr', 'stale')],
     lambda st, step: not step.ok and step.reason == 'StaleApproval'),
    ('TASK-08：Stopped{Paused} 时来 Send，只落 Inbound，不发任何事', 'T1',
     [('send', 'u'), ('P', None, 'plain'), ('cancel', 'Graceful'), ('send', 'u')],
     lambda st, step: st.phase == ('Stopped', ('Paused',))
     and [e['body']['type'] for e in step.events] == ['Inbound'] and not step.effects),
    ('TASK-08：Stopped{Interrupted} 时来 Send，只落 Inbound，不发任何事', 'T1',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'transient'), ('send', 'u')],
     lambda st, step: st.phase[0] == 'Stopped' and st.phase[1][0] == 'Interrupted'
     and [e['body']['type'] for e in step.events] == ['Inbound'] and not step.effects),
    ('9.4：等批准时来 Send（内容是“可以”），只落 Inbound，阶段仍是等批准，不发任何事', 'T1',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('raw', send_text('可以'))],
     lambda st, step: st.phase[0] == 'AwaitApproval'
     and [e['body']['type'] for e in step.events] == ['Inbound'] and not step.effects
     and step.draft.phase == st.phase),
]

# 视图的事故场景：(名字, 动作序列)。向量取最后一次 CallModel 的 upto。
VIEW_INCIDENTS = [
    ('事故：模型回答时来了新消息，新消息排在回答后面',
     [('send', 'u'), ('P', None, 'plain'), ('send', 'u'), ('M', None, 'done0'), ('P', None, 'plain')]),
    ('事故：工具在跑时来了新消息，新消息排在这批结果后面',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('send', 'u'),
      ('X', 'c3_0', 'Ok'), ('P', None, 'plain')]),
    ('事故：两个调用的结果倒着回来，视图按调用顺序排',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AS', 'AS')),
      ('X', 'c3_1', 'Ok'), ('X', 'c3_0', 'Ok'), ('P', None, 'plain')]),
    ('事故：压缩后视图从摘要开始',
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'cut_last')]),
    ('事故：注入的消息进视图',
     [('send', 'u'), ('P', None, 'inject')]),
]


REF_BLOCK = {'type': 'Ref', 'blob': {'hash': 'ab' * 32, 'len': 70000, 'media_type': 'text/plain'},
             'preview': 'first lines'}
REF_NO_PREVIEW = {'type': 'Ref', 'blob': REF_BLOCK['blob']}


class ContentWorld(X.World):
    """VW6 的场景：照 World 跑，只把 Send 的内容、工具 Ok 结果的内容换成给定的块（Ref、Gone）。"""

    def __init__(self, send_content=None, tool_content=None):
        super().__init__(X.CAPS_RAND)
        self.send_content = send_content
        self.tool_content = tool_content

    def make_input(self, sim, act):
        made = super().make_input(sim, act)
        if made is None:
            return None
        inp, j, cap = made
        if inp['type'] == 'Send' and self.send_content is not None:
            inp = dict(inp, inbound=dict(inp['inbound'], content=list(self.send_content)))
        elif inp['type'] == 'ToolDone' and inp['outcome']['type'] == 'Ok' and self.tool_content is not None:
            inp = dict(inp, outcome=dict(inp['outcome'], content=list(self.tool_content)))
        return inp, j, cap


def gone(reason):
    return {'type': 'Gone', 'reason': reason}


# VW6、VW7、VW8 的场景，排在 view.json 最后：(名字, World, 动作序列, 取哪几次 CallModel, 检查)。
# 每次取的 CallModel 一条向量，日志都是跑完的整份，upto 是那次 CallModel 的 upto。检查收 [(upto, 视图)]，不过就报错。
APPROVER_EDIT = '[The approver changed the arguments to: {"x":1}]'


def _results(views):
    return [it for it in views[-1][1] if it['type'] == 'ToolResult']


def _is_prefix(a, b):
    return len(a) <= len(b) and b[:len(a)] == a


VIEW_RULE_CASES = [
    ('VW6：用户消息里的 Gone 和 Ref 原样留着',
     ContentWorld(send_content=[gone('Erased'), REF_BLOCK]),
     [('send', 'u'), ('P', None, 'plain')], 'last',
     lambda views: views[-1][1][0]['content'] == [gone('Erased'), REF_BLOCK]),
    ('VW6：工具结果里的 Ref 和四种 Gone 原样留着',
     ContentWorld(tool_content=[REF_NO_PREVIEW, gone('Redacted'), gone('NotKept'), gone('Erased'), gone('Withdrawn')]),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'),
      ('P', None, 'plain')], 'last',
     lambda views: [r['content'] for r in _results(views)] == [[
         REF_NO_PREVIEW, gone('Redacted'), gone('NotKept'), gone('Erased'), gone('Withdrawn')]]),
    ('VW6：Denied、Unknown、Skipped 的结果，视图里只有日志里的内容，内核不加文字',
     X.World(X.CAPS_RAND),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done3'), ('G', None, ('Deny', 'AX', 'AS')), ('cancel', 'Now'),
      ('crash',), ('cont',), ('P', None, 'plain')], 'last',
     lambda views: [(r['status'], r['content']) for r in _results(views)] == [
         ('Denied', [{'type': 'Text', 'text': 'no'}]), ('Unknown', []), ('Skipped', [])]),
    ('VW7：视图只增',
     X.World(X.CAPS_RAND),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('send', 'u'),
      ('X', 'c3_0', 'Ok'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'plain')], 'all',
     lambda views: len(views) >= 3 and all(_is_prefix(a[1], b[1]) and len(a[1]) < len(b[1])
                                           for a, b in zip(views, views[1:]))),
    ('VW7 的例外：压缩那一次',
     X.World(X.CAPS_RAND),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'cut_last')], 'all',
     lambda views: len(views) == 2 and views[1][1][0]['type'] == 'Summary' and not _is_prefix(views[0][1], views[1][1])),
    ('VW8：批准时改了参数，工具回 Ok，那句话是结果内容的第一个 Text 块',
     X.World(X.CAPS_RAND),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'edit'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'), ('P', None, 'plain')], 'last',
     lambda views: [r['content'] for r in _results(views)] == [
         [{'type': 'Text', 'text': APPROVER_EDIT}, {'type': 'Text', 'text': 'r'}]]),
    ('VW8：批准时改了参数，工具回 Unknown，那句话在说明最前面，换行后接原来的说明',
     X.World(X.CAPS_RAND),
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'edit'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Unknown'), ('P', None, 'plain')], 'last',
     lambda views: [(r['status'], r['content']) for r in _results(views)] == [
         ('Unknown', [{'type': 'Text', 'text': APPROVER_EDIT + '\nlost'}])]),
]


def view_rule_vectors():
    out = []
    for name, world, acts, which, check in VIEW_RULE_CASES:
        sim, infos = C.run_actions(world, acts)
        uptos = [fx['upto'] for info in infos if info['ok'] for fx in info['effects'] if fx['type'] == 'CallModel']
        if not uptos:
            raise AssertionError(f'{name}：没有 CallModel')
        if which == 'last':
            uptos = uptos[-1:]
        views = [(u, K.view(sim.log, u)) for u in uptos]
        if not check(views):
            raise AssertionError(f'{name}：视图和场景说的不符：{views}')
        for k, (u, _v) in enumerate(views, 1):
            vname = name if which == 'last' else f'{name}：第 {k} 次调模型（upto={u}）'
            out.append(view_vector(vname, sim.log, u))
    return out


# truncate.json：(名字, 输入, max_lines, max_bytes)。期望由模型的 truncate 算出。
# 前 15 条是 03-kernel-view.md 原来手写的 15 个例子（按原来的先后），名字和任务卡 P1-K12 原来的 12 个用例一致。
TRUNCATE_CASES = [
    ('例 1：没超不截', 'a\nb\nc\n', 10, 100),
    ('例 2：行数正好到上限，最后一行没有换行，不截', 'a\nb\nc\nd', 4, 100),
    ('例 3：空串不截', '', 0, 0),
    ('例 4：行数超，按行留头留尾', 'a\nb\nc\nd\ne\n', 2, 100),
    ('例 5：奇数行上限，尾多留一行', 'a\nb\nc\nd\ne\n', 3, 100),
    ('例 6：单行超字节，切前缀后缀', 'abcdefghij', 10, 4),
    ('例 7：多字节字符只在边界上切', 'ééééé', 10, 5),
    ('例 8：后缀从字符边界开始', 'héllo wörld', 10, 7),
    ('例 9：最后一行没有换行', 'line1\nline2\nline3\nline4', 4, 12),
    ('例 10：字节先到', '12345\n12345\n12345\n12345\n', 100, 13),
    ('例 11：第一行比头的字节预算长，头取前缀，尾取整行', 'x' * 30 + '\nshort\n', 100, 20),
    ('例 12：头一行太长取前缀，尾取整行', 'aaaaaaaaaa\nb\n', 4, 12),
    ('例 13：行数上限为 0，只剩标记', 'abc', 0, 100),
    ('例 14：字节上限为 0，只剩标记', 'abc\ndef\n', 2, 0),
    ('例 15：默认上限，3000 行留头 1000 行、尾 1000 行', 'a\n' * 3000, 2000, 51200),
    # 行数上限：正好、少一、多一
    ('边界：行数正好等于上限，不截', 'a\nb\nc\n', 3, 1000),
    ('边界：行数比上限少一，不截', 'a\nb\n', 3, 1000),
    ('边界：行数比上限多一', 'a\nb\nc\nd\n', 3, 1000),
    ('边界：行数比上限多一，最后一行没有换行', 'a\nb\nc\nd', 3, 1000),
    ('边界：末尾有换行，行数超', 'a\nb\nc\n', 2, 1000),
    ('边界：末尾没有换行，行数超', 'a\nb\nc', 2, 1000),
    ('边界：只有换行的空行', '\n\n\n', 2, 1000),
    ('边界：只有一个换行，行数上限为 0', '\n', 0, 100),
    ('边界：行数上限为 1，只留尾一行', 'a\nb\n', 1, 100),
    # 字节上限：正好、少一、多一
    ('边界：字节数正好等于上限，不截', 'abcdefghij', 100, 10),
    ('边界：字节数比上限少一，不截', 'abcdefghi', 100, 10),
    ('边界：字节数比上限多一', 'abcdefghijk', 100, 10),
    ('边界：字节上限是奇数，尾多留一个字节', 'abcdefghij', 100, 5),
    ('边界：多行，字节数比上限多一，头的一行比头的预算多一取前缀，尾的一行正好等于尾的预算', '12345\n12345\n', 100, 11),
    ('边界：尾的一行比尾的预算多一，取后缀', '12345\n12345\n', 100, 10),
    ('边界：两个上限都正好，不截', 'a\nb\n', 2, 4),
    ('边界：两个上限都超', 'a\nb\nc\n', 2, 5),
    ('边界：中间一行比整个字节预算还长', 'a\n' + 'x' * 50 + '\nb\n', 10, 10),
    ('边界：最后一行比尾的预算长、没有换行，尾取后缀', 'short\n' + 'y' * 30, 100, 20),
    ('边界：行数上限为 1 的单行，只有尾的字节预算有用', 'abcdefghij', 1, 4),
    ('边界：空串，上限不为 0，不截', '', 10, 100),
    ('边界：非空，两个上限都是 0，只剩标记', 'x', 0, 0),
    # 多字节：头、尾的切点落在字符里的每一个位置
    *[(f'多字节：{len(ch.encode("utf-8"))} 字节的字符，切点落在字符里第 {off} 个字节', ch * 4, 10,
       2 * (len(ch.encode('utf-8')) + off))
      for ch in ('é', '中', '😀') for off in range(len(ch.encode('utf-8')))],
    ('多字节：按行取时数字节不数字符', '中\n中\n中\n', 100, 8),
    ('多字节：头的一行差一个字节，取前缀落在字符边界上', '中\n中\n中\n', 100, 7),
    ('多字节：第一行太长，前缀退到字符边界', '中中中\nab\n', 100, 8),
    ('多字节：最后一行太长，后缀进到字符边界', 'ab\n中中中', 100, 8),
    # CRLF：只认 \n，\r 是普通字节
    ('CRLF：按行留头留尾，\\r 留在行里', 'a\r\nb\r\nc\r\n', 2, 100),
    ('CRLF：头的前缀切在 \\r 和 \\n 之间', 'abc\r\ndef\r\n', 100, 8),
    ('CRLF：尾的后缀从 \\n 开始', 'abc\r\ndef\r\n', 100, 2),
    ('CRLF：单独的 \\r 不算换行', 'a\rb\rc', 100, 4),
]


def truncate_vectors():
    out = []
    labels = set()
    names = set()
    for name, text, max_lines, max_bytes in TRUNCATE_CASES:
        if name in names:
            raise AssertionError(f'truncate 向量重名：{name}')
        names.add(name)
        limits = {'max_lines': max_lines, 'max_bytes': max_bytes}
        notes = []
        got = K.truncate(text, limits, 'HeadTail', notes)
        labels.update(notes)
        out.append({'name': name, 'text': text, 'limits': limits, 'mode': 'HeadTail', 'expect': got})
    return out, [x for x in K.TRUNCATE_BRANCHES if x not in labels]


def vec_name(b):
    tag = '' if b['real'] else '（合成输入）'
    return f"{b['col']}：{' > '.join(b['path'])}{tag}"


def expect_of(ok, reason, events, effects):
    if ok:
        return {'accepted': {'events': list(events), 'effects': list(effects)}}
    return {'rejected': reason}


def bucket_vector(b):
    return {'name': vec_name(b), 'rule': b['rule'], 'given': list(b['log']), 'input': b['inp'],
            'now_ms': b['now'], 'expect': expect_of(b['ok'], b['reason'], b['events'], b['effects'])}


def last_input(world, sim, a):
    """最后一个动作对应的输入和 decide 用的状态。"""
    if a[0] == 'raw':
        return a[1](sim), sim.st
    a = C.resolve(sim, a)
    if a[0] == 'crash':
        return {'type': 'Recover'}, K.replay(sim.log)
    made = world.make_input(sim, a)
    if made is None:
        raise ValueError(f'动作不适用：{a}')
    return made[0], sim.st


def incident_vectors():
    world = X.World(X.CAPS_RAND)
    out = []
    for rule, name, acts in INCIDENTS:
        sim, _ = C.run_actions(world, acts[:-1])
        inp, st = last_input(world, sim, acts[-1])
        now = X.T0_MS + sim.t
        step = K.decide(st, inp, now)
        if rule == 'U':
            # U 的文件：按 U 接受的，和 U 管的五种回报被拒（不带用量的 Stale、Ended）的边界
            if inp['type'] not in K.U_INPUTS or not (step.rule == 'U' or step.reason in ('Stale', 'Ended')):
                raise AssertionError(f'{name}：{K.input_row(inp)} 走的是 {step.rule}/{step.reason}，不是 U 或 U 的边界')
        elif step.rule != rule:
            raise AssertionError(f'{name}：最后的输入走的是 {step.rule}，不是 {rule}')
        v = {'name': name, 'rule': step.rule, 'given': list(sim.log), 'input': inp, 'now_ms': now,
             'expect': expect_of(step.ok, step.reason, step.events, step.effects)}
        out.append((rule, v, step.path))
    return out


def prd_vectors():
    world = X.World(X.CAPS_RAND)
    out = []
    for name, rule, acts, check in PRD_CASES:
        sim, _ = C.run_actions(world, acts[:-1])
        inp, st = last_input(world, sim, acts[-1])
        now = X.T0_MS + sim.t
        step = K.decide(st, inp, now)
        if step.rule != rule or not check(st, step):
            raise AssertionError(f'{name}：走的是 {step.rule}，结果 {step.expect_json()}，和例子不符')
        given = list(sim.log)
        out.append(({'name': name, 'rule': step.rule, 'given': given, 'input': inp, 'now_ms': now,
                     'expect': expect_of(step.ok, step.reason, step.events, step.effects)}, step.path))
    return out


def view_vector(name, log, upto):
    """一条 view 向量。自检（和运行器 run_view_vectors 同一条规则）：log 里有 seq 不超过 upto 的 Compacted 时，
    用从 seq 等于 k + 1 的那条起的后缀再算一遍（k 是最后一条这样的 Compacted 的 upto），和整段的结果不同就停下报错。"""
    full = K.view(log, upto)
    comps = [e for e in log if e['seq'] <= upto and e['body'].get('type') == 'Compacted']
    if comps:
        k = comps[-1]['body']['upto']
        start = next((i for i, e in enumerate(log) if e['seq'] == k + 1), None)
        if start is None:
            raise AssertionError(f'{name}：日志里没有 seq {k + 1}，取不出后缀')
        if K.view(log[start:], upto) != full:
            vector = {'name': name, 'given': list(log), 'upto': upto, 'expect_view': full}
            raise AssertionError(f'{name}：用从 seq {k + 1} 起的后缀算出的视图和整段的不同：'
                                 f'{json.dumps(vector, ensure_ascii=False)}')
    return {'name': name, 'given': list(log), 'upto': upto, 'expect_view': full}


def view_incidents():
    world = X.World(X.CAPS_RAND)
    out = []
    for name, acts in VIEW_INCIDENTS:
        sim, infos = C.run_actions(world, acts)
        calls = [fx for info in infos if info['ok'] for fx in info['effects'] if fx['type'] == 'CallModel']
        if not calls:
            raise AssertionError(f'{name}：没有 CallModel')
        out.append(view_vector(name, sim.log, calls[-1]['upto']))
    return out


def sort_key(b):
    return (COL_ORDER[b['col']], not b['real'], [LABEL_ORDER[x] for x in b['path']])


# random.json：种子、深度、条数、大小
RANDOM_SEEDS = range(1, 601)      # 和 explore.py 的随机运行同一种跑法：random.Random(种子)，长度 randint(10, 70)
RANDOM_MIN_DEPTH = 12             # 广度搜索完整展开到第 11 层（deep 配置；wide 是第 6 层）：只取第 12 层及更深的步
RANDOM_TARGET = 240               # 至少 200 条
RANDOM_MAX_BYTES = 590_000       # 文件不超过约 600 KB


def canon(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def random_vectors(files):
    """从带种子的随机运行里抽深层的步，按“输入 × 阶段”格子轮流取，每格里按结果（接受走到的分支 / 拒绝码）轮流取。"""
    seen = set()
    for name, doc in files.items():
        if name in ('evolve.json', 'view.json'):
            continue
        for v in doc['vectors']:
            seen.add((canon(K.replay(v['given']).to_json()), canon(v['input'])))
    world = X.World(X.CAPS_RAND)
    cells = {}
    runs = {'steps': 0, 'deep_steps': 0, 'dup': 0}

    def on_step(sim, depth, info):
        runs['steps'] += 1
        cur['k'] += 1
        if depth < RANDOM_MIN_DEPTH:
            return
        runs['deep_steps'] += 1
        inp = info['inp']
        key = (canon(sim.st.to_json()), canon(inp))
        if key in seen:
            runs['dup'] += 1
            return
        seen.add(key)
        row, col = K.input_row(inp), K.phase_col(sim.st.phase)
        sig = ('接受：' + info['path'][-1]) if info['ok'] else ('拒绝：' + info['reason'])
        if info['ok'] and info['rule'] == 'U':
            sig = '接受：U'
        cells.setdefault((row, col), {}).setdefault(sig, []).append(
            (len(sim.log), cur['seed'], cur['k'], depth, sim.log, inp, X.T0_MS + sim.t))

    cur = {}
    for sd in RANDOM_SEEDS:
        cur['seed'], cur['k'] = sd, 0
        rng = random.Random(sd)
        found, _sim = X.random_run(world, rng, rng.randint(10, 70), on_step=on_step)
        if found:
            raise AssertionError(f'随机运行种子 {sd} 有违规：{found[0][:2]}')
    # 每格：结果种类按名字排，每种里日志短的先；轮流取
    queues = {}
    for (row, col), groups in cells.items():
        lists = [sorted(groups[g], key=lambda c: c[:3]) for g in sorted(groups)]
        q = []
        for i in range(max(len(x) for x in lists)):
            q.extend(x[i] for x in lists if i < len(x))
        queues[(row, col)] = q
    order = [(r, c) for r in K.ROWS for c in K.COLUMNS if (r, c) in queues]
    picked = []
    rnd = 0
    while len(picked) < RANDOM_TARGET and any(rnd < len(queues[k]) for k in order):
        for k in order:
            if rnd < len(queues[k]) and len(picked) < RANDOM_TARGET:
                picked.append((k, queues[k][rnd]))
        rnd += 1
    out = []
    size = 0
    for (row, col), (_n, sd, k, depth, log, inp, now) in picked:
        st = K.replay(log)
        step = K.decide(st, inp, now)
        v = {'name': f'随机：种子 {sd} 第 {k} 步（第 {depth} 层），{row} × {col}' + ('' if step.ok else f'，拒 {step.reason}'),
             'rule': step.rule, 'given': list(log), 'input': inp, 'now_ms': now,
             'expect': expect_of(step.ok, step.reason, step.events, step.effects)}
        n = len(canon(v)) + 4
        if size + n > RANDOM_MAX_BYTES:
            break
        size += n
        out.append(((row, col), v, step.path))
    stats = {'seeds': f'{RANDOM_SEEDS.start}–{RANDOM_SEEDS.stop - 1}', 'min_depth': RANDOM_MIN_DEPTH,
             'steps': runs['steps'], 'deep_steps': runs['deep_steps'], 'dup_dropped': runs['dup'],
             'cells_reached': len(queues), 'picked': len(out)}
    return out, stats


def dump_vectors_one_per_line(doc, f):
    """random.json 的写法：外形和别的文件一样，只是每条向量写成一行（不缩进），文件小一些。"""
    f.write('{\n')
    for k, v in doc.items():
        if k != 'vectors':
            f.write(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n')
    f.write(' "vectors": [\n')
    f.write(',\n'.join('  ' + json.dumps(v, ensure_ascii=False, separators=(',', ':')) for v in doc['vectors']))
    f.write('\n ]\n}\n')


def build(corp):
    """返回 {文件名: 文档}，以及覆盖统计。"""
    files = {}
    per_rule = {r: [] for r in RULE_FILES}
    for b in sorted(corp.buckets.values(), key=sort_key):
        per_rule[b['rule']].append((bucket_vector(b), b['path']))
    for rule, v, path in incident_vectors():
        per_rule[rule].append((v, path))
    covered_labels = set()
    for rule, (fname, fn, rust) in RULE_FILES.items():
        vecs = per_rule[rule]
        branches = {}
        for _v, path in vecs:
            for lab in path:
                branches[lab] = branches.get(lab, 0) + 1
                covered_labels.add(lab)
        files[fname + '.json'] = {
            'generated_by': GENERATED_BY, 'rule': rule, 'model_fn': fn, 'rust_file': rust,
            'branches': dict(sorted(branches.items(), key=lambda kv: LABEL_ORDER[kv[0]])),
            'vectors': [v for v, _ in vecs],
        }
    prd = prd_vectors()
    branches = {}
    for _v, path in prd:
        for lab in path:
            branches[lab] = branches.get(lab, 0) + 1
    files['prd.json'] = {'generated_by': GENERATED_BY, 'rule': 'PRD', 'model_fn': 'decide',
                         'rust_file': 'src/decide/mod.rs',
                         'branches': dict(sorted(branches.items(), key=lambda kv: LABEL_ORDER[kv[0]])),
                         'vectors': [v for v, _ in prd]}
    # table.json：每格一条，真实的优先、日志短的优先
    cells = {}
    for b in corp.buckets.values():
        k = (b['row'], b['col'])
        old = cells.get(k)
        rank = (not b['real'], len(b['log']), [LABEL_ORDER[x] for x in b['path']])
        if old is None or rank < old[0]:
            cells[k] = (rank, b)
    table = []
    for row in K.ROWS:
        for col in K.COLUMNS:
            if (row, col) in cells:
                b = cells[(row, col)][1]
                v = bucket_vector(b)
                v['name'] = f"{row} × {col}：{' > '.join(b['path'])}" + ('' if b['real'] else '（合成输入）')
                table.append(v)
    files['table.json'] = {'generated_by': GENERATED_BY, 'what': '“输入 × 阶段”表每格一条（T16）',
                           'rows': list(K.ROWS), 'columns': list(K.COLUMNS), 'vectors': table}
    rv, rstats = random_vectors(files)
    branches = {}
    rcells = {}
    for cell, _v, path in rv:
        rcells[cell] = rcells.get(cell, 0) + 1
        for lab in path:
            branches[lab] = branches.get(lab, 0) + 1
    files['random.json'] = {'generated_by': GENERATED_BY, 'rule': 'RANDOM', 'model_fn': 'decide',
                            'rust_file': 'src/decide/mod.rs',
                            'branches': dict(sorted(branches.items(), key=lambda kv: LABEL_ORDER[kv[0]])),
                            'vectors': [v for _c, v, _p in rv]}
    rstats['cells'] = {f'{r} × {c}': rcells[(r, c)] for r in K.ROWS for c in K.COLUMNS if (r, c) in rcells}
    rstats['accepted'] = sum(1 for _c, v, _p in rv if 'accepted' in v['expect'])
    rstats['rejected'] = len(rv) - rstats['accepted']
    # evolve.json
    ev = []
    ev_labels = set()
    for key, log in sorted(corp.evolve.items(), key=lambda kv: (len(kv[1]), kv[0])):
        ev_labels.update(key)
        ev.append({'name': ' + '.join(key), 'given': list(log), 'expect_state': K.replay(log).to_json()})
    files['evolve.json'] = {'generated_by': GENERATED_BY, 'model_fn': 'evolve', 'rust_file': 'src/evolve.rs',
                            'vectors': ev}
    # view.json
    vw = []
    vw_labels = set()
    for key, (log, upto) in sorted(corp.view.items(), key=lambda kv: (len(kv[1][0]), kv[0])):
        vw_labels.update(key)
        vw.append(view_vector('视图：' + (' + '.join(key) if key else '只有消息和回答'), log, upto))
    for v in view_incidents():
        notes = []
        K.view(v['given'], v['upto'], notes)
        vw_labels.update(notes)
        vw.append(v)
    vw.extend(view_rule_vectors())
    files['view.json'] = {'generated_by': GENERATED_BY, 'model_fn': 'view', 'rust_file': 'src/view.rs',
                          'vectors': vw}
    # truncate.json
    tr, tr_missing = truncate_vectors()
    files['truncate.json'] = {'generated_by': GENERATED_BY, 'model_fn': 'truncate', 'rust_file': 'src/truncate.rs',
                              'vectors': tr}
    stats = {
        'cells': len(cells), 'cells_total': len(K.ROWS) * len(K.COLUMNS),
        'missing_cells': [f'{r} × {c}' for r in K.ROWS for c in K.COLUMNS if (r, c) not in cells],
        'synthetic_only_cells': sorted(f'{r} × {c}' for (r, c), (rank, b) in cells.items() if not b['real']),
        'labels': len(covered_labels), 'labels_total': len(K.BRANCHES),
        'missing_labels': [x for x in K.BRANCHES if x not in covered_labels],
        'evolve_labels_missing': [x for x in K.EVOLVE_BRANCHES if x not in ev_labels],
        'view_labels': sorted(vw_labels),
        'rule_vectors': sum(len(files[fn + '.json']['vectors']) for fn, _f, _r in RULE_FILES.values()),
        'per_file': {n: len(f['vectors']) for n, f in files.items()},
        'table_vectors': len(table), 'evolve_vectors': len(ev), 'view_vectors': len(vw),
        'view_rule_vectors': len(vw) - len(corp.view) - len(VIEW_INCIDENTS),
        'truncate_vectors': len(tr), 'truncate_branches_missing': tr_missing,
        'incidents': len(INCIDENTS) + len(VIEW_INCIDENTS), 'prd_vectors': len(prd), 'random': rstats,
        'corpus_states': corp.states, 'corpus_decides': corp.decides, 'buckets': len(corp.buckets),
    }
    return files, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default=os.path.dirname(HERE))
    ap.add_argument('--states', type=int, default=100_000, help='语料广度搜索的状态上限')
    args = ap.parse_args()
    corp = C.collect(max_states=args.states, verbose=True)
    files, stats = build(corp)
    out = os.path.join(args.repo, 'crates', 'agent-kernel', 'tests', 'data', 'vectors')
    os.makedirs(out, exist_ok=True)
    for name, doc in files.items():
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            if name == 'random.json':
                dump_vectors_one_per_line(doc, f)
            else:
                json.dump(doc, f, ensure_ascii=False, indent=1)
                f.write('\n')
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    bad = stats['missing_cells'] or stats['missing_labels'] or [
        x for x in stats['evolve_labels_missing'] if x != 'E.Unknown'] or stats['random']['picked'] < 200 \
        or stats['truncate_branches_missing']
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
