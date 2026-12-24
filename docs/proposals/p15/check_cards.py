"""查 1.5 的任务卡。用法：python3 -I 查任务卡.py            查全部，出错退出 1
                        python3 -I 查任务卡.py 自测       先证明每条检查都抓得住错
                        python3 -I 查任务卡.py 排期       查完再算并行、关键路径
                        python3 -I 查任务卡.py 只看 box P15-E01 P15-E02   只列这个领域（或这几张卡）的问题，写卡的人用
卡在 07_任务卡/phase15/<领域>.json，形状和仓库的 docs/tasks 一样：{"area": "...", "tasks": [...]}"""
import copy, fnmatch, glob, json, os, re, sys
P = os.path.expanduser('~/Documents/OpenAgent_Phase1.5_规划_2026-12-22')
L = dict(base='B', box='E', act='P', flow='F', runner='R', ledger='L', route='M', tools='T', connect='C', team='A',
         memory='N', find='K', auto='W', verify='V', gateway='S', dev='D', skeleton='G', cross='X', batch0='X')
STAGES = ['0', '1', '2A', '2B', '3', '4', '5']
# 能等谁：2A、2B 同时做；2B 的卡可以点名等 2A 的某一张，反过来不行，所以不会互等
BEFORE = {'0': [], '1': ['0'], '2A': ['0', '1'], '2B': ['0', '1', '2A'], '3': ['0', '1', '2A', '2B'], '4': ['0', '1', '2A', '2B', '3'], '5': STAGES[:-1]}
MUST = dict(id=str, title=str, stage=str, tier=str, size=str, owns=list, edits=list, tests=list, read=list, after=list, covers=list, cases=list, red_cmd=str, green_cmd=str)
MAY = dict(kind=str, by=list, creates=list, fixtures=list, locks=list, os=list, benign=list, evidence=list, scenes=list, reqs=list, notes=str, max_lines=int, network=bool, optional=bool, what=str, how=dict, needs_real=list)
DRILL = ('P15-B29', 'P15-X27', 'P15-X28', 'P15-X29', 'P15-X30')     # 从外面加东西的演练（约定 8.2、17）
# 指着别的用例又不点名：前九种是仓库 tools/check_elision.py 对卡片的规矩，照抄；后一种是同一个毛病换了说法
POINTS = re.compile(r'上一条(?!\s*(?:事件|消息|提交|记录|命令|日志|输入|行|`))|[上前]一个?用例|同上|（略）|\(略\)|(?<![忽策])略。|以此类推|(?<!等)待补|^同一条(?:[，；]|\S{2}$|规则写了)|^上面[那的]')
# 第 23 项：用例提到的函数、要真跑的命令。换成假的要写在同一句里（“换成假的”“假的 `x::y`”），或写在这张卡的 notes 里
CALL = re.compile(r'(?<![\w:])([A-Za-z_]+)::([a-z_][a-z0-9_]*)')
FAKED = re.compile(r'换成|假的|假函数|假实现|空函数|注入')
REAL = ('crates/agent-cli/tests/', 'tests/scenarios/', 'tests/consumer/', 'evals/')
# 第 24 项：要外面程序的用例住在专门起名的测试文件里，CI 才知道另跑一步（《04》3.1）
OUTSIDE = (('os_container', re.compile(r'真的? ?(?:docker|podman)|真容器')), ('os_office', re.compile(r'(?<!没)有 (?:LibreOffice|tesseract)|tesseract 装了|真的 ?(?:LibreOffice|tesseract)')), ('os_media', re.compile(r'(?<!没)有 `ffmpeg`|真的 ?`ffmpeg`')), ('os_service', re.compile(r'真装')))
ROWS = {'crates/agent-runner/src/parts.rs'}                       # 每张卡只加自己那一行：不要求写先后，也不因为它给两批之间添等（约定第 17 节 edits）
WRITES_DB = ['crates/agent-runner/src/%s/*' % d for d in 'db task drive budget approve action trigger wait message channel agent memory project connect'.split()]

def load(folder):
    cards, bad = [], []
    for f in sorted(glob.glob(folder + '/*.json')):
        area = os.path.basename(f)[:-5]
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception as e: bad.append(f'[01] {area}.json 读不了：{e}'); continue
        for c in d.get('tasks', []): c['_area'] = area; cards.append(c)
    return cards, bad

