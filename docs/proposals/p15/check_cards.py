"""查 1.5 的任务卡。用法：python3 -I 查任务卡.py            查全部，出错退出 1
                        python3 -I 查任务卡.py 自测       先证明每条检查都抓得住错
                        python3 -I 查任务卡.py 排期       查完再算并行、关键路径
                        python3 -I 查任务卡.py 只看 box P15-E01 P15-E02   只列这个领域（或这几张卡）的问题，写卡的人用
卡在 07_任务卡/phase15/<领域>.json，形状和仓库的 docs/tasks 一样：{"area": "...", "tasks": [...]}
进了仓库叫 docs/proposals/p15/check_cards.py，读 docs/tasks 里的卡和旁边的设计；骨架开始搬设计以后就不准了，那时看 plan.py check。"""
import copy, fnmatch, glob, json, os, re, subprocess, sys
P = (os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '')
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = HERE[:-len('/docs/proposals/p15')] if HERE.endswith('/docs/proposals/p15') else ''
L = dict(base='B', box='E', act='P', flow='F', runner='R', ledger='L', route='M', tools='T', connect='C', team='A',
         memory='N', find='K', auto='W', verify='V', gateway='S', dev='D', skeleton='G', cross='X', batch0='X')
STAGES = ['0', '1', '2A', '2B', '3', '4', '5']
# 能等谁：2A、2B 同时做；2B 的卡可以点名等 2A 的某一张，反过来不行，所以不会互等
BEFORE = {'0': [], '1': ['0'], '2A': ['0', '1'], '2B': ['0', '1', '2A'], '3': ['0', '1', '2A', '2B'], '4': ['0', '1', '2A', '2B', '3'], '5': STAGES[:-1]}
MUST = dict(id=str, title=str, stage=str, tier=str, size=str, owns=list, edits=list, tests=list, read=list, after=list, covers=list, cases=list, red_cmd=str, green_cmd=str)
MAY = dict(speed=list, contract=dict, kind=str, by=list, creates=list, fixtures=list, locks=list, os=list, benign=list, evidence=list, scenes=list, reqs=list, notes=str, max_lines=int, network=bool, optional=bool, what=str, how=dict, needs_real=list, runs=list, freezes=bool, because=dict, replaces=list)
DRILL = ('P15-B29', 'P15-X27', 'P15-X28', 'P15-X29', 'P15-X30')     # 从外面加东西的演练（约定 8.2、17）
# 指着别的用例又不点名：前九种是仓库 tools/check_elision.py 对卡片的规矩，照抄；后一种是同一个毛病换了说法
POINTS = re.compile(r'上一条(?!\s*(?:事件|消息|提交|记录|命令|日志|输入|行|`))|[上前]一个?用例|同上|（略）|\(略\)|(?<![忽策])略。|以此类推|(?<!等)待补|^同一条(?:[，；]|\S{2}$|规则写了)|^上面[那的]')
# 第 23 项：用例提到的函数、要真跑的命令。换成假的要写在同一句里（“换成假的”“假的 `x::y`”），或写在这张卡的 notes 里
CALL = re.compile(r'(?<![\w:])([A-Za-z_]+)::([a-z_][a-z0-9_]*)')
FAKED = re.compile(r'换成|假的|假函数|假实现|空函数|注入')
REAL = ('crates/agent-cli/tests/', 'tests/scenarios/', 'tests/consumer/', 'evals/')
# 第 24 项：要外面程序的用例住在专门起名的测试文件里，CI 才知道另跑一步（《04》3.1）
OUTSIDE = (('os_container', re.compile(r'真的? ?(?:docker|podman)|真容器')), ('os_office', re.compile(r'(?<!没)有 (?:LibreOffice|tesseract)|tesseract 装了|真的 ?(?:LibreOffice|tesseract)')), ('os_media', re.compile(r'(?<!没)有 `ffmpeg`|真的 ?`ffmpeg`')), ('os_service', re.compile(r'真装')))
ROWS = {'crates/agent-runner/src/parts.rs', *(f'tests/data/keys/{x}.toml' for x in ('pack', 'role', 'flow', 'connection'))}   # 每张卡只加自己那一行（约定第 17 节 edits）
WRITES_DB = ['crates/agent-runner/src/%s/*' % d for d in 'db task drive budget approve action trigger wait message channel agent memory project connect'.split()]

def load(folder):
    cards, bad = [], []
    for f in sorted(glob.glob(folder + '/*.json')):
        area = os.path.basename(f)[:-5]
        if REPO:                                                    # 仓库里一批一个领域一份：_p15-2a-tools.json、p15-2a-tools.json
            m = re.fullmatch(r'_?p15-(?:0|1|2a|2b|3|4|5)-(\w+)', area)
            if not m: continue
            area = m[1]
        try:
            with open(f, encoding='utf-8') as stream:
                d = json.load(stream)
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

def deps(cards):                                                    # 写明的先后，加上“每批的卡都等本批骨架，每一版的第一张骨架等上一版的门，门等这一批全部的卡”
    by = {c['id']: c for c in cards}; out = {}
    sk = {s: [c['id'] for c in cards if c['id'][:5] == 'P15-G' and c['stage'] == s] for s in STAGES}
    gate = {s: [c['id'] for c in cards if c.get('kind') == 'gate' and c['stage'] == s] for s in STAGES}
    prev = {'1': ['0'], '2A': ['1'], '2B': [], '3': ['2A', '2B'], '4': ['3'], '5': ['4']}   # 一版一版来：上一版的门过了，下一版的骨架才合；2A、2B 是同一版，2B 的骨架只等 2A 的骨架（写在它的 after 里）
    for c in cards:
        d = [x for x in c['after'] if x in by]
        if c.get('kind') == 'fix': out[c['id']] = sorted(set(d) - {c['id']}); continue   # 阶段验收、主干红了多出来的修复卡：不等骨架，不然它挡着骨架、骨架又挡着它
        if c['id'] in sk[c['stage']] or not sk[c['stage']]: d += [g for s in prev.get(c['stage'], []) for g in gate[s]]
        else: d += sk[c['stage']]
        if c['id'] in gate[c['stage']] and not any(g != c['id'] and c['id'] in by[g]['after'] for g in gate[c['stage']]):   # 每批最后一张门，等这一批其余全部的卡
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
    return out

