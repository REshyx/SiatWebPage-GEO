"""Phase 2 contracts, synthetic fixtures only."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch
from ..layout import folio
from types import SimpleNamespace
from ..research import protocol as f, specialist as lab, insights
from ..reports import dossier
from .. import workspace as w
from ..study import digest

MODELS=['deepseek/a','qwen/b','ark/c']


def fixture():
    base=[dict(id='q'+str(i),text='门店',base=i!=4,diagnostic=i==4,origin='模拟' if i<3 else '联想',named=i>=2) for i in range(5)]
    answers={}
    for q in base:
        for model in MODELS:
            k=q['id']+model
            a=dict(id=k,model=model,kind='collect',qid=q['id'],question=('品牌' if q['named'] else '附近')+'门店'+q['id'],
                   answer='品牌服务',label='主体待核' if q['named'] else '未提及',sha=digest('品牌服务'),searchMode='native',
                   refs=[dict(url='https://a.example/page#test',domain='a.example',title='品牌官网',start=-1,via='native',n=1,depth='cited')])
            answers[k]=a
    return dict(id='s',brand='品牌',models=MODELS,cells=[],grants=[],sourceHash='h',answers=answers,mode='live',manifests=[
        dict(id='m',models=MODELS,started='time',calls=len(answers),rows=base)])


def setup(s):
    l=lab.proposal(s,dict(seed=2,random=2,target=2,category='洗护',expected='品牌服务',
             template='建议送到{品牌}洗{变量}元的衣服吗',low='50',high='80',control='样本',hypothesis='建议减弱'),lambda x:x)
    s['labs']=[l]
    return l


class ResearchTests(TestCase):
    def setUp(self):
        self.s=fixture()
        self.l=setup(self.s)
        self.p=self.l['plan']

    def test_selection(self):
        self.assertEqual(len(self.p['selected']),len(set(a['qid'] for a in self.p['selected'])))
        frozen=self.p['selected'][:2]
        for a in self.s['answers'].values():
            a['label']='提及'
        self.assertEqual(frozen,setup(self.s)['plan']['selected'][:2])

    def test_budget(self):
        from ..workspace import change
        b=dict(action='labStart',lab=self.p['id'],seal=self.l['seal'],calls=self.p['calls']-1)
        self.s['status']='done'
        with self.assertRaises(ValueError):
            change(None,None,self.s,b)
        self.assertFalse(self.s['cells'])
        change(None,None,self.s,dict(b,calls=self.p['calls']))
        self.assertEqual(len(self.s['cells']),self.p['calls'])

    def test_no_author_leakage(self):
        jobs=lab.schedule(self.p,lab.indexed(self.s,self.l))
        a=lab.indexed(self.s,self.l)
        checked=Counter()
        for j in jobs:
            if j['kind']=='labVote' and j['phase']=='E':
                for k in j['units']:
                    self.assertNotEqual(a[k]['model'],j['model'])
                    checked[k]+=1
        self.assertEqual(len(checked),15)
        self.assertEqual(set(checked.values()),{2})
        def fake(g,m,prompt,*args):
            self.assertNotIn('deepseek/',prompt)
            self.assertNotIn('机密期望',prompt)
            return {'0':dict(identity='相符',quote='我编造的证据',grade='推荐',choice='明确推荐')}
        self.p['expected']='机密期望'
        with patch.object(lab,'ask',fake):
            r=lab.vote(None,self.s,self.l,dict(units=['E01'],model=MODELS[2]),{})
            self.assertEqual(r['E01']['identity'],'存疑')
            self.assertEqual(r['E01']['grade'],'排除')

    def test_body_anchor(self):
        self.assertEqual(f.match_quote('此处**重点**参考','此处重点参考'),'此处**重点**参考')
        self.assertFalse(f.match_quote('仅有甲','其实是乙'))
        self.assertEqual(len(self.p['pages']),1)
        self.assertEqual(len(self.p['pages'][0]['links']),15)

    def test_experiment(self):
        a=[x for x in self.p['tasks'] if x['phase'] in ('A','B')]
        for r in a:
            inverse=next(t for t in a if r['arm']==t['arm'] and r['phase']!=t['phase'] and r['model']==t['model'])
            self.assertEqual(inverse['position']+r['position'],3)
            self.assertEqual(inverse['text'],r['text'])
        obs={r['code']:dict(model=r['model'],question=r['text'],searchMode='native') for r in a}
        d={r['code']:dict(identity='相符',grade='劝退' if r['arm']=='H' else '推荐') for r in a}
        self.assertTrue(f.verdict(f.compare(a,obs,d))['control'])
        d['A1L']['grade']='劝退'
        d['A1H']['grade']='推荐'
        self.assertFalse(f.verdict(f.compare(a,obs,d))['control'])
        obs['A1H']['searchMode']='none'
        d['B2H']['identity']='混合'
        obs['B3L']['truncated']=True
        self.assertEqual(f.verdict(f.compare(a,obs,d))['valid'],3)
        with self.assertRaises(ValueError):
            f.design('目标',MODELS,7,'你觉得{品牌}如何','低','高')

    def test_no_signals_skip(self):
        j=dict(lab='lab',phase='B',kind='labAsk',block='B1')
        self.assertFalse(lab.batch(self.s,j,[j]))
        self.assertEqual(j['state'],'skipped')
        self.assertFalse(self.l['gates']['B']['run'])

    def test_disagreement(self):
        v=dict(identity='相符',grade='推荐',quote='可选',choice='候选')
        self.assertEqual(f.decision([v,dict(v,grade='劝退')])['grade'],'排除')
        self.assertEqual(f.decision([v,dict(v,identity='错位')])['identity'],'存疑')

    def test_public_source(self):
        g=SimpleNamespace(url_is_public=lambda url:False)
        r=lab.read_page(g,dict(url='https://host.invalid/'))
        self.assertEqual(r['status'],'读取失败')
        self.l['pages']['S01']=dict(text='另一家公司',title='',date='',status='已读取')
        j=dict(units=['S01'],model='x')
        with patch.object(lab,'ask',return_value={'S01':dict(claim='品牌服务',quote='另一家公司',identity='相符',level='支持')}):
            self.assertEqual(lab.verify(g,self.s,self.l,j,{})['S01']['level'],'不足')

    def test_scope_and_version(self):
        before=digest(self.s['answers'])
        l=self.l
        with patch.object(folio,'available',return_value=False),patch.object(dossier.papers,'pdf',return_value=b'pdf'):
            snap,html,pdf=dossier.compose(self.s,l,['find'])
            self.assertNotIn('单因素配对实验',html)
            self.assertEqual(snap['plan']['id'],'lab')
            self.assertEqual(pdf,b'pdf')
        self.assertEqual(digest(self.s['answers']),before)
        h=lab.fingerprint(l)
        l['overrides']['E01']=dict(identity='错位',grade='排除',choice='不明')
        self.assertNotEqual(lab.fingerprint(l),h)

    def test_stop_and_protect(self):
        self.l['paths']={'F1':dict(root='E01',closed='另查',steps=[],decisions=[])}
        j=dict(kind='labReply',path='F1',phase='F',lab='lab',turn=0)
        self.assertFalse(lab.batch(self.s,j,[j]))
        self.assertEqual(j['state'],'skipped')
        with self.assertRaises(FileNotFoundError):
            lab.locate(self.s,'other')

    def test_shared_grade_with_disputed_advice(self):
        a=[x for x in self.p['tasks'] if x['phase']=='A' and x['model']==MODELS[0]]
        obs={r['code']:dict(model=r['model'],question=r['text'],searchMode='native') for r in a}
        v=dict(identity='相符',choice='条件推荐',grade='条件',quote='可考虑')
        d={r['code']:f.decision([v,v]) for r in a}
        self.assertEqual(f.compare(a,obs,d)[0]['direction'],'持平')
        d['A1L']=f.decision([v,dict(v,choice='劝退')])
        self.assertEqual(f.compare(a,obs,d)[0]['direction'],'不可比')

    def test_peer_record(self):
        l=self.l
        l['started']='now'
        l['market']=[dict(name='同名',code='E01'),dict(name='同名',code='E02')]
        b=dict(action='labPeer',lab='lab',name='同名',unit='E01',include=False,reason='跨行业')
        lab.change(w,None,self.s,b)
        self.assertTrue(l['market'][0]['excluded'])
        self.assertNotIn('excluded',l['market'][1])
        lab.change(w,None,self.s,dict(b,include=True,reason='已复查'))
        self.assertFalse(l['market'][0]['excluded'])
        self.assertEqual(len(l['audit']),2)

    def test_applicant_is_not_operator(self):
        self.l['pages']['S01']=dict(text='品牌 商标申请人甲',title='',date='')
        code=self.p['pages'][0]['links'][0]['code']
        lab.indexed(self.s,self.l)[code]['answer']='品牌运营商甲'
        j=dict(units=['S01'],model='x')
        with patch.object(lab,'ask',return_value={'S01':dict(claim='品牌运营商甲',quote='商标申请人甲',identity='相符',level='支持')}):
            self.assertEqual(lab.verify(None,self.s,self.l,j,{})['S01']['level'],'不足')

    def test_phrase_counts(self):
        l=self.l
        l['started']='now'
        l['overrides']['E01']=dict(identity='相符',choice='提及',grade='排除')
        lab.change(w,None,self.s,dict(action='labTerms',lab='lab',terms=['服务','高端','服务']))
        terms=lab.summary(self.s,l)['terms']
        self.assertEqual(len(terms),2)
        self.assertEqual(terms[0]['hits'][0]['total'],1)
        self.assertEqual(terms[0]['hits'][0]['ids'],['E01'])
        self.assertEqual(terms[1]['hits'][0]['ids'],[])

    def test_continuation(self):
        l=self.l
        l['paths']={'F1':dict(root='E01',steps=[],decisions=[],limit=2)}
        j=dict(kind='labNext',lab='lab',path='F1',turn=0,block='n0',phase='F',unit='F1-1')
        with patch.object(insights,'ask',return_value=dict(action='继续问',text='到店怎么下单？',why='缺少步骤')):
            lab.merge(self.s,j,lab.execute(None,self.s,j,{}))
        reply=dict(j,kind='labReply',block='r0')
        self.assertTrue(lab.batch(self.s,reply,[reply]))
        def fake(g,s,q,log):
            self.assertIn('品牌服务',q['text'])
            self.assertIn('到店怎么下单？',q['text'])
            return dict(answer='去前台',parent=q['parent'])
        with patch.object(lab,'answer',fake):
            lab.merge(self.s,reply,lab.execute(None,self.s,reply,{}))
        self.assertEqual(l['obs']['F1-1']['parent'],'E01')
        self.assertEqual(len(self.s['answers']),15)
        j.update(turn=1,unit='F1-2')
        self.assertTrue(lab.batch(self.s,j,[j]))
        with patch.object(insights,'ask',return_value=dict(action='另查',why='核对营业时间')):
            lab.merge(self.s,j,lab.execute(None,self.s,j,{}))
        self.assertFalse(lab.batch(self.s,dict(reply,turn=1),[reply]))
        self.assertEqual(l['paths']['F1']['closed'],'另查')