def reach(after):                                                   # 每张卡的全部前置
    memo, on = {}, set()
    def go(i):
        if i in memo: return memo[i]
        if i in on: raise ValueError(i)
        on.add(i); s = set()
        for x in after.get(i, []): s |= {x} | go(x)
        on.discard(i); memo[i] = s; return s
    return {i: go(i) for i in after}

def deps(cards):                                                    # 写明的先后，加上“每批的卡都等本批骨架，骨架等前一张骨架和隔一批的门，门等这一批全部的卡”
    by = {c['id']: c for c in cards}; out = {}
    sk = {s: [c['id'] for c in cards if c['id'][:5] == 'P15-G' and c['stage'] == s] for s in STAGES}
    gate = {s: [c['id'] for c in cards if c.get('kind') == 'gate' and c['stage'] == s] for s in STAGES}
    prev = {'1': ['0'], '2A': [], '2B': [], '3': ['1'], '4': ['2A', '2B'], '5': ['3', '4']}   # 最多同时开着两批：隔一批的门要过，紧挨着的不等
    for c in cards:
        d = [x for x in c['after'] if x in by]
        if c['id'] in sk[c['stage']] or not sk[c['stage']]: d += [g for s in prev.get(c['stage'], []) for g in gate[s]]
        else: d += sk[c['stage']]
        if c['id'] in gate[c['stage']] and not any(c['id'] in by[g]['after'] for g in gate[c['stage']]):   # 每批最后一张门，等这一批其余全部的卡
            d += [x['id'] for x in cards if x['stage'] == c['stage'] and not x.get('optional')]   # 可选的不挡门
        out[c['id']] = sorted(set(d) - {c['id']})
    # 外环卡（kind = outer）：名字由骨架先登记、先红，正文和实现同时写。自己只等架子；`by` 是哪几张卡合完它必须绿。
    # 别的卡写着等它，等的是“它绿了”，所以连 `by` 一起等；`by` 里排在最后的那张要等正文写好（没有正文，它没法翻绿）
    outer = {c['id']: c for c in cards if c.get('kind') == 'outer'}
    for c in cards:
        if c['id'] not in outer: out[c['id']] = sorted(set(out[c['id']]) | {y for x in c['after'] if x in outer for y in outer[x]['by'] if y in by})
    low = {}
    def deep(i, seen=()):
        if i not in low and i not in seen: low[i] = 1 + max([deep(x, seen + (i,)) for x in out.get(i, []) if x in out] or [0])
        return low.get(i, 0)
    for o in outer.values():
        b = [x for x in o.get('by') or [] if x in by]
        if b and o['id'] != 'P15-X01': last = max(b, key=lambda x: (deep(x), x)); out[last] = sorted(set(out[last]) | {o['id']})
    who, at = {}, {s: k for k, s in enumerate(STAGES)}                # 不同批的两张卡动同一个文件：晚一批的等早一批的，不用写。骨架、门不算：骨架合并前本来就要先合进最新 main
    for c in cards:
        if c['id'][:5] != 'P15-G' and c.get('kind') != 'gate':
            for f in set((c.get('owns') or []) + (c.get('edits') or []) + (c.get('tests') or [])) - ROWS: who.setdefault(f, []).append(c)
    for cs in who.values():
        for b in cs: out[b['id']] = sorted(set(out[b['id']]) | {a['id'] for a in cs if at[a['stage']] < at[b['stage']]})
    return out