FEATURE = {'agent-runtime': None, 'agent-std': None, 'agent-cli': 'P1-X45'}   # `testkit` 特性：一期就有的写 None；别的包随它的 Cargo.toml 一起来
def entries(cards, before, files):
    """[26] 轮到这张卡的时候，它的命令跑不跑得起来：包、特性、测试入口、脚本，要么仓库里有，要么前置的卡建了，要么它自己建；它自己写的测试文件，红绿两条命令都要跑到。"""
    bad, memo = [], {}
    globs = [(c['id'], g) for c in cards for g in c.get('creates') or []]
    def made(f):
        if f not in memo: memo[f] = {c['id'] for c in cards if f in c['owns'] or f in c['tests']} | {i for i, g in globs if fnmatch.fnmatch(f, g)}
        return memo[f]
    for c in cards:
        i = c['id']
        if i[:4] != 'P15-': continue
        here = lambda f: f in files or bool(made(f) & (before[i] | {i}))
        def want(f, k):
            if not here(f): bad.append(f'[26] {i} 的 {k} 要 {f}，轮到它时还没有（{"、".join(sorted(made(f))) or "没人"}建）')
        for f in c['tests'] + c['edits']:
            m = re.fullmatch(r'((?:crates|tests)/[^/]+/tests/[^/]+)/[^/]+\.rs', f)
            if m and '/common/' not in f and '/data/' not in f: want(m[1] + '/main.rs', '测试入口')
        ran = {}
        for k in ('red_cmd', 'green_cmd'):
            for part in re.split(r'\s*&&\s*', c[k]):
                w = part.split(); at = lambda name: [w[n + 1] for n, x in enumerate(w[:-1]) if x == name]
                for f in w[1:]:
                    if re.search(r'\.(py|sh)$', f): want(f, k); ran.setdefault(f, set()).add(k)
                if part.endswith(f'outer.py mine {i}'): [ran.setdefault(f, set()).add(k) for f in c['tests']]   # 它跑这张卡在 joint、scenarios 里的全部测试
                if w[0] != 'cargo' or w[1] not in ('build', 'nextest', 'test'): continue
                if '--workspace' in w and w[1] != 'build' and not set(w) - {'cargo', 'test', 'nextest', 'run', '--workspace', '--locked', '--all-features'}: [ran.setdefault(f, set()).add(k) for f in c['tests']]   # 整个工作区、没带筛选，才算全跑到
                dirs = [os.path.dirname(x) for x in at('--manifest-path')] or [next((d for d in (f'crates/{p}', f'tests/{p}') if d + '/Cargo.toml' in files or made(d + '/Cargo.toml')), f'crates/{p}') for p in at('-p')]
                for d in dirs:
                    want(d + '/Cargo.toml', k); p = os.path.basename(d); mods = [x.split('::')[0] for x in w if re.fullmatch(r'[a-z][a-z0-9_]*::[a-z0-9_:]*', x)]
                    if any('testkit' in x for x in at('--features')) and FEATURE.get(p) and FEATURE[p] not in before[i] | {i}: bad.append(f'[26] {i} 的 {k} 要 {p} 的 testkit 特性，加它的 {FEATURE[p]} 不在前置里')
                    for t in at('--test'):
                        one, many = f'{d}/tests/{t}.rs', f'{d}/tests/{t}/main.rs'
                        if not here(one): want(many, k)
                        for f in ([one] if here(one) else [f'{d}/tests/{t}/{m}.rs' for m in mods] or [f for f in c['tests'] if f.startswith(f'{d}/tests/{t}/')]): ran.setdefault(f, set()).add(k)
                    if not at('--test'):
                        for f in c['tests']:
                            if f.startswith(d + '/'): ran.setdefault(f, set()).add(k)
        if i[:5] == 'P15-G' or c.get('kind') == 'docs': continue
        for f in c['tests']:
            if f.endswith('.rs') and '/tests/' in f and not f.endswith('/main.rs') and '/common/' not in f:
                for k in ('red_cmd', 'green_cmd'):
                    if k not in ran.get(f, ()): bad.append(f'[26] {i} 的 {k} 没有跑到它自己的 {f}')
    return bad

