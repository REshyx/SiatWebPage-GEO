"""Offline stage tests. No external requests and no project writes."""
import json
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from .. import workspace as w, study
from ..research import inquiry as iq, research_flow as flow
from ..reports import research_book as book
from ..studio import content
from ..study import digest, dump


class Research(unittest.TestCase):
    def setUp(self):
        s=self.s=dict(id='example',mode='live',brand='山里泉',goal='怎么选',aliases=[],brief='',status='ready',
                      models=['deepseek/test'],pool=[],answers={},cells=[],journal=[],ledger=[],grants=[],manifests=[])
        q=dict(id='Q1',named=False,intent='购买',task='求推荐',text='买哪款水')
        s['pool'].append(q)
        for i,(text,label) in enumerate([('推荐山里泉','明确推荐'),('可选溪水与溪水牌','未提及'),('不推荐山里泉','待复核'),('山里泉','提及')]):
            key=str(i)
            s['answers'][key]=dict(id=key,kind='collect',model='deepseek/test',question=q['text'],qid=q['id'],
                              answer=text,sha=digest(text),truncated=i==3,reviewed=i!=2,label=label,
                              other=['溪水','溪水牌'] if i==1 else [],refs=[],quote=text if i==0 else '')
        s['answers']['z']=dict(s['answers']['0'],kind='repeat',parent='0',id='z',model='ark/test')
        self.g=SimpleNamespace(DEFAULT_PLATFORMS=s['models'])
        self.env=patch.object(w,'G',self.g)
        self.env.start()
        self.addCleanup(self.env.stop)

    def run_local(self,keys=None):
        w.change(None,None,self.s,dict(action='geoRun',mode='local',keys=keys or list(iq.MODULES),calls=0))
        return self.s['researchRuns'][-1]

    def test_metrics(self):
        self.s['ledger'].append(dict(op='entity',name='溪水',aliases='溪水牌、溪水'))
        r=self.run_local()
        self.assertEqual((r['first'],r['valid'],r['repeat']),(4,2,1))
        fs={x['key']:x for x in r['findings']}
        self.assertEqual(fs['recall']['table'][1][2:],[4,2,1,1])
        self.assertEqual(fs['roles']['table'][1],['溪水',1,1,1])
        self.assertIn('可比 0 对',fs['special']['summary'])
        self.assertEqual(iq.pending(self.s),['2'])
        self.assertFalse(self.s['cells'])
        self.assertIn('G11',content.sources(self.s))
        for keys in ([],['roles','roles'],['freeform']):
            with self.assertRaises(ValueError):
                iq.select(keys)

    def test_question_signals_are_separate_from_model_answers(self):
        s=self.s
        f=self.run_local(['behavior'])['findings'][0]
        self.assertEqual(f['name'],'提问洞察')
        self.assertIn('常见程度未知',f['summary'])
        s['journal']=[dict(kind='signal',qid=q,source='课堂',priority='高',text='怎么选') for q in ('Q1','Q1','unused')]
        r=self.run_local(['behavior'])
        f=r['findings'][0]
        self.assertIn('关联用户记录 2 条，其中 1 道原问有多条记录',f['summary'])
        self.assertEqual(f['table'][1][1:], [1,1,1])
        self.assertEqual(len(r['context']['signals']),2)

    def test_seal_and_sources(self):
        r=self.run_local(['behavior'])
        s=json.loads(dump(self.s))
        self.assertEqual(flow.latest(s,r['id']),r)
        v=json.loads(dump(s))
        flow.present(v)
        self.assertNotIn('researchRuns',v)
        self.assertFalse(v['inquiry']['runs'][0]['stale'])
        s['journal'].append(dict(kind='fact',code='V1',name='企业',text='企业说明',source='用户材料'))
        self.assertNotIn('G11',content.sources(s))
        with self.assertRaises(ValueError):
            flow.latest(s,r['id'])
        r['findings'][0]['refs']=['E999']
        with self.assertRaises(ValueError):
            flow.latest(self.s,r['id'])
        self.s['answers']['0']['answer']='非法改动'
        with self.assertRaises(ValueError):
            self.run_local()

    def test_negative_and_manual(self):
        with patch.object(study,'ask',return_value={'rows':[[0,'明确推荐','不推荐山里泉','理由',[],'结束','']]}):
            out=iq.judge(self.g,self.s,dict(ids=['2'],model='deepseek/test'),{})
            self.assertFalse(out['2']['reviewed'])
        self.s['answers']['2']['reason']='工作台复核'
        self.assertFalse(iq.pending(self.s))

    def test_budget_and_block(self):
        s=self.s
        args=dict(action='geoRun',mode='review',keys=['roles'],calls=1)
        with self.assertRaises(ValueError):
            w.change(None,None,s,args)
        w.change(None,None,s,dict(args,calls=3))
        judge,plan,analyse=s['cells']
        judge['state']='failed'
        self.assertTrue(flow.blocked(s,analyse))
        judge['state']='done'
        self.assertFalse(flow.blocked(s,plan))
        self.assertTrue(flow.blocked(s,analyse))
        with self.assertRaises(ValueError):
            flow.change(w,s,dict(action='geoReport',run=analyse['run'],books=['strategy'],calls=1))

    def test_probe_isolation(self):
        s=self.s
        r=self.run_local()
        with self.assertRaises(ValueError):
            w.change(None,None,s,dict(action='geoProbe',origin='效果监测',gap=-1,run=r['id'],text='附近买哪种水',model=s['models'][0],calls=1))
        w.change(None,None,s,dict(action='geoProbe',origin='内容生产',gap=-1,run=r['id'],text='附近买哪种水',model=s['models'][0],calls=1))
        job=s['cells'][-1]
        self.g.research_native=lambda *_: dict(answer='仍需核对',trace=[],native='test')
        self.g.research_citations=lambda *_: []
        w.merge(None,s,job,w.execute(s,job,{}))
        with self.assertRaises(ValueError):
            flow.latest(s,r['id'])
        after=iq.build(s,['roles'],'r')
        self.assertEqual(after['first'],4)
        self.assertEqual(after['extras'][0]['origin'],'内容生产')
        self.assertEqual(len(s['answers']),5)

    @patch.object(flow.folio,'available',return_value=True)
    def test_select_analyse_publish(self,_):
        s=self.s
        w.change(None,None,s,dict(action='geoRun',mode='review',keys=['behavior'],calls=2))
        planner,job=s['cells']
        def plan(k):
            return dict(plans=[dict(key=k,hypothesis='调查同题差异',queries=[dict(op='compare',code='E01')])])
        with patch.object(study,'ask',return_value=plan('behavior')):
            w.merge(None,s,planner,w.execute(s,planner,{}))
        planner['state']='done'
        note=dict(key='behavior',finding='同题观察',counter='没有用户记录',action='查记录',refs=['E01'])
        with patch.object(study,'ask',return_value=dict(notes=[dict(note,refs=['E99'])])):
            with self.assertRaises(ValueError):
                w.execute(s,job,{})
        with patch.object(study,'ask',return_value=dict(notes=[note])):
            w.merge(None,s,job,w.execute(s,job,{}))
        s['status']='done'
        job['state']='done'
        r=s['researchRuns'][0]
        args=dict(action='deliveryBuild',kind='volumes',writer=s['models'][0],judge=s['models'][-1],
                  pages=20,confirmed=True,books=['strategy'],calls=4,run=r['id'])
        w.change(None,None,s,args)
        editor,write,design,proof,render=s['cells'][-5:]
        with patch.object(study,'ask',return_value=dict(plan('strategy'),editorial=dict(reader='经营人员',thesis='调查同题差异',visual='选择过程',order=['behavior'],aims={'behavior':'行为差异'}))):
            w.merge(None,s,editor,w.execute(s,editor,{}))
        editor['state']='done'
        self.assertTrue(flow.blocked(s,render))
        sample=dict(title='先复核',lead='待查',basis='题单',close='需复测',sections=[
            dict(key='behavior',title='核对场景',body='购买'*65,contrast='没有实证'*35,next='复验'*65,refs=['E01'])],
            synthesis=dict(keys=['behavior'],title='复查',argument='分析'*60,rival='反例'*60,test='复测'*60,refs=['E01','E02']))
        with patch.object(study,'ask',return_value=sample):
            w.merge(None,s,write,w.execute(s,write,{}))
        self.assertTrue(flow.blocked(s,render))
        self.assertFalse(flow.blocked(s,design))
        self.assertTrue(flow.blocked(s,proof))
        w.merge(None,s,design,dict(motif='示意'))
        self.assertFalse(flow.blocked(s,proof))
        w.merge(None,s,proof,dict(text=sample,proof={'after':digest(sample)}))
        self.assertFalse(flow.blocked(s,render))
        s['status']='done'
        write['state']='done'
        render['state']='failed'
        w.change(None,None,s,dict(args,calls=0))
        self.assertEqual(s['cells'][-1]['kind'],'geoPrint')
        self.assertEqual(len(s['grants']),2)
        db=sqlite3.connect(':memory:')
        db.execute('create table reports(id,stage,snapshot,html,pdf)')
        snap=dict(research=r,article=sample,title=flow.VOLUMES['strategy'],at='today',figures=1,pages=8)
        with patch.object(flow.pipe.Engine,'render',return_value=(snap,'html',b'pdf')):
            w.merge(db,s,render,w.execute(s,render,{}))
        self.assertEqual(json.loads(db.execute('select snapshot from reports').fetchone()[0])['research']['seal'],r['seal'])
        self.assertFalse(s['geoDrafts'])
        db.close()
