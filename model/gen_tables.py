#!/usr/bin/env python3
"""用参考模型生成两张表。可重复跑，结果确定。

写到 <repo>/docs/04-spec/_generated/：
  transition_table.md  “输入 × 阶段”表：15 行（11 种输入，Resume、Cancel 按子类分行）× 8 列（6 个阶段，Stopped 分成
                       Paused、Budget、Interrupted 三列）；每格列出这条输入在这个阶段走得到的每一种结果
  evolve_table.md      evolve 表：每种事件（按分支）改状态的哪些字段

表里的内容都来自跑模型：每格的结果是语料里真的 decide 出来的（corpus.py），字段是真的折叠出来比对的。

用法：python3 -I gen_tables.py [--repo 仓库根目录]（默认是脚本所在目录的上一级）
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import corpus as C  # noqa: E402
import gen_vectors as GV  # noqa: E402
import kernel_model as K  # noqa: E402

LABEL_ORDER = {k: i for i, k in enumerate(K.BRANCHES)}
OPTIONAL = {k for k, v in K.BRANCHES.items() if v[2]}
KEEP_CLASSES = ('Prepare', 'ContextOverflow')
PER_CALL = ('T2.injected', 'T5.invalid', 'T5.deny', 'T5.wave', 'T6.denied', 'T10.skipped', 'T11.skipped',
            'T11.unknown', 'T14.unknown')
ROW_NOTE = {
    'Send': '调用方', 'Resume{Continue}': '调用方', 'Resume{Approval}': '调用方', 'Resume{Budget}': '调用方',
    'Cancel{Graceful}': '调用方', 'Cancel{Now}': '调用方', 'Cancel{End}': '调用方', 'Recover': '运行时（崩溃后重放完）',
    'Prepared': '运行时（Prepare 的回报）', 'PrepareFailed': '运行时（Prepare 的回报）',
    'ModelDone': '运行时（CallModel 的回报）', 'ModelFailed': '运行时（CallModel 的回报）',
    'Gated': '运行时（Gate 的回报）', 'ToolDone': '运行时（Exec 的回报）', 'CustomEmit': '扩展',
}


def ev_abs(b):
    t = b.get('type')
    if t == 'ToolResult':
        return f'ToolResult{{{b["status"]}}}'
    if t == 'Usage':
        return 'Usage{call}' if 'call' in b else 'Usage'
    if t == 'Suspended':
        r = b['reason']
        rt = r['type']
        if rt == 'Budget':
            return f'Suspended{{Budget{{{r["kind"]}}}}}'
        if rt == 'Interrupted':
            c = r['cause']
            if c['type'] == 'Failed':
                cls = c['class'] if c['class'] in KEEP_CLASSES else 'class'
                return f'Suspended{{Interrupted{{Failed{{{cls}}}}}}}'
            return f'Suspended{{Interrupted{{{c["type"]}}}}}'
        return f'Suspended{{{rt}}}'
    if t == 'Resumed':
        return f'Resumed{{{b["cause"]["type"]}}}'
    return t


def fx_abs(fx):
    if fx['type'] == 'Prepare':
        return 'Prepare{force}' if fx['force'] else 'Prepare'
    return fx['type']


def collapse(items):
    out = []
    for x in items:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return '、'.join(f'`{x}`' + (f'×{n}' if n > 1 else '') for x, n in out) or '无'


def groups_of(buckets):
    """按（行、列、去掉“有的话”分支后的分支链）分组。每组取带“有的话”分支最多的样本，其次真实的、日志短的。"""
    groups = {}
    for b in buckets:
        core = tuple(x for x in b['path'] if x not in OPTIONAL)
        k = (b['row'], b['col'], core)
        g = groups.setdefault(k, {'opts': set(), 'real': False, 'best': None})
        g['opts'].update(x for x in b['path'] if x in OPTIONAL)
        g['real'] = g['real'] or b['real']
        rank = (-sum(1 for x in b['path'] if x in OPTIONAL), not b['real'], len(b['log']))
        if g['best'] is None or rank < g['best'][0]:
            g['best'] = (rank, b)
    return groups


def chain(core, opts):
    """分支链：核心分支保持代码走的先后；“有的话”的分支插在同一条规则里排在它后面的第一个核心分支前面。"""
    out = []
    for x in core:
        rule = K.BRANCHES[x][0]
        for o in sorted(opts, key=LABEL_ORDER.get):
            if K.BRANCHES[o][0] == rule and o not in out and LABEL_ORDER[o] < LABEL_ORDER[x]:
                out.append(o)
        out.append(x)
    for o in sorted(opts, key=LABEL_ORDER.get):
        if o not in out:
            out.append(o)
    return ' > '.join(f'{x}（有的话）' if x in opts else x for x in out)


def transition_md(corp):
    groups = groups_of(corp.buckets.values())
    by_cell = {}
    for (row, col, core), g in groups.items():
        by_cell.setdefault((row, col), []).append((core, g))
    L = []
    L.append('# “输入 × 阶段”转移表')
    L.append('')
    L.append('> 由 `model/gen_tables.py` 从参考模型 `model/kernel_model.py` 生成，别手改。改了模型就重跑。')
    L.append('')
    L.append('## 怎么读')
    L.append('')
    L.append('1. 行是输入（11 种，`Resume`、`Cancel` 按子类分行，共 15 行），列是 decide 之前的阶段'
             '（6 个，`Stopped` 按原因分成 3 列，共 8 列）。')
    L.append('2. 总表每格列出这格走得到的结果：`拒 X` 是拒绝码；`接受` 后面是这次走到的最后一个分支。')
    L.append('3. 明细表每行是一格里的一种结果：分支链（`>` 连起来，核心分支的先后就是代码走的先后）、'
             '落的事件、发的 effect。事件和 effect 取自这一组里带“有的话”分支最多的那个样本。')
    L.append('4. “（有的话）”的分支只在输入带了那样东西时才走（例如带了用量才落 `Usage`）；'
             '它们排在同一条规则里后面那个核心分支的前面，彼此按“分支说明”表的顺序。')
    L.append('5. `×k` 是样本里连着落了 k 条。按调用落的分支（' + '、'.join(f'`{x}`' for x in PER_CALL) +
             '）条数随调用个数变，样本里的个数只是一例。')
    L.append('6. 失败类别除 `Prepare`、`ContextOverflow` 外写成 `class`（`Transient`、`Overloaded` 等走同一个分支）。')
    L.append('7. 规则 U：' + '、'.join(f'`{r}`' for r in K.U_INPUTS) + ' 被规则以 `Stale` 拒绝、而它带着用量时，'
             '改为接受，只落一条 `Usage`（`ToolDone` 的带 `call`），不发事，阶段和 epoch 不动；别的拒绝原因（含 `Ended`）不变。'
             '总表里这些格子写成“`Stale`；带用量走 U”（`ModelDone` 一定带用量，所以它过期时总是走 U）。'
             '明细里走 U 的那一行，分支链以规则的拒绝分支加 `U.usage` 结尾，向量在 `vectors/u_stale_usage.json`。')
    L.append('8. “合成”：运行时按规矩不会这样回报（没有对应的在途 effect），但内核必须照表处理；'
             '这样的结果在向量里名字带“（合成输入）”。')
    L.append(f'9. 语料：{corp.states} 个状态，{corp.decides} 次 decide，{len(corp.buckets)} 种'
             f'（输入、阶段、分支链）。')
    L.append('')
    L.append('## 总表')
    L.append('')
    L.append('| 输入 | ' + ' | '.join(K.COLUMNS) + ' |')
    L.append('|' + '---|' * (len(K.COLUMNS) + 1))
    for row in K.ROWS:
        cells = []
        for col in K.COLUMNS:
            items = by_cell.get((row, col), [])
            rej = sorted({g['best'][1]['reason'] for core, g in items if not g['best'][1]['ok']})
            acc = []
            for core, g in sorted(items, key=lambda it: [LABEL_ORDER[x] for x in it[0]]):
                if g['best'][1]['ok'] and core[-1] not in acc:
                    acc.append(core[-1])
            u_cell = row in K.U_INPUTS and ('U.usage' in acc or 'Stale' in rej)
            if u_cell:
                acc = [x for x in acc if x != 'U.usage']
                rej = [r for r in rej if r != 'Stale']
            parts = (['`Stale`；带用量走 U'] if u_cell else []) + [f'拒 `{r}`' for r in rej]
            if acc:
                parts.append('接受：' + '、'.join(acc))
            cells.append('<br>'.join(parts) if parts else '（语料里没有）')
        L.append(f'| `{row}` | ' + ' | '.join(cells) + ' |')
    L.append('')
    L.append('## 明细')
    for row in K.ROWS:
        rule = K.ROW_RULE[row]
        fname, fn, rust = GV.RULE_FILES[rule]
        L.append('')
        extra = '；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）' \
            if row in K.U_INPUTS else ''
        L.append(f'### `{row}`：{rule}（`{fn}` ↔ `{rust}`，向量 `vectors/{fname}.json`{extra}；来自{ROW_NOTE[row]}）')
        L.append('')
        L.append('| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |')
        L.append('|---|---|---|---|---|---|')
        for col in K.COLUMNS:
            items = by_cell.get((row, col), [])
            if not items:
                L.append(f'| {col} | （语料里没有） |  |  |  |  |')
                continue
            for core, g in sorted(items, key=lambda it: (it[1]['best'][1]['ok'],
                                                         [LABEL_ORDER[x] for x in it[0]])):
                b = g['best'][1]
                res = '接受' if b['ok'] else f'拒 `{b["reason"]}`'
                evs = collapse([ev_abs(e['body']) for e in b['events']]) if b['ok'] else '无'
                fxs = collapse([fx_abs(f) for f in b['effects']]) if b['ok'] else '无'
                L.append(f'| {col} | {res} | {chain(list(core), g["opts"])} | {evs} | {fxs} | '
                         f'{"真实" if g["real"] else "合成"} |')
    L.append('')
    L.append('## 分支说明')
    L.append('')
    L.append('| 分支 | 规则 | 说明 | 有的话 |')
    L.append('|---|---|---|---|')
    for k, (rule, desc, opt) in K.BRANCHES.items():
        L.append(f'| `{k}` | {rule} | {desc} | {"是" if opt else "否"} |')
    L.append('')
    return '\n'.join(L)


def evolve_md(corp):
    L = []
    L.append('# evolve 表')
    L.append('')
    L.append('> 由 `model/gen_tables.py` 从参考模型 `model/kernel_model.py` 的 `evolve` 生成，别手改。')
    L.append('')
    L.append('## 怎么读')
    L.append('')
    L.append('1. 每行是一条事件折叠时走的分支组合（`evolve` 里记下的标签，按走的先后）。')
    L.append('2. “改的字段”是语料里这种组合真的改过的状态字段（折叠前后逐字段比）。`last_seq` 每条事件都改。')
    L.append('3. 有的字段在样本里刚好没变（例如本来就是那个值），所以“改的字段”是见到的并集，规则以“说明”为准。')
    L.append(f'4. 语料：{corp.states} 个状态。')
    L.append('')
    L.append('## 按分支组合')
    L.append('')
    L.append('| 事件 | 分支组合 | 改的字段（见到的） | 说明 |')
    L.append('|---|---|---|---|')
    order = {k: i for i, k in enumerate(K.EVOLVE_BRANCHES)}
    rows = sorted(corp.evolve_fields.items(), key=lambda kv: [order[x] for x in kv[0]])
    for key, fields in rows:
        ev = key[0].split('.')[1] if key else '无'
        ev = 'AssistantMessage' if ev == 'AM' else ev
        fs = '、'.join(f'`{f}`' for f in K.FIELDS if f in fields) or '无'
        desc = '；'.join(K.EVOLVE_BRANCHES[x] for x in key)
        L.append(f'| `{ev}` | {" + ".join(f"`{x}`" for x in key)} | {fs} | {desc} |')
    # 不认识的事件：语料（和向量）里不会有，直接折叠一条看
    s = K.State()
    n = K.evolve(s, K.envelope(1, 0, {'type': 'FutureEvent', 'x': 1}), notes := [])
    a, b = s.to_json(), n.to_json()
    fs = '、'.join(f'`{f}`' for f in K.FIELDS if a.get(f) != b.get(f))
    L.append(f'| （不认识的事件） | {" + ".join(f"`{x}`" for x in notes)} | {fs} | '
             f'{K.EVOLVE_BRANCHES["E.Unknown"]}（向量里不许出现不认识的事件，这一行由 codec_roundtrip.rs 测） |')
    L.append('')
    L.append('## 按事件汇总')
    L.append('')
    L.append('| 事件 | 可能改的字段（见到的并集） |')
    L.append('|---|---|')
    per = {}
    for key, fields in rows:
        per.setdefault(key[0].split('.')[1], set()).update(fields)
    for ev in ('SessionStarted', 'Inbound', 'AM', 'ToolStarted', 'ToolResult', 'Suspended', 'Resumed',
               'Compacted', 'Usage', 'Custom', 'Ended'):
        name = 'AssistantMessage' if ev == 'AM' else ev
        fs = '、'.join(f'`{f}`' for f in K.FIELDS if f in per.get(ev, ()))
        L.append(f'| `{name}` | {fs or "（语料里没有）"} |')
    L.append('')
    L.append('## 分支说明')
    L.append('')
    L.append('| 分支 | 说明 |')
    L.append('|---|---|')
    for k, desc in K.EVOLVE_BRANCHES.items():
        L.append(f'| `{k}` | {desc} |')
    L.append('')
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default=os.path.dirname(HERE))
    ap.add_argument('--states', type=int, default=100_000, help='语料广度搜索的状态上限（和 gen_vectors.py 一致）')
    args = ap.parse_args()
    corp = C.collect(max_states=args.states, verbose=True)
    out = os.path.join(args.repo, 'docs', '04-spec', '_generated')
    os.makedirs(out, exist_ok=True)
    for name, text in (('transition_table.md', transition_md(corp)), ('evolve_table.md', evolve_md(corp))):
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'写了 {os.path.join(out, name)}（{text.count(chr(10))} 行）')


if __name__ == '__main__':
    main()