TOP = re.compile(r'crates/[^/]+/tests/[^/*]+\.rs')
DATA = re.compile(r'(?<![A-Za-z0-9_/-])tests/data/[A-Za-z0-9_./-]*(?![A-Za-z0-9_./*-])')   # 用例的给、做和说明里写到的样本；带星号的是“有几份算几份”，不查
CASE = {'name', 'kind', 'rule', 'given', 'when', 'then', 'expect', 'run', 'os', 'where'}
ONLY = re.compile(r'^(?:〔[^〕]*〕)?(?:在哪跑：)?只在 ?((?:macOS|Linux|Windows)(?:、(?:macOS|Linux|Windows))*)')   # 用例开头写着只在哪几个系统判得了
WHERE = re.compile(r'test:[\w./-]+|self:(tools|model|evals|docs|tests)/[\w./-]+\.(py|sh)( [\w./ -]+)?|run:[a-z]+\.yml/[a-z-]+(/[a-z-]+)?|gate:([1-9]|10)|batch:(1|2A|2B|3|4|5)')   # 约定第 17 节
RUN = re.compile(r'[a-z0-9_]+@(ubuntu|macos|windows)-[a-z0-9.\-]+(\+[a-z]+)?')   # <脚本>@<系统>[+<开关>]
def check(cards, items, scenes, files, heads, limits, rules=None, skip=None, fns=None):
    bad = []; by = {}
    for c in cards:
        i = str(c.get('id', '?'))
        for k, t in {**MUST, **MAY}.items():
            if k not in c: bad += [f'[02] {i} 缺字段 {k}'] if k in MUST else []
            elif type(c[k]) is not t or t is list and not all(isinstance(x, dict if k in ('cases', 'replaces', 'speed') else str) for x in c[k]) or k == 'because' and not all(isinstance(x, str) for x in c[k].values()): bad.append(f'[02] {i} 的 {k} 类型不对')
        for x in c['cases'] if isinstance(c.get('cases'), list) else []:
            ok = lambda k, v: isinstance(v, str) or k == 'os' and v is None or k in ('rule', 'os') and isinstance(v, list) and all(isinstance(y, str) for y in v)
            if isinstance(x, dict) and not ('name' in x and all(ok(k, v) for k, v in x.items() if k in CASE)): bad.append(f'[02] {i} 的用例 {x.get("name")} 缺名字，或字段类型不对')
        bad += [f'[02] {i} 有不认识的字段 {k}' for k in c if k not in MUST and k not in MAY and not k.startswith('_')]
        letter = L.get(c.get('_area'), '?')
        if not (re.fullmatch(rf'P15-{letter}\d\d[a-z]?', i) or (c.get('stage') == '0' and re.fullmatch(r'P1-X\d\d', i))): bad.append(f'[03] {i} 编号不对，或放错了文件')
        if i in by: bad.append(f'[03] {i} 重复')
        by[i] = c
    if any(x.startswith('[02]') for x in bad): return bad
    for c in cards:
        i = c['id']
        if c['stage'] not in STAGES: bad.append(f'[03] {i} 批次不对'); return bad
        if c['tier'] not in ('strong', 'normal', 'light') or c['size'] not in ('S', 'M', 'L'): bad.append(f'[03] {i} 的 tier 或 size 不对')
        for k in ('after',):
            for x in c.get(k, []):
                if x not in by: bad.append(f'[04] {i} 的 {k} 指向不存在的 {x}')
                elif x == i: bad.append(f'[06] {i} 的 {k} 写了它自己')
                elif by[x]['stage'] != c['stage'] and by[x]['stage'] not in BEFORE[c['stage']]: bad.append(f'[05] {i}（批 {c["stage"]}）依赖了 {x}（批 {by[x]["stage"]}）')
    d = deps(cards)
    try: before = reach(d)
    except ValueError as e: return bad + [f'[06] 先后成环，环上有 {e}']
    bad += entries(cards, before, files)
    for c in cards:
        if c.get('freezes'):                                         # 编候选包的那张：这一批该进包的都合了才轮到它
            late = sorted(x['id'] for x in cards if x['stage'] == c['stage'] and x['id'] != c['id'] and x.get('kind') != 'gate' and not x.get('optional') and x['id'] not in before[c['id']])
            if late: bad.append(f'[27] {c["id"]} 冻结得太早，还有 {"、".join(late)} 没合')
        bad += [f'[28] {c["id"]} 的 runs 写法不对：{x}' for x in c.get('runs') or [] if not RUN.fullmatch(x)]
        bad += [f'[29] {c["id"]} 的 {x} 放在顶层：新测试放 tests/<块>/，一块一个程序（《04》第 2 节）；P15-G01 的栏杆数着一期那些，多一个就红' for x in sorted({*c['owns'], *c['tests'], *(c.get('creates') or [])}) if TOP.fullmatch(x) and x not in files]
    sk = [c for c in cards if c.get('creates')]; allnames = {x.get('name') for c in cards for x in c['cases']}
    owner = {}
    for c in cards:
        i = c['id']
        for f in c['owns']:
            if '*' in f: bad.append(f'[07] {i} 的 owns 写了通配 {f}')
            if f in files: bad.append(f'[07] {i} 的 owns 里 {f} 是老文件，要写进 edits')
            if f in owner: bad.append(f'[07] {f} 归了两张卡：{owner[f]}、{i}')
            owner[f] = i
            if sk and c['stage'] != '0' and not any(fnmatch.fnmatch(f, g) and (s['stage'] == c['stage'] or s['stage'] in BEFORE[c['stage']]) for s in sk for g in s['creates']): bad.append(f'[08] {i} 的 {f} 没有同批或更早的骨架登记')   # 第 0 批没有骨架，登记在 P0-G05 名下（05 第 7.1 节）
    made = {f for c in cards for f in c['tests'] + (c.get('fixtures') or [])}   # 测试文件、样本由把它写进 tests、fixtures 的那张卡建，后面的卡写进 edits
    for c in cards:
        for f in c['edits']:
            if '*' in f: bad.append(f'[07] {c["id"]} 的 edits 写了通配 {f}')
            elif f not in files and f not in owner and f not in made and not any(fnmatch.fnmatch(f, g) for s in sk for g in s['creates']): bad.append(f'[07] {c["id"]} 要改的 {f} 没人建')
    creates = [(s, g) for s in sk for g in s['creates']]              # 两张卡改同一个文件不排先后（《05》第 6 节）；只有一种要等：文件是别的卡新建的，骨架又没先放
    maker = {**{x: c['id'] for c in cards for x in c['tests'] + (c.get('fixtures') or [])}, **owner}
    for c in cards:
        for f in c['edits']:
            o = maker.get(f)
            if o and o != c['id'] and f not in files and f not in ROWS and o not in before[c['id']] and not (c['id'] in before[o] and by[o]['stage'] == '0') and not any(fnmatch.fnmatch(f, g) and (s['id'] == c['id'] or s['id'] in before[c['id']]) for s, g in creates): bad.append(f'[09] {c["id"]} 要改 {f}，它是 {o} 新建的，骨架没先放，得等 {o}')
    ver = {'0': 0, '1': 1, '2A': 2, '2B': 2, '3': 3, '4': 4, '5': 5}; plain = lambda c: c['id'][:5] != 'P15-G' and c.get('kind') not in ('outer', 'gate')
    for c in cards:                                                  # 每条先后说得出为了什么：多等一张，后面整条线都晚一两个小时。隔着一道门的、骨架、门、外环卡、只补测试的卡不查
        named = {x.get('card') for x in (c.get('how') or {}).get('use') or []}; y = c.get('because') or {}; names = {x.get('name') for x in c['cases']}
        for j in c['after'] if plain(c) and c.get('kind') != 'tests' and c.get('how') else []:
            if j in by and plain(by[j]) and ver[by[j]['stage']] == ver[c['stage']] and j not in named and len(y.get(j, '')) < 8: bad.append(f'[33] {c["id"]} 等 {j}，没写为了什么：施工单的 use 没点它的名，because 里也没有')
        for j, w in y.items():
            if j not in c['after'] and not (REPO and j.startswith('P1-')): bad.append(f'[33] {c["id"]} 的 because 里写着 {j}，after 里没有它')      # 仓库里第 0 批的卡在 cross.json，不进这张图
            for x in re.findall(r'\b[a-z0-9]+(?:_[a-z0-9]+){3,}\b', w):
                if x not in names and x not in allnames: bad.append(f'[33] {c["id"]} 等 {j} 的理由点了 {x}，没有这条用例')
    brought = {}                                                     # 样本由谁交：没写在卡上，写手一放就越界
    for c in cards:
        for f in {*c['owns'], *c['tests'], *(c.get('creates') or []), *(c.get('fixtures') or [])}:
            if re.match(r'crates/[^/]+/tests/data/', f) and f not in files: bad.append(f'[30] {c["id"]} 的 {f}：crates/*/tests/data/ 归 CODEOWNERS，放一个就要 owner 点一次；新样本放仓库根的 tests/data/')
            if f.startswith('tests/data/'): brought.setdefault(f, []).append(c['id'])
    for c in cards:
        near = before[c['id']] | {c['id']} | set(c.get('by') or [])
        said = ' '.join([c.get('notes', ''), *(str(x.get(k) or '') for x in c['cases'] for k in ('given', 'when'))])
        for f in sorted({m[0].rstrip('./') for m in DATA.finditer(said)}):
            who = {x for g, y in brought.items() if g.rstrip('/') == f or g.startswith(f + '/') or f.startswith(g.rstrip('/') + '/') for x in y}
            if f != 'tests/data' and not who and not any(g == f or g.startswith(f + '/') for g in files): bad.append(f'[30] {c["id"]} 用到 {f}，没有一张卡交（写进那张卡的 fixtures）')
            elif who and not who & near: bad.append(f'[30] {c["id"]} 用到 {f}，交它的 {"、".join(sorted(who))} 不在前置里')
    tests = {}
    for c in cards:
        i = c['id']; skeleton = i[:5] == 'P15-G'; gate = c.get('kind') == 'gate'
        for f in c['tests']:
            if f in tests: bad.append(f'[10] 测试 {f} 归了两张卡：{tests[f]}、{i}')
            tests[f] = i
        names = [x.get('name', '') for x in c['cases']]
        for r in c.get('replaces') or []:      # [34] 要换断言、要删的老测试：文件在这张卡手里、真有那条、写着由谁接替
            t = r.get('test', ''); g, _, n = t.partition('::'); mk = [z for z in cards if z['id'] != i and g in z['tests'] + z['owns']]
            if set(r) - {'test', 'by', 'gone', 'expect'} or not re.fullmatch(r'[\w./-]+\.(rs|py|sh)::\w+', t) or r.get('expect') not in (None, 'pass') or r.get('gone') not in (None, True): bad.append(f'[34] {i} 的 replaces 写法不对：{t}'); continue
            if g not in c['edits'] + c['tests']: bad.append(f'[34] {i} 要换 {t}，可这个文件不在它的 edits、tests 里')
            if r.get('by') not in names: bad.append(f'[34] {i} 换掉 {n}，没写清由这张卡的哪条用例接替：{r.get("by")}')
            if g not in files and not any(n in [k['name'] for k in z['cases']] for z in cards if z['id'] in before[i] and (g in z['tests'] + z['edits'])): bad.append(f'[34] {i} 要换的 {n} 不在 {g} 里：排在它前面、写这个文件的卡没有这条')
        if len(names) != len(set(names)): bad.append(f'[11] {i} 用例重名')
        for x in c['cases']:
            if set(x) - CASE: bad.append(f'[31] {i}/{x.get("name")} 有不认识的字段：{"、".join(sorted(set(x) - CASE))}')
            if x.get('kind') not in ('ok', 'err', 'benign', 'crash') or x.get('expect') not in (None, 'pass'): bad.append(f'[31] {i}/{x.get("name")} 的 kind 只许 ok err benign crash，expect 只许 pass')
            if set(x.get('os') or []) - set(c.get('os') or ['linux', 'windows']): bad.append(f'[31] {i}/{x.get("name")} 只在 {"、".join(x["os"])} 上跑，卡的 os 没写全')
            w = x.get('where') or ''
            if not c['tests'] and not x.get('run') and not WHERE.fullmatch(w): bad.append(f'[32] {i}/{x.get("name")} 的卡没有测试文件，得写 where：到哪找这条的结果（{w or "没写"}）')
            if w.startswith('batch:') and w[6:] != c['stage']: bad.append(f'[32] {i}/{x.get("name")} 写着在批 {w[6:]} 的门里判，卡是批 {c["stage"]}')
            if w.startswith('gate:') and not gate: bad.append(f'[32] {i}/{x.get("name")} 不是门卡，不能到门的结果里找')
            if w.startswith('test:'): t = w[5:]; mk = {o for o, g in ((z['id'], g) for z in cards for g in z['owns'] + z['tests'] + (z.get('creates') or [])) if g == t or g.startswith(t.rstrip('/') + '/')}; bad += [f'[32] {i}/{x.get("name")} 要到 {t} 里找，轮到它时还没有这个文件（{"、".join(sorted(mk)) or "没人"}建）'] if not mk & (before[i] | {i}) and not any(g == t or g.startswith(t.rstrip('/') + '/') for g in files) else []
            if w.startswith('test:') and not gate and not i.startswith(('P15-G', 'P1-X')) and not any(w[5:] == g or w[5:].startswith(g.rstrip('/') + '/') for g in c['owns'] + c['edits'] + c['tests']): bad.append(f'[32] {i}/{x.get("name")} 要到 {w[5:]} 里找，可这个文件不归这张卡（owns、edits、tests 里都没有），写手加不进去')
            m = ONLY.match(x.get('given') or ''); far = {s.lower() for s in m[1].split('、')} - set(x.get('os') or c.get('os') or ['linux', 'windows']) if m else set()
            if m and len(far) == len(m[1].split('、')): bad.append(f'[31] {i}/{x.get("name")} 写着只在 {m[1]} 判得了，卡的 os 里一个都没有')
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
        bad += [f'[16] {i} 的用例 {x["name"]} 标着 benign，卡的 benign 名单里没有' for x in c['cases'] if x.get('kind') == 'benign' and x['name'] not in (c.get('benign') or [])]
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
                if (x.get('where') or '').startswith('batch:'): continue                 # 真模型的，批末才跑：那时整批都合了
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

