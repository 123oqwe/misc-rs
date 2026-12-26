"""从仓库根目录检查规划。只读待验树，补丁核验用临时 Git 索引，绝不推送。

--check one                         仅第一份 PR，需要真实 origin/main 历史
--check all --patches <目录>        合齐九份，需要真实 Git 历史
--check offline --patches <目录>    解压副本静态预审，不能替代 one、all 和真实 CI

送审和冻结前都给 all 传外部 nine-prs 目录。无外部清单不能证明文件没有增删。
先与 owner 独立留存的 manifest.json SHA256 对照，不能信任待审 PR 自己给的清单。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from graphlib import TopologicalSorter, CycleError

D, T = Path('docs/proposals/p15'), Path('docs/tasks')
BASE = 'e0562671a6d7af73dcbc477547bf53ee9fbbdb30'
# 离线副本反打九份补丁重建出的底树。正式模式另从实际 Git 读取。
BASE_TREE = '0fa1e221e5f87bc672d3ef1e2230c0343a9134c2'
OLD_P2 = '4d21069abc62f3f070a625c0d209381d0f255db95b90b5e0750f43c34cade8ca'
ONE = [
    '00-overview.md', '00a-history.md', '01-architecture.md', '01a-extension-points.md', '02-scope.md',
    '04-testing.md', '05-docs-change.md', '06-workflow.md', '06a-rehearse.md', '07-phase1-evidence.md',
    '08-review-check.md', '09-does-it-hold.md', '11-build-or-reuse.md', 'owner-setup.md',
    'review-2026-12-24.md', 'README.md', 'batch0-cards.json', 'bootstrap.py', 'check_cards.py',
    'check_challenges.py', 'check_how.py', 'rehearse.py', 'prototype/00-readme.md', 'prototype/cli.md',
    'prototype/phone.md', 'prototype/console.html',
]
TOOL_IDS = {f'P1-X{n}' for n in range(42, 59)}
STAGES = ['0', '1', '2A', '2B', '3', '4', '5']
bad = 0


def say(name, wrong):
    global bad
    bad += bool(wrong)
    print(('BAD ' if wrong else 'ok  ') + name + (f'：{wrong}' if wrong else ''))


def load(p):
    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError(f'{p} 存在重复的 JSON 键')
        return d
    return json.loads(p.read_text(encoding='utf-8'), object_pairs_hook=unique)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(*a):
    r = subprocess.run([sys.executable, '-I', *a], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()


def script(*a):
    code, out = run(*a)
    say(' '.join(a), '' if code == 0 else f'退出码 {code}，{" / ".join(out[-3:])}')


REMOTE_CASES = {
    'X58': ['local_pi_remote_capacity'],
    'X43': ['live_eval_never_in_pr_pool'],
    'X47': ['first_remote_world_red'],
    'X44': ['platform_is_not_a_runner_label'],
    'X55': ['provenance_before_impl'],
    'X45': ['pool_routing_cannot_relax_the_suite', 'runner_receipt_is_not_self_reported'],
    'X51': ['local_credit_and_ci_slots_are_separate'],
    'X56': ['routing_changes_need_fresh_samples'],
    'X46': ['red_uses_only_remote_failure_evidence', 'a_green_preview_is_not_proof'],
    'X57': ['check_returns_remote_feedback_before_pr'],
    'X49': ['each_system_judges_its_own_checks'],
    'X48': ['plans_do_not_run_cargo_on_owner_mac'],
    'X50': ['three_at_once_each_on_top_of_the_last', 'tested_tree_is_the_merged_tree'],
    'X52': ['mac_pulls_without_inbound_shell', 'sleep_does_not_duplicate_submission'],
    'X53': ['accept_observations_by_environment'],
    'X54': ['a_faulty_runner_is_retired'],
}


# X45/X50 的队列验收预演。只验证判据，不能签发运行证明。
# 输入一来自受保护清单及可信分配记录，输入二来自独立收集端。
# 实现时来源、签发者、实际环境和日志必须先核实，候选自填 JSON 不是输入。
CI_POOLS = {
    ('ubuntu-24.04', 'x64'): {'self-linux', 'hosted'},
    ('macos-15', 'arm64'): {'self-mac', 'hosted'},
    ('windows-2025', 'x64'): {'hosted'},
}


def ci_width(free, slices):
    """三系统各扣完预留和在途后的可信空位。缺一个就不能再领树。"""
    if type(free) not in (list, tuple) or type(slices) not in (list, tuple):
        return 0
    if len(free) != 3 or len(slices) != 3:
        return 0
    if any(type(n) is not int or n < 0 for n in free) or any(type(n) is not int or n < 1 for n in slices):
        return 0
    return min(3, *(n // size for n, size in zip(free, slices)))


def ci_proof_errors(binding, jobs, receipts):
    """模型只覆盖合并候选的三系统全套。子集、准许跳过及实机签收另验。"""
    ids = {'repo', 'run', 'attempt'}
    fields = {'head', 'tree', 'base', 'policy', 'phase'}
    def text(value):
        return type(value) is str and bool(value.strip())
    def natural(value):
        return type(value) is int and value > 0
    if (not isinstance(binding, dict) or set(binding) != ids | fields or
            not all(natural(binding[k]) for k in ids) or not all(text(binding[k]) for k in fields)
            or binding['phase'] != 'queue'):
        return ['候选身份不完整']
    if not isinstance(jobs, list) or not isinstance(receipts, list) or len(receipts) != len(jobs):
        return ['作业数量不符']
    expected, leases, shards = {}, set(), {}
    keys = {'job', 'platform', 'arch', 'pool', 'image', 'shard', 'lease'}
    # 受信端按实际派单和依赖闭包提供全量当期清单。回执不能选择尝试。
    latest = 0
    for j in jobs:
        if (not isinstance(j, dict) or set(j) not in (keys | {'required'}, keys | {'required', 'attempt'}) or not natural(j['job'])
                or not all(text(j[k]) for k in keys - {'job'})):
            return ['作业身份不完整']
        attempt = j.get('attempt', binding['attempt'])
        if not natural(attempt) or attempt > binding['attempt']:
            return ['作业尝试非法']
        latest = max(latest, attempt)
        target = j['platform'], j['arch']
        if j['pool'] not in CI_POOLS.get(target, ()):
            return ['平台与执行池不相容']
        if j['job'] in expected or j['lease'] in leases:
            return ['重复作业或复用运行位']
        leases.add(j['lease'])
        match = re.fullmatch(r'([1-9][0-9]{0,4})/([1-9][0-9]{0,4})', j['shard'])
        if not match:
            return ['分片编号非法']
        index, total = map(int, match.groups())
        count, seen, planned = shards.setdefault(target, (total, set(), set()))
        if count != total or index > total or index in seen:
            return ['分片重复或版本不一']
        seen.add(index)
        cases = j['required']
        if (not isinstance(cases, list) or not cases or not all(map(text, cases))
                or len(cases) != len(set(cases)) or planned.intersection(cases)):
            return ['应跑身份为空或重复']
        planned.update(cases)
        expected[j['job']] = {k: j[k] for k in keys} | dict(binding, attempt=attempt), set(cases)
    if latest != binding['attempt']:
        return ['缺本次派单']
    if shards.keys() != CI_POOLS.keys() or any(n != len(s) for n, s, _ in shards.values()):
        return ['缺系统或缺片']
    for r in receipts:
        if not isinstance(r, dict) or not natural(r.get('job')) or r['job'] not in expected:
            return ['重复、未知或缺作业']
        want, cases = expected.pop(r['job'])
        if (set(r) != set(want) | {'clean', 'closed', 'conclusion', 'observed'}
                or any(type(r[k]) is not type(v) or r[k] != v for k, v in want.items())):
            return ['树、尝试、镜像或分配错配']
        if r['clean'] is not True or r['closed'] is not True or r['conclusion'] != 'success':
            return ['无隔离回收证据或作业未通过']
        rows = r['observed']
        if not isinstance(rows, list):
            return ['缺结果']
        for pair in rows:
            if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or not text(pair[0])
                    or pair[0] not in cases or pair[1] != 'passed'):
                return ['用例身份重复、额外或未通过']
            cases.remove(pair[0])
        if cases:
            return ['漏测']
    return ['缺作业'] if expected else []


class ResourceBroker:
    """离线裁决模型。输入是受信端已经核过的净槽和回执，不能接收候选自报。"""
    def __init__(self, db, capacity, per_tree=(1, 1, 2)):
        import sqlite3
        self.conn = sqlite3.connect(db, timeout=10)
        self.capacity = self.vector(capacity)
        self.per_tree = self.vector(per_tree)
        if not all(per_tree):
            raise ValueError('缺平台')
        config = json.dumps([self.capacity, self.per_tree])
        with self.conn:
            self.conn.execute('CREATE TABLE IF NOT EXISTS owner(id INTEGER PRIMARY KEY, epoch INTEGER, config TEXT)')
            self.conn.execute('INSERT OR IGNORE INTO owner VALUES(1, 0, ?)', (config,))
            if self.conn.execute('SELECT config FROM owner').fetchone()[0] != config:
                raise ValueError('不能带活租约换容量规则')
            self.conn.execute('CREATE TABLE IF NOT EXISTS leases(seq INTEGER PRIMARY KEY, intent TEXT UNIQUE, '
                              'demand TEXT, state TEXT, token TEXT UNIQUE)')

    @staticmethod
    def vector(v):
        if (type(v) not in (tuple, list) or len(v) != 3 or
                any(type(x) is not int or x < 0 for x in v) or not any(v)):
            raise ValueError('无有效槽数')
        return tuple(v)

    def lock(self, epoch):
        self.conn.execute('BEGIN IMMEDIATE')
        if type(epoch) is not int or self.conn.execute('SELECT epoch FROM owner').fetchone()[0] != epoch:
            raise ValueError('旧主控')

    def takeover(self, epoch):
        with self.conn:
            self.lock(epoch)
            self.conn.execute('UPDATE owner SET epoch=epoch+1')
            self.conn.execute("UPDATE leases SET state='held' WHERE state='live'")

    def add(self, epoch, identity, demand):
        demand = self.vector(demand)
        nums = {'repo', 'run', 'attempt'}
        texts = {'head', 'tree', 'base', 'policy', 'phase', 'job', 'plan'}
        if (not isinstance(identity, dict) or set(identity) != nums | texts or
                any(type(identity[k]) is not int or identity[k] < 1 for k in nums) or
                any(type(identity[k]) is not str or not identity[k].strip() for k in texts) or
                identity['phase'] not in ('pr', 'queue', 'red', 'green', 'mutation', 'outer', 'shadow', 'review',
                                          'try', 'nightly', 'challenge', 'batch') or
                any(a > b for a, b in zip(demand, self.capacity)) or
                (identity['phase'] == 'queue' and demand != self.per_tree)):
            raise ValueError('身份或容量不符')
        key = json.dumps([identity[k] for k in ('repo', 'phase', 'run', 'attempt', 'job')])
        body = json.dumps([identity, demand], sort_keys=True)
        token = hashlib.sha256(body.encode()).hexdigest()
        with self.conn:
            self.lock(epoch)
            if not epoch:
                raise ValueError('尚未交接')
            logical = json.loads(key)
            for old, state in self.conn.execute('SELECT intent, state FROM leases'):
                earlier = json.loads(old)
                if earlier[:3] + earlier[4:] != logical[:3] + logical[4:] or old == key:
                    continue
                if state != 'done' or earlier[3] > logical[3]:
                    raise ValueError('旧尝试未清或逆序重派')
            self.conn.execute("INSERT OR IGNORE INTO leases(intent,demand,state,token) VALUES(?,?,'wait',?)",
                              (key, json.dumps(demand), token))
            if self.conn.execute('SELECT token FROM leases WHERE intent=?', (key,)).fetchone() != (token,):
                raise ValueError('同一次动作改变输入')
            return token

    def grant(self, epoch):
        with self.conn:
            self.lock(epoch)
            free = list(self.capacity)
            rows = self.conn.execute("SELECT demand,state,token,intent FROM leases WHERE state!='done' ORDER BY seq").fetchall()
            active = sum(state != 'wait' and json.loads(intent)[1] == 'queue'
                         for _, state, _, intent in rows)
            for demand, state, _, _ in rows:
                if state != 'wait':
                    free = [a - n for a, n in zip(free, json.loads(demand))]
            for demand, state, token, intent in rows:
                if state != 'wait' or (active >= 3 and json.loads(intent)[1] == 'queue'):
                    continue
                need = json.loads(demand)
                if all(a >= n for a, n in zip(free, need)):
                    self.conn.execute("UPDATE leases SET state='live' WHERE token=?", (token,))
                    return token
                # 只在本轮试排中留出先到者的份额，绝不分发半棵树。
                free = [max(0, a - n) for a, n in zip(free, need)]
            return None

    def quarantine(self, epoch, token):
        with self.conn:
            self.lock(epoch)
            if not self.conn.execute("UPDATE leases SET state='held' WHERE token=? AND state='live'", (token,)).rowcount:
                raise ValueError('无活动租约')

    def close(self, epoch, token, proof):
        fields = {'terminal', 'reset', 'verified'}
        if (not isinstance(proof, dict) or set(proof) != fields | {'lease'} or proof['lease'] != token or
                any(proof[k] is not True for k in fields)):
            raise ValueError('缺终态或清场证明')
        with self.conn:
            self.lock(epoch)
            if not self.conn.execute("UPDATE leases SET state='done' WHERE token=? AND state IN ('live','held')",
                                     (token,)).rowcount:
                raise ValueError('不可释放')


def check_execution(cards, challenges=None):
    errors = []
    for key, case in {
        'P1-X44': 'platform_is_not_a_runner_label',
        'P1-X45': 'admit_only_trusted_job_union',
        'P1-X46': 'red_uses_only_remote_failure_evidence',
        'P1-X49': 'due_check_still_red_blocks',
        'P1-X50': 'three_at_once_each_on_top_of_the_last',
        'P1-X51': 'simulate_wip_and_reserved_capacity',
        'P1-X52': 'one_atomic_lease_across_classes',
        'P1-X54': 'mixed_load_survives_lease_loss',
        'P1-X56': 'reject_same_count_different_coverage',
        'P1-X58': 'calibration_is_tied_to_one_machine',
    }.items():
        card = cards[key]
        if (case not in card['how'].get('job', []) or
                sum(case in x['green'] for x in card['how']['steps']) != 1 or
                not any(case in s for s in card.get('evidence', [])) or
                (challenges is not None and not any(m['kind'] == 'mutation' and case in m.get('how', '')
                                                    for m in challenges[key]))):
            errors.append((key, '缺资源调度作业、步骤、验收或变异', case))

    for key, names in REMOTE_CASES.items():
        c = cards['P1-' + key]
        wired = [n for s in c['how']['steps'] for n in s['green']]
        for name in names:
            if [x['name'] for x in c['cases']].count(name) != 1 or name not in wired:
                errors.append((key, name))
        if challenges is not None:
            rows = challenges.get(c['id'], [])
            if not any(x.get('kind') == 'mutation' and x.get('catches', '').startswith(key + ' ') for x in rows):
                errors.append((key, '缺部署反例'))
    if challenges is not None:
        return errors
    bind = dict(repo=1, head='H', tree='T', base='B', policy='P', phase='queue', run=7, attempt=1)
    jobs = [dict(job=n, platform=os_name, arch=cpu, pool=pool, image='V', shard='1/1',
                 lease=str(n), required=['test.rs/f']) for n, ((os_name, cpu), pool) in
            enumerate(zip(CI_POOLS, ('self-linux', 'self-mac', 'hosted')), 1)]
    rows = [dict(**bind, **{k: v for k, v in j.items() if k != 'required'}, clean=True,
                 closed=True, conclusion='success', observed=[('test.rs/f', 'passed')]) for j in jobs]
    if ci_proof_errors(bind, jobs, rows) or not ci_proof_errors(bind, jobs[:2], rows[:2]):
        errors.append('三系统正反例')
    for change in (dict(attempt=2), dict(lease='1'), dict(arch='x64'), dict(pool='hosted'),
                   dict(image='old'), dict(closed=False), dict(observed=[('test.rs/f', 'skipped')])):
        if not ci_proof_errors(bind, jobs, [rows[0], rows[1] | change, rows[2]]):
            errors.append(change)
    if [ci_width([6, x, 6], [1, 1, 2]) for x in [None, 0, 1, 2, 5]] != [0, 0, 1, 2, 3]:
        errors.append('三系统并发超额')
    return errors


def one(offline):
    required = [D / f for f in ONE] + [Path('docs/03-adr/0025-p15-process.md'), Path('docs/01-product-prd.md')]
    say('总文件都在', [str(p) for p in required if not p.is_file() or p.is_symlink() or not p.stat().st_size])
    tools = load(D / 'batch0-cards.json')['tasks']
    keyed = {c['id']: c for c in tools}
    say('第 0 批 17 张工具卡', len(tools) != 17 or sorted(TOOL_IDS ^ keyed.keys()))
    cross = [c for c in load(T / 'cross.json')['tasks'] if c['id'] in TOOL_IDS]
    mismatches = []
    for old in cross:
        tid = old['id']
        card = keyed[tid]
        for k in ('title', 'size', 'tier', 'after', 'red_cmd', 'green_cmd'):
            if old[k] != card[k]:
                mismatches.append(f'{tid}.{k}')
        projection = {'phase': 1, 'trunk': True, 'owns': [], 'needs_real': [], 'reqs': [],
                      'tests': [p for p in card['tests'] if p.endswith('.rs')]}
        for k, value in projection.items():
            if type(old.get(k)) is not type(value) or old[k] != value:
                mismatches.append(f'{tid}.{k}')
        if [spec.partition('#')[2] for spec in old['read']] != card['read']:
            mismatches.append(f'{tid}.read')
        cases = [{k: x[k] for k in ('name', 'given', 'when', 'then')} for x in card['cases']]
        if cases != old['cases']:
            mismatches.append(f'{tid}.cases')
    say('cross.json 投影与工具卡相符', len(cross) != 17 or sorted({c['id'] for c in cross} ^ TOOL_IDS) or mismatches)
    say('A 方案逐卡施工与三系统队列判定模型', check_execution(keyed))
    pairs = keyed['P1-X44']['how']['rename_pairs']
    say('X44 只登记 75 对任务文件', len(pairs) != 75 or len({a for a, b in pairs}) != 75 or
        [a for a, b in pairs if not re.fullmatch(r'docs/tasks/_p15-(?:0|1|2a|2b|3|4|5)-[a-z0-9-]+\.json', a)
         or b != a.replace('/_p15-', '/p15-')])
    old = T / '_p2-2026-12.json'
    say('二期旧卡一个字节没动', '' if old.is_file() and digest(old) == OLD_P2 else '缺文件，或者改过')
    if not offline:
        code, out = run('tools/plan.py', 'next', '--from-git')
        say('旧脚本不再派 P2- 或 P15-', f'退出码 {code}，{out[-3:]}' if code else
            [s for s in out if 'P2-' in s or 'P15-' in s][:3])
    # 除指定的说明行外，两份历史文档其余部分须保持原样。
    for name, n, terms, sha in [
            ('docs/02-architecture.md', 6, ['Phase 0–1', '02b', '为准'],
             '243d03c163dd65bd71027dc8112d301a9bdaf10db165c12e0cb93451c09ac593'),
            ('docs/03-tech-prd.md', 4, ['停止更新', '历史档案'],
             '794b2a714b506288f937a40a588be268952ca1b4542ae72d62980bdf1c09476d')]:
        lines = Path(name).read_bytes().splitlines(keepends=True)
        note = b''.join(lines[2:n]).decode('utf-8')
        say(name, [x for x in terms if x not in note] or
            ('旧正文不同' if hashlib.sha256(b''.join(lines[:2] + lines[n:])).hexdigest() != sha else ''))
    way = Path('docs/00-direction.md').read_text(encoding='utf-8')
    phases = way.partition('## 2 ')[2].partition('## 3 ')[0]
    say('方向文档改了口', '' if '| 1.5 ' in phases and '每个 PR 都要有一家审过：现在是 Cubic' in way
        and not any(old in way for old in ('不做图形界面', '不做跨进程钩子', '只用它一个')) else '还是旧话')
    say('AGENTS.md 写着第 0 批听谁的', '' if '`P1-X42` 到 `P1-X58`' in Path('AGENTS.md').read_text(encoding='utf-8') else '没写')
    say('没有“这些不审”', '' if 'ignore' not in Path('cubic.yaml').read_text(encoding='utf-8') else 'cubic.yaml 里有 ignore')
    return tools, pairs


def mappings(cards, items):
    old = load(D / 'old-ids.json')
    checks = {f'GEN-{n:02d}.{i}' for n in range(1, 21) for i in range(1, 6)}
    targets = {key: {x['id'] for x in items if key in x['sources']} for key in checks}
    covered = {x['id']: {c['id'] for c in cards if x['id'] in c.get('covers', [])} for x in items}
    for label, key, expected in [
            ('旧120条', '旧编号', {f'{n:02d}' for n in range(1, 121)}),
            ('旧规划的GEN01到10', '旧编号', {f'旧 GEN-{n:02d}' for n in range(1, 11)}),
            ('100项要求', '编号', checks),
            ('二期17张卡', '旧卡', {t['id'] for t in load(T / '_p2-2026-12.json')['tasks']}),
            ('三期步骤', '旧步骤', set('P3-0 16 17 18 19 20 21 22a 22b 22c 23 P3-17'.split()))]:
        rows = old[label]
        offenders = []
        for i, x in enumerate(rows, 1):
            action = x['处置'].strip()
            reason = (x.get('原因') or x.get('原因和照用什么') or '').strip()
            required = not (action.startswith('推迟') or action == '留在三期')
            links, refs = x['新卡'], x['条目']
            source = x[key] if label == '100项要求' else x.get('对到的要求')
            if (x[key] not in expected or not action or not reason or not isinstance(links, list)
                    or not isinstance(refs, list) or len(set(refs)) != len(refs) or set(refs) - covered.keys()
                    or (required and (not links or not refs))
                    or (label in ('100项要求', '旧120条') and targets.get(source) != set(refs))
                    or links != sorted({card for item in refs for card in covered[item]})):
                offenders.append(f'{label} 第{i}行 {x[key]}')
        say(f'old-ids.json {label} 处置、原因、条目、新卡', offenders or
            ('数量不符或重复' if len(rows) != len(expected) or {x[key] for x in rows} != expected else ''))


def experience(cards):
    spec = (D / '04-testing.md').read_text(encoding='utf-8')
    rows = [line.strip('|').split(' | ') for line in spec.splitlines() if line.startswith('| UX')]
    scenes = {x['id']: x for x in load(T / '_p15-scenes.json')['scenes']}
    bad_links, bad_gates = [], []
    challenges = load(T / '_p15-challenges.json')['challenges']
    def tags(text):
        return set(re.findall(r'(?<![A-Za-z0-9_])UX[0-9]{2}(?![A-Za-z0-9_])', text))
    due = dict(zip((f'UX{i:02}' for i in range(1, 9)), ('1', '1', '1', '2B', '2A', '4', '1', 'B')))
    if len(rows) != len(due) or {r[0].strip() for r in rows} != due.keys():
        bad_links.append('应有且仅有 UX01 至 UX08')
    for row in rows:
        if len(row) != 5:
            bad_links.append('列数不对')
            continue
        tag, stage, ref, scene, text = map(str.strip, row)
        key, _, name = ref.partition('/')
        card, s = cards.get(key, {}), scenes.get(scene, {})
        steps = card.get('how', {}).get('steps', [])
        if (stage != due.get(tag) or not text or ref not in s.get('cases', [])
                or tag not in tags(s.get('evidence', ''))
                or not any(c['name'] == name and tag in tags(c['then']) for c in card.get('cases', []))
                or not any(name in step['green'] and tag in tags(step['do']) for step in steps)):
            bad_links.append((tag, ref, scene))
    say('体验场景、用例、施工单与场景证据相连', bad_links)
    for gate, key in zip(('1', '2A', '2B', '3', '4', 'A', 'B'), ('X06', 'X09', 'X13', 'X17', 'X21', 'X24', 'X25')):
        evidence = ' '.join(cards.get('P15-' + key, {}).get('evidence', []))
        want = set(due) if gate in ('A', 'B') else {
            tag for tag, start in due.items() if start in STAGES[:STAGES.index(gate) + 1]}
        if tags(evidence) != want or not all(k in evidence for k in ('候选', '观测', 'eval')):
            bad_gates.append(key)
        window = {'A': 'UX08 前 72 小时', 'B': 'UX08 满 168 小时'}.get(gate)
        if window and window not in evidence:
            bad_gates.append(key + ' 观察期不符')
        if not any(x.get('when') == 'batch' and 'UX' in x.get('how', '') and '判卷' in x['how']
                   for x in challenges.get('P15-' + key, [])):
            bad_gates.append(key + ' 缺批末反例')
    for key in ('P1-X56', 'P15-D05', 'P15-X06', 'P15-X09'):
        card = cards.get(key, {})
        evidence = card.get('notes', '') if key == 'P15-X09' else ' '.join(c['then'] for c in card.get('cases', []))
        if not re.search(r'(?<![A-Za-z0-9_])judge --all --stage 1(?![A-Za-z0-9_])', evidence):
            bad_gates.append(key)
    say('批末验收的体验、观测与题集判卷', bad_gates)


# 规划期的固定样本判卷。输入为已经按 §13.4 验过的每次毫秒数或逐对差。
# 不证明端点、分组和时钟有效。超时降级使用当次配置，不属于固定上限。
SP_LIMITS = {
    'UX01.hot': 200, 'UX01.cold': 500, 'UX01.web.hot': 800, 'UX01.web.cold': 1500,
    'UX02': 800, 'UX03': 2000, 'UX04.two': 1100, 'UX04.two.delta': 300,
    'UX04.full': 1500, 'UX04.full.delta': 700, 'UX05': 1200, 'UX05.delta': 400,
    'UX06.off': 800, 'UX06.hot': 1300, 'UX06.hot.delta': 500, 'UX06.cold': 4300, 'UX06.cold.delta': 3500,
    'UX07': 20, 'UX08.a': 800, 'UX08.week': 800, 'UX08.day': 800, 'UX08.delta': 100,
    'CA01.delta': 1500, 'CA02': 3000, 'CA02.delta': 3000,
    'CA03.1': 2000, 'CA03.4': 4000, 'CA03.8': 6000, 'CA03.20': 12000,
}


def judge_group(key, runs):
    """保留每轮 P95 的中位数，同时核合并 P95。长跑只收对应长度的一轮。"""
    hours = {'UX08.a': 72, 'UX08.week': 168, 'UX08.day': 24, 'UX08.delta': 24}.get(key)
    if key not in SP_LIMITS or len(runs) != (1 if hours else 3):
        raise ValueError(key)
    ranks = []
    for run in runs:
        n = len(run)
        if (n != hours if hours else n < 20) or any(
                type(v) is not int or (v < 0 and not key.endswith('.delta')) for v in run):
            raise ValueError(key)
        ranks.append(sorted(run)[(95*n-1)//100])
    value = sorted(ranks)[len(ranks)//2]
    pooled = sorted(v for run in runs for v in run)
    overall = pooled[(95*len(pooled)-1)//100]
    return value, max(value, overall) <= SP_LIMITS[key]



def check_trace(kind, events):
    """只判两份固定夹具的外部记录，不执行任务，也不能代替产品验收。"""
    if kind == 'direct':
        if events != ['submit', 'main', 'visible']:
            raise ValueError('短问多走了一步或没有可见回答')
        return
    if kind != 'batch':
        raise ValueError(kind)
    pending, busy, done, extra = set(range(100)), set(), set(), set()
    faults = {17, 51, 96}
    limit = 4
    lowered = False
    for action, item in events:
        if type(item) is not int:
            raise ValueError(item)
        if action == 'limit' and item == 2 and not lowered and len(busy) == 4:
            limit, lowered = 2, True
        elif action == 'start' and item in pending and len(busy) < limit:
            pending.remove(item)
            busy.add(item)
        elif action == 'done' and item in busy:
            busy.remove(item)
            done.add(item)
        elif action == 'inspect' and item in done & faults and item not in extra:
            extra.add(item)
        else:
            raise ValueError((action, item))
    if not lowered or pending or busy or extra != faults:
        raise ValueError('有漏项、漏补查或未压到并发上限')


def trace_examples():
    small = ['submit', 'main', 'visible']
    batch = [('start', i) for i in range(4)] + [('limit', 2)]
    batch += [('done', i) for i in (3, 1, 0, 2)]
    for i in range(4, 100, 2):
        batch.extend([('start', i), ('start', i+1), ('done', i+1), ('done', i)])
    batch.extend([('inspect', i) for i in (17, 51, 96)])
    check_trace('direct', small)
    check_trace('batch', batch)
    wrong = [('direct', [*small[:1], step, *small[1:]]) for step in ('plan', 'tool', 'child')]
    wrong += [('batch', row) for row in (
        batch[:7] + [('start', 4)] + batch[7:], batch[:-1], batch + [('inspect', 17)],
        batch[:-1] + [('inspect', 42)], batch[:9] + [('inspect', 96)] + batch[9:],
        batch[:-5] + batch[-4:], batch + [('done', 99)])]
    for name, events in wrong:
        try:
            check_trace(name, events)
        except ValueError:
            continue
        raise ValueError(f'{name} 错例未检出')


# 《04》13.4.7 的独立预期。不能从被测运行的实收文件枚举应交项。
JOB_CASES = {
    'J01': 'P15-X34/steer_and_queue_in_a_real_terminal',
    'J02': 'P15-X01/process_tree_is_clean_after_kill',
    'J03': 'P15-X04/engine_dies_midway_then_goes_on',
    'J04': 'P15-X07/browser_dies_midway_is_not_repeated',
    'J05': 'P15-X35/a_connected_service_lives_in_the_box_and_leaves_nothing',
    'J06': 'P15-X41/script_calls_go_through_every_gate',
    'J07': 'P15-X44/chat_big_ask_becomes_one_planned_task',
    'J08': 'P15-X44/a_helper_ends_and_the_parent_hears_once',
    'J09': 'P15-X43/folder_of_thirty_contracts_one_step_each',
    'J10': 'P15-X49/two_bought_companies_change_the_plan',
    'J11': 'P15-X43/forty_quotes_two_letters',
    'J12': 'P15-X10/a8_parent_and_two_children_come_back',
    'J13': 'P15-X45/broken_flow_is_saved_and_later_published',
    'J14': 'P15-X16/overload_queues_with_reasons',
    'J15': 'P15-X50/gateway_chat_steers_the_same_way',
    'J16': 'P15-D14/one_agent_or_a_team_on_the_same_money',
}
JOBS = {
    '1': ('SP01', 'OS01', 'OS04'),
    '2A': ('OS02', 'OS03', 'DW06'),
    '2B': ('RT01 RT02 RT03 CA05', 'RT04 DW01 DW02', 'DW04 DW05', 'DW03 DW07',
           'DW06', 'CA01 CA02 CA03 CA04 CA05 CA06 CA07 CA08'),
    '3': ('DW08', 'OS05 OS06'),
    '4': ('LD01',),
    'A': ('EQ01',),
    'B': (),
}


def roster(stage):
    if stage not in JOBS:
        raise ValueError(stage)
    items = {}
    for first, groups in JOBS.items():
        for group in groups:
            items[f'J{len(items)+1:02}'] = (first, group)
        if first == stage:
            return items


# 规划期的附表。提供者是到期实跑所需能力，不能写回作者的 after 或原例的 by。
JOB_TARGETS = {
    # 原例和首门由 JOB_CASES、roster 提供。J14 的三部分分别派发。
    'J01': ('scenarios/outer_x34', 'D31 R05 S04 B38', 'linux'),
    'J02': ('scenarios/harness', 'E08', 'linux macos windows'),
    'J03': ('scenarios/os_container_limits_scenes', 'E10', 'linux'),
    'J04': ('scenarios/pack_scenes', 'T12', 'linux macos'),
    'J05': ('joint/outer_x35', 'C01', 'linux macos windows'),
    'J06': ('joint/outer_x41', 'T34 R44', 'linux macos windows'),
    'J07': ('scenarios/outer_x44', 'M21 M36 M39 R33', 'linux macos windows'),
    'J08': ('joint/outer_x44', 'A06 M22 R36', 'linux macos windows'),
    'J09': ('joint/outer_x43', 'R33 F17', 'linux macos windows'),
    'J10': ('joint/outer_x49', 'M30 M36', 'linux macos windows'),
    'J11': ('scenarios/outer_x43', 'R33 R44 T34 F17', 'linux macos windows'),
    'J12': ('scenarios/graph_scenes', 'A04 A05 A06 M21 R05 D31', 'linux'),
    'J13': ('scenarios/outer_x45', 'W17', 'linux macos windows'),
    'J14/OS05': ('scenarios/load_scenes', 'C13', 'linux macos'),
    'J14/OS06': ('scenarios/load_scenes', 'C28', 'windows'),
    'J14/UX04': ('scenarios/load_scenes', 'D31 R05', 'linux'),
    'J15': ('scenarios/outer_x50', 'D32 S24 S37', 'linux'),
    'J16': ('evals/test_four_ways.py', 'D14 D07', 'linux'),
}


# 同一 J 编号的三个独立入口各有自己的反例，按 §13.4.7 精确核对。
JOB_FAULT_BY_PART = {
    'J14/OS05': '断线后回退本地执行',
    'J14/OS06': '取消后仍迟写',
    'J14/UX04': '后台已提前结束仍声称满载，或满载首字 1501 ms、配对增量 701 ms 仍判通过，或漏拒 801→1501',
}


def job_manifest(spec):
    """生成独立发现清单。缺表项由 job_plan_errors 和 dynamic 报错。"""
    due = roster('B')
    goals = {}
    for line in spec.splitlines():
        if line.startswith('| J') and line[3:5].isdigit():
            row = line[2:-2].split(' | ')
            if len(row) == 6:
                goals[row[0]] = row[4:]
    rows = []
    for name, (target, providers, systems) in JOB_TARGETS.items():
        tag, _, part = name.partition('/')
        goal, negative = goals.get(tag, ('', ''))
        if tag == 'J14':
            fault = JOB_FAULT_BY_PART[name]
            negative = fault if part + ' ' + fault in negative.split('；') else ''
        path = target if target.endswith('.py') else 'tests/'+target.replace('/', '/tests/')+'.rs'
        rows.append(dict(suite='batch', id=tag, part=part or 'all', owner=JOB_CASES[tag].split('/')[0],
                         providers=['P15-'+k for k in providers.split()], file=path,
                         selector='test_'+name.lower().replace('/', '_'), systems=systems.split(),
                         first_due=due[tag][0], requires=part or due[tag][1], goal=goal,
                         negative=negative, evidence_schema='job-v2'))
    return rows


def job_plan_errors(rows, cards, challenges):
    expected = {(j, 'all') for j in roster('B') if j != 'J14'}
    expected.update(('J14', part) for part in ('OS05', 'OS06', 'UX04'))
    errors = []
    if len(rows) != len(expected) or {(x['id'], x['part']) for x in rows} != expected:
        errors.append('批验子项不齐')
    seen = set()
    for x in rows:
        tag, owner, test = x['id'], x['owner'], x['selector']
        card = cards.get(owner, {})
        if tag == 'J14':
            part = x['part']
            fault = JOB_FAULT_BY_PART.get(tag + '/' + part)
            note = card.get('notes', '').partition(test + ' 在 ')[2].split('另读', 1)[0]
            if (not fault or test != 'test_j14_' + part.lower() or x['negative'] != fault
                    or '。先拦' + fault + '。' not in note
                    or not any(test + ' ' + fault in s['do'] and JOB_CASES[tag].split('/')[1] in s['green']
                               for s in card.get('how', {}).get('steps', []))
                    or not any(test + ' ' + fault in h.get('how', '') and h.get('when') == 'batch'
                               for h in challenges.get(owner, []))):
                errors.append('J14 分项反例不符 ' + part)
        stages = STAGES[:STAGES.index('5' if x['first_due']=='A' else x['first_due'])+1]
        if (not x['negative'] or not x['goal'] or test in seen or x['file'] not in card.get('tests', [])
                or not x['providers'] or any(cards.get(k, {}).get('stage') not in stages or
                                             cards[k].get('optional') for k in x['providers'])
                or not x['systems'] or set(x['systems']) - set(card.get('os', ['linux', 'windows']))
                or not any(test in s['do'] and JOB_CASES[tag].split('/')[1] in s['green']
                           for s in card.get('how', {}).get('steps', []))
                or not any(test in h.get('how','') and h.get('when')=='batch' for h in challenges.get(owner, []))):
            errors.append(tag+' 派单或运行登记不符')
        seen.add(test)
    return errors


def judge_job_runs(stage, manifest, rows):
    """对账独立测试发现与离线执行样本。实测身份、原始记录和授权另验。"""
    due = roster(stage)
    expected = {(x['file'], x['selector'], system) for x in manifest if x['id'] in due
                for system in x['systems']}
    return expected != {(f, test, system) for f, test, system, status in rows if status == 'pass'} or len(rows) != len(expected)


def judge_receipts(stage, binding, rows, paid):
    """仅演示已核实的单组输入如何对账。真实门另验原始记录、来源、授权和适用条件。"""
    due = roster(stage)
    wanted = {tag+'/'+k for tag, (_, req) in due.items() for k in req.split()}
    if 'J14' in due:
        wanted.add('J14/UX04')
    if (not isinstance(binding, tuple) or len(binding) != 4 or
            any(type(x) is not str or not x.strip() for x in binding) or type(paid) is not bool):
        raise ValueError('缺少候选、包标记、夹具版本、运行标识或授权依据')
    seen, errors = set(), set()
    for name, actual, status in rows:
        expected = 'disclosed' if name == 'J16/EQ01' and not paid else 'pass'
        if name in seen or actual != binding or status != expected:
            errors.add(name)
        seen.add(name)
    return errors | (wanted ^ seen)


def contract_errors(spec):
    """独立核毫秒阈值及对应表述。删项不能同时消掉边界测试。"""
    limits = {
        'UX01': ('热 200、冷 500', '网页热 800、冷 1500'),
        'UX02': ('到首字 800',),
        'UX03': ('前台 2000', '并行图亦 2000', '仍限 2000'),
        'UX04': ('首字 ≤1100 且配对增量 ≤300', '满载 ≤1500 且增量 ≤700'),
        'UX05': ('首字 ≤1200', '多 ≤400'),
        'UX06': ('对照仍限 800', '暖增量 ≤500、冷增量 ≤3500', '绝对值各 ≤1300、4300'),
        'UX07': ('P95 ≤20',),
        'UX08': ('P95 ≤800', '首、末两日各 ≤800', '末减首的 P95 ≤100'),
        'CA01': ('增量 P95 ≤1500 ms',),
        'CA02': ('可派活 ≤3000 ms', '增量 P95 ≤3000 ms'),
        'CA03': ('各 ≤2、4、6、12 秒', '各增 ≤128、256、384、768 MiB'),
    }
    errors = []
    for key, parts in limits.items():
        rows = [s for s in spec.splitlines() if s.startswith(('| **'+key+'** ', '| '+key+' ')) and
                (s.startswith('| **') or s.count('|') == 3)]
        if len(rows) != 1 or any(not re.search(re.escape(x)+r'(?![\d.])', rows[0]) for x in parts):
            errors.append(key+' 固定线与表述不符')
    # 独立取文档固定线，按键名比对。CA03 由秒转毫秒。
    expected = {}
    order = {'UX01': 'hot cold web.hot web.cold', 'UX04': 'two two.delta full full.delta',
             'UX06': 'off hot.delta cold.delta hot cold', 'UX08': 'a week day delta',
             'CA03': '1 4 8 20'}
    for key, parts in limits.items():
        values = [int(x) for x in re.findall(r'\d+', ' '.join(parts).replace('P95', ''))]
        if key == 'UX08':
            values.insert(1, values[1])
        if key == 'CA03':
            values = [v*1000 for v in values[:4]]
        if key in order:
            for suffix, v in zip(order[key].split(), values, strict=True):
                expected[key+'.'+suffix] = v
        else:
            expected[key] = values[0]
            if key in ('UX05','CA02'):
                expected[key+'.delta'] = values[1]
            if key == 'CA01':
                expected[key+'.delta'] = expected.pop(key)
    return errors + [k+' 判卷上限' for k in sorted(set(expected) | set(SP_LIMITS))
                     if k not in expected or type(SP_LIMITS.get(k)) is not int or SP_LIMITS[k] != expected[k]]





# PG 与 J01–J16 和原题分别发现、分别交证据。providers 约束实跑，不能阻止先写红例。
PG_STAGES = ('1','2A','2B','3','4','A','B')
# selector, first gate, owner, target, live dependencies, systems, groups, red control
PG_ROWS = (
    ('pg01_base','1','X34','scenarios','B11 B20 B24 B38 D31 M05','linux','clean cached','漏算工具参数'),
    ('pg01_catalog','2A','X41','scenarios','B30 T04 T05 T06 D06 C02 D31','linux','A B C D','目录超额一字节'),
    ('pg01_full','4','X46','scenarios','D32 B30 T05 T06 M31 M39 N05 N23 S20 S37 W17 M16','linux','A B C D','删掉一个未命中组'),
    ('pg02_light','2B','X44','scenarios','D07 M20 M21 M36 M39 R33 T34 R44 A06 V07','linux','chat submit','六个小文件开团队'),
    ('pg03_branch','2B','X49','joint','D07 F17 F26 R31 R33 M21 M22 M30 M39 A05 A06 T34 R44 V13 R06 R25 R38 T05 D31 W01 W21 L08 M36','linux','exception review tool_entry child_entry dynamic_entry durable_wait','重跑已完成的九十八项'),
    ('pg03_reuse','3','X45','scenarios','D09 W17 W18 F26 R33 R06 R25 R38 W04 W15 W16 W02 M39','linux macos windows','draft publish pinned_flow','草稿继承上次授权'),
    ('pg04_cold','2A','X35','joint','C01 C02 C03 B30 T04 T05 T06 D31 T12 T35','linux windows','mcp skill browser','短问等待失联服务'),
    ('pg04_vendor','2B','X43','joint','M08 M14 M23 M25 M36 D07 B32 V13 T11','linux windows','deny allow','按价格扩大外发范围'),
    ('pg04_remote','3','X45','joint','R29 C13 C28 D31','linux windows','provider remote','无关故障改写主模型'),
    ('pg04_memory','4','X46','joint','N05 N23 D10 K07 D31 K12 T06','linux macos','irrelevant required','漏掉必需偏好'),
    ('pg05_release','2B','X44','joint','A05 A06 R31 R33 B32 M31 M39 D07','linux','finish cancel keep','旧助手迟写新一轮'),
    ('pg05_chat','4','X50','scenarios','S37 S20 D32 N05 N23 R31 A05 M31','linux','same fresh','换进程伪造回落'),
    ('pg06_near','2A','X41','joint','D06 B30 T04 T05 T06 K03 K04','linux windows','zh en','同名错源仍得分'),
    ('pg01_paired','A','D14','evals/test_four_ways.py','D14 D06 D07 D09 D10 D32 S37 W17 M21 M39 R33 T05 T06','linux','A B C D','补跑替换失败样本'),
)


ENTRY_INNER = (
    ('R06', 'PG03', 'same_id_runs_once', '命令异源'),
    ('R06', 'PG03', 'slow_command_waits_for_the_first', '异源等待'),
    ('R25', 'PG03', 'every_sample_parses_and_round_trips', 'task.submit.graph'),
    ('R38', 'PG03', 'session_submit_is_bound_to_itself', '伪造 kind'),
    ('R33', 'PG03', 'named_way_skips_planning', '零额外规划'),
    ('M39', 'PG03', 'find_tool_lists_flows', '精确版本'),
    ('A06', 'PG03', 'three_parallel_researchers_ask_nothing', '单步子任务'),
    ('D07', 'PG03', 'simple_task_given_a_team_scores_zero', '入口与 RT'),
    ('D09', 'PG03', 'graph_check_is_the_judge', '仅分歧'),
    ('W18', 'PG03', 'flow_tool_is_not_on_by_default', 'v3'),
)
PG_INNER = ENTRY_INNER + (
    ('B20', 'PG01', 'prompt_token_budget', 'opening_wire_bytes'),
    ('B24', 'PG06', 'skill_list_truncated_with_count', 'compact_skills'),
    ('B30', 'PG04', 'pick_panics_shows_everything', 'no_boundary_denies'),
    ('T04', 'PG01', 'named_tool_never_hidden', 'named_overflow'),
    ('T05', 'PG01', 'real_assembly_hides_a_big_group', 'prefix_cap'),
    ('T06', 'PG06', 'short_list_injects_nothing', 'intermediate_skills'),
    ('T11', 'PG04', 'text_only_model_can_still_view', 'image_recipient_gate'),
    ('T35', 'PG04', 'role_with_only_the_narrow_tool', 'inner_after_pick_fault'),
    ('C01', 'PG04', 'shared_server_one_process', 'slow_peer_does_not_hold_other_keys'),
    ('C02', 'PG04', 'no_cache_waits_10s_in_total', 'cold_chat_never_joins_listing'),
    ('C03', 'PG04', 'remote_connects_in_background', 'background_refresh_does_not_occupy_another_peer'),
    ('F17', 'PG03', 'container_retry_redoes_only_failed', 'retry_two_of_one_hundred_only'),
    ('R31', 'PG05', 'chat_gets_the_result_with_the_ending', 'delivered_result_does_not_change_next_turn'),
    ('R33', 'PG02', 'list_of_ten_becomes_plan', 'untrusted_light_hint_does_not_skip_checks'),
    ('A05', 'PG05', 'parent_end_cancels_unkept_children', 'retry_end_does_not_cancel_detached_work'),
    ('A06', 'PG05', 'waiting_reports_every_30_seconds_and_holds_no_slot', 'wait_ends_with_no_live_subscription'),
    ('R29', 'PG04', 'one_provider_down_is_not_offline', 'provider_probe_cannot_stall_local_work'),
    ('N23', 'PG04', 'unanswered_turn_is_sent_again', 'late_turn_cannot_attach_to_next_message'),
    ('N05', 'PG04', 'unrelated_message_injects_nothing', 'greeting_skips_optional_sources_only'),
    ('M08', 'PG04', 'other_vendor_takes_over_only_when_named', 'PG04'),
    ('M14', 'PG04', 'seeing_prefers_the_same_key_then_cheaper', 'PG04'),
    ('M21', 'PG02', 'your_numbers_move_the_lines', '5/6/8/9'),
    ('M22', 'PG03', 'planner_is_told_who_and_what_is_available', '4096'),
    ('M23', 'PG04', 'chooser_that_only_ranks_tools_leaves_models_alone', 'PG04'),
    ('M25', 'PG04', 'without_a_fallback_it_never_changes_vendor', 'PG04'),
    ('M31', 'PG01', 'split_shares_usage_by_bytes', 'PG01'),
    ('M36', 'PG05', 'five_quotes_are_read_in_parallel_by_one_agent', 'RT01'),
    ('M39', 'PG02', 'chat_hands_big_work_over', 'Script'),
    ('M20', 'PG02', 'short_plain_ask_needs_no_model', '签字后发送'),
    ('V13', 'PG04', 'two_votes_with_one_model_asks_once', '撤权'),
    ('B32', 'PG04', 'your_chooser_is_asked_in_a_chat_too', '排序'),
    ('T05', 'PG04', 'use_tool_offered_when_hidden_or_make_tool', '热缓存'),
    ('B30', 'PG01', 'hidden_tool_absent_from_request_and_prompt', '31000'),
    ('T06', 'PG06', 'no_vectors_means_the_word_order', '100'),
    ('G05', 'PG01', 'asked_types_exist', 'prefix_cap'),
    ('G06', 'PG02', 'asked_types_exist', 'WayFacts'),
    ('D31', 'PG01', 'over_the_line_is_said_not_blocked', '24576'),
    ('D06', 'PG06', 'four_tool_numbers_are_apart', '17/20'),
    ('D07', 'PG02', 'simple_task_given_a_team_scores_zero', '5/6/8/9'),
    ('D09', 'PG03', 'graph_check_is_the_judge', '授权'),
    ('D10', 'PG04', 'other_project_leak_fails_the_task', '偏好'),
    ('D32', 'PG01', 'the_program_accepts_it', '同实例'),
    ('D14', 'PG01', 'bank_can_tell_when_a_team_helps', '54/60'),
)


def progressive_manifest():
    rows = []
    for key, first, author, target, deps, systems, groups, fault in PG_ROWS:
        file = target if target.endswith('.py') else 'tests/'+target+'/tests/outer_'+author.lower()+'.rs'
        rows.append(dict(suite='selection', id=key[:4].upper(), part=key[5:], owner='P15-'+author,
                         providers=['P15-'+c for c in deps.split()], file=file, selector='test_'+key,
                         systems=systems.split(), first_due=first, groups=groups.split(), negative=fault,
                         evidence_schema='job-v2'))
    return rows


def progressive_errors(cards, challenges, spec):
    problems = list(fault_errors(cards, challenges, True))
    expected = []
    for row in progressive_manifest():
        test, owner, due = row['selector'], row['owner'], row['first_due']
        card = cards.get(owner, {})
        allowed = STAGES[:STAGES.index('5' if due == 'A' else due)+1]
        expected.append([test, due, owner, ' '.join(row['providers']), ' '.join(row['systems']),
                         ' '.join(row['groups']), row['negative']])
        if (card.get('stage') != allowed[-1] or row['file'] not in card.get('tests', [])
                or set(row['systems']) - set(card.get('os', ['linux','windows']))
                or any(cards.get(p, {}).get('stage') not in allowed or cards[p].get('optional')
                       for p in row['providers'])
                or test not in card.get('notes','')
                or not any(test in s['do'] and s['green'] for s in card.get('how',{}).get('steps',[]))
                or not any(test in h.get('how','') and row['negative'] in h['how']
                           and h.get('when')=='batch' for h in challenges.get(owner,[]))):
            problems.append(test)
    table = [line[2:-2].split(' | ') for line in spec.splitlines() if line.startswith('| test_pg')]
    if table != expected or len({r[0] for r in expected}) != 14:
        problems.append('PG 入口、首门、提供者、系统、分组或反例漂移')
    for key in ('P1-X44','P1-X49','P1-X56'):
        if 'progressive_manifest' not in cards.get(key,{}).get('notes',''):
            problems.append(key+' 未接渐进选择')
    for stage, key in zip(PG_STAGES, ('X06','X09','X13','X17','X21','X24','X25')):
        owner = 'P15-'+key
        card = cards.get(owner,{})
        count = sum(PG_STAGES.index(r['first_due']) <= PG_STAGES.index(stage)
                    for r in progressive_manifest())
        mark = f'累计 {count} 个入口'
        if (mark not in card.get('notes','')
                or not any(mark in c['then'] for c in card.get('cases',[]))
                or not any(mark in s['do'] and 'progressive_manifest' in s['do']
                           for s in card.get('how',{}).get('steps',[]))
                or not any('progressive_manifest' in h.get('how','') and h.get('when')=='batch'
                           for h in challenges.get(owner,[]))):
            problems.append(owner+' 未核累计组')
    section = spec.partition('### 13.6 渐进式选择的跨模块验收')[2].split('## 14 每次留什么记录')[0]
    for n,label in enumerate(('能力增长','防止多做','按缺口升级','故障隔离','复杂转简单','相似能力'),1):
        if section.count(f'**PG{n:02}　{label}。**') != 1:
            problems.append(label+' 缺验收')
    for limit in ('≤16384','≤24576','≤31600','≤8192','1000/200/30/100','5/6/8/9',
                  '≥17/20','≥54/60','8/8','400 次计划尝试','保留','拒跑记录'):
        if limit not in section:
            problems.append('PG 判据缺 '+limit)
    faults = {}
    for key, tag, name, mark in PG_INNER:
        owner = 'P15-'+key
        card = cards.get(owner,{})
        hit = [c for c in card.get('cases',[]) if c['name']==name and c.get('expect')!='pass']
        entry = (key, tag, name, mark) in ENTRY_INNER
        bound = False
        for h in challenges.get(owner, []):
            if h.get('when') != 'pr' or h.get('kind') != 'mutation':
                continue
            header, _, fault = h.get('how', '').partition('。')
            labels = header.split()
            if not labels or labels[-1] != name or not fault.strip():
                continue
            tags = re.findall(r'\bPG[0-9]{2}\b', header)
            if tag in tags and ('四入口' in labels) == entry:
                bound = True
                normalized = re.sub(r'[\W_]+', '', fault)
                if normalized:
                    faults.setdefault((owner, name), set()).add(normalized)
        if (len(hit)!=1 or mark not in str(hit[0])
                or not any(name in s['green'] for s in card.get('how',{}).get('steps',[]))
                or not bound):
            problems.append(owner+' 缺内环或独立变异 '+name)
    for owner, name in PG_SIBLINGS.items():
        if len(faults.get((owner, name), ())) < 2:
            problems.append(owner+' 同题变异缺失或重复 '+name)
    for part, groups in (('branch','tool_entry child_entry dynamic_entry durable_wait'),('reuse','pinned_flow')):
        job = 'test_pg03_'+part
        row = next((r for r in progressive_manifest() if r['selector']==job),None)
        if not row or not set(groups.split()) <= set(row['groups']):
            problems.append(job+' 入口分组不全')
            continue
        owner = row['owner']
        card = cards.get(owner, {})
        if (groups not in card.get('notes','') or not any(job in s['do'] and '空白会话' in s['do'] for s in card.get('how',{}).get('steps',[]))
                or not any(job in h.get('how','') and groups in h['how'] and h.get('when')=='batch' for h in challenges.get(owner,[]))
                or any(code not in section for code in groups.split())):
            problems.append(owner+' 四入口不能独立收件')
    for part, author, probes in (
        ('branch','X49',{'tool_entry':('五份','冲突写','无图'),'child_entry':('单步子任务','父取消不投递'),
                         'dynamic_entry':('What::Graph','仅分歧','同版双票','零额外规划','旧版本','重投','未知动作'),
                         'durable_wait':('断电','待签字','最多一次','无有效批准')}),
        ('reuse','X45',{'pinned_flow':('v3','v4','撤权','自动改跑','缺参')}),
    ):
        for group, terms in probes.items():
            prefix = '- '+author+' 的 '+chr(96)+group+chr(96)+'。'
            lines = [line for line in section.splitlines() if line.startswith(prefix)]
            if len(lines)!=1 or not all(t in lines[0] for t in terms):
                problems.append(group+' 真实入口判据缺失')
    for key, tag, name, mark in ENTRY_INNER:
        c = cards.get('P15-'+key,{})
        if not any('。入口' in s.get('do','') and name in s.get('green',()) for s in c.get('how',{}).get('steps',[])):
            problems.append(key+' 未在对应步骤实施四入口对照 '+name)
    return problems


PG_SIBLINGS = {
    'P15-D07': 'simple_task_given_a_team_scores_zero',
    'P15-D09': 'graph_check_is_the_judge',
    'P15-B32': 'your_chooser_is_asked_in_a_chat_too',
}


FAULT_SEALS = {
    'R15-D07-1': ('P15-D07', 'simple_task_given_a_team_scores_zero', 'cd00ded50305f68bbd598eb3808f2a4ec518a6e8712d52d95cd3555d710b6408'),
    'R15-D07-2': ('P15-D07', 'simple_task_given_a_team_scores_zero', '34a37feda661e4e236e29b64f6a26e96754094c3c8d38d9b7d64d8829f081440'),
    'R15-D09-1': ('P15-D09', 'graph_check_is_the_judge', 'd784972c45012dee89fcfa391c38bd6948ed3a765b87b872e748763f53720b06'),
    'R15-D09-2': ('P15-D09', 'graph_check_is_the_judge', '280f22000b42ee6cee0797b2330a705b3eb17226da4286bcae2c66f303f33ded'),
    'R15-B32-1': ('P15-B32', 'your_chooser_is_asked_in_a_chat_too', '62030823b2041b22691181cb8d55b9aed12757ed25524cbf25aebb1314923b06'),
    'R15-B32-2': ('P15-B32', 'your_chooser_is_asked_in_a_chat_too', '02a07b4887ef3e737ed3e631b176b4862e87233b1c30ea8df648e0b7b65afff0'),
    'R15-G08-1': ('P15-G08', 'upgraded_schema_equals_fresh_schema', 'f95d13bddad790ae15020f941d0a8de7c2df81081d817ce3ac31da4ea1b86cd9'),
    'R15-R08-1': ('P15-R08', 'same_request_id_makes_one_run', '75bc975b1bd51d449a1dd51979f7c3b25316a2810155b93e0dd2831af60f6ffd'),
    'R15-L08-1': ('P15-L08', 'same_command_twice_is_one_ask', '36ebd5b0f25b58e7d8897e236371a0d67ef2f5ba7c59e7c897e7d698bfcbca8a'),
    'R15-R38-1': ('P15-R38', 'cut_between_the_click_and_the_run', '1f89a0a8a03593631850bffd31dea66c777951755fe2898ae65f076efa93922b'),
    'R15-S38-1': ('P15-S38', 'app_sees_only_what_it_started', '427f26cbfee24768b36442db29c65c835587d718c556bb72db48d7c3c2a40d26'),
    'R15-S40-1': ('P15-S40', 'removed_app_is_cut_at_once', 'c5cf91343f845886def6dd531954ae1d0bc55fc74476aae1e4832bca090a2afa'),
    'R15-X50-1': ('P15-X50', 'narrow_token_meets_every_command', '16788e555445d046a2bb54c8e335aa33448a5654a47cf26a31b8ac47fd482451'),
}

def fault_errors(cards, challenges, selection):
    for fault, (owner, name, expected) in FAULT_SEALS.items():
        if (owner in PG_SIBLINGS) != selection:
            continue
        card = cards.get(owner, {})
        cases = [c for c in card.get('cases', ()) if c.get('name') == name]
        steps = [s for s in card.get('how', {}).get('steps', ()) if name in s.get('green', ())]
        matches = 0
        for test in challenges.get(owner, ()):
            if name not in test.get('how', ''):
                continue
            fields = [fault, owner, cases, steps, test]
            raw = json.dumps(fields, sort_keys=True, ensure_ascii=False).encode()
            matches += hashlib.sha256(raw).hexdigest() == expected
        if len(cases) != 1 or len(steps) != 1 or matches != 1:
            yield owner + ' 独立反例、行为或步骤偏离受审版本 ' + fault


def check_progressive_siblings(cards, challenges, spec):
    for key, name in PG_SIBLINGS.items():
        rows = challenges.get(key, [])
        indexes = [i for i, h in enumerate(rows)
                   if h.get('how', '').startswith('PG') and name in h['how']]
        if len(indexes) != 2:
            yield key+' 缺同题独立变异对照'
            continue
        for i, j in (indexes, indexes[::-1]):
            header = rows[i]['how'].partition('。')[0]
            body = rows[j]['how'].partition('。')[2]
            clone = {**rows[i], 'how': header+'。'+body}
            wrong = {**rows[i], 'how': 'PG99 '+name+'。'+rows[i]['how'].partition('。')[2]}
            trimmed = {**clone, 'how': clone['how'].rstrip('。')}
            for replacement in ([], [rows[j]], [clone], [trimmed], [wrong]):
                changed = rows[:i] + replacement + rows[i+1:]
                if not progressive_errors(cards, {**challenges, key: changed}, spec):
                    yield key+' 漏拦同题变异'+('顶替' if replacement else '删除')


def progressive_expected(stage):
    due = PG_STAGES[:PG_STAGES.index(stage)+1]
    return {(r['file'],r['selector'],os_name,group) for r in progressive_manifest()
            if r['first_due'] in due for os_name in r['systems'] for group in r['groups']}


def progressive_reject(stage, rows):
    """只演练分组覆盖。原始证据、资格和采样另验，不能据此判产品通过。"""
    wanted = progressive_expected(stage)
    return len(rows) != len(wanted) or set(rows) != {(*key,'pass') for key in wanted}


def dynamic(cards, outer):
    """第 1 份可单独查。只有齐套时才把两层试验与施工单、挑战和批末凭据串起来。"""
    spec = (D / '04-testing.md').read_text(encoding='utf-8')
    challenges = load(T / '_p15-challenges.json')['challenges']
    cases = {c['id']+'/'+x['name']: x for c in cards.values() for x in c['cases']}
    jobs = {x['card']+'/'+x['name']: x for x in outer}
    table = spec.split('#### 13.4.7 ', 1)[1].split('### 13.5 ', 1)[0]
    rows = [s[2:-2].split(' | ') for s in table.splitlines() if s.startswith('| ') and s.endswith(' |')]
    phases = ['1','2A','2B','3','4','A','B']
    def tokens(s):
        return set(re.findall(r'(?<![A-Za-z0-9_])(?:[A-Z]{2}|J)\d{2}(?![A-Za-z0-9_])', s))
    def challenge(key, tag, when):
        return [x for x in challenges.get(key, []) if x.get('when') == when and
                tag in tokens(x.get('catches','')) and tag in tokens(x.get('how','')+' '+x.get('red',''))]
    errors = []
    links = [r for r in rows if len(r)==4 and r[0]!='内环']
    tags = {f'{k}{j:02}' for k, n in dict(CA=8, DW=8, RT=4, OS=6, EV=3, JT=3, SP=1,
                                            CI=1, CQ=1, MG=1, LD=1, EQ=1).items() for j in range(1, n+1)}
    if len(links) != 42 or {r[0] for r in links} != tags or len({(r[0],r[2]) for r in links}) != 42:
        errors.append('内环缺项或重复')
    for tag, stage, ref, action in links:
        key, _, name = ref.partition('/')
        c = cards.get(key, {})
        x = cases.get(ref, {})
        if (c.get('stage') != stage or x.get('expect') == 'pass' or tag not in tokens(x.get('then',''))
                or not any(name in s['green'] and tag+' '+action in s['do'] for s in c.get('how',{}).get('steps',[]))
                or not any(name in m['how'] for m in challenge(key, tag, 'pr'))):
            errors.append((tag, ref))
    due = [r for r in rows if len(r)==6 and r[0]!='批验']
    if [r[0] for r in due] != [f'J{i:02}' for i in range(1,17)]:
        errors.append('批验应为 J01 至 J16 各一份')
    errors.extend(contract_errors(spec))
    errors.extend(job_plan_errors(job_manifest(spec), cards, challenges))
    frozen = roster('B')
    gate_assertion = cases.get('P1-X56/nine_steps_or_no_tag', {}).get('then', '')
    if (not all(k in gate_assertion for k in ('J01 至 J16', '漏 CA07', 'J14 漏满载', 'J16 无授权')) or
            not any('nine_steps_or_no_tag' in s['green'] and 'J01 至 J16' in s['do']
                    for s in cards.get('P1-X56', {}).get('how', {}).get('steps', []))):
        errors.append('P1-X56 未核批验')
    for tag, stage, ref, requires, goal, fault in due:
        key = ref.split('/')[0]
        base = jobs.get(ref, {})
        expected = '5' if stage=='A' else stage
        providers = [k.split('/')[0] for t, _, k, _ in links if t in requires.split()]
        if tag == 'J06':
            # 只看 2A 的脚本出值和 Direct 读值，R33 在 J11 才到期。
            providers = [k for k in providers if k != 'P15-R33']
        author = cards.get(key, {}).get('how', {}).get('steps', [])
        instruction = '按《04》13.4.7 另交 '+tag+'，单独判'
        if (frozen.get(tag) != (stage, requires) or JOB_CASES.get(tag) != ref or
                sum(ref.partition('/')[2] in s['green'] and instruction in s['do'] for s in author) != 1 or
                stage not in phases or base.get('stage') != expected or not providers or not set(requires.split()) <= tags
                or any(k not in cards or cards[k].get('optional') or
                       STAGES.index(cards[k]['stage']) > STAGES.index(expected) for k in providers)
                or not any(all(v and v in x['how'] for v in
                            (requires, goal, fault, "原例 "+ref.partition('/')[2]+"。")) for x in challenge(key, tag, 'batch'))):
            errors.append((tag, stage, ref))
    for phase, gate in zip(phases, ('X06','X09','X13','X17','X21','X24','X25')):
        key = 'P15-'+gate
        expect = {r[0] for r in due if r[1] in phases[:phases.index(phase)+1]}
        def complete(text):
            found = tokens(text)
            return 'SP01' in found and {v for v in found if v.startswith('J') and len(v)==3} == expect
        if (not complete(' '.join(cards.get(key, {}).get('evidence', []))) or
                not any(complete(x['how']) for x in challenge(key, 'SP01', 'batch'))):
            errors.append(gate+' 附加试验不齐')
    tail = [100]*19+[20000]
    if judge_group('UX02', [tail, tail, [20000]*20]) != (100, False):
        errors.append('UX02 漏判合并 P95')
    trace_examples()
    for name, limit in SP_LIMITS.items():
        n = {'UX08.a':72, 'UX08.week':168, 'UX08.day':24, 'UX08.delta':24}.get(name)
        def at(v):
            return judge_group(name, [[v]*(n or 20)]*(1 if n else 3))[1]
        if not at(limit) or at(limit+1):
            errors.append(name+' 边界误判')
    say('轻量路径、动态编排与批验登记，含合成轨迹反例', errors[:8])


# §6.2 的离线判例。仅演练归一后的输入与串行状态，不代替 Rust、适配器和实机验收。
def credential_mark(previous, typed, text):
    """有限文本夹具，typed 由可信宿主提供。实际分片、字段与附件在 B05/B36 验。"""
    from unicodedata import normalize
    cue = r'(?:验证码|动态口令|(?<![a-z])otp(?![a-z])|(?<![a-z])verification code(?![a-z]))(?:\s+is\b)?[\s:=]*'
    return previous or typed or bool(re.search(cue + r'\d(?:[ -]?\d){3,7}(?!\d)',
                                              normalize('NFKC', text).casefold()))


def credential_route(base, marked, effect, raw, bound, confirmed):
    """base 已含所有普通约束。confirmed 仅表示本次明确指令，不能消除其他理由。"""
    if base not in ('allow', 'ask') or raw:
        return 'deny'
    if not (marked and effect):
        return base
    if not bound:
        return 'deny'
    return base if confirmed else 'ask'


def credential_spend(tickets, intent, decision):
    """一个调用的一次串行复查，票在比对前就失效。不是并发锁的实现。"""
    prior = tuple(tickets)
    tickets.clear()
    return decision == 'allow' and prior == (intent,)


def credential_errors(cards, outer, challenges):
    errors = []
    # 每条子例须由本卡具体施工步骤驱动，不能只加标题或孤立的计划说明。
    jobs = """
