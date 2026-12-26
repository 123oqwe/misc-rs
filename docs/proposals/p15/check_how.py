"""查每张卡的施工单：规划快照内嵌的 how，{卡号: {say use change write steps red}}。
用法：python3 -I docs/proposals/p15/check_how.py                 查全部，缺哪张也报
      python3 -I docs/proposals/p15/check_how.py <文件.json>     只查这一份（写的人用；不报缺哪张）
      python3 -I docs/proposals/p15/check_how.py 自测            先证明每条检查抓得住错
查什么：
  1 每条用例正好归一步，一条不漏；写着 expect=pass 的不用归（归了也行）
  2 owns 的文件都在 write 里，edits 的都在 change 里，没有多写别人的文件
  3 说“用一期的、改一期的”：文件在 main 的快照里，名字在那个文件里搜得到
  4 说“用前面某张卡做的”：那张卡真的排在前面（含骨架），名字在设计、约定或那张卡里搜得到
  5 说“用某个库”：在锁文件或约定第 3 节的单子里
  6 字数、空话；不许用“同上”“上一条”指代别处（一期的 tools/check_elision.py 会拦）"""
import copy, json, os, re, sys
from pathlib import Path
if not __debug__:
    raise SystemExit("run without -O")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
S = str(ROOT) + '/'
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import check_cards as T
CARDS, errors = T.load(str(ROOT / 'docs/tasks'))
if errors:
    raise SystemExit(errors)
CARDS += json.loads((HERE / 'batch0-cards.json').read_bytes())['tasks']
BY = {c['id']: c for c in CARDS}
BEFORE = T.reach(T.deps(CARDS))
for _c in CARDS: BEFORE[_c['id']] = BEFORE[_c['id']] | {y for x in (_c.get('by') or []) for y in {x} | BEFORE.get(x, set())}   # 外环卡用得上的，是等着变绿的那几张写的
LOCK = set(re.findall(r'^name = "([^"]+)"', open(S + 'Cargo.lock', encoding='utf-8').read(), re.M)) | set('rten rusqlite landlock axum jiff ignore fs4 reedline similar encoding_rs htmd rmcp monty croner hmac proptest crossterm toml_edit tokio-tungstenite'.split())
DOC = {f.stem: f.read_text(encoding='utf-8') for f in (HERE / 'design').glob('*.md')}
for name in ('04-testing', '06-workflow'):
    DOC[name] = (HERE / (name + '.md')).read_text(encoding='utf-8')
ALLDOC = '\n'.join(DOC.values())
CTEXT = {i: json.dumps(c, ensure_ascii=False) for i, c in BY.items()}
KINDS = {'old': {'name', 'for'}, 'card': {'name', 'for'}, 'crate': {'for'}, 'std': {'for'}, 'program': {'for'}, 'format': {'for'}}
EMPTY = re.compile(r'照设计做|按规则实现|照规则写|实现相应|完成相关|见设计|照 `?what|略$|以此类推|待定')
BACK = re.compile(r'同上|（略）|待补|上一条(?!\s*(?:事件|消息|提交|记录|命令|日志|输入|行|`))|[上前]一个?用例')   # 后两样照 tools/check_elision.py 的 JSON_RULES
word = lambda n: re.findall(r'[A-Za-z_][A-Za-z0-9_]*', n)
read = lambda f: json.loads(Path(f).read_bytes())
_txt = {}

def old(f):
    if f not in _txt:
        p = (ROOT / f).resolve()
        if not p.is_relative_to(ROOT) or Path(f).is_absolute():
            raise SystemExit(f'施工单不允许越界读取 {f}')
        _txt[f] = p.read_text(encoding='utf-8', errors='replace') if p.is_file() else None
    return _txt[f]

