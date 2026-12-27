"""查挑战：工作底稿/挑战/*.json，{卡号: [{kind, …}]}。防的是“只对着卡上的样例写，样例过了，别的不对”。
用法：python3 -I 查挑战.py                 查全部，缺哪张也报
      python3 -I 查挑战.py <文件.json>     只查这一份
      python3 -I 查挑战.py 自测
每条是两种之一：
  {"kind": …, "case": "用例名"}                              这张卡（或外环）已经有一条用例守着这一类，点名就行
  {"kind": …, "catches": …, "how": …, "red": …, "when": …}   另出一道：复核的人在这个 PR 上跑，或者批末、每晚由机器跑
进了仓库叫 docs/proposals/p15/check_challenges.py，读 docs/tasks/_p15-challenges.json；正式的 `tools/check_challenges.py` 由 P1-X44 照它写。
规矩：每张卡至少一条；tier 是 strong 的至少一条是另出的；碰数据库、对外动手的卡要有 fault；有正常用法用例的卡要有 pair。"""
import glob, json, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); IN_REPO = H.endswith('/docs/proposals/p15'); P = (H[:-len('/docs/proposals/p15')] if IN_REPO else os.path.dirname(H)) + '/'
KIND = {'hidden': '写的时候看不到的输入', 'reference': '另写一份算法逐个比', 'property': '不管什么输入都要成立的一句', 'metamorphic': '输入变一下，输出该怎么跟着变',
        'mutation': '把代码改坏，看抓不抓得住', 'fault': '断电、超时、满盘', 'differential': '两种实现、两条路对照', 'static': '不跑，读源码就看得出', 'side_effect': '核对外面真的发生了几次',
        'pair': '该拦的拦、不该拦的放，成对', 'reconcile': '几处记的账对得上', 'review': '换一个人照规格从头看'}
WHEN = {'pr': '复核时，在这个 PR 上', 'batch': '这一批的门以前', 'nightly': '每晚'}
NEW = {'kind', 'catches', 'how', 'red', 'when'}

def read(p): return json.load(open(p, encoding='utf-8'))

def cards():
    if not IN_REPO: return {c['id']: c for f in glob.glob(P + '07_任务卡/phase15/*.json') for c in read(f)['tasks']}
    batch = {c['id']: c for c in read(H + '/batch0-cards.json')['tasks']}
    projected = {c['id'] for c in read(P + 'docs/tasks/cross.json')['tasks'] if re.fullmatch(r'P1-X(4[2-9]|5\d)', c['id'])}
    if batch.keys() != projected: sys.exit('批 0 权威卡和旧投影的编号不符')
    return {c['id']: c for f in glob.glob(P + 'docs/tasks/*p15-*.json') for c in read(f).get('tasks', [])} | batch

def registered(): return {o['name'] for o in (read(next(q for q in (P + 'docs/tasks/blocks.json', H + '/blocks.json') if os.path.exists(q)))['outer'] if IN_REPO else read(H + '/外环.json'))}

def check(i, L, c, outer):
    bad = []; e = lambda t: bad.append(f'{i}：{t}')
    if c is None: return [f'{i}：没有这张卡']
    if not isinstance(L, list) or not L: return [f'{i}：一条都没有']
    names = {x['name']: x for x in c['cases']}; kinds = set(); fresh = 0
    for n, x in enumerate(L, 1):
        if not isinstance(x, dict) or not all(isinstance(v, str) for v in x.values()): e(f'第 {n} 条的字段不对：{x}'); continue
        k = x.get('kind'); kinds.add(k)
        if k not in KIND: e(f'第 {n} 条的 kind 不认识：{k}'); continue
        if set(x) == {'kind', 'case'}:
            if x['case'] not in names and x['case'] not in outer: e(f'第 {n} 条点名的用例 {x["case"]} 不在这张卡里，也不是外环检查')
        elif set(x) == NEW:
            fresh += 1
            if x['when'] not in WHEN: e(f'第 {n} 条的 when 不认识：{x["when"]}')
            for f, lo, hi in (('catches', 10, 90), ('how', 20, 200), ('red', 6, 90)):
                if not lo <= len(x[f]) <= hi: e(f'第 {n} 条的 {f} 有 {len(x[f])} 字，要 {lo} 到 {hi}')
            if re.search(r'同上|见设计|照规则|待定|略$', x['how'] + x['red']): e(f'第 {n} 条是空话')
        else: e(f'第 {n} 条的字段不对：{sorted(x)}')
    if c.get('tier') == 'strong' and not fresh: e('strong 的卡至少另出一条')
    if any(x.get('kind') == 'crash' for x in c['cases']) and 'fault' not in kinds: e('有断电用例的卡，要有一条 fault')
    if (c.get('benign') or any(x.get('kind') == 'benign' for x in c['cases'])) and 'pair' not in kinds: e('有正常用法用例的卡，要有一条 pair')
    return bad

def selftest():
    c = dict(tier='strong', cases=[dict(name='a', kind='ok'), dict(name='b', kind='crash'), dict(name='d', kind='benign')])
    new = dict(kind='reference', catches='除法向上取整也能过的实现', how='拿候选提交号当种子，随机一万组，另用宽整数照公式算一遍', red='任何一组不相等', when='pr')
    good = [new, dict(kind='fault', case='b'), dict(kind='pair', case='d')]; assert check('X', good, c, set()) == [], check('X', good, c, set())
    n = 0
    for want, L in (('一条都没有', []), ('不认识', [{**new, 'kind': 'x'}, *good]), ('不在这张卡里', [*good, dict(kind='hidden', case='zz')]), ('strong 的卡', good[1:]), ('要有一条 fault', [new, good[2]]), ('要有一条 pair', good[:2]),
                    ('字段不对', [{'kind': 'fault'}, *good]), ('字段不对', [None, *good]), ('when 不认识', [{**new, 'when': 'x'}, *good[1:]]), ('字，要', [{**new, 'how': '试试'}, *good[1:]]), ('空话', [{**new, 'how': '同上，' + '照样再来一遍，把每一组都过一遍看看'}, *good[1:]])):
        b = check('X', L, c, set()); assert any(want in x for x in b), (want, b); n += 1
    print(f'自测：{n} 条坏样本都抓住了')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['自测']: selftest(); sys.exit()
    C = cards(); outer = registered(); bad = []; seen = {}
    for f in a or ([P + 'docs/tasks/_p15-challenges.json'] if IN_REPO else sorted(glob.glob(H + '/挑战/*.json'))):
        for i, L in (read(f)['challenges'] if IN_REPO else read(f)).items():
            if i in seen: bad.append(f'{i} 写了两份：{seen[i]}、{f}')
            seen[i] = f; bad += check(i, L, C.get(i), outer)
    if not a: miss = sorted(set(C) - set(seen)); bad += [f'{len(miss)} 张卡还没有挑战：{" ".join(miss[:12])}…'] if miss else []
    print(f'{len(seen)} 张卡的挑战，{len(bad)} 个问题'); [print('  -', x) for x in bad]; sys.exit(1 if bad else 0)