def scene_rows():                                                   # 90 个场景那张表：规划里一份，进了仓库原样在 _p15-scenes.json
    d = json.load(open(REPO + '/docs/tasks/_p15-scenes.json' if REPO else P + '/工作底稿/场景分批.json', encoding='utf-8')); return d['scenes'] if REPO else d

def table(rows, cards):                                             # 第 34 项：每个场景都写清用什么材料、怎样算过、留什么证据、由哪几条用例判
    have = {f'{c["id"]}/{x["name"]}' for c in cards for x in c['cases']}
    return [f'[34] 场景 {s["id"]} 的 {k} 是空的' for s in rows for k in ('fixture', 'expect', 'evidence', 'cases') if not any(x.strip() for x in s.get(k) or '')] + \
           [f'[34] 场景 {s["id"]} 写着由 {x} 判，卡里没有这条用例' for s in rows for x in s.get('cases') or [] if x not in have]

def world():
    if REPO: return repo_world()
    items = {i['id']: ('做' if i['do'] == '做' and i['batch'] not in ('-', '留口') else i['do'] + '*') for i in json.load(open(P + '/范围表.json', encoding='utf-8'))}
    scenes = {s['id']: s['batch'] for s in scene_rows()}
    files = set(open(P + '/工作底稿/现有检查/文件_908cd14.txt', encoding='utf-8').read().split('\n'))
    files |= {f'docs/proposals/p15/adr/{n}.md' for n in re.search(r"ADR = .*? in '([^']+)'", open(P + '/工作底稿/预演引导PR.py', encoding='utf-8').read())[1].split()}   # 规划进仓库那个 PR 带进去的提议
    files |= {'docs/proposals/p15/design/' + os.path.basename(f) for f in glob.glob(P + '/03_怎么做/[!0]*.md')}   # 设计也在那个 PR 里：P15-E33 要改 box.md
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