def check(i, s):
    bad = []; c = BY.get(i)
    if not c: return [f'{i}：没有这张卡']
    e = lambda t: bad.append(f'{i}：{t}')
    m = BACK.search(json.dumps(s, ensure_ascii=False))
    if m: e(f'用“{m[0]}”指代别处，要写全')
    for k, t in dict(say=str, use=list, change=list, write=list, steps=list, red=str).items():
        if not isinstance(s.get(k), t): e(f'缺 {k}，或类型不对')
    extra = set()
    if i == 'P1-X44':
        extra.add('rename_pairs')
        paths = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'docs/tasks').glob('_p15-*.json'))
                 if 'tasks' in read(p)]
        if len(paths) != 75 or s.get('rename_pairs') != [[p, p.replace('/_p15-', '/p15-')] for p in paths]:
            e('rename_pairs 必须逐对匹配 75 个实际任务文件')
    for k in set(s) - extra - {'say', 'use', 'change', 'write', 'steps', 'red', 'job'}: e(f'不认识的字段 {k}')
    if bad: return bad
    lim = lambda what, t, n: e(f'{what} 太长（{len(t)} 字，上限 {n}）：{t[:30]}…') if len(t) > n else None
    lim('say', s['say'], 90); lim('red', s['red'], 200)
    if len(s['say']) < 8: e('say 太短')
    if re.search(r'\b[A-Z]-\d+', s['say']): e('say 是给人看的一句话，不写规则编号')
    names = [k['name'] for k in c['cases']]; free = {k['name'] for k in c['cases'] if k.get('expect') == 'pass'}; seen = []
    if not 1 <= len(s['steps']) <= 9: e(f'steps 有 {len(s["steps"])} 步，要 1 到 9')
    for n, x in enumerate(s['steps'], 1):
        if set(x) != {'do', 'green'}: e(f'第 {n} 步要正好有 do、green'); continue
        lim(f'第 {n} 步', x['do'], 260)
        if len(x['do']) < 12 or EMPTY.search(x['do']): e(f'第 {n} 步是空话：{x["do"][:40]}')
        if '`' not in x['do']: e(f'第 {n} 步没写动哪个文件或函数（用反引号）')
        if n == 1 and not x['green']: e('第 1 步要让至少一条用例变绿')
        for g in x['green']:
            if g not in names: e(f'第 {n} 步的 {g} 不是这张卡的用例')
            if g in seen: e(f'{g} 归了两步')
            seen.append(g)
    miss = [n for n in names if n not in seen and n not in free]
    for g in s.get('job', []):
        if g not in names: e(f'job 里的 {g} 不是这张卡的用例')
    if miss: e('没归到哪一步：' + '、'.join(miss))
    if s['steps'] and s['steps'][0].get('green') and s['steps'][0]['green'][0] not in s['red']: e(f'red 要点名第一条先红的 {s["steps"][0]["green"][0]}')
    owns, edits = set(c['owns']) | set(c.get('creates') or []), {f for f in c['edits'] if not re.fullmatch(r'crates/[^/]+/tests/\w+/main\.rs', f)}   # 各测试目录的 main.rs 只加 mod 行，由骨架一次写全（测试归目录.py 加的）
    tests = set(c['tests'])
    for x in s['write']:
        if set(x) != {'file', 'what'}: e('write 每条要正好有 file、what'); continue
        f = x['file']; lim('write ' + os.path.basename(f), x['what'], 150)
        if f not in owns and f not in c['tests'] and not (f.endswith('*') and any(o.startswith(f[:-1]) for o in owns)): e(f'write 的 {f} 不归这张卡新建')
    got = [x['file'] for x in s['write'] if 'file' in x]
    for f in owns - tests:
        if not any(f == g or (g.endswith('*') and f.startswith(g[:-1])) for g in got): e(f'要新建的 {f} 没写在 write 里')
    cf = set()
    for x in s['change']:
        if set(x) != {'file', 'at', 'to'}: e('change 每条要正好有 file、at、to'); continue
        f = x['file']; cf.add(f); lim('change ' + os.path.basename(f), x['to'], 170)
        if f not in edits and not (f.endswith('*') and any(o.startswith(f[:-1]) for o in edits)): e(f'change 的 {f} 不在这张卡的 edits 里'); continue
        t = old(f)
        if i == 'P1-X55' and f == 'tools/selftest.sh':
            import hashlib
            if x['at'] != 'discover' or t is None or hashlib.sha256(t.encode()).hexdigest() != 'e1804e370ec09b9667d115114661d31b5ef5fead457e55b6da4ad0cce6ba5426':
                e('X55 discover 必须定位本期实际执行 unittest 的原始脚本，另验真实发现和每组退出')
        if t is not None and not x['at'].startswith('+'):
            w = word(x['at'])
            if not w: e(f'change {f} 的 at 要写老代码里的名字，新加的用 + 开头')
            elif not re.search(r'(?<![A-Za-z0-9_])' + re.escape(w[-1]) + r'(?![A-Za-z0-9_])', t): e(f'{f} 里搜不到 {w[-1]}')
    for f in edits:
        if not any(f == g or (g.endswith('*') and f.startswith(g[:-1])) for g in cf): e(f'要改的 {f} 没写在 change 里')
    for x in s['use']:
        k = next((k for k in KINDS if k in x), None)
        late = x.get('wait') is False and k == 'card'; x = {a: b for a, b in x.items() if a != 'wait'} if late else x
        if not k or set(x) != KINDS[k] | {k}: e(f'use 的格式不对：{json.dumps(x, ensure_ascii=False)[:90]}'); continue
        lim('use ' + str(x[k])[:20], x['for'], 90)
        if k == 'old':
            t = old(x['old']); w = word(x['name'])
            # 文件名必须整串出现。Rust 的模块::符号仍按声明末词找。
            if re.fullmatch(r'[\w.-]+\.(?:py|sh|rs)', x['name']): w = [x['name']]
            if t is None: e(f'use：main 上没有 {x["old"]}')
            elif not w or not re.search(r'(?<![A-Za-z0-9_])' + re.escape(w[-1]) + r'(?![A-Za-z0-9_])', t): e(f'use：{x["old"]} 里搜不到 {x["name"]}')
        elif k == 'card':
            if x['card'] not in BY: e(f'use：没有 {x["card"]}'); continue
            if x['card'] not in BEFORE[i] and not late: e(f'use：{x["card"]} 不排在 {i} 前面，用不上')
            if x['card'] in BEFORE[i] and late: e(f'use：{x["card"]} 已经排在 {i} 前面，去掉 wait')
            w = word(x['name'])
            if w and not re.search(r'(?<![A-Za-z0-9_])' + re.escape(w[-1]) + r'(?![A-Za-z0-9_])', CTEXT[x['card']] + ALLDOC): e(f'use：设计和 {x["card"]} 里都搜不到 {x["name"]}')
        elif k == 'crate' and x['crate'].split('::')[0].replace('_', '-') not in LOCK and x['crate'].split('::')[0] not in LOCK: e(f'use：{x["crate"]} 不在锁文件，也不在约定第 3 节的单子里')
    return bad