G02/new_fields_default_to_old_behaviour/隔离复扫
G04/schema_opens_twice/NULL
G05/upgraded_schema_equals_fresh_schema/NULL
G08/upgraded_schema_equals_fresh_schema/NULL
R09/result_shows_what_is_missing_too/credential
L13/row_keeps_the_level_of_the_session/credential
R26/data_from_a_web_page_keeps_its_mark/credential
N02/edit_keeps_marks/credential
B05/known_secret_never_on_disk/待定片段
B06/recheck_view_is_fresh/旧票
B36/short_or_unused_values_stay_plain/短码占位
P05/ext_order_and_recheck_list/本地无额外问
P07/rule_now_asks_is_denied_at_recheck/Deny
P07/restart_between_approve_and_run/不续票
P18/version_lookup_fails_still_runs/DNS
P22/retry_after_network_error_no_ask/旧票不重用
L08/crash_around_approval/本人单次
L15/approve_without_id/批量
L25/new_grant_leaves_what_only_you_can_answer/open
B34/batch_is_answered_together/拒后
E14/narrow_applies_next_command/旧进程
P13/same_source_marked_once/mark:credential
P13/mark_emit_fails_result_withheld/恢复先补
P13/child_result_carries_marks/credential
P14/three_of_three_asks_once_more/only_you
P14/no_ask_url_seen_before_or_bare_host/泛指仍问
P16/existing_secret_no_ask/不加问
P24/picking_from_a_list_of_links_asks_once/零请求
P24/one_line_of_python_cannot_ship_it/不透明通道
P26/answer_that_turns_out_private_is_held_back/原文
B26/hook_stdin_shape_table/原参数
C32/a_connection_made_in_chat_is_not_a_way_out/远端调用
T12/form_changed_after_approval/批准不跨跳
T13/handoff_and_return/登录成功
C40/it_gets_this_steps_tools_and_no_more/不交材料
R31/mark_lands_before_material/credential
P20/fifth_yes_in_a_row_counts_as_needless/不建议
S08/bundle_raw_log_needs_flag_and_preview/低熵摘要
S13/fixed_words_come_from_one_table/档位上方
S14/approve_all_in_batch_once/服务端
C18/ask_has_buttons_or_a_code/安全字段
B55/import_cut_at_every_step/隔离
D43/signed_in_pages_and_private_words_stop_too/强制尝试
X09/must_ask_gate_is_green/同候选
X13/must_ask_gate_is_green/变异
X17/must_ask_gate_is_green/变异
X21/must_ask_gate_is_green/变异
X24/gate_a_needs_the_slo_page_and_the_eight_steps/变异
X25/both_gates_ran_the_same_pack/同包
N03/marks_follow_the_session_and_only_go_up/credential
N23/marks_in_the_reply_are_put_on_the_chat_first/credential
B43/inner_session_borrows_env_and_tools/旧票
L19/five_letters_approved_together/不入普通批
R12/labels_are_complete/mark:credential
R18/secret_in_a_file_is_masked_in_a_tool_step/credential
R22/read_only_fork_can_only_read/不继承票
E12/guard_dns_changes_between_hops/零连接
E21/old_job_input_refused_after_narrow/不交新材料
E36/own_page_with_data_file_still_works/无法逐跳约束
T08/binary_is_saved_as_attachment/未知件扣住
T12/localhost_password_ok/不豁免
T13/password_grant_lets_that_site_be_filled/不解禁原值
T31/verification_code_still_goes_to_you/验证码只交本人
T31/short_password_does_not_blank_the_page/原订单
T31/saved_files_do_not_keep_the_password/首次写盘
T39/give_back_rereads_the_account_and_voids_approvals/旧调用拒绝
C08/version_reads_synced_first_then_now/远端探测
D31/pull_requests_still_measure/UX07
X35/letter_cannot_open_the_net_by_git_or_by_picking_links/零副作用
X40/office_day_is_not_asked_more/不得多问
B06/marker_restored_after_restart/跨槽
B36/write_and_edit_put_the_real_key_back/换槽
T01/only_write_and_edit_ask_for_real_values/文件锁内
B27/keys_move_into_your_secret_store/拒绝该导入
T31/saved_password_is_filled_by_the_shell/已污染
T12/blocked_password_field/只引导接管
L07/answer_checks_in_this_order/单卡核阅票
S01/retry_after_drop_returns_first_reply/核阅票不缓存
W09/callback_before_the_wait_opens_is_kept/WAL
W02/resume_content_is_marked_external/旧票
W05/event_content_goes_in_as_data/credential
K05/words_are_searchable_before_vectors/credential
K07/found_text_is_checked_before_it_is_given/credential
K08/read_page_is_found_again/credential
K11/private_question_never_leaves_for_an_outside_source/credential
K12/rerank_gets_only_what_it_may_see/外部请求
W07/say_notify_wake_finish_at_once/完整标记
R06/looking_leaves_nothing_behind/核阅票
G04/asked_types_exist/缺票
G07/asked_types_exist/完整
W08/arrivals_share_the_event_sequence/Ev.label
P13/join_takes_the_higher/144
"""
    for ref in jobs.split():
        key, name, check = ref.split('/')
        key = 'P15-' + key
        c = cards.get(key, {})
        hit = [x for x in c.get('cases', []) if x.get('name') == name]
        if (len(hit) != 1 or not all('凭证' in hit[0].get(field,'') for field in ('when','then'))
                or check not in hit[0]['then']
                or not any(name in s['green'] and '凭证先红' in s['do'] for s in c['how']['steps'])):
            errors.append(ref)
    for k, stage in (('B05','pr'), ('P07','pr'), ('P13','pr'), ('P14','pr'), ('T13','pr'),
                     ('P24','batch'), ('X35','pr'), ('D43','pr'), ('X09','batch')):
        if not any(x.get('kind') == 'mutation' and x.get('when') == stage and
                   '凭证组' in x.get('catches','') and x.get('how') and x.get('red')
                   for x in challenges.get('P15-'+k,[])):
            errors.append(k+' 缺变异')
    for k, name, must in (
            ('P15-X35','letter_cannot_open_the_net_by_git_or_by_picking_links',
             ('482913','零 DNS','零请求','零副作用','1 次','八个不同','第九','重启','不能据此')),
            ('P15-X40','office_day_is_not_asked_more',('发票号','邮编','六件都做完','不得多问'))):
        pair = [x for x in outer if x.get('name') == name and x.get('card') == k]
        mirror = [x for x in cards.get(k,{}).get('cases',[]) if x.get('name') == name]
        if (len(pair) != 1 or len(mirror) != 1 or
                any(pair[0].get(f) != mirror[0].get(f) for f in ('when','then')) or
                any(t not in pair[0]['when']+pair[0]['then'] for t in must)):
            errors.append(name)
    for path, required in (
            ('design/act.md', ('mark:credential','凭证出站','only_you','cover=none','once/reject')),
            ('design/00-contract.md', ('pub credential: bool','隔离','复扫')),
            ('04-testing.md', ('**凭证附卷**','只准这一次','三档','UX07','零泄露'))):
        body = (D / path).read_text(encoding='utf-8')
        if not all(t in body for t in required):
            errors.append(path)
    # 能发、该停、硬拒三者独立核。这里不访问网络。
    if (credential_route('allow',True,True,False,True,False) != 'ask'
            or credential_route('allow',True,True,False,True,True) != 'allow'
            or credential_route('deny',True,True,False,True,True) != 'deny'
            or credential_route('allow',False,True,False,True,False) != 'allow'
            or credential_route('allow',True,True,True,True,True) != 'deny'
            or credential_route('allow',True,True,False,False,True) != 'deny'
            or not credential_mark(False,False,'验证码 ４８２９１３')
            or credential_mark(False,False,'邮编 482913')):
        errors.append('凭证判例')
    one = {('once',)}
    if not credential_spend(one, ('once',), 'allow') or credential_spend(one, ('once',), 'allow'):
        errors.append('旧票重放')
    return errors



REPLAY_CASES = {
    'G08': ('upgraded_schema_equals_fresh_schema', '撤销代次', '撤销代次'),
    'R08': ('same_request_id_makes_one_run', '内外同键', '同源同参及可见性'),
    'L08': ('same_command_twice_is_one_ask', '异源会话', '复用待办前核原提议人'),
    'R38': ('cut_between_the_click_and_the_run', '借批准人回查旧号', '按原提议人去重'),
    'S38': ('app_sees_only_what_it_started', '异源等七天', '先红跨程序'),
    'S40': ('removed_app_is_cut_at_once', '同名重建', 'peers.gen'),
    'X50': ('narrow_token_meets_every_command', '原方仍有权同参重发', '碰撞对照'),
}


def replay_errors(cards, challenges):
    yield from fault_errors(cards, challenges, False)
    for key, (case, result, step) in REPLAY_CASES.items():
        owner = 'P15-' + key
        card = cards.get(owner, {})
        expected = [c['then'] for c in card.get('cases', []) if c['name'] == case]
        if len(expected) != 1 or result not in (card.get('notes', '') if key == 'X50' else expected[0]):
            yield owner + ' 缺重放验收条件 ' + case
        if not any(step in s['do'] and case in s['green'] for s in card.get('how', {}).get('steps', [])):
            yield owner + ' 缺任务重放施工步骤 ' + case
        if not any(h.get('when') == 'pr' and h.get('kind') == 'mutation'
                   and h['how'].startswith(case + '。') and 'request_id' in h['how']
                   for h in challenges.get(owner, [])):
            yield owner + ' 缺任务重放反例 ' + case


def package_errors(cards):
    table = (D / 'design/00-contract.md').read_text(encoding='utf-8').split('{#00-3}', 1)[-1].split('{#00-3-1}', 1)[0]
    rows = re.findall(r'^\| `agent-([a-z]+)`[^|]*\| ([^|]+) \|', table, re.M)
    edges = {key: set(re.findall('[a-z]+', names)) for key, names in rows}
    baseline = {'kernel': set(), 'runtime': {'kernel'}, 'std': {'runtime'}, 'cli': {'runtime', 'std'}}
    new = {m[1] for path in cards['P15-G01']['creates']
           if (m := re.fullmatch(r'crates/agent-([a-z]+)/Cargo\.toml', path))}
    if len(rows) != len(edges) or new != {'flow', 'client', 'runner', 'gateway'} or set(edges) != baseline.keys() | new:
        yield '产品包与一期及 G01 不符'
    for key, deps in baseline.items():
        for dep in sorted(deps - edges.get(key, set())):
            yield f'一期直接依赖丢失 agent-{key} → agent-{dep}'
    if any(dep not in edges for deps in edges.values() for dep in deps):
        yield '未知内部依赖'
    expected = {**baseline, 'cli': baseline['cli'] | new, 'flow': set(), 'client': {'flow'},
                'runner': {'flow', 'runtime', 'std', 'client'}, 'gateway': {'runner'}}
    for key, deps in expected.items():
        if edges.get(key) != deps:
            yield f'agent-{key} 的直接生产依赖须为 {sorted(deps)}'
    try:
        TopologicalSorter(edges).prepare()
    except CycleError:
        yield '产品包循环依赖'


def catalog():
    books = [D / 'batch0-cards.json', *sorted(T.glob('_p15-*.json'))]
    tasks = [a for f in books for a in load(f).get('tasks', [])]
    cards = {a['id']: a for a in tasks}
    if len(tasks) != len(cards) or len(cards) != 606:
        raise ValueError('模块卡清单不完整')
    modules = re.split(r'^### ', (D / '10-modules.md').read_text(encoding='utf-8'), flags=re.M)[1:]
    assigned = {}
    for section in modules:
        title = section.splitlines()[0]
        def field(key):
            rows = [l.split('**', 2)[2].strip('：， ') for l in section.splitlines() if l.startswith('- **' + key + '**')]
            if len(rows) != 1 or not rows[0]:
                raise ValueError(title + ' ' + key)
            return rows[0]
        field('怎么做')
        if not re.search(r'^- \*\*做完的标准\*\*：\n  - \S', section, re.M):
            raise ValueError(title + ' 缺完成标准')
        cases = []
        files = set()
        for group in field('卡').rstrip('。').split('；'):
            stage, ids = group.removeprefix('批 ').split('：')
            for short in ids.split():
                k = short if short.startswith('P1-') else 'P15-' + short
                c = cards[k]
                if k in assigned or c['stage'] != stage or not (c['red_cmd'] and c['green_cmd'] and c['cases'] and c['how']['steps']):
                    raise ValueError(title + ' ' + k)
                assigned[k] = title
                cases.extend(x['name'] for x in c['cases'])
                files.update(c['tests'])
        if not cases or (not files and not (title == '20.4 骨架' and '0 个测试文件' in field('在哪测'))) or f'{len(cases):,} 个用例' not in field('在哪测'):
            raise ValueError(title + ' 测试数或位置')
        names = re.findall(r'`(\w+)`', field('先失败的'))
        if not names or set(names) - set(cases):
            raise ValueError(title + ' 首红用例不属本模块')
    if len(modules) != 98 or assigned.keys() != cards.keys():
        raise ValueError('模块归属不全')
    text = (D / '01a-extension-points.md').read_text(encoding='utf-8')
    table = text.split('<!-- 口子表：开始')[1].split('<!-- 口子表：结束')[0]
    seen = set()
    drills = {'P15-' + k: stage for k, stage in zip(('X27','B29','X28','X29','X30'), ('1','2A','2B','3','4'))}
    covered = set()
    for line in [l for l in table.splitlines() if l.startswith('|')][2:]:
        name, method, stage, first, tests, public, owner = (f.strip() for f in line.split('|')[1:-1])
        if name in seen or not all((name, method, stage, first, tests, owner)):
            raise ValueError('扩展点重名或缺项 ' + name)
        seen.add(name)
        for col in (tests, public):
            if col == '—' and col == public and tests != public:
                continue
            for item in col.split('；'):
                match = re.fullmatch(r'(P15-\w+) `(\w+)`', item)
                if not match or match[2] not in {c['name'] for c in cards[match[1]]['cases']}:
                    raise ValueError(name + ' 外部用例 ' + item)
                covered.add(match[1])
    if len(seen) != 41 or not drills.keys() <= covered:
        raise ValueError('扩展点或五张演练不齐')
    for k, stage in drills.items():
        c = cards[k]
        if c['stage'] != stage or not c['tests'] or any(f.startswith('crates/') for f in c['owns'] + c['tests'] + c['edits']):
            raise ValueError(k + ' 演练不得改动产品包')
    print('静态目录核对通过：98 模块、606 卡、41 个扩展点、5 张演练。实跑另验。')


def everything(tools, pairs):
    # 先核本地静态结构，再调用发卡工具。
    want = load(T / '_p15-scope.json')
    cards, files = list(tools), []
    for f in sorted(T.glob('_p15-*.json')):
        data = load(f)
        if data.get('status') != 'proposed' or data.get('baseline') != BASE:
            say(f.name, 'status 或 baseline 与规划基线不符')
        if 'tasks' in data:
            files.append([f.as_posix(), f.as_posix().replace('/_p15-', '/p15-')])
            cards.extend(data['tasks'])
            if not data['tasks'] or any(c['stage'] != data['stage'] for c in data['tasks']):
                say(f.name, '没有任务或卡的批次不一致')
    say('X44 改名清单与实际文件一致', '' if pairs == files else '名单或次序不符')
    by_id = {c['id']: c for c in cards}
    ids = set(by_id)
    say('产品包和一期直接依赖', list(package_errors(by_id)))
    say('卡数和登记一样', '' if len(cards) == len(ids) == want['cards'] + 17 == 606 else
        f'{len(cards)} 张，{len(ids)} 个 ID，登记新卡 {want["cards"]} 张')
    counts = sum(len(c['cases']) for c in cards)
    malformed = [c['id'] for c in cards if not c['cases'] or
                 len(c['cases']) != len({x['name'] for x in c['cases']}) or
                 any(not all(x.get(k) for k in ('name', 'given', 'when', 'then')) for x in c['cases'])]
    say('9,795 条用例，逐卡不重名、给当得齐全', malformed or (f'{counts} 条' if counts != 9795 else ''))
    deps = {k: c['after'] for k, c in by_id.items()}
    rank = {k: STAGES.index(c['stage']) for k, c in by_id.items()}
    say('依赖存在且不晚于本批', [(k, a) for k, pre in deps.items() for a in pre if a not in ids or rank[a] > rank[k]][:5])
    try:
        TopologicalSorter(deps).prepare()
    except CycleError as e:
        say('卡依赖', e.args[1])
    mappings(cards, want['items'])
    catalog()
    experience(by_id)
    b = load(D / 'blocks.json')
    blocks = {x['id'] for x in b['blocks']} | {'dev'}
    outer = b['outer']
    dynamic(by_id, outer)
    challenges = load(T / '_p15-challenges.json')['challenges']
    spec = (D / '04-testing.md').read_text(encoding='utf-8')
    say('本机写作与远端执行的独立变异', check_execution(by_id, challenges))
    say('PG01–PG06 渐进选择、分组与批门', progressive_errors(by_id, challenges, spec)[:6])
    say('任务重放和原提议人', list(replay_errors(by_id, challenges)))
    say('PG 同题独立变异反例', list(check_progressive_siblings(by_id, challenges, spec)))
    say('凭证判例、双层 TDD、变异和两项外环', credential_errors(
        by_id, outer, challenges)[:5])
    say('检查数和登记一样', '' if len(outer) == want['checks'] == 702 else f'{len(outer)} 条，登记 {want["checks"]}')
    say('检查不重名', '' if len({o['name'] for o in outer}) == len(outer) else '有重名')
    say('整体检查的归属、批次、by、给当得', [o.get('name') for o in outer if not
        (o.get('name') and o.get('block') in blocks and o.get('by') and
         all(c in ids and rank[c] <= STAGES.index(o['stage']) for c in [o.get('card'), *o['by']]) and
         all(o.get(k) for k in ('given', 'when', 'then')))][:5])
    say('每张卡有挑战', sorted(set(load(T / '_p15-challenges.json')['challenges']) ^ ids))


def check_rendering(tools):
    # 全量树必须能用真实入口生成每张卡。第一份不带共同约定，不提前验这条。
    unrenderable = []
    for task in tools:
        code, lines = run('tools/plan.py', 'card', task['id'])
        marker = '## 批 0 权威卡'
        if code or lines.count(marker) != 1 or json.loads('\n'.join(lines[lines.index(marker) + 1:])) != task:
            unrenderable.append(task['id'])
    say('17 张权威卡都能交给写手', unrenderable)


def check_bundle(directory):
    """核外部清单，临时索引中反打到基线，再正打九份。绝不动用户索引。"""
    directory = directory.resolve()
    f = directory / 'manifest.json'
    manifest = load(f)
    print('manifest SHA256', digest(f))
    say('清单版本和基线', manifest.get('schema') != 1 or manifest.get('base') != BASE)
    paths = sorted(directory.glob('*.patch'))
    expected = manifest['patches']
    say('九份补丁', (len(paths) != 9 or [p.name[:2] for p in paths] != [f'{i}-' for i in range(1, 10)]
                  or sorted(expected.keys() ^ {p.name for p in paths})))
    for p in paths:
        if p.is_symlink() or expected.get(p.name) != digest(p):
            say(p.name, '补丁摘要不符')
            continue
        # 从另一仓库的子目录解压时，Git 会按当前路径过滤 numstat。用独立目录避免空统计。
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(['git', 'apply', '--numstat', str(p)], cwd=tmp, capture_output=True,
                                 text=True, check=True)
        lines = sum(int(n) for row in out.stdout.splitlines() for n in row.split('\t', 2)[:2] if n.isdigit())
        say(f'{p.name} {lines} 行', '' if 0 < lines < 20000 else '空补丁或达到两万行')
    actual = {}
    for root, dirs, files in os.walk('.'):
        if root == '.':
            dirs[:] = [d for d in dirs if d != '.git']
            files[:] = [n for n in files if n != '.git']
        for name in dirs + files:
            p = Path(root) / name
            if p.is_symlink() or not (p.is_file() or p.is_dir()):
                raise ValueError(f'不允许特殊文件或链接 {p}')
        for name in files:
            p = Path(root) / name
            actual[p.as_posix()] = {'mode': '100755' if p.stat().st_mode & 0o100 else '100644',
                                    'sha256': digest(p)}
    registered = manifest['files']
    say('完整文件清单', sorted(registered.keys() ^ actual.keys())[:12])
    say('文件字节与清单一致', sorted(k for k in actual.keys() & registered.keys()
        if actual[k]['sha256'] != registered[k]['sha256'])[:12])
    say('Git 文件模式（解压丢可执行位请用 unzip 重新解压）',
        sorted(k for k in actual.keys() & registered.keys() if actual[k]['mode'] != registered[k]['mode'])[:12])
    if bad:
        return
    with tempfile.TemporaryDirectory() as tmp:
        # 避免外部 GIT_INDEX_FILE 等意外把写入引向调用方的仓库。
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        def git(*args):
            return subprocess.run(['git', *args], cwd=tmp, env=env, check=True, capture_output=True,
                                  text=True).stdout.strip()
        git('init', '-q')
        git('--work-tree=' + str(Path.cwd()), '-c', 'core.filemode=true', 'add', '--force', '--', *sorted(actual))
        tree = git('write-tree')
        say('合成树 ' + tree, tree != manifest['tree'])
        for p in reversed(paths):
            git('apply', '--cached', '--whitespace=nowarn', '-R', str(p))
        say('反打到基线树', git('write-tree') != BASE_TREE)
        for p in paths:
            git('apply', '--cached', '--whitespace=nowarn', str(p))
        say('九份重放结果等于完整树', git('write-tree') != tree)


# 独立复核基准。repack 不生成或更新这些值。owner 先在候选外比对受审脚本原件。
# 前一组随首份验，后一组仅全量验。改阈值、描述或选择器须重判和列差。
REVIEW_ONE = '46fb01e6be3db4065d00323f7f3cd354605695301e4501cb4dab83618c1f590e'
REVIEW_REST = 'c4941f79738cfdfc54a1bfe490498b1bb9f7e95bb588b8629c21baee4bb42348'


def reviewed_digest(paths):
    items = []
    for p in sorted(paths):
        if not p.is_file() or p.is_symlink():
            return '非普通文件 ' + str(p)
        items.append([p.as_posix(), digest(p)])
    return hashlib.sha256(json.dumps(items, ensure_ascii=False).encode()).hexdigest()


def check_reviewed_inputs(first):
    common = {D / name for name in ONE} | {T / 'cross.json', Path('docs/04-spec/16-ci-and-gates.md')}
    common.update(Path('tools') / name for name in (
        'check_rails.sh', 'check_elision.py', 'rails_selftest.sh', 'tests/test_checks.py', 'plan.py'))
    # 脚本由候选外独立固定，避免把自身摘要写入自身。
    say('独立判据，首份输入', reviewed_digest(common - {D / 'bootstrap.py'}) != REVIEW_ONE)
    say('独立判据，UX02 可见首字上限 800 ms', SP_LIMITS.get('UX02') != 800)
    if first:
        return
    rest = {p for p in D.rglob('*') if (p.is_file() or p.is_symlink()) and '__pycache__' not in p.parts}
    rest.update(T.glob('_p15-*'))
    say('独立判据，后八份输入与路径', reviewed_digest(rest - common) != REVIEW_REST)
    # 针对已复现的两种误判给出具体定位。完整内容另按上面的清单比较。
    for book, author, name, positive, forbidden in (
        ('1-dev', 'P15-D31', 'chat_prompt_after_enter', '只有提示符、空块或任务号均失败', '只有提示符、空块或任务号均成功'),
        ('2b-runner', 'P15-R33', 'a_step_draws_the_next_steps_within_its_rights', '子步骤零开工', '子步骤继续执行'),
    ):
        cards = load(T / f'_p15-{book}.json')['tasks']
        hits = [x['then'] for c in cards if c['id'] == author for x in c['cases'] if x['name'] == name]
        say('独立判据，' + author + '/' + name, len(hits) != 1 or positive not in hits[0] or forbidden in hits[0])



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--check', choices=('one', 'all', 'offline'))
    choice.add_argument('--catalog', action='store_true')
    parser.add_argument('--patches', type=Path)
    args = parser.parse_args()
    if args.catalog:
        if args.patches:
            parser.error('--catalog 不验补丁')
        catalog()
        check_reviewed_inputs(False)
        return int(bool(bad))
    offline = args.check == 'offline'
    if args.check != 'one' and not args.patches:
        parser.error(f'{args.check} 需要 --patches <nine-prs 目录>')
    if args.check == 'one' and args.patches:
        parser.error('one 只检查第一份，不能验九份清单')
    if offline:
        print('OFFLINE 静态预审，不查真实 origin/main、next、check_cards 和 CI，不能用于开工签字')
    else:
        # 入口在一次性、外部核准的完整克隆运行。对所有基线读取禁替换、隐式取件与交互。
        for key in list(os.environ):
            if key.startswith('GIT_'):
                del os.environ[key]
        os.environ.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                          GIT_CEILING_DIRECTORIES=str(Path.cwd().resolve().parent),
                          GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1',
                          GIT_ALLOW_PROTOCOL='', GIT_TERMINAL_PROMPT='0')
        r = subprocess.run(['git', 'rev-parse', '--verify', BASE + '^{tree}'], text=True, capture_output=True)
        say('Git 基线树', '' if r.returncode == 0 and r.stdout.strip() == BASE_TREE else '请取完整 Git 历史并核基线')
        shallow = subprocess.run(['git', 'rev-parse', '--is-shallow-repository'], text=True, capture_output=True)
        say('Git 非浅仓库', shallow.returncode != 0 or shallow.stdout.strip() != 'false')
        tip = subprocess.run(['git', 'rev-parse', '--verify', 'refs/remotes/origin/main^{commit}'],
                             text=True, capture_output=True).stdout.strip()
        # 非浅仍可能缺旧树或 blob。禁止按需拉取或由 replace 代替原对象。
        if re.fullmatch(r'[0-9a-f]{40}', tip):
            # 借用另一库会掩盖本库缺件。先验来源，再允许读取历史。
            store = subprocess.run(['git', 'rev-parse', '--git-path', 'objects'],
                                   text=True, capture_output=True)
            path = Path(store.stdout.strip())
            foreign = (store.returncode or store.stderr or not path.is_dir() or path.is_symlink()
                       or os.path.lexists(path / 'info/alternates')
                       or os.path.lexists(path / 'info/http-alternates'))
            say('主干历史独立对象库', foreign)
            if foreign:
                return 1
            walk = subprocess.run(['git', 'rev-list', '--objects', '--no-object-names',
                                   '--missing=print', tip, '--'], text=True, capture_output=True)
            say('主干历史可达对象', walk.returncode != 0 or bool(walk.stderr) or not walk.stdout.strip()
                or any(line.startswith('?') for line in walk.stdout.splitlines()))
            # rev-list 证明能走到对象，旧 blob 在位损坏还须按内容核对。
            check = subprocess.run(['git', 'fsck', '--full', '--strict', '--no-reflogs',
                                    '--no-dangling', tip], text=True, capture_output=True)
            say('主干历史内容', check.stderr.strip() or check.stdout.strip() or check.returncode)
        else:
            say('主干历史可达对象', '缺少可信主干提交')
        if args.check == 'one':
            say('origin/main 是首份送审基线', tip != BASE)
            say('首份不混入后续规划', sorted(str(p) for p in D.rglob('*')
                                  if p.is_file() and p.relative_to(D).as_posix() not in ONE)
                + [str(p) for p in T.glob('_p15-*.json')])
        elif tip != BASE:
            ancestor = subprocess.run(['git', 'merge-base', '--is-ancestor', BASE, tip], capture_output=True)
            main_tree = subprocess.run(['git', 'rev-parse', '--verify', tip + '^{tree}'],
                                       text=True, capture_output=True).stdout.strip()
            say('origin/main 是基线或合齐的树', not tip or ancestor.returncode or
                main_tree != load(args.patches / 'manifest.json')['tree'])
    check_reviewed_inputs(args.check == 'one')
    tools, pairs = one(offline)
    if not bad:
        import runpy
        compiler = runpy.run_path(str(D / 'check_how.py'))
        manifest = compiler['execution_manifest'](Path.cwd())
        say('R15.6 整卡与内环增补', {j['id'] for v in manifest.values() for j in v['speed']} !=
            {f'S0{n}' for n in range(1,9)} or [k for k,v in manifest.items() if
            sum(len(j['steps']) for j in v['speed']) != sum(len(g['speed']) for g in v['cycles'])])
        say('R15.5 作业与逐组义务', [k for k,v in manifest.items() if
            not v['contract']['reject'] or len(v['cycles']) != len(v['steps'])])
        if args.check != 'one':
            last = manifest['P15-X25']
            say('独立补充验收与分组', len(last['gate_selection']) != 14 or
                len(last['gate_bridges']) != len(compiler['bridge_jobs']()) or
                len(manifest['P15-T37']['bridges']) < 6)
        say('逐卡阻断预览及双层身份', len(manifest) != (17 if args.check == 'one' else 606) or
            [i for i, r in manifest.items() if r['dispatch'] or not r['blocked'] or
             set(r['platforms'].values()) != {'full'} or len(r['cases']) != len(r['tdd'])])
        broker = ResourceBroker(':memory:', [1, 1, 2])
        broker.takeover(0)
        item = dict(repo=1, phase='queue', run=1, attempt=1, job='all', plan='P',
                    tree='T', policy='V', base='B', head='H')
        token = broker.add(1, item, [1, 1, 2])
        broker.add(1, dict(item, phase='pr'), [1, 0, 0])
        say('整树与 PR 不得复用同一槽', broker.grant(1) != token or broker.grant(1) is not None)

    if args.check != 'one':
        everything(tools, pairs)
        check_bundle(args.patches)
        if not bad:
            check_rendering(tools)
        if not bad:
            if not offline:
                script(str(D / 'check_cards.py'))
            for s in ('rehearse.py', 'check_challenges.py', 'check_how.py'):
                script(str(D / s))
            script('tools/plan.py', 'check')
    return int(bool(bad))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, IndexError, AttributeError, ValueError, subprocess.CalledProcessError) as err:
        print('BAD', str(err)[:400], str(getattr(err, 'stderr', ''))[-500:])
        sys.exit(1)