def repo_world():
    """仓库里的同一批数据：范围和场景在 docs/tasks 的两份数据里，老文件照 `_p15-scope.json` 写的基线提交数。"""
    rd = lambda f: json.load(open(f'{REPO}/docs/tasks/{f}', encoding='utf-8')); scope = rd('_p15-scope.json')
    items = {i['id']: ('做' if i['do'] == '做' and i['batch'] not in ('-', '留口', '0') else i['do'] + '*') for i in scope['items']}      # 批 0 的卡是旧格式，不写 covers
    files = set(subprocess.run(['git', '-C', REPO, 'ls-tree', '-r', '--name-only', scope['baseline']], capture_output=True, text=True, check=True).stdout.split('\n'))
    files |= {'docs/proposals/p15/' + os.path.relpath(f, HERE) for f in glob.glob(HERE + '/**/*', recursive=True)}
    files |= {f for c in rd('cross.json')['tasks'] + rd('phase0.json')['tasks'] if re.fullmatch('P1-X(?:4[2-9]|5[0-8])|P0-G05', c['id']) for f in c['tests'] + (c.get('creates') or [])} - {f for c in load(REPO + '/docs/tasks')[0] for f in c['owns']}; FEATURE['agent-cli'] = None      # 批 0 都合了才轮到 1.5 的卡；它们新建的文件登记在 P0-G05 名下
    heads, rules = set(), {}
    for f in glob.glob(HERE + '/design/*.md') + [HERE + '/' + x for x in ('04-testing.md', '05-docs-change.md', '06-workflow.md')]:
        a = os.path.basename(f)[:-3]; a = a[:2] if a[0] == '0' else a; t = open(f, encoding='utf-8').read()
        heads |= {a + '-' + h.replace('.', '-') for h in re.findall(r'^#{2,4} (\d+(?:\.\d+)*)', t, re.M)}
        if a in L: rules.update({r: a for r in re.findall(rf'^\s*(?:[-*]|\d+\.)\s+\**({L[a]}-\d+[a-z]?)\b', t.split('## 卡片草稿')[0], re.M)})
    return items, {s['id']: s['batch'] for s in scene_rows()}, files, heads, [], rules, scope['untested'], None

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
    base = dict(title='t', stage='1', tier='normal', size='S', owns=[], edits=['old.rs'], tests=[], read=['box-1'], after=[], covers=['I-01'], red_cmd='cargo test --workspace', green_cmd='cargo test --workspace',
                cases=[dict(name=f'c{n}_x', kind='ok', given='g', when='w', then='返回 3', where='test:old.rs') for n in range(3)])
    def mk(i, area, **k): return {**copy.deepcopy(base), 'id': i, '_area': area, **k}
    good = [mk('P15-E01', 'box', owns=['crates/a/x.rs']), mk('P15-E02', 'box', edits=['crates/a/x.rs', 'old.rs'], after=['P15-E01'], scenes=['S1'])]
    env = ({'I-01': '做'}, {'S1': '1'}, {'old.rs'}, {'box-1'}, [('box', 'c1_x')])
    assert check(copy.deepcopy(good), *env) == [], check(copy.deepcopy(good), *env)
    n = []
    def hit(tag, change, env2=None):
        n.append(tag); g = copy.deepcopy(good); change(g); out = check(g, *(env2 or env)); assert any(tag in x for x in out), (tag, out)
    hit('[02]', lambda g: g[0]['cases'].append(None)); hit('[02]', lambda g: g[0].update(how=[])); hit('[02]', lambda g: g[0]['cases'][0].update(then=1)); hit('[02]', lambda g: g[0].pop('tier')); hit('[02]', lambda g: g[0].update(foo=1)); hit('[03]', lambda g: g[0].update(id='P15-B01')); hit('[03]', lambda g: g[1].update(id='P15-E01'))
    hit('[04]', lambda g: g[1].update(after=['P15-E09'])); hit('[06]', lambda g: g[0].update(after=['P15-E02'])); hit('[06]', lambda g: g[0].update(after=['P15-E01'])); hit('[03]', lambda g: g[0].update(size='SM'))
    hit('[05]', lambda g: g[0].update(stage='2B') or g[1].update(stage='2A')); hit('[05]', lambda g: g[0].update(stage='3'))
    hit('[07]', lambda g: g[0].update(owns=['old.rs'])); hit('[07]', lambda g: g[1].update(owns=['crates/a/x.rs'])); hit('[07]', lambda g: g[1].update(edits=['nobody.rs'])); hit('[07]', lambda g: g[0].update(owns=['a/*.rs']))
    hit('[08]', lambda g: g.append(mk('P15-G01', 'skeleton', creates=['crates/b/*'], covers=[])))
    ga = lambda *a: mk('P15-X06', 'cross', kind='gate', after=list(a), covers=[])      # 批里的卡反过来等门，就是环
    g = copy.deepcopy(good) + [mk('P15-E09', 'box', stage='2A', kind='fix', covers=[]), mk('P15-G05', 'skeleton', stage='2A', creates=['crates/b/*'], covers=[], after=['P15-E09'])]
    assert deps(g)['P15-E09'] == [] and 'P15-E09' in deps(g)['P15-G05'], '修复卡不等骨架，被它挡住的骨架等它'
    g = copy.deepcopy(good) + [ga(), mk('P15-G05', 'skeleton', stage='2A', creates=['crates/b/*'], covers=[]), mk('P15-G06', 'skeleton', stage='2B', creates=['crates/c/*'], covers=[], after=['P15-G05'])]
    assert 'P15-X06' in deps(g)['P15-G05'] and deps(g)['P15-G06'] == ['P15-G05'], '下一版的骨架等上一版的门，同一版的不等'
    g = copy.deepcopy(good) + [ga(), mk('P15-G05', 'skeleton', stage='2A', creates=['crates/b/*'], covers=[], after=['P15-X06']), mk('P15-E03', 'box', stage='2A', edits=['crates/a/x.rs'])]
    assert not [x for x in check(g, *env) if '[09]' in x or '[06]' in x], check(g, *env)
    hit('[06]', lambda g: g.append(ga()) or g[1].update(after=['P15-E01', 'P15-X06'])); g = copy.deepcopy(good) + [mk('P15-E03', 'box', edits=['old.rs'])]; assert check(g, *env) == [] and 'P15-E02' not in deps(g)['P15-E03'], '两张卡改同一个老文件，不排先后'
    g = copy.deepcopy(good) + [ga(), mk('P15-E03', 'box', optional=True)]; assert 'P15-E03' not in deps(g)['P15-X06'] and 'P15-E02' in deps(g)['P15-X06']
    hit('[09]', lambda g: g[1].update(after=[])); p = 'crates/agent-runner/src/parts.rs'; g = copy.deepcopy(good); g[0].update(owns=[p]); g[1].update(edits=[p], after=[]); assert not [x for x in check(g, *env) if '[09]' in x], '只加一行的文件不排先后'; hit('[10]', lambda g: g[0].update(tests=['t.rs']) or g[1].update(tests=['t.rs']))
    hit('[11]', lambda g: g[0]['cases'][0].update(then='正确')); hit('[11]', lambda g: g[0]['cases'][0].update(name='中文')); hit('[11]', lambda g: g[0].update(cases=[])); hit('[11]', lambda g: g[0]['cases'][0].pop('given'))
    hit('[12]', lambda g: g[0].update(owns=[f'crates/a/{n}.rs' for n in range(8)])); hit('[13]', lambda g: g[0].update(read=['box-9'])); hit('[13]', lambda g: g[0].update(read=[]))
    hit('[14]', lambda g: g[0].update(owns=['crates/agent-runner/src/db/x.rs'])); hit('[15]', lambda g: g[0].update(owns=['crates/a/os_x.rs'])); hit('[16]', lambda g: g[0].update(benign=['nope'])); hit('[16]', lambda g: g[0]['cases'][0].update(kind='benign'))
    hit('[16]', lambda g: None, (*env[:4], [('box', 'never_written')])); hit('[17]', lambda g: None, ({'I-01': '做', 'I-02': '做'}, *env[1:])); hit('[17]', lambda g: g[0].update(covers=['I-99']))
    hit('[20]', lambda g: g[0].update(owns=['crates/agent-cli/src/cmd/x.rs']))
    hit('[25]', lambda g: g[0].update(notes='`edits` 加 `crates/a/y.rs`：多一行。')); hit('[25]', lambda g: g[0].update(notes='`edits` 加 `crates/b/x.rs`：多一行。')); g = copy.deepcopy(good); g[0].update(notes='`edits` 加 `crates/a/x.rs`：多一行。'); assert check(g, *env) == [], check(g, *env)
    # 第 26 到 28 项：入口、命令、冻结、手动运行
    N = 'cargo nextest run -p a --test box '; en = ({'crates/a/Cargo.toml'},)
    def rust(g): g[0].update(tests=['crates/a/tests/box/main.rs', 'crates/a/tests/box/one.rs'], red_cmd=N + 'one::', green_cmd=N + 'one::')
    e26 = (*env[:2], env[2] | en[0], *env[3:]); g = copy.deepcopy(good); rust(g); assert check(g, *e26) == [], check(g, *e26)
    hit('[26]', lambda g: rust(g) or g[0].update(tests=['crates/a/tests/box/one.rs']), e26)                               # 入口归排在后面的骨架建：谁都动不了
    hit('[26]', lambda g: rust(g) or g[0].update(green_cmd=N + 'two::'), e26); hit('[26]', lambda g: rust(g) or g[0].update(red_cmd='cargo nextest run -p nobody --test box one::'), e26)
    hit('[26]', lambda g: g[0].update(tests=['crates/a/tests/box/one.rs'], red_cmd="cargo nextest run --workspace -E 'test(x)'", green_cmd="cargo nextest run --workspace -E 'test(x)'"))
    hit('[26]', lambda g: g[0].update(green_cmd='python3 -I tools/nobody.py')); e27 = (*env[:2], env[2] | {'crates/agent-cli/Cargo.toml'}, *env[3:])
    hit('[26]', lambda g: g[0].update(green_cmd='cargo test -p agent-cli --features testkit'), e27); g = copy.deepcopy(good); g[0].update(green_cmd='cargo test -p agent-cli'); assert check(g, *e27) == [], '特性还没加就用'
    hit('[27]', lambda g: g[0].update(freezes=True)); g = copy.deepcopy(good); g[1].update(freezes=True); assert check(g, *env) == [], check(g, *env)
    g = copy.deepcopy(good) + [mk('P15-E03', 'box', optional=True)]; g[1].update(freezes=True); assert check(g, *env) == [], '可做可不做的不挡冻结'
    hit('[28]', lambda g: g[0].update(runs=['line'])); g = copy.deepcopy(good); g[0].update(runs=['line@ubuntu-24.04', 'box@macos-15', 'box@ubuntu-24.04+open']); assert check(g, *env) == [], check(g, *env)
    hit('[29]', lambda g: g[0].update(tests=['crates/a/tests/new.rs'])); g = copy.deepcopy(good); g[1].update(edits=['crates/a/x.rs', 'crates/a/tests/old.rs', 'old.rs']); assert check(g, *(*env[:2], env[2] | {'crates/a/tests/old.rs'}, *env[3:])) == [], '老的顶层文件照改'
    hit('[30]', lambda g: g[0].update(fixtures=['crates/a/tests/data/x/'])); hit('[30]', lambda g: g[0]['cases'][0].update(given='`tests/data/nobody/` 三份')); hit('[30]', lambda g: (g[1].update(fixtures=['tests/data/y/']), g[0]['cases'][0].update(given='`tests/data/y/a.json`')))
    g = copy.deepcopy(good); g[0].update(fixtures=['tests/data/y/']); g[1]['cases'][0].update(given='`tests/data/y/a.json`，连同 `crates/a/tests/data/old/`'); assert check(g, *env) == [], check(g, *env)
    hit('[31]', lambda g: g[0]['cases'][0].update(given='只在 macOS；一个文件')); hit('[32]', lambda g: g[0]['cases'][0].pop('where')); hit('[32]', lambda g: g[0].update(edits=[])); hit('[32]', lambda g: g[0]['cases'][0].update(where='test:nobody.rs')); hit('[32]', lambda g: g[0]['cases'][0].update(where='gate:1')); hit('[32]', lambda g: g[0]['cases'][0].update(where='batch:2A')); g = copy.deepcopy(good); g[0]['cases'][0].update(where='batch:1'); assert check(g, *env) == [], check(g, *env); hit('[32]', lambda g: g[0]['cases'][0].update(where='作业是绿的'))
    for v in ({'test': 'old.rs'}, {'test': 'old.rs::a', 'by': 'nobody'}, {'test': 'far.rs::a', 'by': 'c0_x'}, {'test': 'old.rs::a', 'by': 'c0_x', 'expect': 'ok'}): hit('[34]', lambda g, v=v: g[0].update(replaces=[v]))
    hit('[31]', lambda g: g[0]['cases'][0].update(foo=1)); hit('[31]', lambda g: g[0]['cases'][0].update(expect='ok')); hit('[31]', lambda g: g[0]['cases'][0].pop('kind')); hit('[31]', lambda g: g[0]['cases'][0].update(os=['macos'])); g = copy.deepcopy(good); g[0].update(os=['linux', 'macos']); g[0]['cases'][0].update(os=['macos']); assert check(g, *env) == [], check(g, *env)
    hit('[21]', lambda g: g.append(mk('P15-X27', 'cross', owns=['crates/a/src/y.rs'])))
    hit('[22]', lambda g: g[0]['cases'][1].update(given='同上，再加一步')); hit('[22]', lambda g: g[0]['cases'][1].update(given='同用例 `c7_x` 的 given'))
    g = copy.deepcopy(good); g[0]['cases'][1].update(given='同用例 `c0_x` 的 given', then='上一条消息还在'); g[1]['cases'][1].update(given='`P15-E01` 的用例 `c2_x` 做完以后'); assert check(g, *env) == [], check(g, *env)
    g = copy.deepcopy(good); g[0].update(owns=['crates/a/x.rs', 'crates/agent-cli/src/cmd/x.rs'], tests=['crates/agent-cli/tests/x/cmd_x.rs', 'crates/agent-cli/tests/x/main.rs']); g[1].update(edits=['crates/a/x.rs', 'crates/agent-cli/tests/x/cmd_x.rs', 'old.rs']); assert check(g, *env) == [], check(g, *env)
    hit('[09]', lambda g: g[0].update(tests=['t.rs']) or g[1].update(edits=['t.rs'], after=[]))
    U = lambda *a: {'use': [{'card': x, 'name': 'f', 'for': 'g'} for x in a]}; hit('[33]', lambda g: g[1].update(how=U())); hit('[33]', lambda g: g[1].update(because={'P15-E01': 'c7_x_y_z 要它'})); hit('[33]', lambda g: g[0].update(because={'P15-E02': '要它的函数'}))
    for k in (dict(how=U('P15-E01')), dict(how=U(), because={'P15-E01': 'c1_x 要跑到它写的正文'})): g = copy.deepcopy(good); g[1].update(k); assert check(g, *env) == [], check(g, *env)
    hit('[24]', lambda g: g[0]['cases'][0].update(given='真 docker；一个文件')); hit('[24]', lambda g: g[0]['cases'][0].update(given='文档包开好，有 LibreOffice'))
    g = copy.deepcopy(good); g[0]['cases'][0].update(given='机器上没有 LibreOffice'); g[1]['cases'][0].update(given='真 docker'); g[1].update(tests=['a/tests/os_container_x.rs']); assert check(g, *env) == [], check(g, *env)
    hit('[18]', lambda g: g[1].pop('scenes')); hit('[18]', lambda g: g[1].update(scenes=['S9'])); hit('[18]', lambda g: g[1].update(stage='3'))
    r = [dict(name=f'c{k}_x', kind='ok', given='g', when='w', then='返回 3', rule=['E-1'], where='test:old.rs') for k in range(3)]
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
    g = copy.deepcopy(good); g[0]['cases'][0].update(when='调 `m::f`', where='batch:1'); assert not any('[23]' in y for y in check(g, *F())), '批末才跑的不查谁写的'
    # 第 34 项：场景那张表有空格子，或者点了卡里没有的用例
    row = dict(id='S1', batch='1', fixture='f', expect='e', evidence='v', cases=['P15-E01/c0_x', 'P15-E02/c1_x']); assert table([row], good) == [], table([row], good)
    for k, v in (('fixture', ''), ('expect', ' '), ('evidence', None), ('cases', []), ('cases', ['P15-E01/c0_x', 'P15-E01/nobody_x']), ('cases', ['c0_x'])):
        n.append('[34]'); out = table([row, {**row, 'id': 'S2', k: v}], good); assert len(out) == 1 and out[0].startswith('[34] 场景 S2 '), (k, v, out)
    print(f'自测通过：好样本 0 个问题，{len(n)} 个坏样本全抓到，盖住 {len(set(n))} 类检查')