def selftest():
    i = 'P15-L03'; g = read(HERE / 'how-samples.json')
    good = g[i]; assert check(i, good) == [], check(i, good)
    for k in g: assert check(k, g[k]) == [], check(k, g[k])
    def broke(f, want, k=i):
        s = copy.deepcopy(g[k]); f(s); b = check(k, s); assert any(want in x for x in b), (want, b)
    broke(lambda s: s['steps'][0]['green'].pop(), '没归到哪一步')
    broke(lambda s: s['steps'][1]['green'].append(s['steps'][0]['green'][0]), '归了两步')
    broke(lambda s: s['steps'][1]['green'].append('nope'), '不是这张卡的用例')
    broke(lambda s: s['write'].pop(), '没写在 write 里')
    broke(lambda s: s['write'].append({'file': 'crates/agent-runner/src/runner.rs', 'what': 'x'}), '不归这张卡新建')
    broke(lambda s: s['use'].append({'card': 'P15-X25', 'name': 'Tx', 'for': 'x'}), '用不上')
    broke(lambda s: next(u for u in s['use'] if u.get('card')).update(wait=False), '去掉 wait')
    broke(lambda s: s['use'].append({'crate': 'diesel', 'for': 'x'}), '不在锁文件')
    broke(lambda s: s['use'].append({'old': 'crates/agent-kernel/src/event.rs', 'name': 'Nope', 'for': 'x'}), '搜不到')
    broke(lambda s: s['use'].append({'old': 'tools/selftest.sh', 'name': 'test_checks.py', 'for': 'x'}), '搜不到')
    positive = copy.deepcopy(good)
    positive['use'].extend([{'old': 'tools/selftest.sh', 'name': 'discover', 'for': '发现测试'},
                            {'old': 'crates/agent-kernel/src/event.rs', 'name': 'event::Event', 'for': '事件'}])
    assert not check(i, positive), check(i, positive)
    broke(lambda s: s['steps'][0].update(do='照设计做，写 `chain`，把它做完'), '空话')
    broke(lambda s: s['steps'][0].update(do='同上，把 `chain` 也这样写一遍，再接进来'), '指代别处')
    broke(lambda s: s.update(red='就是红的'), 'red 要点名')
    broke(lambda s: s['change'][0].update(at='no_such_fn'), '搜不到', 'P15-B01')
    broke(lambda s: s['change'].pop(), '没写在 change 里', 'P15-B01')
    print('自测：14 条坏样本都抓住了，样板都过')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['自测']: selftest(); sys.exit()
    bad, seen = [], {}
    if not a and len(BY) != 606:
        bad.append(f'规划卡数量错误 {len(BY)}')
    if not a:
        for c in CARDS:
            i = c['id']
            if i in seen: bad.append(f'{i} 写了两份')
            if not isinstance(c.get('how'), dict):
                bad.append(f'{i} 缺施工单')
                continue
            seen[i] = 'how'
            bad += check(i, c['how'])
    for f in a:
        try: data = read(f)
        except (OSError, ValueError) as exc:
            bad.append(f'{f} 读不了：{exc}')
            continue
        for i, s in data.items():
            if i.startswith('_'): continue
            if i in seen: bad.append(f'{i} 写了两份')
            seen[i] = f
            bad += check(i, s)
    print(f'{len(seen)} 张施工单，{len(bad)} 个问题')
    for b in bad: print(b)
    sys.exit(1 if bad else 0)