def check(cards, items, scenes, files, heads, limits, rules=None, skip=None, fns=None):
    bad = []; by = {}
    for c in cards:
        i = c.get('id', '?')
        for k, t in MUST.items():
            if k not in c: bad.append(f'[02] {i} 缺字段 {k}')
            elif not isinstance(c[k], t): bad.append(f'[02] {i} 的 {k} 类型不对')
        bad += [f'[02] {i} 有不认识的字段 {k}' for k in c if k not in MUST and k not in MAY and not k.startswith('_')]
        letter = L.get(c.get('_area'), '?')
        if not (re.fullmatch(rf'P15-{letter}\d\d[a-z]?', i) or (c.get('stage') == '0' and re.fullmatch(r'P1-X\d\d', i))): bad.append(f'[03] {i} 编号不对，或放错了文件')
        if i in by: bad.append(f'[03] {i} 重复')
        by[i] = c
    if any(x.startswith('[02]') for x in bad): return bad
    for c in cards:
        i = c['id']
        if c['stage'] not in STAGES: bad.append(f'[03] {i} 批次不对'); return bad
        if c['tier'] not in ('strong', 'normal', 'light') or c['size'] not in 'SML': bad.append(f'[03] {i} 的 tier 或 size 不对')
        for k in ('after',):
            for x in c.get(k, []):
                if x not in by: bad.append(f'[04] {i} 的 {k} 指向不存在的 {x}')
                elif by[x]['stage'] != c['stage'] and by[x]['stage'] not in BEFORE[c['stage']]: bad.append(f'[05] {i}（批 {c["stage"]}）依赖了 {x}（批 {by[x]["stage"]}）')
    d = deps(cards)
    try: before = reach(d)
    except ValueError as e: return bad + [f'[06] 先后成环，环上有 {e}']
    sk = [c for c in cards if c.get('creates')]
    owner, touch = {}, {}
    for c in cards:
        i = c['id']
        for f in c['owns']:
            if '*' in f: bad.append(f'[07] {i} 的 owns 写了通配 {f}')
            if f in files: bad.append(f'[07] {i} 的 owns 里 {f} 是老文件，要写进 edits')
            if f in owner: bad.append(f'[07] {f} 归了两张卡：{owner[f]}、{i}')
            owner[f] = i; touch.setdefault(f, []).append(i)
            if sk and c['stage'] != '0' and not any(fnmatch.fnmatch(f, g) and (s['stage'] == c['stage'] or s['stage'] in BEFORE[c['stage']]) for s in sk for g in s['creates']): bad.append(f'[08] {i} 的 {f} 没有同批或更早的骨架登记')   # 第 0 批没有骨架，登记在 P0-G05 名下（05 第 7.1 节）
        for f in c['edits'] + c['tests']: touch.setdefault(f, []).append(i)
    made = {f for c in cards for f in c['tests']}                     # 测试文件由把它写进 tests 的那张卡建，后面的卡写进 edits
    for c in cards:
        for f in c['edits']:
            if '*' in f: bad.append(f'[07] {c["id"]} 的 edits 写了通配 {f}')
            elif f not in files and f not in owner and f not in made and not any(fnmatch.fnmatch(f, g) for s in sk for g in s['creates']): bad.append(f'[07] {c["id"]} 要改的 {f} 没人建')
    for f, cs in touch.items():
        cs = sorted(set(cs)) if f not in ROWS else []
        for n, a in enumerate(cs):
            for b in cs[n + 1:]:
                far = 'P15-G' in (a[:5], b[:5]) and by[a]['stage'] != by[b]['stage']   # 骨架和别的批
                if not far and a not in before[b] and b not in before[a]: bad.append(f'[09] {a} 和 {b} 都动 {f}，没有先后')
    tests = {}
    for c in cards:
        i = c['id']; skeleton = i[:5] == 'P15-G'; gate = c.get('kind') == 'gate'
        for f in c['tests']:
            if f in tests: bad.append(f'[10] 测试 {f} 归了两张卡：{tests[f]}、{i}')
            tests[f] = i
        names = [x.get('name', '') for x in c['cases']]
        if len(names) != len(set(names)): bad.append(f'[11] {i} 用例重名')
        for x in c['cases']:
            if not re.fullmatch(r'[a-z][a-z0-9_]*', x.get('name', '')): bad.append(f'[11] {i} 用例名不对：{x.get("name")}')
            if not x.get('then') or re.fullmatch(r'(正确|正常|成功|通过|符合预期)。?', x['then'].strip()): bad.append(f'[11] {i}/{x.get("name")} 没写死期望')
            if c['stage'] in ('0', '1') and not (x.get('given') and x.get('when')): bad.append(f'[11] {i}/{x.get("name")} 批 0、1 要写 given 和 when')
        low = 2 if skeleton or gate or c.get('kind') == 'docs' else (3 if c['size'] == 'S' else 5)
        if not low <= len(names) <= 30: bad.append(f'[11] {i} 有 {len(names)} 个用例，要 {low} 到 30')
        src = [f for f in c['owns'] + c['edits'] if f.startswith('crates/') and '/tests/' not in f and not f.endswith(('.toml', '.md'))]   # 只数产品代码，测试、文档、脚本、权限档这类数据文件不数
        if not skeleton and not gate and len(src) > 6: bad.append(f'[12] {i} 动了 {len(src)} 个源码文件，要拆')
        if not 1 <= len(c['read']) <= 5: bad.append(f'[13] {i} 的 read 要 1 到 5 节')
        for r in c['read']:
            if r not in heads: bad.append(f'[13] {i} 要读的 {r} 不存在')
        code = c['owns'] + c['edits']
        if any(fnmatch.fnmatch(f, g) for f in code for g in WRITES_DB) and not skeleton and not any(x.get('kind') == 'crash' for x in c['cases']) and '不写库' not in c.get('notes', ''): bad.append(f'[14] {i} 会写库，没有断电用例')
        if any(re.search(r'/os_\w*\.rs$|/os\.rs$', f) for f in code) and not c.get('os'): bad.append(f'[15] {i} 碰了平台代码，没写 os')
        for x in c.get('benign', []):
            if x not in names: bad.append(f'[16] {i} 的 benign 里 {x} 不在 cases 里')
        if any(f.startswith('crates/agent-cli/src/') for f in code) and not skeleton and not any(f.startswith('crates/agent-cli/tests/') for f in c['tests'] + c['edits']): bad.append(f'[20] {i} 改了命令行，没有跑真程序的测试（约定 16 第 8 条）')
        if i in DRILL and [f for f in code if f.startswith('crates/') and '/src/' in f]: bad.append(f'[21] {i} 是扩展演练，不许动 crates/ 下的源码')
        for x in c['cases']:
            for k in ('given', 'when', 'then'):
                s = x.get(k) or ''; m = POINTS.search(s)
                if m: bad.append(f'[22] {i} 的 {x.get("name")} 在 {k} 里写“{m[0]}”，没点名：回去看清楚指的是哪一条（中间插过新用例，紧挨着的常常不是它），写成“同用例 `名字` 的 given”')
                for q, y in re.findall(r'(?:`(P15-[A-Z]\d\d)` 的)?用例 `([a-z0-9_]+)`', s):
                    if y not in ({z.get('name') for z in by[q]['cases']} if q in by else names): bad.append(f'[22] {i} 的 {x.get("name")} 说“用例 `{y}`”，{q or "这张卡里"}没有这一条')
        for pre, word in OUTSIDE:
            for x in c['cases']:
                if word.search(x.get('given') or '') and not any(os.path.basename(f).startswith(pre) for f in c['tests'] + c['edits']): bad.append(f'[24] {i} 的 {x.get("name")} 要外面的程序，这张卡没有 {pre}*.rs 测试文件（《04》3.1）')
        for x in c['covers']:
            if x not in items: bad.append(f'[17] {i} 的 covers 里 {x} 不在范围表')
        for x in c.get('scenes', []):
            if x not in scenes: bad.append(f'[18] {i} 的 scenes 里 {x} 不存在')
        short = lambda z: os.path.basename(z) if '/tests/' in z else z; have = {short(z) for z in c['owns'] + c['edits'] + c['tests'] + c.get('creates', [])}   # 第 25 项：说明里说了要加的文件，卡上得真有；测试归过目录，只比文件名
        bad += [f'[25] {i} 的说明写着 `edits` 加 {z}，卡上没有' for m in re.finditer(r'`edits`[^。；`]{0,8}(?:加|多)([^。；]*)', c.get('notes', '')) for z in re.findall(r'`([^`\s]+/[^`\s]+\.[a-z]+)`', m[1]) if not any(('/' + h).endswith('/' + short(z)) for h in have)]
        if not c['covers'] and not skeleton and not gate: bad.append(f'[17] {i} 没写 covers')
    cov = {x for c in cards for x in c['covers']}
    bad += [f'[17] 条目 {x} 没有卡' for x, v in items.items() if v == '做' and x not in cov]
    for s, b in scenes.items():
        got = [c['stage'] for c in cards if s in c.get('scenes', [])]
        if not got: bad.append(f'[18] 场景 {s} 没有卡')
        elif not any(g == b or g in BEFORE[b] for g in got): bad.append(f'[18] 场景 {s} 该在批 {b} 过，卡却排在 {sorted(set(got))}')
    rules, skip = rules or {}, skip or {}                             # 规则编号 → 领域；skip：不用测的规则 → 理由
    tested = {}
    for c in cards:
        for x in c['cases']:
            for r in x.get('rule', []): tested.setdefault(r, f"{c['id']}/{x['name']}")
    bad += [f'[19] {w} 写的规则 {r} 在设计里没有' for r, w in tested.items() if r not in rules]
    bad += [f'[19] 规则 {r}（{a}）没有用例' for r, a in rules.items() if r not in tested and r not in skip]
    bad += [f'[19] {r} 写了不测，又有用例' for r in skip if r in tested]
    bad += [f'[19] {r} 不测的理由太短' for r, w in skip.items() if len(w) < 6]
    for a in set(rules.values()):
        n, k = sum(v == a for v in rules.values()), sum(rules.get(r) == a for r in skip)
        if k * 10 > n: bad.append(f'[19] （{a}）{n} 条规则里 {k} 条写了不测，超过一成')
    if fns:
        fown, cown, fine = fns.get('函数', {}), dict(fns.get('命令', {})), fns.get('不算', {}); mods = {n.split('::')[0] for n in fown}; seen = set()
        for c in cards:
            for f in c['owns']:
                m = re.fullmatch(r'crates/agent-cli/src/cmd/(\w+)\.rs', f)
                if m: cown.setdefault(m[1], c['id'])
        wide = lambda s: re.sub(r'([A-Za-z_]+)::\{([^}]*)\}', lambda m: ' '.join(f'{m[1]}::{y.strip()}' for y in m[2].split(',')), s)   # `m::{a, b}` 摊开成两个名字
        said = lambda n, s: any(n in x and FAKED.search(x) for x in re.split('[；。]', wide(s)))
        for c in cards:
            i = c['id']; have = before[i] | {i} | {y for x in (c.get('by') or []) for y in {x} | before.get(x, set())}; notes = c.get('notes', '');   # 外环卡用到的，是它等着变绿的那几张写的
            real = any(f.startswith(REAL) for f in c['tests'] + c['edits'])
            if i[:5] == 'P15-G' or c['stage'] == '0': continue
            for x in c['cases']:
                s = '；'.join(x.get(k) or '' for k in ('given', 'when', 'then')); need = []
                for m, f in sorted(set(CALL.findall(s))):
                    n = f'{m}::{f}'
                    if n not in fown:
                        if m in mods: bad.append(f'[23] {n} 归哪张卡没登记（函数归卡.json），{i} 的 {x["name"]} 用到')
                    elif not said(n, s) and not said(n, notes): need.append((n, fown[n]))
                if real: need += [(f'openagent {w}', cown[w]) for w in sorted(set(re.findall(r'openagent ([a-z]+)\b', x.get('when') or ''))) if w in cown]
                for n, o in need:
                    k = f'{i} {x["name"]} {n}'
                    if o not in by or o in have: continue
                    if k in fine: seen.add(k); continue
                    bad.append(f'[23] {i}（批 {c["stage"]}）的 {x["name"]} 要用 {n}，写它的 {o}（批 {by[o]["stage"]}）不在前置里')
        bad += [f'[23] “不算”里的 {k} 用不着了' for k in fine if k not in seen]
        bad += [f'[23] “不算”里 {k} 的理由太短' for k, w in fine.items() if len(w) < 6]
    allcases = {x['name'] for c in cards for x in c['cases']}
    bad += [f'[16] 限制表里的好用用例 {x}（{a}）没有卡写它' for a, x in limits if x not in allcases]
    return bad