if __name__ == '__main__':
    if sys.argv[1:] == ['自测']: selftest(); sys.exit()
    cards, bad = load(REPO + '/docs/tasks' if REPO else P + '/07_任务卡/phase15')
    if REPO:                                                         # 第 0 批是旧格式的卡，在 cross.json 里，由仓库自己的脚本查
        old = {x for c in cards for x in c['after'] if x.startswith('P1-')}
        for c in cards: c['after'] = [x for x in c['after'] if x not in old]
    bad += check(cards, *world()) + table(scene_rows(), cards) if cards else ['还没有卡']
    if sys.argv[1:2] == ['只看']:                                    # 别的领域没写完不算你的；读不了、缺字段、成环会让后面的检查没跑，所以总是列出来
        area, ids = sys.argv[2], sys.argv[3:]; mine = ids or [c['id'] for c in cards if c['_area'] == area]
        bad = [x for x in bad if x[:4] in ('[01]', '[02]', '[06]') or any(i in x for i in mine) or (not ids and f'（{area}）' in x)]; cards = [c for c in cards if c['id'] in mine]
    print(f'{len(cards)} 张卡，{len(bad)} 个问题'); [print('  -', x) for x in bad]
    if sys.argv[1:] == ['排期'] and not any(x[:4] in ('[02]', '[03]', '[04]', '[06]') for x in bad): plan(cards)
    sys.exit(1 if bad else 0)
