"""查每张卡的施工单：规划快照内嵌的 how，{卡号: {say use change write steps red}}。
用法：python3 -I docs/proposals/p15/check_how.py                 查全部，缺哪张也报
      python3 -I docs/proposals/p15/check_how.py <文件.json>     只查这一份（写的人用；不报缺哪张）
      python3 -I docs/proposals/p15/check_how.py 自测            先证明每条检查抓得住错
      python3 -I docs/proposals/p15/check_how.py names --write  登记新出现的老名字（只加不删）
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
LOCK = set(re.findall(r'^name = "([^"]+)"', (ROOT/'Cargo.lock').read_text(encoding='utf-8'), re.M)) | set('rten rusqlite landlock axum jiff ignore fs4 reedline similar encoding_rs htmd rmcp monty croner hmac proptest crossterm toml_edit tokio-tungstenite'.split())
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

NAMES_PATH = HERE / 'how-names.json'
_HOW_NAMES = None
_DRAFT = False


def _atom(name):
    if isinstance(name, str) and re.fullmatch(r'[\w.-]+\.(?:py|sh|rs)', name):
        return name
    w = word(name or '')
    return w[-1] if w else None


def _found(t, atom):
    return bool(re.search(r'(?<![A-Za-z0-9_])' + re.escape(atom) + r'(?![A-Za-z0-9_])', t))


def _names_map():
    global _HOW_NAMES
    if _HOW_NAMES is None:
        if not NAMES_PATH.exists():
            _HOW_NAMES = {}
            return _HOW_NAMES
        try:
            data = read(NAMES_PATH)
        except (OSError, ValueError) as exc:
            raise SystemExit(f'{NAMES_PATH.name} 读不了：{exc}')
        if not isinstance(data, dict):
            raise SystemExit(f'{NAMES_PATH.name} 顶层不是对象')
        out = {}
        for f, v in data.items():
            if v is None:
                out[f] = None
            elif isinstance(v, dict):
                entry = {}
                for nm, cards in v.items():
                    if not isinstance(nm, str) or not isinstance(cards, list) or not all(isinstance(x, str) for x in cards):
                        raise SystemExit(f'{NAMES_PATH.name} 格式不对：{f}')
                    entry[nm] = set(cards)
                out[f] = entry
            else:
                raise SystemExit(f'{NAMES_PATH.name} 格式不对：{f}')
        _HOW_NAMES = out
    return _HOW_NAMES


def name_refs(cards=None):
    for c in (CARDS if cards is None else cards):
        cid = c.get('id')
        how = c.get('how') or {}
        for x in how.get('change') or []:
            if not isinstance(x, dict):
                continue
            f, at = x.get('file'), x.get('at')
            if not isinstance(f, str) or not isinstance(at, str) or at.startswith('+') or '*' in f:
                continue
            atom = _atom(at)
            yield cid, 'change', f, atom or at, at
        for x in how.get('use') or []:
            if not isinstance(x, dict) or 'old' not in x:
                continue
            f, nm = x.get('old'), x.get('name')
            if not isinstance(f, str) or not isinstance(nm, str) or '*' in f:
                continue
            atom = _atom(nm)
            if atom:
                yield cid, 'use', f, atom, nm


def _explain_note(i, f, atom, why):
    if why == 'gone':
        return f"说明：{i}：{os.path.basename(f)} 里的 {atom} 写卡时有、现在没了；看谁改的：git log -G '\\b{atom}\\b' -- {f}"
    return f"说明：{i}：{os.path.basename(f)} 里的 {atom} 写卡时文件还没有；现在搜不到，只作说明"


def _ref_state(i, f, atom):
    t = old(f)
    if t is None:
        return 'absent', None
    raw = _names_map()
    found = _found(t, atom)
    if f not in raw:
        return ('unregistered' if found else 'missing'), None
    info = raw[f]
    if info is None:
        return 'null', _explain_note(i, f, atom, 'null')
    if found:
        cards = info.get(atom)
        if cards and i in cards:
            return 'ok', None
        return 'unregistered', None
    cards = info.get(atom)
    if cards and i in cards:
        return 'gone', _explain_note(i, f, atom, 'gone')
    return 'missing', None


def missing_name_notes(i):
    out = []
    for cid, _kind, f, atom, _raw in name_refs():
        if cid != i or not _found('', atom) and not atom:
            continue
        if not isinstance(atom, str) or not atom:
            continue
        state, note = _ref_state(i, f, atom)
        if state in ('gone', 'null') and note and note not in out:
            out.append(note)
    return out


def write_names():
    existing = {}
    for f, v in _names_map().items():
        if v is None:
            existing[f] = None
        else:
            existing[f] = {nm: set(cards) for nm, cards in v.items()}
    declared = {p for c in CARDS for k in ('owns', 'creates') for p in c.get(k) or []
                if isinstance(p, str) and not any(ch in p for ch in '*?[')}
    refs = {}
    for cid, kind, f, atom, raw in name_refs():
        refs.setdefault(f, []).append((cid, kind, atom, raw))
    for f, entries in refs.items():
        t = old(f)
        if t is None:
            if f in declared:
                existing.setdefault(f, None)
            continue
        old_val = existing.get(f, None) if f in existing else {}
        val = {} if old_val is None else {nm: set(cards) for nm, cards in old_val.items()}
        found_all = True
        for cid, kind, atom, raw in entries:
            if atom is None or not _found(t, atom):
                found_all = False
                continue
            if old_val is None:
                # file was null: only start enforcing once every referenced name is present
                found_all = found_all and True
            val.setdefault(atom, set()).add(cid)
        if old_val is None and not found_all:
            continue  # keep null note-only
        existing[f] = val
    data = {}
    for f in sorted(existing):
        v = existing[f]
        data[f] = None if v is None else ({nm: sorted(cards) for nm, cards in sorted(v.items())} if v else {})
    NAMES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    global _HOW_NAMES
    _HOW_NAMES = None
    print(f'{len(data)} 个文件、{sum(len(v) for v in data.values() if isinstance(v, dict))} 个名字')

# R15.5 补充跨层验收由独立外环卡编写。提供者决定实跑时机，不改变作者的开工依赖。
_CROSS = (
    ('gateway_limits','X34','S35 S07 E03 R24','低软限启动 Gateway 并发连接，核服务端扩容和子命令原限额','把扩大的上限泄给子命令'),
    ('review_restart','X35','P19 P14 P07 L08 R20','复核超时后重启仍只有一条批准待办。拒绝动作不调用复核模型，外部原文不出境','复核回复替代主人批准'),
    ('mcp_material','X35','C29 C02 B28','显式启用服务材料，列表与读取核允许清单，图片先过钩子，服务自带 read_resource 优先于同名合成入口且只暴露一个','列表已过滤但实际读取绕过钩子'),
    ('add_model_offline','X43','M38 M18 M29','聊天和列表零目录请求。离线显式添加退出 1、给模板且零写入。受控目录可用时显式添加同名异厂模型才加前缀，重开保留旧条目和新条目不确定标志','离线仍写盘或覆盖原厂模型'),
    ('take_copy','X43','R39 R09 R24 R36','两个并发取件逐字节核对且不覆盖，越界拒绝，清理后返回清理日期','检查后再覆盖另一个请求刚写的文件'),
    ('review_head','X45','C27 W10 W13 W17','受控外部世界中审核期间替换提交，旧意见不得发出，干净新头可出结论','复用旧头审批或允许复核角色直接发布评论'),
    ('published','X45','T37 T35 W17 W18 R10','父对话调用已发布流程，记录一个任务编号、可见进度和唯一结果','工具只返回已排队就宣称完成'),
    ('unpublished','X45','T37 W17 W18','仅草稿且从未发布时提示发布，不开任务不收流程费。另有已发布版与新草稿时默认只运行最新发布版','先建任务再拒绝'),
    ('resume_once','X45','T37 W01 W18 L07 L08 R20','批准前重启 Gateway，恢复后仍为同一待办，批准一次后父对话只接收一次结果','重建第二份待办或重复交付'),
    ('callback','X45','T37 T34 T35 P07 L10','外部脚本合法回调能返回，越权回调被拒，父日志可查且禁发邮件实收为零','子程序继承整个工具目录'),
    ('receipt','X45','T37 T34 L10 L21 R20','外发后中断并重放，已确认的邮件只一封，未知结果须显式对账，不能盲发','把未知当失败自动再发'),
    ('cost','X45','T37 W18 R13 L05 L17 R20','假模型非零用量，按会话逐笔对齐父子事件、账本与费用查询，重启不重复入账','只记父调用或把子调用重复收费'),
    ('import_cancel','X50','G05 S47 S46 S40 B56','浏览器上传中强杀 Gateway，重开后无新会话，一天后清理暂存，正常导入保持只读','中断后保留孤立会话'),
    ('source_disable','X50','G05 S47 S46 N29 B56 B18 P13 K07 R22 B19','网页停用来源后重启，本会话下一轮和助手各入口均无原文，其他会话仍可读，恢复使用后本会话可读','只隐藏网页列表而请求仍携原文'),
    ('temp_refresh','X50','G05 S47 S46 S15','关闭临时页一分钟重开，聊天不删除且回答继续，显式保存后仅保留一个普通会话并切换网址','把刷新误作关闭删除任务'),
)


def bridge_jobs():
    rows = []
    for name, author, deps, goal, negative in _CROSS:
        file = 'tests/scenarios/tests/outer_' + author.lower() + '.rs'
        systems = ['linux','macos'] if name == 'gateway_limits' else ['linux','macos','windows']
        rows.append(dict(suite='bridge', owner='P15-'+author, providers=['P15-'+k for k in deps.split()],
                         first_due={'X34':'1','X35':'2A','X43':'2B','X45':'3','X50':'4'}[author],
                         selector='test_bridge_'+name, file=file, systems=systems, groups=['real'],
                         goal=goal, negative=negative, evidence_schema='job-v2'))
    return rows


def _contract_error(c, how):
    contract = c.get('contract', {})
    if not isinstance(contract, dict) or any(not isinstance(contract.get(k), str) or not contract[k].strip()
                                             for k in ('accept','reject')) or contract['accept'] == contract['reject']:
        return '缺完整行为或反例'
    numbers = {v['name']: n for n, v in enumerate(c['cases'], 1)}
    samples = how.get('job', [])
    if len(set(samples)) != len(samples) or [numbers.get(g) for g in samples] != contract.get('bad_samples'):
        return '坏样本与作业不符'
    rows = [[numbers.get(g) for g in step['green']] for step in how['steps']]
    if rows != contract.get('groups'):
        return '断言与步骤不符'
    empty = {str(n) for n, group in enumerate(rows, 1) if not group}
    carry = contract.get('carry', {})
    if set(carry) != empty or any(not carry[n].strip() for n in empty):
        return '无新增绿的步骤必须指定回归或交接证据'


def _cycles(c, tdd, guards):
    prior, rows = set(guards), []
    for n, step in enumerate(c['how']['steps'], 1):
        targets = step['green']
        rows.append(dict(step=n, target=targets, rules={k:tdd[k] for k in targets},
                         regress=sorted(prior - set(targets)),
                         evidence=c['contract'].get('carry', {}).get(str(n))))
        prior.update(k for k in targets if tdd[k] not in ('batch-special','outer-red-until-due','recompute-by'))
    return rows


def _check_cross(cards, rows, stages):
    if len({j['selector'] for j in rows}) != len(rows):
        raise ValueError('补充验收入口重名')
    for j in rows:
        c = cards[j['owner']]
        allowed = stages[:stages.index(j['first_due'])+1]
        if (j['file'] not in c['tests'] or not j['providers'] or not j['negative']
                or any(cards[i].get('optional') or cards[i]['stage'] not in allowed
                       for i in [j['owner'], *j['providers']])):
            raise ValueError(j['selector']+' 验收目标或拓扑不成立')


def _fingerprint(value):
    import hashlib
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# 以前登记“可以先写、PR 要等另一张”的次序。现在前置没合不动笔（ADR-0025 第 8 条），正式次序就是 after，这里有意留空。
FORMAL = {}

def speed_plan(cards, partial):
    """基于已审卡片编译补充义务。首片缺的跨片依赖由 eight-slices 继续阻断。"""
    rows = {i:c['speed'] for i,c in cards.items() if 'speed' in c}
    pin = '44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a' if partial else '80ec2e70463c0dc3ad567cc4f4164e1fcf637241298dfac12356b639c71a2075'
    if _fingerprint(rows) != pin:
        raise ValueError('提速判据、责任人或步骤变化须独立复审')
    graph = T.deps(list(cards.values()))
    ancestors = T.reach({i:set(deps).union(FORMAL.get(i, ())) for i,deps in graph.items()})
    ids = set()
    def text_fields(item, keys, other=()):
        if (not isinstance(item, dict) or set(item) != set(keys).union(other) or
                any(type(item[k]) is not str or not item[k].strip() for k in keys)):
            raise ValueError('提速义务或步骤缺字段')
    for i, jobs in rows.items():
        if not isinstance(jobs, list) or not jobs:
            raise ValueError('空提速清单 '+i)
        for job in jobs:
            text_fields(job, ('id','accept','reject','evidence','mutant'), ('requires','steps'))
            identity = (i,job['id'])
            needs = job['requires']
            if (identity in ids or not re.fullmatch(r'S0[1-8]', job['id']) or
                    job['accept']==job['reject'] or not isinstance(needs,list) or
                    len(needs)!=len(set(needs)) or not isinstance(job['steps'],list) or not job['steps']):
                raise ValueError('提速判据冲突 '+i)
            if not partial and not set(needs) <= ancestors[i]:
                raise ValueError('提速步骤引入未登记依赖 '+i)
            ids.add(identity)
            seen = set()
            for step in job['steps']:
                text_fields(step, ('red','green','regress'), ('n',))
                n = step['n']
                if (type(n) is not int or n in seen or not 1 <= n <= len(cards[i]['how']['steps'])
                        or step['red']==step['green']):
                    raise ValueError('步骤错配 '+i)
                seen.add(n)
    return rows


def speed_evidence(card, tree, records):
    """只核对已验真、同树同卡的补充索引，不替代原始回执和其他门。"""
    if (card not in BY or len(BY)!=597 or not isinstance(records,list) or
            type(tree) is not str or not re.fullmatch('[a-f0-9]{40}',tree)):
        return False
    jobs = speed_plan(BY, False).get(card, [])
    if not jobs:
        return False
    expected = {(j['id'],n,k) for j in jobs for n,k in
                [(0,'accept'),(0,'reject'),(0,'mutant'),(0,'restore')] +
                [(s['n'],k) for s in j['steps'] for k in ('red','green','regress')]}
    used = set()
    for r in records:
        if (type(r) is not dict or set(r)!={'card','tree','id','n','kind','receipt'} or
                r['card']!=card or r['tree']!=tree or type(r['n']) is not int or
                any(type(r[k]) is not str or not r[k].strip() for k in ('id','kind','receipt'))):
            return False
        item = r['id'],r['n'],r['kind']
        if item not in expected or r['receipt'] in used:
            return False
        expected.remove(item)
        used.add(r['receipt'])
    return not expected


def _freeze(cards, outer, partial):
    for i,c in cards.items():
        problem = _contract_error(c,c['how'])
        if problem:
            raise ValueError(i+' '+problem)
    if not partial:
        if _fingerprint(outer) != '689b5ed9315f8119babb6da616e571481e7f4c47372149a969d08c5c5c81c0bf':
            raise ValueError('外环判据或提供者偏离独立复核表')
    rows = {i:{k:c.get(k) for k in ('cases','contract','how','after','by','stage','os','tests','red_cmd','green_cmd')}
            for i,c in cards.items()}
    if _fingerprint(rows) != ('8d5a91c5ba2bc9df72a19b4de1344c8b731cefa99ba25645d95a9ff859473d1f' if partial else '9a0b9776a7ccb37d91a2b30d3dc36a77e23deb30004869b553e58f1137152597'):
        raise ValueError('测试契约或步骤已改变，需独立重审')


def review_cycles(row, records, red, tree, merged=()):
    """只核受信执行器已验证的回执索引，无法用此投影证明实际跑过。"""
    if (any(type(x) is not str or not x.strip() for x in (red,tree)) or merged is None
            or not isinstance(records,list) or row.get('id') not in BY):
        return False
    expected = execution_manifest(ROOT, [], [], row['phase'], merged)[row['id']]
    if (expected['cycles'] != row['cycles'] or expected['steps'] != row['steps']
            or not expected['cycles'] or any(not isinstance(x,dict) or type(x.get('n')) is not int for x in records)):
        return False
    return records == [dict(n=g['step'], tree=tree, red=red, cases=g['target'],
                            regress=g['regress'], evidence=g['evidence']) for g in row['cycles']]


def review_cross(row, records, tree, merged):
    """仅核对同树逐组覆盖。任何未获授权的评测仍按原门单列 not run。"""
    import runpy
    rules = runpy.run_path(str(HERE/'bootstrap.py'))
    gates = dict(zip(('P15-'+k for k in 'X06 X09 X13 X17 X21 X24 X25'.split()),rules['PG_STAGES'],strict=True))
    if row.get('id') not in gates or not isinstance(merged,(set,frozenset)):
        return False
    stages = rules['PG_STAGES']
    due = stages[:stages.index(gates[row['id']])+1]
    for key, registry in [('gate_selection',rules['progressive_manifest']()), ('gate_bridges',bridge_jobs())]:
        if row[key] != [j for j in registry if j['first_due'] in due]:
            return False
    jobs = row['gate_selection'] + row['gate_bridges']
    if type(tree) is not str or not tree.strip() or not jobs or any(not {j['owner'], *j['providers']} <= merged for j in jobs):
        return False
    required = {(j['file'],j['selector'],p,g,tree,'pass') for j in jobs
                for p in j['systems'] for g in j['groups']}
    if not isinstance(records,(list,tuple)) or any(not isinstance(x,(list,tuple)) or len(x)!=6
            or any(type(v) is not str for v in x) for x in records):
        return False
    return len(records) == len(required) and {tuple(x) for x in records} == required


def check(i, s):
    bad = []; c = BY.get(i)
    if not c: return [f'{i}：没有这张卡']
    if not isinstance(s, dict): return [f'{i}：施工单不是对象']
    e = lambda t: bad.append(f'{i}：{t}')
    m = BACK.search(json.dumps(s, ensure_ascii=False))
    if m: e(f'用“{m[0]}”指代别处，要写全')
    for k, t in dict(say=str, use=list, change=list, write=list, steps=list, red=str).items():
        if not isinstance(s.get(k), t) or t is list and not all(isinstance(x, dict) and all(isinstance(v, str) or a == 'wait' and isinstance(v, bool) or a == 'green' and isinstance(v, list) and all(isinstance(g, str) for g in v) for a, v in x.items()) for x in s[k]): e(f'缺 {k}，或类型不对')
    if not isinstance(s.get('job', []), list): e('job 类型不对')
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
            atom = _atom(x['at'])
            if not atom:
                if not (f in _names_map() and _names_map()[f] is None):
                    e(f'change {f} 的 at 要写老代码里的名字，新加的用 + 开头')
            elif '*' not in f:
                state, note = _ref_state(i, f, atom)
                if state in ('gone', 'null'):
                    print(note)
                elif state == 'unregistered':
                    msg = f'{f} 里 {atom} 没登记，跑 check_how.py names --write'
                    if _DRAFT:
                        msg = f'{f} 里 {atom} 没登记（草稿文件需合并后由规划 PR 运行 names --write）'
                    e(msg)
                elif state == 'missing': e(f'{f} 里搜不到 {atom}')
    for f in edits:
        if not any(f == g or (g.endswith('*') and f.startswith(g[:-1])) for g in cf): e(f'要改的 {f} 没写在 change 里')
    for x in s['use']:
        k = next((k for k in KINDS if k in x), None)
        late = x.get('wait') is False and k == 'card'; x = {a: b for a, b in x.items() if a != 'wait'} if late else x
        if not k or set(x) != KINDS[k] | {k}: e(f'use 的格式不对：{json.dumps(x, ensure_ascii=False)[:90]}'); continue
        lim('use ' + str(x[k])[:20], x['for'], 90)
        if k == 'old':
            t = old(x['old']); atom = _atom(x['name'])
            if t is None and x['old'] in _names_map() and _names_map()[x['old']] is None:
                if atom:
                    print(_explain_note(i, x['old'], atom, 'null'))
            elif t is None: e(f'use：main 上没有 {x["old"]}')
            elif not atom: e(f'use：{x["old"]} 里搜不到 {x["name"]}')
            elif '*' not in x['old']:
                state, note = _ref_state(i, x['old'], atom)
                if state in ('gone', 'null'):
                    print(note)
                elif state == 'unregistered':
                    msg = f'use：{x["old"]} 里 {x["name"]} 没登记，跑 check_how.py names --write'
                    if _DRAFT:
                        msg = f'use：{x["old"]} 里 {x["name"]} 没登记（草稿文件需合并后由规划 PR 运行 names --write）'
                    e(msg)
                elif state == 'missing': e(f'use：{x["old"]} 里搜不到 {x["name"]}')
        elif k == 'card':
            if x['card'] not in BY: e(f'use：没有 {x["card"]}'); continue
            if x['card'] not in BEFORE[i] and not late: e(f'use：{x["card"]} 不排在 {i} 前面，用不上')
            if x['card'] in BEFORE[i] and late: e(f'use：{x["card"]} 已经排在 {i} 前面，去掉 wait')
            w = word(x['name'])
            if w and not re.search(r'(?<![A-Za-z0-9_])' + re.escape(w[-1]) + r'(?![A-Za-z0-9_])', CTEXT[x['card']] + ALLDOC): e(f'use：设计和 {x["card"]} 里都搜不到 {x["name"]}')
        elif k == 'crate' and x['crate'].split('::')[0].replace('_', '-') not in LOCK and x['crate'].split('::')[0] not in LOCK: e(f'use：{x["crate"]} 不在锁文件，也不在约定第 3 节的单子里')
    if not bad:
        problem = _contract_error(c,s)
        if problem: e(problem)
    return bad

def roll(have, want):
    """拿挑战登记里的卡号逐个比，缺哪张、多哪张都点名。"""
    return [f'缺卡 {i}' for i in sorted(want - have)] + [f'登记里没有的卡 {i}' for i in sorted(have - want)]


def module_card_ids(text):
    ids = set()
    for line in text.splitlines():
        if not line.startswith('- **卡**：'):
            continue
        raw = line.split('：', 1)[1].strip().rstrip('。')
        for group in raw.split('；'):
            group = group.strip()
            if group.startswith('批 '):
                group = group[2:]
            _, sep, short = group.partition('：')
            if not sep:
                continue
            for token in short.split():
                ids.add(token if token.startswith('P1-') else 'P15-' + token)
    return ids


def card_id_errors(have, modules_text=None):
    if modules_text is None:
        modules_text = (ROOT / 'docs/proposals/p15/10-modules.md').read_text(encoding='utf-8')
    have, want = set(have), module_card_ids(modules_text)
    return [f'缺卡 {i}' for i in sorted(want - have)] + \
        [f'不在模块清单里的卡 {i}' for i in sorted(have - want)]


def selftest():
    global _HOW_NAMES
    if not (HERE / 'how-samples.json').is_file(): raise SystemExit('自测要用 how-samples.json 和产品卡，它们在规划的第 3 份里，合了再跑')
    saved_names, saved_txt = _HOW_NAMES, dict(_txt)
    real = _names_map()
    _HOW_NAMES = {f: (None if v is None else {nm: set(cs) for nm, cs in v.items()}) for f, v in real.items()}
    for rel_f, nm, ci in (('tools/selftest.sh', 'discover', 'P15-L03'),
                          ('crates/agent-kernel/src/event.rs', 'Event', 'P15-L03')):
        entry = _HOW_NAMES.get(rel_f)
        if entry is None:
            entry = {}
        entry.setdefault(nm, set()).add(ci)
        _HOW_NAMES[rel_f] = entry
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
    assert '不是对象' in check(i, None)[0]; broke(lambda s: s['use'].append(None), '类型不对'); broke(lambda s: s['steps'][0].update(do=None), '类型不对'); broke(lambda s: s['steps'][0].update(green={'a': 1}), '类型不对')
    assert roll({'A', 'C'}, {'A', 'B'}) == ['缺卡 B', '登记里没有的卡 C'], '换掉一张卡要点名'
    try:
        known_files = list(_names_map().keys())
        _HOW_NAMES = {k: {} for k in known_files}
        b = check(i, copy.deepcopy(g[i]))
        assert any('没登记，跑 check_how.py names --write' in x for x in b), b
        _HOW_NAMES = {'crates/agent-runtime/src/driver.rs': {'finish': {'P15-B01'}}}
        _txt['crates/agent-runtime/src/driver.rs'] = 'fn other() {}\n'
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            b = check('P15-B01', copy.deepcopy(g['P15-B01']))
        assert not any('搜不到 finish' in x for x in b), b
        assert '说明：P15-B01' in buf.getvalue() and 'finish' in buf.getvalue(), buf.getvalue()
        _HOW_NAMES = {k: {} for k in known_files}
        s = copy.deepcopy(g['P15-B01'])
        s['change'][0]['at'] = 'no_such_fn'
        assert any('搜不到 no_such_fn' in x for x in check('P15-B01', s))
    finally:
        _HOW_NAMES = saved_names
        _txt.clear(); _txt.update(saved_txt)
    print('自测：20 条坏样本都抓住了，样板都过')


# R15.4 受信规划投影。受理端必须重新算实际树，绝不从 PR 加载本模块或执行这里的命令。
_SYSTEM_CHANGE = re.compile(
    r'crates/[^/]+/(?:src/(?:[^/]+/)*os(?:_[^/]*)?\.rs|tests/(?:[^/]+/)*os_[^/]*\.rs)'
    r'|crates/agent-std/src/(?:env|store|ext/mcp|mcp)/.+|crates/agent-cli/src/os_signals\.rs'
    r'|install/.+|tools/package\.sh|\.github/(?:workflows|actions)/.+|\.cargo/config\.toml'
    r'|rust-toolchain\.toml|Cargo\.lock', re.DOTALL)
_SPECIAL = {'apple_container_is_a_real_virtual_machine': 'macos-26+apple-container',
            'kata_is_a_real_virtual_machine': 'linux+kata',
            'spans_reach_the_official_collector_while_it_runs': 'otel-collector',
            'clean_machine_to_first_job_in_five_minutes': 'clean-machine'}


def _known(values, field):
    if values is None:
        return set()
    if not isinstance(values, (list, tuple, set, frozenset)) or any(
            not isinstance(v, str) or not v or '\x00' in v for v in values):
        raise ValueError(field)
    if field == 'changed' and any(set(p.split('/')) & {'', '.', '..'} or '\\' in p for p in values):
        raise ValueError('需要仓库相对路径，含改名前后两端')
    return set(values)


def execution_manifest(root, changed=None, labels=None, phase='pr', merged=None):
    """只读逐卡需求。changed 是所有增删、改名前后路径。merged 是候选前主干卡号集。
    None 代表未知；[] 表示确知为空。规划缺输入只出阻断投影。永不证明已运行或授权。
    """
    if phase not in ('pr', 'main', 'batch'):
        raise ValueError('phase')
    missing = [k for k, v in [('changed', changed), ('labels', labels), ('merged', merged)] if v is None]
    files, tags, base = _known(changed, 'changed'), _known(labels, 'labels'), _known(merged, 'merged')
    tasks = Path(root).resolve() / 'docs/tasks'
    prop = tasks.parent / 'proposals/p15'
    deck, errors = T.load(str(tasks))
    if errors:
        raise ValueError(errors)
    zero = read(prop / 'batch0-cards.json')['tasks']
    cards = {c['id']: c for c in zero + deck}
    partial = not deck
    if ({c['id'] for c in zero} != {f'P1-X{n}' for n in (42,43,44,45,47,48,49,55,56)}
            or len(cards) != len(zero) + len(deck) or len(cards) not in (9, 597) or base - cards.keys()):
        raise ValueError('卡号、重号、基线或数量不符')
    if partial:
        missing.append('eight-slices')
    import hashlib
    challenge_file = tasks / '_p15-challenges.json'
    challenges = {} if partial and not challenge_file.exists() else read(challenge_file)['challenges']
    if not partial and (cards.keys() != challenges.keys() or not all(challenges.values())
                        or sum(map(len, challenges.values())) != 2794
                        or hashlib.sha256(challenge_file.read_bytes()).hexdigest() !=
                        'cdabba0e72328f7184efd36927a98170257cfe3b1a20459760751ee476e42ee7'):
        raise ValueError('挑战覆盖不完整')
    deps = T.deps(zero + deck)
    T.reach(deps)  # 拒绝环，防止过滤未登记前置后误发。
    if not partial and any(set(c['after']) - cards.keys() for c in cards.values()):
        raise ValueError('未知前置')
    registry_file = prop / 'blocks.json'
    outer = [] if partial and not registry_file.exists() else read(registry_file)['outer']
    _freeze(cards, outer, partial)
    speed = speed_plan(cards, partial)
    registry = {o['name']: o for o in outer}
    if (not partial and len(registry) != 702) or len(outer) != len(registry):
        raise ValueError('外环登记数量或重名')
    names = {i: {v['name'] for v in c['cases']} for i, c in cards.items()}
    related = {i: [] for i in cards}
    # 与当前卡无关但早已到期的仍须验。共用不可变身份序列，避免丢掉回归检查。
    already_due = []
    for o in outer:
        owner, name = o['card'], o['name']
        required = {owner, *o['by']}
        if not partial and (o['level'] not in {'eval', 'scene', 'joint'} or not o['by'] or required - cards.keys() or name not in names[owner]):
            raise ValueError(f'{name} 外环正文、提供者或用例缺失')
        on = o.get('on', [])
        lane = ('eval' if o['level'] == 'eval' else 'hand' if on == ['hand']
                else 'nightly' if on == ['nightly'] else 'ci')
        platforms = on or cards.get(owner, {}).get('os') or ['linux']
        if lane == 'ci' and set(platforms) - {'linux', 'windows', 'macos'}:
            raise ValueError(f'{name} 非法系统')
        if not partial and merged is not None and required <= base and lane == 'ci':
            already_due.append(name)
        for i in sorted(required & cards.keys()):
            due = None if partial or merged is None else required <= base | {i}
            related[i].append(dict(name=name, card=owner, by=o['by'], stage=o['stage'], level=o['level'],
                                   late=o.get('late', False), lane=lane, due=due, on=on,
                                   targets=platforms if lane == 'ci' else [],
                                   waiting=None if due is None else sorted(required - base - {i})))
    import runpy
    rules = runpy.run_path(str(HERE / 'bootstrap.py'))
    jobs = rules['job_manifest']((HERE / '04-testing.md').read_text(encoding='utf-8'))
    if len(jobs) != 18 or any(not j['goal'] or not j['negative'] for j in jobs):
        raise ValueError('批门作业目录不完整')
    stages = rules['PG_STAGES']
    pg, bridges = rules['progressive_manifest'](), bridge_jobs()
    if not partial:
        _check_cross(cards,bridges,stages)
        for stage in stages:
            due = stages[:stages.index(stage)+1]
            expanded = [(j['file'],j['selector'],p,g,'pass') for j in pg if j['first_due'] in due
                        for p in j['systems'] for g in j['groups']]
            if rules['progressive_reject'](stage,expanded):
                raise ValueError('渐进选择分组缺失或重复')
    known = not partial and merged is not None
    baseline_bridges = [j for j in bridges if known and {j['owner'], *j['providers']} <= base]
    formal = FORMAL
    result = {}
    for i, c in sorted(cards.items()):
        how, cases, local = c['how'], c['cases'], names[i]
        guards = [v['name'] for v in cases if v.get('expect') == 'pass']
        steps = how['steps']
        green = [k for step in steps for k in step['green']]
        if (not local or len(local) != len(cases) or len(green) != len(set(green))
                or local != set(green) | set(guards) or set(how.get('job', [])) - local):
            raise ValueError(f'{i} 内环步骤或用例归属不完整')
        proof = 'PLAN' if i == 'P1-X42' else '机器验'
        skeleton = i.startswith('P15-G')
        gate = c.get('kind') == 'gate'
        double = skeleton or (c.get('_area') in {'flow', 'runner', 'ledger', 'act', 'box'} and c['tier'] == 'strong')
        critical = i.startswith(('P15-F', 'P15-L', 'P15-P')) or (
            i.startswith('P15-R') and any(v['kind'] == 'crash' for v in cases))
        double = double or critical
        mutants = proof != 'PLAN' and (i == 'P1-X45' or 'P1-X45' in base or c['stage'] != '0')
        runs, trial = c.get('runs', []), {}
        os_set = set(c.get('os', []))
        for v in cases:
            os_set.update(v.get('os') or [])
            if 'run' in v:
                matches = [r for r in runs if r == v['run'] or r.startswith(v['run'] + '@')]
                if not matches:
                    raise ValueError(f'{i} 试验目标缺失')
                trial[v['name']] = matches
        for run in runs:
            host = run.split('@')[1].split('-')[0]
            os_set.add('linux' if host == 'ubuntu' else host)
        if os_set - {'linux', 'macos', 'windows'}:
            raise ValueError(f'{i} 非法平台')
        declared = set(c['owns'] + c['edits'] + c['tests'] + c.get('fixtures', []) + c.get('creates', []))
        paths = declared | files
        hits = sorted(p for p in paths if _SYSTEM_CHANGE.fullmatch(p))
        reasons = [label for label, condition in (
            ('batch0', c['stage']=='0'), ('unknown', missing), ('all-tree', phase != 'pr'), ('plan', proof == 'PLAN'), ('skeleton', skeleton),
            ('gate', gate), ('os-matrix', 'os-matrix' in tags), ('system', hits)) if condition]
        waits, special, now = [], set(), []
        for o in related[i]:
            name = o['name']
            if o['lane'] != 'ci':
                if name in _SPECIAL:
                    special.add(_SPECIAL[name])
                continue
            if o['due'] is not False:
                now.append(name)
                os_set.update(set(o['targets']) - {'macos'})
                if 'macos' in o['on']:
                    os_set.add('macos')
            elif (not skeleton and not o['late'] and o['stage'] == c['stage'] and i in o['by']
                  and o['waiting'] == [o['card']] and o['card'] not in o['by']):
                waits.append(o['card'])
        active, pending = [], {}
        linked = [j for j in bridges if i == j['owner'] or i in j['providers']]
        for job in linked:
            needed = {job['owner'], *job['providers']} - base - {i}
            if not known or needed:
                pending[job['selector']] = sorted(needed) if known else None
            else:
                active.append(job['selector'])
                os_set.update(job['systems'])
        if os_set - {'linux'} or any('macos' in o['targets'] for o in related[i] if o['name'] in now):
            reasons.append('require-os-matrix')
        platforms = {p: 'full' if reasons or p == 'linux' else 'none' for p in ('linux','windows','macos')}
        challenge_rows = challenges.get(i, [])
        for ch in challenge_rows:
            if 'case' in ch:
                if ch['case'] not in local and ch['case'] not in registry:
                    raise ValueError(f'{i} 挑战用例缺失')
            elif ch.get('when') not in {'pr', 'batch', 'nightly'}:
                raise ValueError(f'{i} 挑战时机缺失')
        # 用例保留原断言。把例外单列，永远不能拿空的普通红测冒充试验或手验。
        tdd = {}
        for v in cases:
            k = v['name']
            o = registry.get(k)
            body = o and o['card'] == i
            if proof == 'PLAN':
                rule = 'plan'
            elif k in guards:
                rule = 'pass-then-break'
            elif k in trial:
                rule = 'trial'
            elif body and (o['level'] == 'eval' or set(o.get('on', [])) & {'hand', 'nightly'}):
                rule = 'batch-special'
            elif i=='P15-G02' and k in {'a_command_not_built_yet_says_whose_it_is','replace_file_is_whole_or_absent'}:
                rule = 'red-then-green'
            elif skeleton or gate:
                rule = 'skeleton-three-os' if skeleton else 'batch-gate'
            elif body and merged is not None and set(o['by']) <= base:
                rule = 'pass-then-break'
            elif not body and c.get('kind') == 'tests' and not runs:
                rule = 'restore-bug-assert-red'
            elif body and set(o['by']) - {i} and merged is not None and not set(o['by']) <= base | {i}:
                rule = 'outer-red-until-due'
            elif body and merged is None and set(o['by']) - {i}:
                rule = 'recompute-by'
            elif body and i not in o['by']:
                rule = 'pass-then-break'
            else:
                rule = 'red-then-green'
            tdd[k] = rule
        specials = [o['name'] for o in outer if gate and o['stage'] == c['stage']
                    and (o['level'] == 'eval' or set(o.get('on', [])) & {'hand', 'nightly'})]
        special.update(_SPECIAL[k] for k in specials if k in _SPECIAL)
        kinds = set(tdd.values())
        proof_jobs = ['plan-review','planning-challenges'] if proof=='PLAN' else [
            label for label,applicable in (
                ('assertion-red',kinds & {'red-then-green','outer-red-until-due','restore-bug-assert-red'}),
                ('initial-pass-then-break','pass-then-break' in kinds),
                ('trial-red-check','trial' in kinds),
                ('skeleton-three-os',skeleton), ('five-bad-samples',i=='P15-G01'),
                ('batch-gate',gate),('gate-negative-controls',gate),
                ('batch-special','batch-special' in kinds),('recompute-by','recompute-by' in kinds),
                ('independent-review',True),('all-applicable-green',True)) if applicable]
        due_ids = rules['roster']({'P15-X24': 'A', 'P15-X25': 'B'}.get(i, c['stage'])) if gate else {}
        stage = {'P15-X24':'A', 'P15-X25':'B'}.get(i,c['stage'])
        cumulative = stages[:stages.index(stage)+1] if gate else ()
        additions = speed.get(i, [])
        cycles = _cycles(c,tdd,guards)
        for g in cycles:
            g['speed'] = [dict(id=j['id'],**s) for j in additions for s in j['steps'] if s['n']==g['step']]
        result[i] = dict(
            speed=additions,
            judge_controls=(['positive-control','targeted-negative','restore-and-replay']
                            if c.get('kind') == 'tests' and not runs else []),
            contract=c['contract'], interfaces=how['use'], cycles=cycles,
            selection_jobs=[j for j in pg if i == j['owner'] or i in j['providers']],
            gate_selection=[j for j in pg if j['first_due'] in cumulative],
            bridges=linked, bridge_due=active, bridge_waiting=pending,
            bridge_regress=[j['selector'] for j in baseline_bridges],
            gate_bridges=[j for j in bridges if j['first_due'] in cumulative],
            operational_deps=formal.get(i, []),
            batch_jobs=[j for j in jobs if i == j['owner'] or i in j['providers']],
            gate_jobs=[j for j in jobs if j['id'] in due_ids],
            id=i, stage=c['stage'], phase=phase, after=c['after'], deps=deps[i], locks=c.get('locks', []),
            blocked=missing + sorted(set(waits) | ((set(deps[i]) | set(formal.get(i, []))) - base)), dispatch=False,
            gate_special=specials, kind=c.get('kind') or ('skeleton' if skeleton else 'work'),
            fixtures=c.get('fixtures', []), creates=c.get('creates', []), freezes=c.get('freezes', False),
            files=sorted(declared), optional=c.get('optional', False),
            machines={p: target for p, target in (
                ('linux', 'ubuntu-24.04-x64'), ('macos', 'macos-15-arm64'), ('windows', 'windows-2025-x64'))
                      if platforms[p] != 'none'},
            mutants_after_x45=(not mutants and proof!='PLAN'), proof=proof, reviews=0 if proof == 'PLAN' else 1 + int(double), mutants=mutants,
            cases=cases, job=how.get('job', []), steps=steps, red=how['red'], guards=guards, tdd=tdd,
            red_cmd=c['red_cmd'], green_cmd=c['green_cmd'], tests=c['tests'], evidence=c.get('evidence', []),
            benign=c.get('benign', []), replaces=c.get('replaces', []), challenges=challenge_rows,
            outer=related[i], baseline_due=already_due.copy(), main_platforms=["linux","windows","macos"],
            special=sorted(special), runs=runs, trial=trial, network=c.get('network', False),
            platforms=platforms, reasons=reasons, hits=hits, os=c.get('os', []),
            check=['fmt','deny','rails','docs','plan','model','changes','test','offline','clippy'] + (['mutants'] if mutants else [])
                  + (['task-branch','cubic-review'] if phase=='pr' else [])
                  + (['test-macos','test-windows'] if reasons else []),
            proof_jobs=proof_jobs, mutation_scope='all' if critical else 'targeted',
            break_rules=dict(branch=None if proof=='PLAN' else 'check/'+i, min_distinct=0 if proof=='PLAN' else 2,
                test_only_delivery=c.get('kind')=='tests' and not runs, reject=c['contract']['reject'],
                guards=[k for k,r in tdd.items() if r=='pass-then-break'],
                pr=[n for n,ch in enumerate(challenge_rows,1) if 'case' not in ch and ch.get('when')=='pr'],
                in_diff=critical, parallel_with=None if proof=='PLAN' else 'test',
                runner=None if proof=='PLAN' else 'MUTANTS_RUNNER'),
            extra=[] if proof=='PLAN' else ['guard-and-stub-assertions','independent-review','challenge',
                'fault-and-side-effect','evidence','benign','review-seven-verdicts'])
    return result

if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] != 'names' and a != ['自测']:
        _DRAFT = True
    if a == ['names', '--write']:
        write_names()
        sys.exit()
    if a == ['自测']: selftest(); sys.exit()
    bad, seen = [], {}
    if not a:
        modules_p = ROOT / 'docs/proposals/p15/10-modules.md'
        ids = [i for i, c in BY.items() if c.get('kind') != 'fix']
        if modules_p.is_file():
            bad += card_id_errors(ids, modules_p.read_text(encoding='utf-8'))
        else:
            bad.append('缺模块清单，核不了少了哪张')
        book = ROOT / 'docs/tasks/_p15-challenges.json'
        fix_ids = {i for i, c in BY.items() if c.get('kind') == 'fix'}
        if book.is_file():
            try:
                book_data = read(book)
            except (OSError, ValueError) as exc:
                bad.append(f'挑战清单读不了：{exc}')
            else:
                if not isinstance(book_data, dict):
                    bad.append('_p15-challenges.json: 最外层要是对象')
                elif not isinstance(book_data.get('challenges'), dict):
                    bad.append('_p15-challenges.json: challenges 要是对象')
                else:
                    challenge_keys = set(book_data['challenges'].keys())
                    challenge_ids = challenge_keys - fix_ids
                    bad += roll(set(ids), challenge_ids)
                    for i in sorted(fix_ids):
                        if i not in challenge_keys:
                            bad.append(f'缺挑战 {i}')
        else:
            bad.append('缺挑战登记，核不了少了哪张')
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
