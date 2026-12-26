"""开工演练：全部任务卡照规矩派、写、合一遍，看会不会卡住、会不会把坏的合进去。只算次序，不编译、不联网：过了只说明规划自己对得上，不说明代码能跑。
用法：python3 -I 演练开工.py [规划文件夹]    全演一遍，有一处不对退出 1
     python3 -I 演练开工.py 自测           先证明每种错都抓得住：把老规矩、写错的登记放回去，它得报
进了仓库叫 docs/proposals/p15/rehearse.py，读 docs/tasks 里的卡和检查登记。改合并规矩以前，先拿它走一遍。
演的是这几件：编号；每张卡轮流合不进去；两张各自绿的 PR 先后合；几个写手同时干，前置没合先叠着写、一趟合三张，会话断、写错、机器坏、没额度、调度台死掉、换了一台、你说停、卡写错了要改、卡在中途改了、主干红了、阶段验收查出问题；候选包冻结以后又改了东西。
每条规矩另拿掉一次，看演练报不报得出：报不出，说明这条规矩没被演到。"""
import collections, copy, glob, heapq, importlib.util, itertools, json, os, random, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); IN_REPO = HERE.endswith('/docs/proposals/p15'); sys.dont_write_bytecode = True
ROOT = next((os.path.abspath(a) for a in sys.argv[1:] if os.path.isdir(a)), HERE[:-len('/docs/proposals/p15')] if IN_REPO else os.path.dirname(HERE))
def module(path):
    s = importlib.util.spec_from_file_location('cards', path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
T = module(f'{HERE}/check_cards.py' if IN_REPO else f'{ROOT}/工作底稿/查任务卡.py')
ID = re.compile(r'P15-[ABCDEFGKLMNPRSTVWX][0-9]{2}[a-z]?|P1-X(?:4[2-9]|5[0-8])'); VERSION = {'0': 0, '1': 1, '2A': 2, '2B': 2, '3': 3, '4': 4, '5': 5}; AT = {s: n for n, s in enumerate(T.STAGES)}
WROTE = {'held', 'ci', 'review', 'queue', 'trip'}                                       # 写完、复核过，只是还没合
OWNISH = lambda c: set(c.get('owns') or []) | set(c.get('edits') or []) | set(c.get('tests') or [])


REAL = {'P1-X42': 60, 'P1-X54': 330, 'P15-D45': 180}                                                                 # 故障演练真打两遍、再没人碰地跑到底，真要这么多分钟
SQL = re.compile(r'crates/agent-runner/src/db/v(\d+)\.sql')


def read():
    if IN_REPO:
        cards = [c for c in T.load(ROOT + '/docs/tasks')[0]]; reg = next(f for f in ('/docs/tasks/blocks.json', '/docs/proposals/p15/blocks.json') if os.path.exists(ROOT + f))
        zero = {x for c in cards for x in c['after'] if x.startswith('P1-')} | {f'P1-X{n}' for n in range(42, 59)}
        old = {t['id']: t for t in json.load(open(ROOT + '/docs/tasks/cross.json', encoding='utf-8'))['tasks'] if t['id'] in zero}
        cards += [dict(id=i, stage='0', size='M', title=t.get('title', ''), after=[x for x in t['after'] if x in old], owns=[], edits=[], tests=[], cases=t['cases'], kind='') for i, t in old.items()]
        outer = json.load(open(ROOT + reg, encoding='utf-8'))['outer']
    else: cards = T.load(ROOT + '/07_任务卡/phase15')[0]; outer = module(ROOT + '/工作底稿/外环清单.py').every({c['id']: c for c in cards})
    return cards, [o for o in outer if o.get('card') and o['by']]


class World:
    def __init__(s, cards, outer):
        s.C = {c['id']: c for c in cards}; s.D = {i: set(v) for i, v in T.deps(cards).items()}; s.O = {o['name']: o for o in outer}; s.outer = outer
        s.gate = {i for i, c in s.C.items() if c.get('kind') == 'gate'}; s.skel = {i for i in s.C if i.startswith('P15-G')}
        s.need = {o['name']: {o['card'], *o['by']} for o in outer}; s.of = collections.defaultdict(list)
        for o in outer:
            for i in s.need[o['name']]: s.of[i].append(o)
        s.judged = lambda o: o.get('level') != 'eval' and not set(o.get('on') or []) & {'nightly', 'hand'}
        s.tail = {}; nxt = collections.defaultdict(set)
        for i, v in s.D.items():
            for j in v: nxt[j].add(i)
        def go(i):
            if i not in s.tail: s.tail[i] = 0; s.tail[i] = dict(S=1, M=2, L=3)[s.C[i].get('size', 'M')] + max([go(n) for n in nxt[i]] or [0])
            return s.tail[i]
        s.nxt = nxt; sys.setrecursionlimit(9999); [go(i) for i in s.D]

    def waits_for_body(s, i, main):
        """正文没合的检查：`by` 里别的都合了，只剩手上这张，它又和检查同一批，就等正文。`late` 的名字和正文一起来，不用等。"""
        return next((o['card'] for o in s.of[i] if not o.get('late') and i in o['by'] and i != o['card'] and o['card'] not in main and s.judged(o) and set(o['by']) - main <= {i} and s.C[i]['stage'] == o['stage'] and i not in s.skel), None)

    def newly_due(s, i, base, main):
        """那遍绿是和 base 合着跑的，现在主干是 main：和 i 有关的，哪几条是这中间才到期的。"""
        return [o['name'] for o in s.of[i] if s.judged(o) and s.need[o['name']] <= main | {i} and not s.need[o['name']] <= base | {i}]

    def ran(s, i, base, main, queue=True):
        """合进去以前，和 i 有关、到期的检查里真的跑过的：排队的在“现在的主干加 i”上跑；不排队的只有 PR 那遍，拿的是 base。"""
        tree = (main if queue else base) | {i}
        return {o['name'] for o in s.of[i] if s.judged(o) and s.need[o['name']] <= tree}


def loops(D):
    """先后绕成圈的，印一圈出来。"""
    left = {i: set(v) & set(D) for i, v in D.items()}
    while True:
        free = [i for i, v in left.items() if not v]
        if not free: break
        for i in free: del left[i]
        for v in left.values(): v -= set(free)
    if not left: return []
    i = min(left); path = []
    while i not in path: path.append(i); i = min(left[i])
    return path[path.index(i):]


def settle(w, dead=()):
    """不管时间，能合的一直合下去；`dead` 里的永远合不进去。返回合进去的。"""
    main = set(); left = {i: len(v) for i, v in w.D.items()}; ready = [i for i, n in left.items() if not n]; held = set()
    while ready:
        i = ready.pop()
        if i in dead: continue
        if w.waits_for_body(i, main): held.add(i); continue
        main.add(i)
        for n in w.nxt[i]:
            left[n] -= 1
            if not left[n]: ready.append(n)
        if held: ready += held; held = set()
    return main


class Run:
    """整套执行方式照真的卡图跑一遍，时间按分钟。`off` 里拿掉哪条规矩，就照没有它的样子跑：
    队列：在拼好的树上重跑，绿了才合。前缀：一趟里前面的没合成，后面的回去重排。重算：合以前再看证据过没过期。代次：换人就换分支。先查：对外动作做以前先看做过没有。
    修先派：队里压得再多，修复卡照派。归谁：两份调度台只认后起的那份。说停：你改了 STOP，就不合、不起新的。同时生效：验收放行和挡住谁在同一个 PR 里。红停：主干红着只收修它的。"""
    RULES = ('队列', '前缀', '重算', '代次', '先查', '归谁', '说停', '修先派', '同时生效', '红停')
    def __init__(s, w, seed, writers=0, off=(), dead=(), train=3, ahead=6):
        s.w, s.rnd, s.off, s.dead, s.writers, s.train, s.ahead = w, random.Random(seed), set(off), set(dead), writers, train, ahead; s.used = s.new = 0
        s.D = {i: set(v) for i, v in w.D.items()}; s.C = dict(w.C); s.tail = dict(w.tail); s.main, s.order, s.bad, s.log = set(), [], [], collections.Counter()
        s.st = {i: 'wait' for i in s.D}; s.e = collections.Counter(); s.live = {}; s.tries = collections.Counter(); s.did = collections.Counter(); s.known = set(); s.depth = {}; s.under = {}; s.tree = {}
        s.ver = collections.Counter(); s.proof = {}; s.base = {}; s.ready = []; s.t = 0.0; s.ev = []; s.no = itertools.count(); s.busy = False; s.red = None; s.broken = {}; s.verdict = {}; s.asked = {}; s.fixes = 0; s.dry = [(s.rnd.uniform(500, 9000), s.rnd.uniform(200, 700)) for _ in range(3)]
        s.halt = 0.0; s.two = -1.0
        for _ in range(3): s.put(s.rnd.uniform(300, 11000), 'stop'); s.put(s.rnd.uniform(300, 11000), 'other')
    def put(s, dt, kind, *a): heapq.heappush(s.ev, (s.t + dt, next(s.no), kind, a))
    def oops(s, text): s.bad.append(text)
    def cap(s): return s.writers or (3 if s.new < 10 else 6 if s.new < 30 else 8)        # 写手照表加（《06》9.4）
    def halted(s): return s.t < s.halt
    def act(s, kind, key):
        """对外的一个动作。调度台可能死在“做了、没记下”那一刻，起来以后先查做过没有；拿掉“先查”，就再做一遍。换了一台机器，旧的那份还醒着：不看归谁，两份一起做。"""
        if s.halted(): s.oops(f'你说了停，还在{kind}：{key}')
        if (kind, key) in s.known: return
        s.did[(kind, key)] += 1
        if s.rnd.random() < .03: s.log['调度台断开'] += 1; s.did[(kind, key)] += '先查' in s.off
        if s.t < s.two: s.did[(kind, key)] += '归谁' in s.off
        s.known.add((kind, key))
        if s.did[(kind, key)] > 1: s.oops(f'{kind}做了 {s.did[(kind, key)]} 遍：{key}')
    def write(s, i, share=1.0, fix=False):
        """起一个会话。fix：红了、有意见，原写手接着改。"""
        if s.used >= s.cap(): return False
        s.used += 1
        if not fix or '代次' not in s.off and s.live.get(i) == 'gone': s.e[i] += 1
        k = (i, s.e[i])
        if not fix: s.act('建分支', k); s.under[i] = {j for j in s.D[i] - s.main if j not in s.w.gate}; s.depth[i] = 1 + max((s.depth.get(j, 0) for j in s.under[i]), default=-1)
        s.live[i] = k; s.st[i] = 'write'; long = 40 * dict(S=1, M=2, L=3)[s.C[i].get('size', 'M')] * s.rnd.uniform(.6, 1.6) * share + REAL.get(i, 0) * (share == 1)
        if s.rnd.random() < .06: s.log['会话断了'] += 1; s.put(45, 'silent', i, s.e[i], share)
        else: s.put(long, 'written', i, s.e[i])
        return True
    def fail(s, i, why):
        """写手的错：同一档第二次先诊断再升档；最高一档也没过就停住。每一档两次，一共六次。诊断出来是卡写错了，当场派改卡的，改完换一代重来。"""
        s.tries[i] += 1; s.log[why] += 1
        if s.tries[i] == 2 and i not in s.dead and s.rnd.random() < .2: s.st[i] = 'replan'; s.log['卡写错了，改卡'] += 1; s.put(s.rnd.uniform(60, 150), 'replan', i); return
        if s.tries[i] >= 6: s.st[i] = 'blocked'; s.log['停住'] += 1; return
        s.ver[i] += 1; s.st[i] = 'fix'
    def sure(s, i): return i not in s.dead and s.tries[i] >= 4                       # 不该停住的卡，后面几次一定过
    def bug(s, i, p): return i in s.dead or not s.sure(i) and s.rnd.random() < p
    def may(s, i):
        """能不能先写着：没合的前置都写完、复核过，往下数不超过六层。只差上一版的门，也先写着。"""
        miss = [j for j in s.D[i] if j not in s.main and j not in s.w.gate]
        if any(s.st[j] not in WROTE for j in miss): return False
        if miss: return max(s.depth.get(j, 0) for j in miss) < s.ahead
        return not (i in s.w.C and s.w.waits_for_body(i, s.main))
    def opened(s, i):                                                                 # 开 PR、排队的条件：前置齐、正文在、上一版的门和验收过了
        if s.D[i] - s.main or i in s.w.C and s.w.waits_for_body(i, s.main): return False
        return i != 'P15-G01' or s.accepted('0')
    def accepted(s, card):
        """批 0 挡 G01。批 5 的两个门号各自触发、各自等结论。"""
        stage = '0' if card == '0' else s.C[card]['stage']
        gate = {'P15-X24': 'A', 'P15-X25': 'B'}.get(card, stage)
        if gate in s.verdict: return True
        if gate in s.asked or s.halted(): return False
        required = s.D[card] if gate == 'A' else {
            j for j, c in s.C.items() if c['stage'] == stage and j not in s.w.gate and not c.get('optional')}
        if required <= s.main:
            cand = len(s.main)
            s.asked[gate] = cand
            s.act('叫 Claude 验收', (gate, cand))
            s.put(180, 'accept', stage, gate)
        return False
    def accept(s, stage, gate):
        x = s.rnd.random(); del s.asked[gate]; merged = [j for j in s.order if s.C[j]['stage'] == stage and j not in s.w.gate and j not in s.w.skel and not j.startswith('FX')]
        if x < .15 and s.fixes < 40: s.add(stage, set()); s.log['验收：先修'] += 1; return      # 先修：卡算在这一批里，修完再叫一次
        if x < .5 and merged:                                                         # 挡一部分：直接等着那张、或者要改同一个文件的，先停
            j = s.rnd.choice(merged); mine = OWNISH(s.C[j]); later = {i for i in s.D if i not in s.main and i not in s.w.gate and (j in s.w.C.get(i, {}).get('after', []) or mine & OWNISH(s.C[i]))}
            nxt = next((k for k in T.STAGES if AT[k] == AT[stage] + 1), stage); f = s.add(nxt, set(), kind='fix'); s.broken[j] = (f, later); s.log['验收：挡一部分'] += 1
            if '同时生效' in s.off: s.put(600, 'late_block', f, later)
            else: s.block(f, later)
        s.verdict[gate] = True
    def block(s, f, later):
        for i in later:
            if i in s.D and i not in s.main and i != f: s.D[i] = s.D[i] | {f}
    def add(s, stage, after, kind='fix'):
        """验收、主干红了，多出来的修复卡：只等自己写的前置，不等骨架；算在哪一批，那一批的门就等它。"""
        s.fixes += 1; f = f'FX{s.fixes:02d}'; s.C[f] = dict(id=f, stage=stage, size='S', after=[], owns=[], edits=[], tests=[], kind=kind); s.D[f] = set(after); s.st[f] = 'wait'; s.tail[f] = 999
        for g in s.w.gate:
            if s.C[g]['stage'] == stage and g not in s.main: s.D[g] = s.D[g] | {f}
        return f
    def fill(s):
        """先收口，再开新的：要修的先修；排着队的过了 8 个，不派新卡。"""
        if s.used >= s.cap() or s.halted() and '说停' not in s.off: return
        for i in sorted((i for i, x in s.st.items() if x == 'fix'), key=lambda i: (i != s.red, -s.tail[i], i)):
            if not s.write(i, .3, True): return
        many = len(s.ready) > 8                                                       # 修复卡不受这条管：主干红着、队里又压了一堆，它也不派，就谁都动不了
        for i in sorted((i for i, x in s.st.items() if x == 'wait' and (not many or s.C[i]['kind' if 'kind' in s.C[i] else 'id'] in ('fix', 'main') and '修先派' not in s.off) and s.may(i)), key=lambda i: (i != s.red, -s.tail[i], i)):
            if not s.write(i): return
    def ci(s, i):
        """前置全合了：搬到最新主干，开 PR。叠着写的，搬过去证据和 CI 一起重来。"""
        s.st[i] = 'ci'; s.act('开 PR', i)
        if s.under.get(i) and i not in s.base: s.ver[i] += 1
        s.base[i] = set(s.main); s.put(22, 'ci', i, s.ver[i])
    def trip(s):
        """合并队列：同时一趟，一趟最多三张，一张叠一张，每一棵都跑全套。"""
        if s.busy or s.halted() and '说停' not in s.off: return
        pick = []
        for i in sorted(s.ready, key=lambda i: (i != s.red, -s.tail[i], i)):
            if s.red and i != s.red and '红停' not in s.off: continue
            if not s.opened(i) or i in s.w.gate and not s.accepted(i): continue
            pick.append(i)
            if len(pick) == s.train: break
        if not pick: return
        s.busy = True; on = set(s.main)
        for i in pick: on.add(i); s.tree[i] = frozenset(on); s.st[i] = 'trip'
        s.put(16, 'trip', tuple(pick), tuple(s.ver[i] for i in pick))
    def land(s, i, v):
        """一趟跑完，轮到这一张：条件现在还成立、它那棵树是绿的，才合。合了答真。"""
        s.ready.remove(i); s.st[i] = 'queue'
        if not s.opened(i) or s.red and i != s.red and '红停' not in s.off: s.ready.append(i); s.log['跑着的时候不够格了'] += 1; return False
        if s.rnd.random() < .02 and s.tries[('p', i)] < 2: s.tries[('p', i)] += 1; s.ver[i] += 1; s.log['卡在中途改了，证据过期'] += 1
        if s.proof.get(i) != s.ver[i] and '重算' not in s.off: s.st[i] = 'proof'; s.put(8, 'proof', i, s.ver[i]); return False
        if s.bug(i, .04) and '队列' not in s.off: s.fail(i, '队列里红'); return False
        if s.rnd.random() < .02 and s.tries[('m', i)] < 2: s.tries[('m', i)] += 1; s.ver[i] += 1; s.log['和主干真冲突'] += 1; s.st[i] = 'fix'; return False
        s.merge(i); return True
    def merge(s, i):
        w = s.w
        if i in s.main: return s.oops(f'{i} 合了两次')
        if s.halted(): s.oops(f'你说了停，{i} 还是合进去了')
        if s.D[i] - s.main: s.oops(f'{i} 的前置没合就进了主干：{sorted(s.D[i] - s.main)[0]}')
        if s.red and i != s.red: s.oops(f'主干红着，{i} 还是合进去了')
        if s.proof.get(i) != s.ver[i]: s.oops(f'{i} 的证据过期了还是合进去了')
        if '队列' not in s.off and s.tree.get(i) != frozenset(s.main | {i}): s.oops(f'{i} 合进去的那棵树没测过')
        if i in w.C:
            for n in w.newly_due(i, s.base.get(i, set()), s.main):
                if n not in w.ran(i, s.base.get(i, set()), s.main, '队列' not in s.off): s.oops(f'{i} 合的时候 {n} 刚到期，没有一遍跑过')
        for j, (f, later) in s.broken.items():
            if i in later and f not in s.main: s.oops(f'{j} 还没修好，{i} 就站在它上面合了')
        if i in w.gate: [s.oops(f'{i} 过门时主干上已经有下一版的 {x}') for x in s.main if VERSION[s.C[x]['stage']] > VERSION[s.C[i]['stage']] and not x.startswith('FX')]
        s.main.add(i); s.order.append(i); s.st[i] = 'done'; s.new += s.C[i]['stage'] != '0'; s.act('合并', i)
        if i == s.red: s.red = None
        elif s.rnd.random() < .01 and not s.red: s.log['主干红了'] += 1; s.red = s.add(s.C[i]['stage'] if not any(g in s.main for g in w.gate if s.C[g]['stage'] == s.C[i]['stage']) else next((k for k in T.STAGES if not any(g in s.main for g in w.gate if s.C[g]['stage'] == k)), '5'), set(), 'main'); s.tail[s.red] = 9999
    def step(s, kind, a):
        rnd = s.rnd
        if s.halted() and kind in ('proof', 'ci', 'review', 'trip', 'accept', 'late_block', 'replan') and '说停' not in s.off: s.put(s.halt - s.t + .1, kind, *a); return       # 停着：在跑的让它跑完，结果先放着
        if kind == 'written':
            i, e = a
            if e != s.e[i] or s.st[i] != 'write': s.log['旧会话的话没听'] += 1; return
            s.used -= 1; s.st[i] = 'proof'; s.live[i] = 'idle'; s.put(8, 'proof', i, s.ver[i])
        elif kind == 'silent':
            i, e, share = a; s.used -= 1; s.st[i] = 'fix'; s.live[i] = 'gone'
            if '代次' in s.off: s.oops(f'{i} 换了人还用原来的分支：两个会话写同一条 wip/{i}/e{e}') if rnd.random() < .5 else None
            else: s.put(rnd.uniform(5, 90), 'written', i, e)                          # 旧的那个后来又醒了，推了它自己那一代的分支
        elif kind == 'proof':
            i, v = a
            if v != s.ver[i] or s.st[i] != 'proof': return
            if s.bug(i, .15): return s.fail(i, '证据那一步没过')
            if rnd.random() < .05: s.log['复核的补丁不行，重做'] += 1; s.put(8, 'proof', i, v); return
            s.proof[i] = s.ver[i]; s.st[i] = 'held'
        elif kind == 'ci':
            i, v = a
            if rnd.random() < .03: s.log['机器坏了，只重跑那个作业'] += 1; s.put(10, 'ci', i, v); return
            if s.proof.get(i) != v:                                                   # 叠着写的，刚搬过来
                if rnd.random() < min(.5, .15 * len(s.under.get(i, ()))) and not s.tries[('b', i)]: s.tries[('b', i)] += 1; s.log['搬过去第一次红，不记失败'] += 1; s.put(25, 'ci', i, v); return
                if '重算' not in s.off: s.proof[i] = v
            if s.bug(i, .15): return s.fail(i, 'CI 红')
            s.st[i] = 'review'; s.act('请审', (i, s.ver[i])); s.put(rnd.uniform(5, 20), 'review', i, v)
        elif kind == 'review':
            i, v = a; dry = next((b + n - s.t for b, n in s.dry if b <= s.t < b + n), 0)
            if dry: s.log['没额度，等着'] += 1; s.put(dry, 'review', i, v); return
            if rnd.random() < .35 and s.tries[('r', i)] < 3: s.tries[('r', i)] += 1; s.log['意见改了再审'] += 1; s.ver[i] += 1; s.proof[i] = s.ver[i]; s.put(25, 'ci', i, s.ver[i]); return
            s.st[i] = 'queue'; s.ready.append(i)
        elif kind == 'trip':
            line, vers = a; s.busy = False
            if rnd.random() < .03: s.log['队列里机器坏了'] += 1; [s.st.update({i: 'queue'}) for i in line]; return
            for n, i in enumerate(line):
                if s.land(i, vers[n]) or '前缀' in s.off: continue
                for j in line[n + 1:]: s.st[j] = 'queue'
                s.log['前面的没合成，回去重排'] += len(line) - n - 1; break
        elif kind == 'replan': i = a[0]; s.tries[i] = 0; s.ver[i] += 1; s.st[i] = 'wait'; s.base.pop(i, None)       # 改卡的 PR 合了：换一代，从头写
        elif kind == 'stop':
            if not s.halted() and len(s.main) < len(s.C): s.halt = s.t + rnd.uniform(30, 300); s.log['你说了停'] += 1; s.put(s.halt - s.t + .2, 'resume')
        elif kind == 'other': s.two = s.t + 30; s.log['换了一台调度台'] += 1
        elif kind == 'accept': s.accept(*a)
        elif kind == 'late_block': s.block(*a)
    def go(s, limit=400000):
        s.fill()
        while s.ev and limit:
            limit -= 1; s.t, _, kind, a = heapq.heappop(s.ev); s.step(kind, a)
            if s.halted() and '说停' not in s.off: continue
            for i in [i for i, x in s.st.items() if x == 'held']:
                if s.opened(i) and (i not in s.w.gate or s.accepted(i)): s.ci(i)
            s.trip(); s.fill()
        s.stuck = {i for i, x in s.st.items() if x not in ('done', 'blocked')}; s.blocked = {i for i, x in s.st.items() if x == 'blocked'}; s.hours = s.t / 60
        alive = collections.Counter(k[1] for k in s.did if k[0] == '建分支'); s.bad += [f'同一代的分支建了 {n} 次：{k}' for k, n in alive.items() if n > 1]
        return s


def pairs(w):
    """每条在 PR 上判的检查：谁都可能排最后的，两两拿出来，两种先后各合一遍；两张各自跑的时候对方都还没合。"""
    up = {}
    def far(i):
        if i not in up: up[i] = set().union(*[{j} | far(j) for j in w.D[i]])
        return up[i]
    out = []
    for o in w.outer:
        if not w.judged(o): continue
        need = w.need[o['name']]; last = [i for i in need if not any(i in far(j) for j in need if j != i)]
        for a, b in itertools.permutations(sorted(last), 2): out.append((o['name'], a, b, frozenset(x for i in need for x in far(i) | {i}) - {a, b}))
    return out


def candidate(rule='新', depth=9):
    """候选包：把每一种先后都走一遍（改进包的文件、只改文档、冻结、跑满 72 和 168 小时、过门、发布、作废重来），找发出去的不是跑过的那份。返回最短的一条坏路。"""
    start = dict(pack=0, batch=False, cand=None, tag=None, hours=0, A=None, B=None, faults=None, out=None); seen, line = set(), collections.deque([(start, ())]); new = rule == '新'
    def step(s):
        yield '这一批的卡合齐', dict(s, batch=True) if not s['batch'] else None
        yield '改了进包的文件', dict(s, pack=s['pack'] + 1) if s['pack'] < 2 else None
        ok = (s['batch'] and s['faults'] == s['pack'] and s['cand'] is None) if new else True
        yield '故障清单整套跑一遍', dict(s, faults=s['pack'])
        yield '编候选包', dict(s, cand=s['pack'], hours=0, A=None if new else s['A'], B=None if new else s['B']) if ok else None
        for h in (72, 168):
            yield f'跑满 {h} 小时', dict(s, hours=max(s['hours'], h)) if s['cand'] is not None else None
        for g, h in (('A', 72), ('B', 168)):
            good = s['cand'] is not None and s['hours'] >= h and s['cand'] == s['pack'] and (g == 'A' or s['A'] == s['cand'])
            yield f'{g} 门写报告', dict(s, **{g: s['cand'] if good else 'fail'})             # 没过也有一份文件
        real = lambda g: s[g] == s['cand'] and s['cand'] is not None if new else s[g] is not None
        yield '标预发布', dict(s, out='pre', tag=s['cand'] if s['tag'] is None else s['tag']) if s['cand'] is not None and s['out'] is None and real('A') else None
        yield '转正式', dict(s, out='final') if s['out'] == 'pre' and real('B') and (not new or real('A') and s['tag'] == s['cand']) else None
        if new: yield '作废：发布和标签一起删', dict(s, cand=None, tag=None, hours=0, A=None, B=None, faults=None, out=None) if s['cand'] not in (None, s['pack']) and s['out'] != 'final' else None
    while line:
        s, path = line.popleft(); key = tuple(sorted((k, str(v)) for k, v in s.items()))
        if key in seen or len(path) > depth: continue
        seen.add(key)
        for what, n in step(s):
            if n is None: continue
            p = path + (what,)
            if n['out'] in ('pre', 'final') and s['out'] != n['out']:
                bad = [x for x, wrong in (('这一批没合齐就发了', not n['batch']), ('报告是没过的', n['A'] in (None, 'fail') or n['out'] == 'final' and n['B'] in (None, 'fail')), ('没跑满小时', n['hours'] < (72 if n['out'] == 'pre' else 168)),
                                           ('标签挂在另一份上', n['tag'] != n['cand']), ('报告说的是另一份包', n['A'] != n['cand'] or n['out'] == 'final' and n['B'] != n['cand'])) if wrong]
                if bad: return len(seen), p, bad
            line.append((n, p))
    return len(seen), None, []


def look(cards, outer, seeds=4, log=print, rule='新', off=()):
    """全演一遍，返回问题。"""
    bad = []; w = World(cards, outer); C = w.C
    ids = [c['id'] for c in cards]; bad += [f'编号不认得：{i}' for i in ids if not ID.fullmatch(i)] + [f'编号重复：{i}' for i, n in collections.Counter(ids).items() if n > 1]
    bad += [f'{c["id"]} 等的 {x} 不存在' for c in cards for x in c['after'] if x not in C]
    log(f'编号：{len(ids)} 张卡、{len(outer)} 条外环检查，{len(bad)} 个不认得、重复或者指错')
    for o in outer:                                                   # 登记
        n, by = o['name'], [x for x in o['by'] if x in C]; early = lambda x: AT[C[x]['stage']] < AT[o['stage']]
        bad += [f'{n} 的 by 里 {x} 不存在' for x in o['by'] if x not in C] + [f'{n} 等着可做可不做的 {x}' for x in by if C[x].get('optional')] + [f'{n}（批 {o["stage"]}）等着后面批次的 {x}' for x in by if AT[C[x]['stage']] > AT[o['stage']]]
        if by and w.judged(o) and all(early(x) for x in by): bad.append(f'{n}：by 全是早批的卡，登记那一刻就到期，没有卡来翻绿它')
    maker, far = {}, {}                                               # 库的迁移文件：一张骨架一个号，合进主干就谁都不许再改
    for c in cards:
        for f in (c.get('creates') or []) + c['owns']:
            m = SQL.fullmatch(f)
            if m: bad += [f'{f} 有两张卡建：{maker[int(m[1])]}、{c["id"]}'] if maker.get(int(m[1]), c['id']) != c['id'] else []; maker[int(m[1])] = c['id']
    bad += [f'{c["id"]} 要改 {f}：号没变、里面变了，用过前一份的库不会再升级' for c in cards for f in c['edits'] if SQL.fullmatch(f)]
    if maker and sorted(maker) != list(range(1, len(maker) + 1)): bad.append(f'迁移文件的号不连着：{sorted(maker)}')
    ring = loops(w.D)
    if ring: return bad + [f'先后绕成圈：{" → ".join(ring)}']
    def up(i):
        if i not in far: far[i] = set().union(*[{j} | up(j) for j in w.D[i]])
        return far[i]
    bad += [f'v{k}.sql 的 {maker[k]} 不等 v{k - 1}.sql 的 {maker[k - 1]}' for k in maker if k - 1 in maker and maker[k - 1] not in up(maker[k])]
    for g in sorted(w.gate, key=lambda i: AT[C[i]['stage']]):         # 每道门过的时候，库里正好是这一版以前的那几号
        last = max((k for k in maker if VERSION[C[maker[k]]['stage']] <= VERSION[C[g]['stage']]), default=0); have = {k for k in maker if maker[k] in up(g)}
        if maker and C[g]['stage'] != '2A' and have != set(range(1, last + 1)): bad.append(f'{g} 过门时库里是 v{sorted(have)}，该是 1 到 {last}')
    if maker: log('迁移文件：' + '、'.join(f'v{k}.sql 归 {maker[k]}（批 {C[maker[k]]["stage"]}）' for k in sorted(maker)))
    whole = settle(w); bad += [f'谁都没出事，{i} 也合不进去' for i in sorted(set(C) - whole)]
    # 每张卡轮流合不进去：不相干的照样做完
    cost, left = {}, {}
    for i in C:
        got = settle(w, {i}); down, st = {i}, [i]
        while st:
            x = st.pop(); more = w.nxt[x] | {b for o in w.of[x] if o['card'] == x for b in o['by'] if C[b]['stage'] == o['stage']}      # 等它写检查正文的，也是等着它
            for n in more - down: down.add(n); st.append(n)
        cost[i] = len(whole) - len(got); extra = whole - got - down
        if extra: bad.append(f'{i} 合不进去，连不相干的 {"、".join(sorted(extra)[:5])} 也停了')
        mates = {x for x in C if VERSION[C[x]['stage']] == VERSION[C[i]['stage']]}; left[i] = len(mates & got) / len(mates)
    top = sorted(cost, key=lambda i: -cost[i]); plain = sorted(left[i] for i in C if i not in w.skel and i not in w.gate and not i.startswith('P1-'))
    log(f'轮流失败：{len(cost)} 种，每种都只停下等着它的卡；停得最多的：' + '、'.join(f'{i} 停 {cost[i]}' for i in top[:3]) + f'；普通的卡失败一张，同一版里照样做得完的，中间值 {plain[len(plain) // 2]:.0%}，最少 {plain[0]:.0%}' if plain else '')
    trial = [i for i, c in C.items() if c.get('runs')]
    if trial: log('试验两种做法都不过，各停几张：' + '、'.join(f'{i} {cost[i]}' for i in sorted(trial)))
    # 两张各自绿的，先后合
    ps = pairs(w); slip = [(n, a, b) for n, a, b, rest in ps if n in w.newly_due(b, set(rest), set(rest) | {a}) and n not in w.ran(b, set(rest), set(rest) | {a}, '队列' not in off)]
    bad += [f'{n}：{a}、{b} 各自是绿的，先合 {a} 再合 {b}，没人再跑就进了主干' for n, a, b in slip[:20]]; log(f'并发合并：{len({p[0] for p in ps})} 条检查有几张都可能排最后，{len(ps)} 种先后，漏过 {len(slip)} 种')
    # 整套执行方式：断、错、坏、没额度、改卡、主干红、验收，都随机来
    for writers in (0, 3):
        runs = [Run(w, s, writers, off).go() for s in range(1, seeds + 1)]; seen = [x for r in runs for x in r.bad]; name = f'{writers} 个写手' if writers else '写手照表加到 8 个'; bad += [f'{name}：{x}' for x in dict.fromkeys(seen)][:10]
        for r in runs:
            if r.stuck or r.blocked: bad.append(f'{name}，卡住 {len(r.stuck | r.blocked)} 张：{"、".join(sorted(r.stuck | r.blocked)[:6])}'); break
        why = sum((r.log for r in runs), collections.Counter()); log(f'{name}，{seeds} 种走法：全部做完 {sum(not r.stuck and not r.blocked for r in runs)}/{seeds}，约 {sum(r.hours for r in runs) / seeds:.0f} 小时；路上平均遇到 ' + '、'.join(f'{k} {v / seeds:.0f}' for k, v in why.most_common()) + f'；做重了、合错了 {len(seen)} 次')
    rnd = random.Random(7); picks = rnd.sample(sorted(i for i in C if i not in w.skel and i not in w.gate and C[i]['stage'] in ('1', '2A', '2B', '3', '4')), 3) if len(C) > 50 else []
    for s, i in enumerate(picks, 1):                                  # 一张卡怎么都做不出来：只停它和等着它的
        r = Run(w, s, 0, off, {i}).go(); down, st = {i}, [i]
        while st:
            x = st.pop(); more = {n for n in r.D if x in r.D[n]} | {b for o in w.of.get(x, []) if o['card'] == x for b in o['by'] if C[b]['stage'] == o['stage']}
            for n in more - down: down.add(n); st.append(n)
        extra = (r.stuck | r.blocked) - down; bad += [f'{i} 做不出来，连不相干的 {"、".join(sorted(extra)[:5])} 也停了'] if extra else []; bad += [f'{i} 做不出来时：{x}' for x in dict.fromkeys(r.bad)][:5]
    if picks: log(f'随便挑 {len(picks)} 张怎么都做不出来（{"、".join(picks)}）：都只停下等着它的，别的照样做完')
    # 冻结
    for c in cards:
        if c.get('freezes'):
            late = sorted(x['id'] for x in cards if x['stage'] == c['stage'] and x['id'] != c['id'] and x.get('kind') != 'gate' and not x.get('optional') and x['id'] in settle(w, {c['id']}) and c['id'] in settle(w, {x['id']}))
            bad += [f'{c["id"]} 不等 {x} 就编候选包' for x in late]
    n, path, why = candidate(rule); log(f'候选包：{n} 种状态，' + ('没有一条路能发出没跑过的包' if not path else '有坏路')); bad += [f'候选包：{" → ".join(path)}：{"、".join(why)}'] if path else []
    return bad


def selftest():
    quiet = lambda *a: None; n = 0
    def mk(i, stage='1', after=(), **k): return dict(id=i, stage=stage, after=list(after), size='M', owns=[], edits=[], tests=[], cases=[], **k)
    zero = [mk('P1-X48', '0')]; g1 = mk('P15-G01', '1', ['P1-X48']); a, b, c = mk('P15-R08'), mk('P15-L13'), mk('P15-X33', kind='outer', by=['P15-R08', 'P15-L13'])
    good = [*zero, g1, a, b, c, mk('P15-B38'), mk('P15-X06', kind='gate'), mk('P15-G05', '2A'), mk('P15-T01', '2A'), mk('P15-X09', '2A', kind='gate')]
    reg = [dict(name='file_reaches_the_next_task', stage='1', card='P15-X33', by=['P15-R08', 'P15-L13'], level='joint')]
    assert look(copy.deepcopy(good), copy.deepcopy(reg), 4, quiet) == [], look(copy.deepcopy(good), copy.deepcopy(reg), 4, quiet)
    def hit(word, change, rule='新', off=(), seeds=4):
        nonlocal n
        g, r = copy.deepcopy(good), copy.deepcopy(reg); out = change({x['id']: x for x in g}, r, g); got = look(g, r, seeds, quiet, rule, off); n += 1; assert any(word in x for x in got), (word, got)
    hit('编号不认得', lambda C, r, g: g.append(mk('P15-Q01')))                                  # K 组就是这样漏掉的：字母表里少一个
    hit('不存在', lambda C, r, g: C['P15-B38']['after'].append('P15-B99'))
    hit('绕成圈', lambda C, r, g: C['P15-R08']['after'].append('P15-B38') or C['P15-B38']['after'].append('P15-R08'))
    for off, word in (('队列', '没人再跑就进了主干'), ('队列', '刚到期，没有一遍跑过')): hit(word, lambda C, r, g: None, off=(off,), seeds=30)   # 两张各自绿的，后合的那张拿着旧的绿进去
    hit('登记那一刻就到期', lambda C, r, g: r.append(dict(name='due_at_birth', stage='2A', card='P15-T01', by=['P15-R08'], level='joint')))
    hit('可做可不做的', lambda C, r, g: C['P15-B38'].update(optional=True) or r[0]['by'].append('P15-B38'))
    hit('后面批次的', lambda C, r, g: r[0]['by'].append('P15-T01'))
    v = 'crates/agent-runner/src/db/v%d.sql'
    hit('号没变、里面变了', lambda C, r, g: C['P15-G01']['owns'].append(v % 1) or C['P15-G05']['edits'].append(v % 1))   # 两张骨架改同一个号：先用过前一份的库，缺的表永远补不上
    hit('不等 v1.sql', lambda C, r, g: C['P15-R08']['owns'].append(v % 1) or C['P15-B38']['owns'].append(v % 2)); hit('不连着', lambda C, r, g: C['P15-G05']['owns'].append(v % 2))
    hit('不等 P15-B38 就编候选包', lambda C, r, g: C['P15-R08'].update(freezes=True))
    keep = T.deps
    try:                                                                                       # 老规矩：下一版的骨架只等前一批的骨架
        T.deps = lambda cs: {i: sorted(set(v) - {'P15-X06'} | {'P15-G01'}) if i == 'P15-G05' else v for i, v in keep(cs).items()}
        hit('过门时主干上已经有下一版的', lambda C, r, g: None)
    finally: T.deps = keep
    big, reg2 = copy.deepcopy(good), copy.deepcopy(reg)                                       # 别的几条规矩各拿掉一条：放一张大点的图，多跑几种走法，总得报出来
    big += [mk(f'P15-S{k:02d}', '1', [f'P15-S{k - 1:02d}'] if k % 3 else []) for k in range(10, 40)] + [mk(f'P15-T{k:02d}', '2A', [f'P15-S{k:02d}']) for k in range(10, 40)]; w2 = World(big, reg2)
    for off, word in (('重算', '证据过期了'), ('前缀', '那棵树没测过'), ('代次', '还用原来的分支'), ('先查', '做了 2 遍'), ('归谁', '做了 2 遍'), ('说停', '你说了停'), ('同时生效', '还没修好'), ('红停', '主干红着')):
        got = [x for s in range(1, 41) for x in Run(w2, s, 6, (off,)).go().bad]; assert any(word in x for x in got), (off, word, got[:3]); n += 1
    runs = [Run(w2, s, 6).go() for s in range(1, 41)]; clean = [x for z in runs for x in z.bad + sorted(z.stuck | z.blocked)]; assert clean == [], clean[:3]
    wide = [*zero, g1] + [mk(f'P15-S{k:02d}', '1', ['P15-G01']) for k in range(10, 70)]; w3 = World(wide, [])        # 一大片都能同时写：主干一红，队里很快压过 8 个
    assert any(Run(w3, s, 12, ('修先派',)).go().stuck for s in range(1, 41)), '队里压满、主干红着，修复卡不派：该锁死'; n += 1
    assert not any(Run(w3, s, 12).go().stuck for s in range(1, 41))
    dual = [*zero, mk('P15-X24', '5', ['P1-X48'], kind='gate'), mk('P15-X25', '5', ['P15-X24'], kind='gate')]
    pair = Run(World(dual, []), 1, 3).go()
    assert set(pair.verdict) == {'A', 'B'} and not pair.stuck and not pair.bad, pair.verdict
    s, path, why = candidate('老'); assert path and why, '老规矩：报告在就算过，该找得到坏路'; n += 1
    print(f'自测通过：好样本 0 个问题，{n} 个坏样本全抓到；老规矩发错包的最短一条路：{" → ".join(path)}（{"、".join(why)}）')



# R15.6 仅演练独立受信端已核实的数据。没有签收、换门、扩容或派发权。
def speed_capacity(local_slots, model_limit, merged1, *, batch0=False, writers=0, reviews=0,
                   reserved=0, uncertain=0, other_calls=0, queue=0, ceiling=3):
    """各占位集合已去重。两种角色分别试算，分配一次后须重算，不能相加。"""
    vals = (local_slots, model_limit, merged1, writers, reviews, reserved, uncertain,
            other_calls, queue, ceiling)
    if type(batch0) is not bool or any(type(x) is not int or x < 0 for x in vals):
        raise ValueError('未知或非法余量，暂停派发')
    seats = min(4, local_slots) if batch0 else local_slots
    local = min(seats, max(0, model_limit * 4 // 5 - other_calls))
    held = reserved + uncertain
    free = max(0, local - held - writers - reviews)
    stage = 3 if batch0 or merged1 < 10 else 6 if merged1 < 30 else 8
    limit = 0 if queue > 8 else min(stage, ceiling)
    return dict(local=local, free=free,
                writers=max(0, min(free - int(not reviews), limit - writers - held)),
                reviews=max(0, min(free, 3 - reviews - held)))


def warm_guest(expected, receipt, *, release=False):
    """保持同一份隔离租约。预热只到干净镜像，归还另核受信的终止及清场回执。"""
    fields = {'host', 'slot', 'lease', 'guest', 'image', 'toolchain', 'cache', 'main'}
    if (type(expected) is not dict or type(receipt) is not dict or type(release) is not bool
            or set(expected) != fields | {'generation'}
            or any(type(expected[k]) is not str or not expected[k].strip() for k in fields)
            or type(expected['generation']) is not int or expected['generation'] <= 0):
        return False
    want = dict(expected, clean=True, isolated=True, readonly=True, trusted=True,
                secrets=False, residue=False, stage='ready')
    if release:
        if receipt.get('stage') not in ('destroyed', 'reset'):
            return False
        want.update(stage=receipt['stage'], closed=True, logs=True)
    return receipt == want and all(type(receipt[k]) is type(v) for k, v in want.items())


def _minutes(x):
    import math
    return type(x) in (int, float) and x > 0 and math.isfinite(x)


def windows_width(current, history):
    """同一已核准布局，按时间顺序传入每趟最慢片分钟数。换布局另开窗口。"""
    from statistics import median
    if (type(current) is not int or current < 2 or type(history) not in (tuple, list)
            or not all(map(_minutes, history))):
        raise ValueError('Windows 分片参数非法')
    return current + int(len(history) >= 20 and median(history[-20:]) > 12)


def windows_plan(packages, current, history, slots):
    """整包按历史成本降序入最轻片。身份含路径、用例及通道，槽少不能减片。"""
    n = windows_width(current, history)
    if type(slots) is not int or slots < n or type(packages) is not dict or len(packages) < n:
        raise ValueError('等待完整额度或重审分片')
    loads, shards, seen = [0] * n, [[] for _ in range(n)], set()
    for name, row in packages.items():
        if (type(name) is not str or not name.strip() or type(row) not in (tuple, list) or len(row) != 2
                or not _minutes(row[0]) or type(row[1]) not in (tuple, list) or not row[1]):
            raise ValueError('缺包或成本')
        for case in row[1]:
            if type(case) is not str or not case.strip() or case in seen:
                raise ValueError('用例身份错误')
            seen.add(case)
    for name in sorted(packages, key=lambda k: (-packages[k][0], k)):
        cost, cases = packages[name]
        i = min(range(n), key=loads.__getitem__)
        loads[i] += cost
        shards[i].extend(cases)
    return tuple(tuple(x) for x in shards)


def windows_complete(plan, binding, jobs, receipts):
    """先核三系统同树有效证据，再以独立复算的 Windows 分片逐例对账。"""
    if (type(plan) not in (list, tuple) or len(plan) < 2
            or module(os.path.join(HERE, 'bootstrap.py')).ci_proof_errors(binding, jobs, receipts)):
        return False
    actual = {j['shard']: set(j['required']) for j in jobs if j['platform'] == 'windows-2025'}
    return len(actual) == len(plan) and all(
        type(cases) in (list,tuple) and all(type(k) is str for k in cases)
        and len(set(cases)) == len(cases) and set(cases) == actual.get(f'{i}/{len(plan)}')
        for i, cases in enumerate(plan, 1))


def _restore_speed(proof, current, scope):
    """只数版本核准并经逐步双跑对照的原始 PR。恢复一个档位不替代切换授权。"""
    if (type(proof) is not dict or proof.get('reviewed') is not True
            or type(scope) is not tuple or len(scope)!=4 or scope[2]==scope[3]
            or any(type(x) is not int or x < 1 for x in scope[1:])
            or type(proof.get('generation')) is not int or (proof.get('policy'),proof['generation'])!=scope[:2]
            or type(proof.get('previous')) is not int or proof['previous'] != current
            or proof.get('rehearsed') is not True or type(proof.get('approved')) is not int
            or not 1 <= proof['approved'] <= 8 or type(proof.get('policy')) is not str
            or not proof['policy'].strip() or type(proof.get('rows')) not in (list,tuple)):
        return False
    checks = {'fmt', 'clippy', 'deny', 'rails', 'docs', 'plan', 'task-branch', 'model', 'offline',
              'test ubuntu-24.04', 'test macos-15', 'test windows-2025', 'cubic-review'}
    counts, drills, seen = collections.Counter(), collections.Counter(), set()
    for row in proof['rows']:
        if type(row) not in (list,tuple) or len(row) != 5:
            return False
        kind, repo, pr, policy, result = row
        if (type(repo) is not int or repo != scope[3 if kind=='drill' else 2]
                or type(pr) is not int or pr <= 0 or (repo,pr) in seen or policy != proof['policy']
                or kind not in ('history', 'drill', 'formal') or type(result) is not str
                or kind == 'history' and result != 'equivalent'
                or kind == 'formal' and result != 'green'
                or kind == 'drill' and result != 'green' and result not in checks):
            return False
        seen.add((repo,pr))
        counts[kind] += 1
        if kind == 'drill':
            drills[result] += 1
    return counts['history'] >= 40 and counts['formal'] >= 10 and drills['green'] >= 3 and checks <= drills.keys()


def quality_ceiling(current, baseline, actual, *, hard=(), recovered=None, scope=None):
    """同口径缺陷率。硬失败或缺数据暂停，退化减一，恢复须有复核和独立批准。"""
    rates = {'rework', 'main_red', 'flaky', 'escape', 'mutant_survival'}
    if (type(current) is not int or not 0 <= current <= 8 or type(hard) not in (tuple,list) or hard):
        return 0
    for x in (baseline, actual):
        if (type(x) is not dict or set(x) != rates or
                any(type(v) not in (int,float) or not 0 <= v <= 1 for v in x.values())):
            return 0
    if any(actual[k] > baseline[k] for k in rates):
        return max(0, current - 1)
    if _restore_speed(recovered, current, scope) and current < recovered['approved']:
        return current + 1
    return current


def clock_due(stage, digest, now, intervals):
    """只核同一包的连续实时时长。受信测点、故障通过、审核与发布权限另验。"""
    limits = {'real-clock':48, 'A':72, 'B':168}
    if (type(stage) is not str or stage not in limits or type(now) is not int or
            type(digest) is not str or not re.fullmatch('[a-f0-9]{64}',digest) or
            type(intervals) not in (list,tuple) or not intervals):
        return False
    last = None
    for item in intervals:
        if type(item) not in (list,tuple) or len(item)!=3:
            return False
        package, start, end = item
        if (package!=digest or type(start) is not int or type(end) is not int
                or not 0<=start<end<=now or last is not None and start!=last):
            return False
        last = end
    return last-intervals[0][1] >= limits[stage]*3600


def remaining_minutes(graph, costs, finished):
    """从每张未完成卡到最远后继的预计分钟。这里的排序不授予开工或合并资格。"""
    if (costs.keys()!=graph.keys() or not finished<=graph.keys() or
            not all(map(_minutes,costs.values()))):
        raise ValueError('缺少有效成本或未知任务')
    next_ = collections.defaultdict(list)
    for i,deps in graph.items():
        for k in deps:
            if k not in graph:
                raise ValueError('未知前件')
            next_[k].append(i)
    minutes, visiting = {}, set()
    def longest(i):
        if i in visiting:
            raise ValueError('依赖环')
        if i not in minutes:
            visiting.add(i)
            minutes[i] = costs[i] + max((longest(k) for k in next_[i]),default=0)
            visiting.remove(i)
        return minutes[i]
    for i in graph:
        longest(i)
    return {i:v for i,v in minutes.items() if i not in finished}



def capacity_profile(linux_cores=8, linux_ram=64, linux_disk=1000, mac_slots=1, windows_slots=2):
    """离线假设，CPU 物理核、内存和盘 GB、时间分钟。绝不作为派发许可。"""
    return dict(linux_cores=linux_cores, linux_ram=linux_ram, linux_disk=linux_disk,
                reserve=[2, 12, 160], guest=[6, 24, 100], linux_slots=3,
                mac_slots=mac_slots, mac=[10,16,256], mac_reserve=[4,8,100], mac_guest=[4,8,100],
                windows_slots=windows_slots, local_slots=4, model_limit=5,
                depth=2, cold=.25, retry=.03, rework=.08, queue_red=.03, write_unit=40,
                observations=[], image='candidate-v1', modules={},
                routing=dict(windows_current=2,windows_history=[],ceiling=8,cost_minutes={},
                             dynamic=True,quality=None),
                timing=dict(cycle_red=.35, cycle_green=.65, cycle_guard=1, cycle_carry=1,
                            cycle_deferred=.5, speed_accept=.5, speed_reject=.5,
                            speed_mutant=1, speed_restore=1, candidate=180, main_fast=.25, main_mismatch=.01, external=12))


def capacity_replay(root, profile, seed=1):
    """R15.6 全树离散事件演练。冻结后的 X42 已在主干。只比较假设，不产生检查或授权。"""
    from pathlib import Path
    from statistics import median
    import math
    p = profile
    defaults = capacity_profile()
    if isinstance(p,dict) and set(p) == set(defaults)-{'timing','routing'}:
        p = dict(p,timing=defaults['timing'],routing=defaults['routing'])
    if not isinstance(p, dict) or set(p) != set(defaults):
        raise ValueError('完整容量与时间参数缺失或未知')
    routing = p['routing']
    if type(routing) is not dict or routing.keys()!=defaults['routing'].keys():
        raise ValueError('调度字段缺失或未知')
    width_win = windows_width(routing['windows_current'],routing['windows_history'])
    ceiling_w = routing['ceiling']
    if type(ceiling_w) is not int or not 1<=ceiling_w<=8:
        raise ValueError('写手上限无效')
    rates = routing['quality']
    if rates is not None:
        if type(rates) is not dict or set(rates)!={'baseline','actual','hard'}:
            raise ValueError('质量收据不全')
        trial = quality_ceiling(ceiling_w,**rates)
        if not trial:
            raise ValueError('质量不足，禁止派发')
    timing = p['timing']
    if not isinstance(timing, dict) or timing.keys()!=defaults['timing'].keys():
        raise ValueError('计时项缺失或未知')
    for k,x in timing.items():
        if type(x) not in (int,float) or not math.isfinite(x) or not (0<=x<=1 if k=='main_mismatch' else x>0):
            raise ValueError(k)
    def integer(x, minimum=1):
        if type(x) is not int or x < minimum:
            raise ValueError('容量须为有界整数')
        return x
    for k in ('reserve', 'guest', 'mac', 'mac_reserve', 'mac_guest'):
        if type(p[k]) is not list or len(p[k]) != 3:
            raise ValueError(k)
        for n in p[k]:
            integer(n)
    for k in ('reserve', 'guest', 'mac_reserve', 'mac_guest'):
        if any(n < floor for n, floor in zip(p[k], capacity_profile()[k])):
            raise ValueError('低于本版主机预留或客体下限')
    spec = [integer(p[k]) for k in ('linux_cores', 'linux_ram', 'linux_disk')]
    linux = min(integer(p['linux_slots']), *((a-b)//c for a,b,c in zip(spec,p['reserve'],p['guest'])))
    local = min(integer(p['local_slots']), integer(p['model_limit'])*4//5)
    if rates is not None and trial < ceiling_w:
        ceiling_w = min(ceiling_w,3,local-1)-1
        if ceiling_w < 1:
            raise ValueError('降档后无空位，暂停派发')
    slots = dict(local=integer(local,2), linux=integer(linux), macos=integer(p['mac_slots']),
                 windows=integer(p['windows_slots'],width_win))
    if any(a<b+c for a,b,c in zip(p['mac'],p['mac_reserve'],p['mac_guest'])):
        raise ValueError('单台 Mac 连一个干净客体也放不下')
    if slots['macos'] > 3 or integer(p['depth'],0)>6 or not isinstance(p['modules'],dict):
        raise ValueError('只模拟一台单槽 Mac 和至多两槽等价外援，WIP 深度 0–6')
    for k in ('cold','retry','rework','queue_red','write_unit'):
        x = p[k]
        if type(x) not in (int,float) or not math.isfinite(x) or not (0 < x if k=='write_unit' else 0<=x<=1):
            raise ValueError(k)
    if p['queue_red'] == 1:
        raise ValueError('永久失败无完工时间')
    # 同一硬件及工件版本、同一池、工种、缓存桶的观测。使用占槽到确认清理的时长，排队由模型生成。
    base = dict(red=3, green=7, challenge=4, mutants=12, quick=1.8, tools=1,
                linux=7, windows=7.35, macos=2.9, windows_selected=4, macos_selected=2)
    base.update((k,v) for k,v in timing.items() if k.startswith(('cycle_','speed_')))
    shape = dict(linux=spec, macos=p['mac'], macos_extra='hosted-arm64', windows='hosted-x64')
    observed, seen = collections.defaultdict(list), set()
    if type(p['observations']) is not list or not isinstance(p['image'],str) or not p['image'].strip():
        raise ValueError('镜像或实测缺失')
    for row in p['observations']:
        if not isinstance(row,dict) or set(row) != ({'pool','machine','image','job','cache','receipt','minutes','phase'}
                | ({'width'} if row.get('job')=='windows' else set())):
            raise ValueError('采样字段')
        pool, job, bucket, minutes, receipt = (row[k] for k in ('pool','job','cache','minutes','receipt'))
        want = job.split('_')[0] if isinstance(job,str) else ''
        allowed = ('macos','macos_extra') if want=='macos' else (('windows',) if want=='windows' else ('linux',))
        if (not isinstance(receipt,str) or not receipt.strip() or receipt in seen or pool not in allowed
                or row['machine']!=shape[pool] or row['image']!=p['image'] or not isinstance(job,str)
                or job not in base or row['phase'] not in (('pr','queue','main') if want in
                    ('quick','tools','linux','macos','windows') else ('try',))
                or bucket not in ('cold','warm') or type(minutes) not in (int,float)
                or not math.isfinite(minutes) or minutes<=0):
            raise ValueError('采样身份、耗时或缓存条件错误')
        seen.add(receipt)
        if job=='windows' and integer(row['width'],2)!=width_win:
            continue
        observed[pool,job,bucket,row['phase']].append(minutes)
    data = Path(root)/'docs/proposals/p15'
    def load_file(f):
        return json.loads((data/f).read_text(encoding='utf-8'))
    cards = T.load(str(Path(root)/'docs/tasks'))[0]+load_file('batch0-cards.json')['tasks']
    outer = load_file('blocks.json')['outer']
    if len(cards)!=606 or len(outer)!=702 or len({c['id'] for c in cards})!=606:
        raise ValueError('需完整冻结树')
    w = World(cards, outer)
    C, D = w.C, w.D
    how = module(str(Path(HERE)/'check_how.py'))
    manifest = how.execution_manifest(Path(root),changed=[],labels=[],phase='pr',merged=set(C))
    if set(C)!=set(manifest) or loops(D):
        raise ValueError('清单或先后顺序无效')
    group = {}
    for section in re.split(r'^### ',(data/'10-modules.md').read_text(encoding='utf-8'),flags=re.M)[1:]:
        for line in re.findall(r'^- \*\*卡\*\*：(.+)',section,flags=re.M):
            for batch in line.rstrip('。').split('；'):
                for short in batch.split('：')[1].split():
                    i = short if short.startswith('P1-') else 'P15-'+short
                    if i in group:
                        raise ValueError(i)
                    group[i] = section.splitlines()[0]
    if group.keys()!=C.keys() or set(p['modules'])-set(group.values()):
        raise ValueError('模块不齐或未知')
    ceiling = {g: integer(p['modules'].get(g,p['depth']),0) for g in set(group.values())}
    if max(ceiling.values())>p['depth']:
        raise ValueError('模块超出全局深度')
    depth, clean = dict(ceiling), collections.Counter()
    extra = {'P1-X46':{'P1-X56','P1-X47'}, 'P1-X51':{'P1-X56'}, 'P1-X54':{'P15-D01'},
             'P15-E01':{'P1-X54'}, 'P15-D27':{'P1-X54'}}
    pilot = {'P1-X43','P1-X44','P1-X47'}
    zero = {i for i in C if C[i]['stage']=='0'}
    gates = {'P15-G01':'0','P15-X06':'1','P15-X09':'2A','P15-X13':'2B',
             'P15-X17':'3','P15-X21':'4','P15-X24':'A','P15-X25':'B'}
    # 同种子同一工作按卡和尝试号取同一分位，便于只变硬件和槽位比较。
    rnd = lambda *key: random.Random(repr((seed,*key))).random()
    counts, busy, used, peaks, waits = (collections.Counter() for _ in range(5))
    Q, events, pending, serial = [], [], [], itertools.count()
    latency=collections.defaultdict(list)
    milestones, heads = {}, collections.deque()
    checked, main_busy = collections.Counter(fast=0,full=0), set()
    planned = sum(len(m['cycles']) for m in manifest.values())
    cycles = collections.Counter(planned=planned,
                                 speed_steps=sum(len(g.get('speed',())) for m in manifest.values() for g in m['cycles']),
                                 plan=len(manifest['P1-X42']['cycles']))
    trace = {'P1-X42':dict(start=0, proof=0, open=0, end=0, depth=0,
                           cycles=cycles['plan'], cycles_replayed=0)}
    main, proof, held, unsent = set(trace), set(trace), set(), set(C)-set(trace)
    hours, task, train = {}, {}, []
    t = new = max_train = 0
    stage = lambda i: C[i]['stage']
    def cap():
        return speed_capacity(local,p['model_limit'],new,batch0='P15-G01' not in main,ceiling=ceiling_w)['writers']
    overrides = routing['cost_minutes']
    if (type(overrides) is not dict or overrides.keys()-C.keys() or not all(map(_minutes,overrides.values()))
            or type(routing['dynamic']) is not bool):
        raise ValueError('关键路径成本须逐卡提供有效分钟')
    graph = {i:set(D[i])|extra.get(i,set()) for i in C}
    prior = T.reach(graph)
    focus = {x:prior[x]|{x} for x in gates}
    focus['P15-X09'] |= focus['P15-X13']  # 2A 和 2B 可以重叠
    vertical = prior['P15-R24'] | {'P15-X26','P15-R24','P15-X32','P15-X33','P15-X34'}
    def cost(i):
        m = manifest[i]
        effort = p['write_unit']*dict(S=1,M=2,L=3)[C[i]['size']]
        checks = 18*m['reviews'] + 2*base['mutants']*int(m['mutants']) + timing['external']
        steps = len(m['cycles'])*(timing['cycle_red']+timing['cycle_green']+2)
        speed = len(m['speed'])*sum(v for k,v in timing.items() if k.startswith('speed_'))
        return overrides.get(i,effort+checks+steps+speed+REAL.get(i,0))
    expected = {i:cost(i) for i in C}
    weights = {}
    rank_version = None
    rank_updates = 0
    samples = collections.defaultdict(list)
    def priority():
        nonlocal weights, rank_version, rank_updates
        if not routing['dynamic']:
            return lambda i:(i not in {'P15-D01','P15-X26'},-w.tail[i],i)
        stage_goal = next((x for x in gates if x not in main),None)
        version = (len(main)//10,stage_goal,new//10)
        if version != rank_version:
            # 同类已完卡从开始到取证的中位数按十卡更新。仅参加排序，不改变占槽成本。
            means = {k:median(v) for k,v in samples.items() if len(v)>=5}
            estimates = {i:overrides.get(i,means.get((C[i]['size'],manifest[i]['mutants']),v))
                         for i,v in expected.items()}
            weights=remaining_minutes(graph,estimates,main)
            rank_version=version
            rank_updates+=1
        urgent = focus.get(stage_goal,set())
        if 'P15-R24' not in main:
            urgent = urgent | vertical
        waiting = {w.waits_for_body(i,main) for i in held}
        return lambda i:(i not in waiting, i not in {'P15-D01','P15-X26'}, i not in urgent, -weights[i], i)

    def service(i,job,pool):
        attempt = task[i]['round']
        if job.startswith('speed_'):
            attempt = (attempt,task[i]['control'])
        if job.startswith('cycle_'):
            attempt = (attempt, task[i]['step'])
        if task[i]['state']=='main':
            attempt = (attempt, 'main')
        bucket = 'cold' if rnd(i,job,attempt,'cold')<p['cold'] else 'warm'
        samples = observed.get((pool,job,bucket,task[i]['state'] if task[i]['state'] in ('pr','queue','main') else 'try'),[])
        counts[bucket]+=1
        counts['observed' if len(samples)>=5 else 'assumed']+=1
        length = median(samples) if len(samples)>=5 else base[job]*(1.6 if bucket=='cold' else 1)+1
        if rnd(i,job,attempt,'infrastructure')<p['retry']:
            counts['retry']+=1
            length *= 2   # 单次同池重试成功，失败时长保守按完整占位计
        return length
    def launch(length,kind,i,need):
        for pool,n in need.items():
            used[pool]+=n
            peaks[pool]=max(peaks[pool],used[pool])
            busy[pool]+=length*n
            if pool in slots and used[pool]>slots[pool]:
                raise ValueError('池超额')
        heapq.heappush(events,(t+length,next(serial),kind,i,need))
    def merge(i):
        nonlocal new
        if D[i]-main or extra.get(i,set())-main or w.waits_for_body(i,main):
            raise ValueError(i+' 早合')
        main.add(i)
        trace[i]['end']=t
        if i not in gates and i!='P1-X58' and not trace[i].get('cycles_replayed'):
            samples[C[i]['size'],manifest[i]['mutants']].append(trace[i]['proof']-trace[i]['start'])
        # 逐个合入点核主干。队列前无已测候选可比，或树不符，必须全跑。
        kind = 'fast' if task[i]['state']=='queue' and rnd(i,'main')>=timing['main_mismatch'] else 'full'
        trace[i]['main_check']=kind
        task[i]['state']='main'
        heads.append(i)
        checked[kind]+=1
        new+=stage(i)=='1'
        # 情景假设每个合入另有一份同模块、唯一身份的独立搬迁实作或演练，含深度为零的卡。
        g=group[i]
        if task[i].get('conflict') or trace[i].get('failures'):
            clean[g]=0
        else:
            counts['clean_drill']+=1
            clean[g]+=1
            if clean[g]>=10:
                depth[g]=min(ceiling[g],depth[g]+1)
                clean[g]=0
    def begin(i,groups):
        task[i]['groups']=collections.deque(groups)
        step(i)
    def step(i):
        job=task[i]
        if job['groups']:
            batch=job['groups'].popleft()
            if isinstance(batch,str):
                job['control']=batch
                batch=job['groups'].popleft()
            if isinstance(batch,int):
                job['step']=batch
                batch=job['groups'].popleft()
            if batch[0]=='external':
                trace[i]['technical']=t
            job['left']=len(batch)
            for name in batch:
                pending.append((t,i,name))
            return
        state=job['state']
        if state=='pilot':
            job['state']='waiting'
            return
        if state=='pr':
            trace[i]['external']=t
            if 'P1-X54' in main:
                Q.append(i)
                job['state']='queue'
                job['ready']=t
            else:
                merge(i)
            return
        if state=='gate':
            # 用可精确表示的小时刻度向上报告，避免 1039.926－943.926 比 96 小。
            hours[gates[i]]=math.ceil(t/60*65536)/65536
            return write(i)
        proof.add(i)
        trace[i]['proof']=t
        held.add(i)
    def cycle_groups(i,m):
        row = trace[i]
        if 'cycles' in row:
            row['cycles_replayed']+=row['cycles']
        else:
            row.update(cycles=len(m['cycles']),cycles_replayed=0)
        # 仅按本次候选已到位的提供者计真实交接。到期外环的全量实跑仍由 PR、队列和批门负责。
        included = task[i]['included'] if task[i]['round']==1 else set()
        missing = {o['name'] for o in m['outer'] if o['card']==i and o['lane']=='ci'
                   and set(o['by'])-main-included-{i}}
        guards = set(m['guards']) | {k for k,v in m['tdd'].items() if v=='pass-then-break'}
        deferred = missing | {k for k,v in m['tdd'].items() if v=='batch-special'}
        row['deferred']=len(deferred)
        guards-=deferred
        row.setdefault('rounds',[]).append(dict(deferred=sorted(deferred),guards=sorted(guards),work=[]))
        if guards:
            yield ['cycle_guard']
        for g in m['cycles']:
            yield g['step']
            cycles['rounds']+=1
            names=set(g['target'])
            pending=names & deferred
            checks=bool(names-deferred-guards or g.get('speed'))
            if not names:
                if not g['evidence']:
                    raise ValueError(i+' 缺承接证据')
                if not row['cycles_replayed']:
                    cycles['carry']+=1
            if checks:
                yield ['cycle_red']
            yield ['implementation' if g['step']==1 else 'cycle_work']
            if pending:
                cycles['deferred']+=1
                yield ['cycle_deferred']
            if not names:
                yield ['cycle_carry']
            if names & guards:
                cycles['guard']+=1
                yield ['cycle_guard']
            if checks:
                yield ['cycle_green']
    def write(i,move=False):
        job,m=task[i],manifest[i]
        job['round']+=1
        job['state']='pilot' if i=='P1-X58' and job['round']==1 else 'write'
        job['step']=0
        names=[['test'],['red'],*cycle_groups(i,m),['green']]
        if m['mutants']:
            names+=[['mutants']]
        names+=[['review']*m['reviews']+(['mutants'] if m['mutants'] else []),['challenge']]
        for control in m['speed']:
            names += [control['id'],['speed_accept'],['speed_reject'],['speed_mutant'],['speed_restore']]
        if move:
            counts['reproof']+=1
            names[0]=['move']
        if i=='P1-X58' and job['state']=='pilot':
            names+=[['probe']]
        begin(i,names)
    def start_pr(i):
        held.remove(i)
        trace[i]['open']=t
        trace[i]['queue']=0
        task[i]['state']='pr'
        platforms=how.prefix_platforms(manifest[i],main)
        if 'P1-X54' not in main:
            platforms=dict.fromkeys(platforms,'full')
        trace[i]['pr_platforms']=platforms
        remote=[]
        for pool in ('macos','windows'):
            level=platforms[pool]
            if level!='none':
                remote.append(pool if level=='full' else pool+'_selected')
        begin(i,[['quick','tools'],['linux']]+([remote] if remote else [])+[['external']])
    def full_tree(i,m):
        return (sum(service(i,j,'linux') for j in ('quick','tools','linux'))
                + max(service(i,'windows','windows'), service(i,'macos',m)))
    def dispatch():
        nonlocal train,max_train
        free={k:n-used[k] for k,n in slots.items()}
        while heads:
            i=heads[0]
            need={}
            length=timing['main_fast']
            if trace[i]['main_check']=='full':
                need=dict(linux=1,macos=1,windows=width_win)
                if any(free[k]<n for k,n in need.items()):
                    break
                for k,n in need.items():
                    free[k]-=n
                need['mac_local']=int(not used['mac_local'])
                length=full_tree(i,'macos' if need['mac_local'] else 'macos_extra')
            heads.popleft()
            main_busy.add(i)
            launch(length,'main',i,need)
        if Q and not (train or heads or main_busy):
            width=min(len(Q),3,free['linux'],free['macos'],free['windows']//width_win)
            if width:
                train,Q[:width]=Q[:width],[]
                max_train=max(max_train,width)
                lengths=[]
                owner=not used['mac_local']
                for idx,i in enumerate(train):
                    trace[i].update(queued=t,main_before=milestones.get('main_ready',0))
                    latency['queue'].append(t-task[i]['ready'])
                    waits['queue']+=t-task[i]['ready']
                    trace[i]['queue']+=t-task[i]['ready']
                    task[i]['round']+=1
                    m='macos_extra' if idx or not owner else 'macos'
                    lengths.append(full_tree(i,m))
                    counts['queue_tree']+=1
                launch(max(lengths),'queue','',dict(linux=width,macos=width,windows=width_win*width,mac_local=int(owner)))
            # 容量不足时先排空已有作业，再接新请求，避免整趟永远预留不到完整一棵树。
        for item in sorted(pending,key=lambda x:x[2]!='review'):
            since,i,name=item
            if name in base:
                pool=name.split('_')[0] if name.startswith(('macos','windows')) else 'linux'
                req=width_win if name=='windows' else 1
                if heads or (Q and not train) or used[pool]+req>slots[pool]:
                    continue
                image='macos_extra' if pool=='macos' and used['mac_local'] else pool
                length=service(i,name,image)
                need={pool:req}
                if image=='macos':
                    need['mac_local']=1
            elif name in ('external','accept','probe'):
                length={'external':timing['external'],'probe':60,'accept':180}[name]
                if name=='accept':
                    gate=gates[i]
                    if gate=='3':
                        milestones.update(label_start=t,label_ready=t+48*60)
                    if gate=='A':
                        # 同一正式包，候选就绪后的两道门共享一条连续台架时钟。
                        start=t+timing['candidate']
                        milestones.update(candidate_start=t,soak_start=start,A=start+72*60,B=start+168*60)
                    if gate in ('A','B'):
                        length+=max(0,milestones[gate]-t)
                need={}
            else:
                role='review' if name=='review' else 'writer'
                if used['local']>=(local if 'P15-G01' in main else min(4,local)) or used[role]>=(3 if role=='review' else cap()):
                    continue
                amount=p['write_unit']*dict(S=1,M=2,L=3)[C[i]['size']]*(.6+rnd(i,'work'))
                if name in ('implementation','cycle_work'):
                    length=(.8*amount+REAL.get(i,0))/trace[i]['cycles']
                    if task[i]['round']>1:
                        length*=.5 if task[i].get('conflict') else .25
                else:
                    length=dict(test=.2*amount,review=18,move=5)[name]
                need={'local':1,role:1}
            if name=='implementation' or name.startswith('cycle_'):
                trace[i]['rounds'][-1]['work'].append([task[i]['step'],name,t,t+length])
            if name.startswith('speed_'):
                trace[i]['rounds'][-1].setdefault('controls',[]).append([task[i]['control'],name,t,t+length])
            latency[name].append(t-since)
            waits[name]+=t-since
            counts[name]+=1
            pending.remove(item)
            launch(length,'done',i,need)
    def unlocked(i):
        return not D[i]-main and not extra.get(i,set())-main and not w.waits_for_body(i,main)
    def active(i):
        return task[i]['state'] not in ('waiting','gate','pr','queue') and i not in held
    def chain(i):
        predecessors=D[i]-main
        under=set(predecessors)
        longest=0
        for j in sorted(predecessors-w.gate):
            n,below=chain(j)
            under.update(below)
            longest=max(longest,n)
        return int(bool(predecessors))+longest,under
    def plan():
        # X58 脚本独立复核和探测后让位。三份真实试验复核完再回填账本。
        x='P1-X58'
        if x in task and task[x]['state']=='waiting' and pilot<=proof:
            write(x)
        for i in sorted(held):
            if unlocked(i):
                if task[i]['rebase']:
                    task[i]['rebase']=False
                    held.remove(i)
                    proof.discard(i)
                    g=group[i]
                    task[i]['conflict']=rnd(i,'conflict')<p['rework']
                    if task[i]['conflict']:
                        depth[g]=max(0,depth[g]-1)
                        clean[g]=0
                        counts['conflict']+=1
                    write(i,True)
                else:
                    start_pr(i)
        if len(Q)>8:
            return
        current={i for i in task.keys()-main if active(i)}
        avail=cap()-len(current)
        if avail<=0:
            return
        occupied=set().union(*(OWNISH(C[i]) for i in current))
        rank=priority()
        def candidates():
            ordered=sorted(unsent,key=rank)
            for _,peers in itertools.groupby(ordered,lambda k:rank(k)[:-2]):
                later=[]
                for k in peers:
                    if OWNISH(C[k]) & occupied:
                        later.append(k)
                    else:
                        yield k
                yield from later
        for i in candidates():
            if i!=x and not pilot<=proof and (task.get(x,{}).get('state')!='waiting' or i not in pilot):
                continue
            if i in zero and len((task.keys()-main)-{x} | ({x} if x in current else set()))>=3:
                continue
            if i not in zero and i!='P15-G01' and 'P15-G01' not in main:
                continue
            miss=D[i]-main
            if miss and (i in gates or i in zero or i in w.gate):
                continue
            if i in gates and (heads or main_busy):
                continue
            if i=='P15-G01' and not zero<=main:
                continue
            if i=='P1-X54' and not extra[i]<=main:
                continue
            if not miss and w.waits_for_body(i,main):
                continue
            if miss-w.gate-proof:
                continue
            stack,under=chain(i)
            if under-w.gate-proof:
                continue
            paths=OWNISH(C[i])
            if stack>min(depth[group[k]] for k in under|{i}) or any(paths&OWNISH(C[j]) for j in under):
                continue
            unsent.remove(i)
            trace[i]=dict(start=t,depth=stack,queued_others=len(Q)+len(train))
            task[i]=dict(round=0,rebase=bool(miss),included=(under & proof)-w.gate)
            if i in gates:
                task[i]['state']='gate'
                begin(i,[['accept']])
            else:
                write(i)
            occupied.update(paths)
            avail-=1
            if not avail:
                break
    changed=True
    while len(main)<len(C) or heads or main_busy:
        if changed:
            plan()
        changed=False
        dispatch()
        if not events:
            raise ValueError(f'容量或依赖阻塞，已完成 {len(main)}，未合 {sorted(task.keys()-main)[:8]}')
        t=events[0][0]
        while events and events[0][0]==t:
            _,_,kind,i,need=heapq.heappop(events)
            used.subtract(need)
            if kind=='done':
                task[i]['left']-=1
                if not task[i]['left']:
                    changed |= not task[i]['groups']
                    step(i)
            elif kind=='main':
                changed=True
                main_busy.remove(i)
                trace[i]['main_checked']=t
                milestones['main_ready']=t
            else:
                changed=True
                for j in train:
                    task[j]['ready']=t
                for index,j in enumerate(train):
                    if rnd(j,task[j]['round'],'failure')<p['queue_red']:
                        counts['queue_red']+=1
                        counts['invalidated']+=len(train)-index-1
                        Q[:0]=train[index+1:]
                        proof.discard(j)
                        g=group[j]
                        depth[g]=max(0,depth[g]-1)
                        clean[g]=0
                        trace[j]['failures']=trace[j].get('failures',0)+1
                        if trace[j]['failures']>=4:
                            raise ValueError(j+' 反复失败，停止估算')
                        write(j,True)
                        break
                    if w.waits_for_body(j,main):
                        counts['body_changed']+=1
                        counts['invalidated']+=len(train)-index-1
                        Q[:0]=train[index+1:]
                        held.add(j)
                        break
                    merge(j)
                train=[]
    milestones['label_release']=max(milestones['label_ready'],trace['P15-X17']['end'])
    t=max(t,milestones['label_release'])
    return dict(forecast_only=True, seed=seed, windows_width=width_win, writer_limit=ceiling_w,
                rank_updates=rank_updates, milestones=milestones, cycles=dict(cycles), main_checks=dict(checked), slots=slots, cards_per_day=round((len(main)-1)*1440/t,3),
                wait_minutes={k:dict(n=len(v),median=median(v),p95=sorted(v)[math.ceil(len(v)*.95)-1],
                                     maximum=max(v)) for k,v in latency.items()},
                peaks=dict(peaks), gate_hours=hours, hours=round(t/60,3),
                wip_reduced={g:v for g,v in depth.items() if v<ceiling[g]},
                max_train=max_train, edges=sum(map(len,D.values())), cards=trace, counts=dict(counts),
                utilisation={k:round(busy[k]/(t*v),4) for k,v in slots.items()},
                wait_hours={k:round(v/60,2) for k,v in waits.items()})


if __name__ == '__main__':
    if '自测' in sys.argv[1:]: selftest(); sys.exit()
    bad = look(*read())
    print('\n'.join('  - ' + x for x in bad[:60]) + ('\n' if bad else '') + f'开工演练：{len(bad)} 个问题'); sys.exit(bool(bad))