def world():
    items = {i['id']: ('做' if i['do'] == '做' and i['batch'] not in ('-', '留口') else i['do'] + '*') for i in json.load(open(P + '/范围表.json', encoding='utf-8'))}
    scenes = {s['id']: s['batch'] for s in json.load(open(P + '/工作底稿/场景分批.json', encoding='utf-8'))}
    files = set(open(P + '/工作底稿/现有检查/文件_908cd14.txt', encoding='utf-8').read().split('\n'))
    files |= {f'docs/proposals/p15/adr/{n}.md' for n in re.search(r"ADR = .*? in '([^']+)'", open(P + '/工作底稿/预演引导PR.py', encoding='utf-8').read())[1].split()}   # 规划进仓库那个 PR 带进去的提议
    heads, limits, rules, skip = set(), [], {}, {}
    for f in glob.glob(P + '/03_怎么做/*.md'):
        a = os.path.basename(f)[:-3]; a = '00' if a.startswith('00_') else a; t = open(f, encoding='utf-8').read()
        heads |= {a + '-' + h.replace('.', '-') for h in re.findall(r'^#{2,4} (\d+(?:\.\d+)*)', t, re.M)}
        if a in L: rules.update({r: a for r in re.findall(rf'^\s*(?:[-*]|\d+\.)\s+\**({L[a]}-\d+[a-z]?)\b', t.split('## 卡片草稿')[0], re.M)})
        q = f'{P}/工作底稿/卡片内容/{a}.json'
        if os.path.exists(q): skip.update(json.load(open(q, encoding='utf-8')).get('_不测', {}))
        for blk in re.findall(r'^\| *限制 *\|[^\n]*\n\|[-| :]+\|\n((?:\|.*\n)+)', t, re.M):
            for row in blk.strip().split('\n'): limits += [(a, x) for x in re.findall(r'`([a-z][a-z0-9_]{5,})`', row.strip().strip('|').split('|')[-1])]
    for f in ('04_怎么测.md', '05_规划文档怎么改.md', '06_执行流程.md'):
        heads |= {f[:2] + '-' + h.replace('.', '-') for h in re.findall(r'^#{2,4} (\d+(?:\.\d+)*)', open(f'{P}/{f}', encoding='utf-8').read(), re.M)}
    return items, scenes, files, heads, limits, rules, skip, json.load(open(P + '/工作底稿/函数归卡.json', encoding='utf-8'))

