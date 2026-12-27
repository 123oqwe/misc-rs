"""Offline only. No runners, paid calls, repository writes or credentials."""
import csv, hashlib, heapq, json, os, runpy, sys
from collections import defaultdict
from fnmatch import fnmatchcase
from pathlib import Path
from statistics import median
D=Path(__file__).resolve().parent
root=D.parents[2]
compiler=runpy.run_path(str(D/'check_how.py'))
cards=compiler['BY']
graph=compiler['T'].deps(list(cards.values()))
anc=compiler['T'].reach(graph)
behind=defaultdict(int)
paths={i:set(t['tests']+t['owns']+t['edits']+t.get('creates',[])+t.get('fixtures',[])) for i,t in cards.items()}
for i,c in cards.items():
    for pair in c['how'].get('rename_pairs',[]):paths[i].update(pair)
locks={i:set(t.get('locks',[])) for i,t in cards.items()}
for i in graph:
    for k in anc[i]:
        behind[k]+={'S':1,'M':2,'L':3}[cards[i]['size']]
rank=sorted(graph,key=lambda i:(-behind[i],i))
base={i for i in cards if cards[i]['stage']=='0'}
gates={i for i,c in cards.items()if c.get('kind')=='gate'}
def overlap(x,y):
    if x & y:return True
    return any(fnmatchcase(p,q) or fnmatchcase(q,p) or
        p.split('*')[0].startswith(q.split('*')[0]) or q.split('*')[0].startswith(p.split('*')[0])
        for p in x for q in y if '*' in p or '*' in q)
collision=defaultdict(set)
by_file=defaultdict(set)
for i in graph:
    for f in paths[i]:by_file[f].add(i)
    for f in locks[i]:by_file['lock:'+f].add(i)
for ids in by_file.values():
    for i in ids:collision[i].update(ids-{i})
for i in graph:
    if any('*' in p for p in paths[i]):
        for k in graph:
            if k!=i and overlap(paths[i],paths[k]):
                collision[i].add(k);collision[k].add(i)
for i in graph:
    if cards[i]['stage']=='0':continue
    assert not (set(graph[i])-cards.keys())
def next_card(done,busy,zero_ok):
    taken=set(busy)
    for i in busy:taken.update(collision[i])
    return next((i for i in rank if i not in done and i not in taken and (zero_ok or i in base)
                 and all(p in done for p in graph[i])),None)

