import unittest
from ..research import research_notes as v
from ..questions import question_skill as qs
from ..studio import content
from .. import workspace as w
from unittest.mock import patch


class Research5Tests(unittest.TestCase):
    def setUp(self):
        self.a=dict(id='a',kind='collect',at=v.now(),qid='P',question='目标',model='m',label='未提及',
                    reviewed=True,refs=[],answer='原答',sha=v.digest('原答'))
        self.s=dict(at=v.now(),id='s',cells=[dict(id='a')],answers={'a':self.a},pool=[dict(id='P')],status='ready',mode='live')
        self.media={'items':[]}

    def record(self,kind,**values):
        v.record(self.s,dict(kind=kind,**values),self.media)
        return self.s['journal'][-1]

    def test_scope(self):
        with self.assertRaises(ValueError):
            self.record('plan',qid='B',cadence='单次',date='2026-12-01',text='原题复测')
        with self.assertRaises(ValueError):
            self.record('link',answer='a',origin='原作者',text='引用',url='https://example.org')
        with self.assertRaises(ValueError):
            self.record('site',date='2026-12-01',url='javascript:x',source='统计',bots='1',visits='1')

    def test_versions(self):
        a=self.record('fact',name='地址',text='旧',source='原件')
        b=self.record('fact',name='地址',text='新',source='更正')
        self.assertEqual(a['code'],b['previous'])
        self.assertNotIn(a['code'],content.sources(self.s))
        self.assertIn(b['code'],content.sources(self.s))
        with self.assertRaises(ValueError):
            self.record('audit',fact=a['code'],answer='a',result='准确',text='引文')

    def test_pair(self):
        b=dict(self.a,kind='repeat',parent='a')
        self.assertTrue(v.comparable(self.a,b))
        for k,x in [('truncated',True),('model','new'),('reviewed',False),('searchMode','other'),('label','主体待核')]:
            self.assertFalse(v.comparable(self.a,dict(b,**{k:x})))

    def test_repeat(self):
        self.s['answers']['b']=dict(self.a,id='b',kind='repeat',parent='a')
        with patch.object(w,'authorize') as auth:
            with self.assertRaises(ValueError):
                w.change(None,None,self.s,dict(action='repeat',id='a'))
            w.change(None,None,self.s,dict(action='repeat',id='a',previous=1))
            self.assertEqual(auth.call_args.args[-1][0]['previous'],1)

    def test_period(self):
        b=self.record('brief',period='周报',answer='a',name='问题',text='答复',decision='复核')
        self.assertEqual(b['total'],1)
        self.a['label']='提及'
        self.assertEqual(b['evidence'][0]['label'],'未提及')
        self.assertEqual(v.digest({k:x for k,x in b.items() if k!='seal'}),b['seal'])

    def test_shot(self):
        m=dict(id='w',title='稿件',version='1',stage='s',scenes=[dict(visual='画面')])
        self.media['items'].append(m)
        code=self.record('fact',name='产品',text='属性',source='原件')['code']
        for key,value in [('scene','0'),('version','2'),('work','not-here')]:
            args=dict(scene='1',version='1',work='w',fact=code,text='已核')
            args[key]=value
            with self.assertRaises(ValueError):
                self.record('shot',**args)
        self.assertEqual(self.record('shot',scene='1',work='w',version='1',fact=code,text='已核')['snapshot']['visual'],'画面')

    def test_fill(self):
        pool=[dict(id=k,origin='模拟',named=False,intent='类别',score=1,text=k,why='理由',supplement=k!='A') for k in 'ABC']
        review=dict(priority=[dict(id=k,why='建议') for k in 'ABC'],
                    checks=[dict(target='已有',ids=['A','B']),dict(target='新增',ids=['C'])])
        self.s['questionSkill']=dict(review=review)
        out=qs.select(self.s,pool,1,1,123,fill=True)
        self.assertEqual([q['id'] for q in out],['A','C'])
        with self.assertRaises(ValueError):
            qs.select(self.s,pool,1,3,123,fill=True)
