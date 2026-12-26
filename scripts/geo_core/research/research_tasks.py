"""Research adapters. Human and program requests use the same stage validators."""
from . import inquiry, research_flow, specialist
from ..study import checked, now

# A plan may propose a follow-up, never grant it. New modules only need an
# adapter with a planner and a command builder. No client-supplied action names.
REGISTRY = {}


def register(key, title, plan, command):
    if key in REGISTRY:
        raise ValueError('重复的研究模块')
    REGISTRY[key] = (title, plan, command)


def directions(s, level):
    runs = s.get('researchRuns', [])
    recent = runs[-1] if runs else {}
    gaps = [x['key'] for x in recent.get('gaps', [])]
    order = list(dict.fromkeys(gaps + ['behavior', 'recall', 'evidence', 'roles', 'special', 'strategy']
                               + list(inquiry.MODULES)))
    return dict(keys=order[:(2, 4, len(order))[level]], depth='deep' if s.get('v6') or level == 2 else 'joint',
                previous=recent.get('id', ''))


def combine(s, b, plan):
    keys = inquiry.select(b.get('keys', plan['keys']))
    mode = b.get('mode', 'local')
    checked(mode in ('local', 'analyse'), '请选择程序复算或模型研判')
    return dict(action='geoRun', keys=keys, mode=mode, depth=plan['depth'],
                retrieval='off', focus=b.get('focus','')[:300], calls=b['calls'])


def revisit(s, level):
    m = (s.get('manifests') or [{}])[-1]
    rows = m.get('rows', [])
    n = min(len(rows), (1, 3, 6)[level])
    first = [a for a in s['answers'].values() if a['kind'] == 'collect']
    ready = bool(n and m.get('started') and len(m.get('models', [])) == 3 and
                 len(first) == m.get('calls') and set(m['models']) == set(s['models']))
    return dict(ready=ready, count=n, pages=(2, 6, 12)[level])


def lab(s, b, plan):
    checked(plan['ready'] and b['calls'] == 0, '专项预演需要三家完整同题首答')
    return dict(action='labPlan', category=(b.get('category') or s['brand'])[:90],
                expected=(b.get('focus') or s['goal'] or s['brand'])[:500],
                random=0, target=plan['count'], pages=plan['pages'], calls=0)


def questions(s, level, current=None):
    runs = s.get('researchRuns', [])
    if not runs or not (current or inquiry.matcher(s))(runs[-1]):
        return dict(run='', items=[])
    r = runs[-1]
    by_code = {k:v['question'] for k,v in r.get('examples', {}).items()}
    items = []
    for i, gap in enumerate(r['gaps']):
        seed = next((by_code[k] for k in gap.get('refs', []) if k in by_code), s['brand'])
        ask = {'behavior':'还有哪些用户场景容易被遗漏？', 'recall':'在什么条件下会换成其他选择？',
               'roles':'有哪些可替代选项，各自适用什么条件？', 'evidence':'哪些公开原文可以核实这些说法？',
               'special':'换一个使用条件后，选择会改变吗？', 'strategy':'哪些事实足以推翻这个建议？'}
        text = seed[:130] + ' ' + ask.get(gap['key'], '有什么反例？')
        if not any(x['text'] == text for x in items):
            items.append(dict(gap=i, reason=gap['text'], text=text))
    return dict(run=r['id'], items=items[:(1, 3, 6)[level]])


def probe(s, b, plan):
    checked(plan['run'] and b.get('run') == plan['run'], '请先复算当前研究')
    return dict(action='geoProbe', run=plan['run'], origin='交付中心' if b['action']=='deliveryResearch' else '研究', gap=b.get('gap', -1),
                text=b.get('text'), model=b.get('model'), calls=b['calls'])


def preset(title, keys):
    def plan(s, level):
        return dict(keys=keys,depth='deep' if s.get('v6') or level==2 else 'joint',preset=True)
    def command(s,b,p):
        return combine(s,dict(b,keys=keys),p)
    register('+'.join(keys),title,plan,command)


# Presets are read-only over existing evidence. A caller cannot attach a book
# or silently change a preset's scope, even when submitting the command directly.
preset('用户需求与发现机会',['behavior','recall'])
preset('竞品入选与引用来源',['roles','evidence'])
preset('稳定性与优化试点',['special','strategy'])
register('combine', '组合研判', directions, combine)
register('revisit', '复测与原页核验', revisit, lab)
register('probe', '定向补问', questions, probe)


def plans(s):
    current=inquiry.matcher(s) if s.get('researchRuns') else ''
    return {k:dict(title=title,levels=[plan(s,n,current) if plan is questions else plan(s,n)
                                      for n in range(3)])
            for k,(title,plan,_) in REGISTRY.items()}


def run(w,c,s,b,level):
    checked(s['mode']=='live' and b.get('confirmed') is True and type(b.get('calls')) is int,
            '请确认研究范围和请求次数')
    checked(type(level) is int and 0<=level<=2 and isinstance(b.get('module'),str)
            and isinstance(b.get('focus',''),str), '请核对专项参数')
    _, planner, build = checked(REGISTRY.get(b.get('module')), '无效的研究模块')
    spec = build(s,b,planner(s,level))
    checked(spec['action'] in ('labPlan','geoRun','geoProbe') and not spec.get('books'),'研究任务不能编制报告')
    if spec['action']=='labPlan':
        specialist.change(w,c,s,spec)
    else:
        research_flow.change(w,s,spec,c)
    item=dict(at=now(),module=b['module'],level=level,keys=spec.get('keys',[]),calls=b['calls'],
              origin='交付中心' if b['action']=='deliveryResearch' else '专项研究')
    if spec['action']=='labPlan':
        item['lab']=s['labs'][-1]['plan']['id']
    elif spec['action']=='geoRun' and spec['mode']=='local':
        item['run']=s['researchRuns'][-1]['id']
        if b['action']=='deliveryResearch':
            s['deliveryOptions']['run']=item['run']
    else:
        item['grant']=s['taskId']
    s['researchHistory']=(s.get('researchHistory',[])+[item])[-60:]
