#!/usr/bin/env python3
"""用参考模型生成 golden 日志：几段完整的会话，每段一个 .jsonl（一行一条事件）和一个 .expect.json。

写到 <repo>/crates/agent-kernel/tests/data/golden/v1/：
  <场景>.jsonl         从 SessionStarted 起的全部事件
  <场景>.expect.json   {scenario: 说明, state: 最终状态, status: 对外状态, upto: 最后一条的 seq, view: 截到 upto 的视图}

每段会话都用 explore.py 的驱动跑（decide -> 落盘 -> 折叠 -> effect 进在途），一路查全部不变量；有违规就报错退出。

用法：python3 -I gen_golden.py [--repo 仓库根目录]（默认是脚本所在目录的上一级）
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import corpus as C  # noqa: E402
import explore as X  # noqa: E402
import kernel_model as K  # noqa: E402

LIMITS_WIDE = {'max_steps': 20, 'max_cost_micros': 10_000}
EDITED_ARGS = {'x': 1}
# VW8 那句话（[The approver changed the arguments to: <json>]）由模拟的运行时在造 ToolDone 时加（explore.tool_done）。


def approve_edit_first_reject_second(sim):
    asks = list(sim.st.batch[2])
    return {'type': 'Resume', 'cause': {'type': 'Approval', 'of': sim.st.phase[1], 'decisions': [
        {'call': asks[0], 'decision': {'type': 'Approve', 'edited_args': EDITED_ARGS}},
        {'call': asks[1], 'decision': {'type': 'Reject', 'note': '这个不要'}}]}}


def aborted_model_cancelled(sim):
    """被立刻停中止的模型调用回 ModelFailed{Cancelled}，带着已经花了的用量（R10）。"""
    j = C.find(sim, 'M', lambda fx, ab, cur: ab)
    fx = sim.infl[j][1]
    return j, {'type': 'ModelFailed', 'epoch': fx['epoch'], 'class': 'Cancelled', 'message': 'cancelled',
               'usage': X.usage(X.FAIL_COST)}


# (场景, 说明, 上限, 步骤)。步骤是 explore 的动作，或 ('raw', 函数)：函数给出调用方的输入，
# 或 ('raw_done', 函数)：函数给出 (在途下标, 运行时的回报)。
SCENARIOS = [
    ('chat_plain', '两轮纯聊天', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'),
      ('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('tools_two_waves', '两个 Exclusive 调用分两波跑，每波前都过闸门', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('AX', 'AX')),
      ('X', 'c3_0', 'Ok'), ('G', None, ('AX',)), ('X', 'c3_1', 'Ok'), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('approval_exec', '要问的调用批准后执行', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('Ask',)), ('appr', 'yes'),
      ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('approval_edited_reject', '两个调用都要问：第一个改了参数批准，第二个否决', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done2'), ('G', None, ('Ask', 'Ask')),
      ('raw', approve_edit_first_reject_second), ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'),
      ('P', None, 'plain'), ('M', None, 'done0')]),
    ('stop_graceful_continue', '工具在跑时温和停，结果照样落，继续后走完', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('cancel', 'Graceful'),
      ('X', 'c3_0', 'Ok'), ('cont',), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('stop_now_continue', '工具在跑时立刻停，被中止的工具回 Unknown，继续后走完', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('cancel', 'Now'),
      ('X', 'c3_0', 'Unknown'), ('cont',), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('crash_recover', '工具在跑时崩溃，恢复落 Unknown 和 Crashed，继续后走完', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('crash',),
      ('cont',), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('budget_raise', '步数上限 1：一步后预算停，调高上限后走完', {'max_steps': 1},
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('X', 'c3_0', 'Ok'),
      ('budget', 'raise'), ('P', None, 'plain'), ('M', None, 'done0')]),
    ('compaction', '第二轮压缩掉第一轮，视图从摘要开始', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'), ('send', 'u'), ('P', None, 'cut_last'),
      ('M', None, 'done0')]),
    ('end', '工具在跑时结束会话：落 Unknown 和 Ended；之后的回报被拒', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done1'), ('G', None, ('AX',)), ('cancel', 'End'),
      ('X', 'c3_0', 'Ok')]),
    ('stale_usage', '过期回报的用量照记（U）：暂停时到的压缩结果、继续后才到的旧回答、立刻停后被中止的模型调用都只落 Usage；'
                    '最后出错停，对外状态是 Interrupted{cause, of}', LIMITS_WIDE,
     [('send', 'u'), ('P', None, 'plain'), ('M', None, 'done0'),
      ('send', 'u'), ('cancel', 'Graceful'), ('P', None, 'cut_last'),
      ('cont',), ('P', None, 'plain'), ('cancel', 'Graceful'), ('cont',), ('M', 'stale', 'done0'),
      ('P', None, 'plain'), ('cancel', 'Now'), ('raw_done', aborted_model_cancelled),
      ('cont',), ('P', None, 'plain'), ('M', None, 'transient')]),
]


def run(world, steps):
    sim = world.initial()
    for st in steps:
        if st[0] == 'raw':
            inp = st[1](sim)
            new, viols, info = world._apply(sim, sim.copy(), inp, None, None)
            if new is None:
                raise AssertionError(f'输入被拒：{info["reason"]}')
        elif st[0] == 'raw_done':
            j, inp = st[1](sim)
            new = sim.copy()
            new.infl = sim.infl[:j] + sim.infl[j + 1:]
            new, viols, info = world._apply(sim, new, inp, sim.infl[j], None)
        else:
            a = C.resolve(sim, st)
            new, viols, info = world.step(sim, a)
            if info is None:
                raise ValueError(f'动作不适用：{st}')
        if viols:
            raise AssertionError(f'{st} 触发了违规：{viols}')
        sim = new if new is not None else sim
    return sim


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default=os.path.dirname(HERE))
    args = ap.parse_args()
    out = os.path.join(args.repo, 'crates', 'agent-kernel', 'tests', 'data', 'golden', 'v1')
    os.makedirs(out, exist_ok=True)
    for name, desc, limits, steps in SCENARIOS:
        sim = run(C.LimitWorld(limits), steps)
        st = K.replay(sim.log)
        if st.to_json() != sim.st.to_json():
            raise AssertionError(f'{name}：重放和增量折叠不同')
        upto = st.last_seq
        with open(os.path.join(out, name + '.jsonl'), 'w', encoding='utf-8') as f:
            for e in sim.log:
                f.write(json.dumps(e, ensure_ascii=False, separators=(',', ':')) + '\n')
        with open(os.path.join(out, name + '.expect.json'), 'w', encoding='utf-8') as f:
            json.dump({'scenario': desc, 'state': st.to_json(), 'status': K.status(st), 'upto': upto,
                       'view': K.view(sim.log, upto)}, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print(f'{name}：{len(sim.log)} 条事件，最终阶段 {K.phase_col(st.phase)}，对外状态 {json.dumps(K.status(st))}')
    print(f'共 {len(SCENARIOS)} 段')


if __name__ == '__main__':
    main()