def simulate(rows,lanes,seed,mode):
    # Times in minutes. A slot is a disposable VM, never a persistent worker.
    t=0; heap=[]; done=set();busy=set(); merged=[];peak=0;zero_ok=False
    pools={'big':[0]*4,'small':[0]*4,'mac':[0],'windows':[0]*6,
           'gh':[0]*12,'apple':[0]*3}
    waits=defaultdict(list);jobs=defaultdict(int); times={};clock=None;serial=0
    def push(at,event,i):
        nonlocal serial
        serial+=1;heapq.heappush(heap,(at,serial,event,i))
    def u(i,event):
        return int(hashlib.sha256(f'{seed}/{i}/{event}'.encode()).hexdigest()[:8],16)/4294967296
    def job(pool,length,phase):
        hosted=not zero_ok or mode=='hosted'
        group=({'big':'gh','small':'gh','mac':'apple'}.get(pool,pool) if hosted else pool)
        slots=pools[group]
        eligible=range(2,4) if group=='big' and phase=='mutants' else range(len(slots))
        slot=min(eligible,key=slots.__getitem__)
        first=slots[slot]
        start=max(t,first);waits[group].append(start-t);jobs[group]+=1
        growth=1+3.4*len(done)/597 if pool!='small' else 1
        factor=1 if group not in ('big','small','mac') else {'big':1.6,'mac':1.5,'small':1}[group]
        overhead=.55 if group in ('big','mac','small') else .2
        if mode=='pressure' and group in ('big','small','mac'):factor/=1.5
        end=start+overhead+length*growth/factor
        slots[slot]=end
        return end
    def start_ci(i,phase):
        cross=i in base or phase=='main' or rows[i]['platforms']['macos']=='full'
        ends=[job('big',x,phase) for x in (4.82,3.58,1.01)]
        ends+=[job('small',x,phase)for x in ([1.4]+[1]* (6 if phase=='main' else 8))]
        if cross:ends +=[job('mac',2.51,phase),job('windows',6.62,phase)]
        if phase in ('green','recheck') and ('P1-X45' in done or i=='P1-X45'):
            ends.append(job('big',12 if rows[i]['mutation_scope']=='all' else 2,'mutants'))
        push(max(ends),phase,i)
    while len(done)<len(graph):
        while len(busy)<(lanes if zero_ok else 4):
            i=next_card(done,busy,zero_ok)
            if not i:break
            assert not(collision[i]&busy) and set(graph[i])<=done
            busy.add(i);peak=max(peak,len(busy))
            n=len(cards[i]['cases'])
            push(t+5+.55*n,'start',i)
        if not heap:raise ValueError('blocked '+str(set(graph)-done))
        t,_,event,i=heapq.heappop(heap)
        if event=='start':start_ci(i,'red')
        elif event=='red':
            cost={'S':12,'M':23,'L':36}[cards[i]['size']]+10*rows[i]['reviews']
            if u(i,'review')<.15:cost+=20
            push(t+cost,'build',i)
        elif event in ('build','retry'):start_ci(i,'green' if event=='build' else 'recheck')
        elif event in ('green','recheck'):
            if event=='green' and u(i,'ci')<.23:push(t+15,'retry',i)
            else:push(t+8,'reviewed',i)
        elif event=='reviewed':
            push(job('small',1,'cubic'),'merge',i)
        elif event=='merge':
            if i=='P15-X24':
                clock=t
                push(t+72*60+180,'admit',i)
            elif i=='P15-X25':
                assert clock is not None
                push(max(t,clock+168*60)+180,'admit',i)
            elif i in gates:push(t+180,'admit',i)
            else:push(t,'admit',i)
        elif event=='admit':
            # Conservative: reserve full main coverage for each merge, no collapse credit.
            pending=next((v for v in busy if v in gates and v in merged),None)
            if pending:push(t+1,'admit',i);continue
            merged.append(i);start_ci(i,'main')
        elif event=='main':
            assert i in busy and i not in done
            done.add(i);busy.remove(i)
            if i in gates:times[i]=round(t/1440,3)
            if not zero_ok and base<=done:
                push(t+180,'zero',i)
        elif event=='zero':
            times['0']=round(t/1440,3);zero_ok=True
    assert len(done)==597 and len(merged)==597 and peak<=lanes and clock and t>=clock+168*60
    return dict(mode=mode,lanes=lanes,seed=seed,days=round(t/1440,3),peak=peak,
        stages=times,jobs=dict(jobs),wait95={k:round(sorted(x)[int(.95*(len(x)-1))],1)for k,x in waits.items()})
def plan():
    return compiler['execution_manifest'](root,[],[],'pr',[])
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    assert len(graph)==597 and len(base)==13
    assert overlap({'src/a'},{'src/*'}) and not overlap({'a'},{'b'})
    assert 'P1-X45' in collision['P1-X49'] and 'P1-X55' in collision['P1-X44']
    assert next_card(set(),set(),False)=='P1-X42'
    assert next_card(base,set(),False) is None
    assert next_card(base,set(),True)=='P15-G01'
    rows=plan()
    if '--matrix' in sys.argv:
        for mode,lanes in [('hosted',4),('hosted',8),('two',4),('two',6),('two',8),('pressure',8)]:
            for seed in range(1,6):
                print(json.dumps(simulate(rows,lanes,seed,mode)),flush=True)
    else:print(json.dumps(simulate(rows,8,1,'two')))