def plan(cards):
    d, w = deps(cards), {c['id']: dict(S=1, M=2, L=3)[c['size']] for c in cards}
    by = {c['id']: c for c in cards}; before = reach(d); fin = {}
    def far(i): fin[i] = fin.get(i) or w[i] + max([far(x) for x in d[i]] or [0]); return fin[i]
    for i in d: far(i)
    end = max(fin, key=fin.get); path = [end]
    while d[path[-1]]: path.append(max(d[path[-1]], key=fin.get))
    print(f'卡 {len(cards)} 张，活 {sum(w.values())} 份（S=1 M=2 L=3）；最长一条链 {fin[end]} 份、{len(path)} 张：', ' → '.join(reversed(path)))
    tail = {i: 0 for i in d}                                        # 后面还压着多少，越大越先做
    for i in sorted(d, key=lambda x: -fin[x]):
        for x in d[i]: tail[x] = max(tail[x], tail[i] + w[i])
    for n in (1, 4, 6, 8):
        t, busy, done, used = 0, {}, {}, 0
        while len(done) < len(d):
            for i, e in list(busy.items()):
                if e <= t: done[i] = e; del busy[i]
            ready = sorted((i for i in d if i not in done and i not in busy and all(x in done for x in d[i])), key=lambda i: (-tail[i] - w[i], i))
            for i in ready:
                if len(busy) >= n: break
                if {l for l in by[i].get('locks', [])} & {l for j in busy for l in by[j].get('locks', [])}: continue
                busy[i] = t + w[i]; used += w[i]
            if busy: t = min(busy.values())
        print(f'  {n} 条线：{t} 份时间，忙 {used * 100 // (t * n)}%')
    for s in STAGES: print(f'  批 {s}：{sum(c["stage"] == s for c in cards)} 张')

def selftest():
    base = dict(title='t', stage='1', tier='normal', size='S', owns=[], edits=[], tests=[], read=['box-1'], after=[], covers=['I-01'], red_cmd='r', green_cmd='g',
                cases=[dict(name=f'c{n}_x', given='g', when='w', then='返回 3') for n in range(3)])
    def mk(i, area, **k): return {**copy.deepcopy(base), 'id': i, '_area': area, **k}
    good = [mk('P15-E01', 'box', owns=['crates/a/x.rs']), mk('P15-E02', 'box', edits=['crates/a/x.rs', 'old.rs'], after=['P15-E01'], scenes=['S1'])]
    env = ({'I-01': '做'}, {'S1': '1'}, {'old.rs'}, {'box-1'}, [('box', 'c1_x')])
    assert check(copy.deepcopy(good), *env) == [], check(copy.deepcopy(good), *env)
    n = []
    def hit(tag, change, env2=None):
        n.append(tag); g = copy.deepcopy(good); change(g); out = check(g, *(env2 or env)); assert any(tag in x for x in out), (tag, out)
    hit('[02]', lambda g: g[0].pop('tier')); hit('[02]', lambda g: g[0].update(foo=1)); hit('[03]', lambda g: g[0].update(id='P15-B01')); hit('[03]', lambda g: g[1].update(id='P15-E01'))
    hit('[04]', lambda g: g[1].update(after=['P15-E09'])); hit('[06]', lambda g: g[0].update(after=['P15-E02']))
    hit('[05]', lambda g: g[0].update(stage='2B') or g[1].update(stage='2A')); hit('[05]', lambda g: g[0].update(stage='3'))
    hit('[07]', lambda g: g[0].update(owns=['old.rs'])); hit('[07]', lambda g: g[1].update(owns=['crates/a/x.rs'])); hit('[07]', lambda g: g[1].update(edits=['nobody.rs'])); hit('[07]', lambda g: g[0].update(owns=['a/*.rs']))
    hit('[08]', lambda g: g.append(mk('P15-G01', 'skeleton', creates=['crates/b/*'], covers=[])))
    ga = lambda *a: mk('P15-X06', 'cross', kind='gate', after=list(a), covers=[])      # 批里的卡反过来等门，就是环
    g = copy.deepcopy(good) + [ga(), mk('P15-G05', 'skeleton', stage='2A', creates=['crates/b/*'], covers=[], after=['P15-X06']), mk('P15-E03', 'box', stage='2A', edits=['crates/a/x.rs'])]
    assert not [x for x in check(g, *env) if '[09]' in x or '[06]' in x], check(g, *env)
    hit('[06]', lambda g: g.append(ga()) or g[1].update(after=['P15-E01', 'P15-X06'])); g = copy.deepcopy(good) + [mk('P15-E03', 'box', stage='2A', edits=['crates/a/x.rs'])]; assert 'P15-E01' in deps(g)['P15-E03'], '晚一批的等早一批的'
    g = copy.deepcopy(good) + [ga(), mk('P15-E03', 'box', optional=True)]; assert 'P15-E03' not in deps(g)['P15-X06'] and 'P15-E02' in deps(g)['P15-X06']
    hit('[09]', lambda g: g[1].update(after=[])); p = 'crates/agent-runner/src/parts.rs'; g = copy.deepcopy(good); g[0].update(owns=[p]); g[1].update(edits=[p], after=[]); assert not [x for x in check(g, *env) if '[09]' in x], '只加一行的文件不排先后'; hit('[10]', lambda g: g[0].update(tests=['t.rs']) or g[1].update(tests=['t.rs']))
    hit('[11]', lambda g: g[0]['cases'][0].update(then='正确')); hit('[11]', lambda g: g[0]['cases'][0].update(name='中文')); hit('[11]', lambda g: g[0].update(cases=[])); hit('[11]', lambda g: g[0]['cases'][0].pop('given'))
    hit('[12]', lambda g: g[0].update(owns=[f'crates/a/{n}.rs' for n in range(8)])); hit('[13]', lambda g: g[0].update(read=['box-9'])); hit('[13]', lambda g: g[0].update(read=[]))
    hit('[14]', lambda g: g[0].update(owns=['crates/agent-runner/src/db/x.rs'])); hit('[15]', lambda g: g[0].update(owns=['crates/a/os_x.rs'])); hit('[16]', lambda g: g[0].update(benign=['nope']))
    hit('[16]', lambda g: None, (*env[:4], [('box', 'never_written')])); hit('[17]', lambda g: None, ({'I-01': '做', 'I-02': '做'}, *env[1:])); hit('[17]', lambda g: g[0].update(covers=['I-99']))
    hit('[20]', lambda g: g[0].update(owns=['crates/agent-cli/src/cmd/x.rs']))
    hit('[25]', lambda g: g[0].update(notes='`edits` 加 `crates/a/y.rs`：多一行。')); hit('[25]', lambda g: g[0].update(notes='`edits` 加 `crates/b/x.rs`：多一行。')); g = copy.deepcopy(good); g[0].update(notes='`edits` 加 `crates/a/x.rs`：多一行。'); assert check(g, *env) == [], check(g, *env)
    hit('[21]', lambda g: g.append(mk('P15-X27', 'cross', owns=['crates/a/src/y.rs'])))
    hit('[22]', lambda g: g[0]['cases'][1].update(given='同上，再加一步')); hit('[22]', lambda g: g[0]['cases'][1].update(given='同用例 `c7_x` 的 given'))
    g = copy.deepcopy(good); g[0]['cases'][1].update(given='同用例 `c0_x` 的 given', then='上一条消息还在'); g[1]['cases'][1].update(given='`P15-E01` 的用例 `c2_x` 做完以后'); assert check(g, *env) == [], check(g, *env)
    g = copy.deepcopy(good); g[0].update(owns=['crates/a/x.rs', 'crates/agent-cli/src/cmd/x.rs'], tests=['crates/agent-cli/tests/cmd_x.rs']); g[1].update(edits=['crates/a/x.rs', 'crates/agent-cli/tests/cmd_x.rs']); assert check(g, *env) == [], check(g, *env)
    hit('[09]', lambda g: g[0].update(tests=['t.rs']) or g[1].update(edits=['t.rs'], after=[]))
    hit('[24]', lambda g: g[0]['cases'][0].update(given='真 docker；一个文件')); hit('[24]', lambda g: g[0]['cases'][0].update(given='文档包开好，有 LibreOffice'))
    g = copy.deepcopy(good); g[0]['cases'][0].update(given='机器上没有 LibreOffice'); g[1]['cases'][0].update(given='真 docker'); g[1].update(tests=['a/tests/os_container_x.rs']); assert check(g, *env) == [], check(g, *env)
    hit('[18]', lambda g: g[1].pop('scenes')); hit('[18]', lambda g: g[1].update(scenes=['S9'])); hit('[18]', lambda g: g[1].update(stage='3'))
    r = [dict(name=f'c{k}_x', given='g', when='w', then='返回 3', rule=['E-1']) for k in range(3)]
    env3 = (*env, {'E-1': 'box'}); g = copy.deepcopy(good); g[0]['cases'] = r; assert check(g, *env3) == [], check(g, *env3)
    hit('[19]', lambda g: None, env3); hit('[19]', lambda g: g[0].update(cases=[{**x, 'rule': ['E-9']} for x in r]), env3)
    hit('[19]', lambda g: g[0].update(cases=r), (*env3, {'E-1': '只是说明，没有行为'})); hit('[19]', lambda g: None, (*env3, {'E-1': '短'}))
    # 第 23 项：要用后面的卡写的函数；命令；没登记的；多余的“不算”
    F = lambda **k: (*env, None, None, {'函数': {'m::f': 'P15-E02', 'm::h': 'P15-E01'}, '命令': {'zap': 'P15-E02'}, '不算': {}, **k})
    calls = lambda t, **k: (lambda g: g[0]['cases'][0].update(when=t, **k))
    assert check(copy.deepcopy(good), *F()) == [], check(copy.deepcopy(good), *F())
    hit('[23]', calls('调 `m::f`'), F()); hit('[23]', calls('调 `m::g`'), F()); hit('[23]', calls('调 `m::f`，假时钟走 1 秒'), F()); hit('[23]', lambda g: None, F(不算={'P15-E01 c0_x m::f': '只是提到名字'}))
    hit('[23]', lambda g: calls('`openagent zap`')(g) or g[0].update(tests=['evals/x.py']), F())
    for t in ('`m::f` 换成假的，调一次', '调 `m::h`', '`openagent zap`'):
        g = copy.deepcopy(good); calls(t)(g); assert check(g, *F()) == [], (t, check(g, *F()))
    g = copy.deepcopy(good); calls('调 `m::f`')(g); assert check(g, *F(不算={'P15-E01 c0_x m::f': '只是提到名字'})) == []
    g[0]['notes'] = '`m::f` 用假的'; assert check(g, *F()) == []
    print(f'自测通过：好样本 0 个问题，{len(n)} 个坏样本全抓到，盖住 {len(set(n))} 类检查')

if __name__ == '__main__':
    if sys.argv[1:] == ['自测']: selftest(); sys.exit()
    cards, bad = load(P + '/07_任务卡/phase15'); bad += check(cards, *world()) if cards else ['还没有卡']
    if sys.argv[1:2] == ['只看']:                                    # 别的领域没写完不算你的；读不了、缺字段、成环会让后面的检查没跑，所以总是列出来
        area, ids = sys.argv[2], sys.argv[3:]; mine = ids or [c['id'] for c in cards if c['_area'] == area]
        bad = [x for x in bad if x[:4] in ('[01]', '[02]', '[06]') or any(i in x for i in mine) or (not ids and f'（{area}）' in x)]; cards = [c for c in cards if c['id'] in mine]
    print(f'{len(cards)} 张卡，{len(bad)} 个问题'); [print('  -', x) for x in bad]
    if sys.argv[1:] == ['排期'] and not any(x[:4] in ('[02]', '[03]', '[04]', '[06]') for x in bad): plan(cards)
    sys.exit(1 if bad else 0)
