"""Offline delivery regressions, no client fixture or provider calls."""
import hashlib
import io
import json
import sqlite3
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from .. import workspace as w
from ..reports import edition as ed
from ..research import synthesis as syn, specialist as lab
from .test_specialist import fixture, setup
from ..study import digest


class DeliveryTests(TestCase):
    def setUp(self):
        s=self.s=fixture()
        s.update(pool=s['manifests'][0]['rows'],editions=[],status='done')
        s['manifests'][0]['hash']='base'
        for a in s['answers'].values():
            a.update(at='2026-12-16',mode='native',quote='',reviewed=True)
        l=self.l=setup(s)
        l.update(started='2026-12-16',terms=['服务','功能'])
        l['overrides']['E01']=dict(identity='相符',choice='提及',grade='排除',quote='品牌服务')
        self.spec=syn.select(s,dict(mode='full',primary='lab',topics=['identity','mind']))
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript(w.SCHEMA)
        self.e=ed.add_version(w,s,self.spec)

    def change(self,act,**args):
        return ed.change(w,self.c,self.s,dict(edition=self.e['id'],action=act,**args))

    def publish(self):
        with patch.object(ed.papers,'pdf',return_value=b'%PDF'):
            self.change('edPublish',confirmed=True,signature=ed.signature(self.e),resolution='核对数据')
        return self.e['report']['id']

    def test_no_duplicate(self):
        self.assertEqual(ed.audit(self.e)['sources'],15)
        self.assertEqual(self.e['pack']['charts']['mind_0']['rows'][0],[ '服务',1,1 ])
        with self.assertRaises(ValueError):
            syn.select(self.s,dict(mode='first',topics=['identity','mind']))
        with self.assertRaises(ValueError):
            syn.select(self.s,dict(mode='full',topics=['identity'],batches=['lab','lab'],primary='lab'))
        with self.assertRaises(FileNotFoundError):
            syn.build(self.s,dict(self.spec,batches=['elsewhere']))

    def test_immutable_impact(self):
        rid=self.publish()
        original=ed.archive(self.c,self.s,rid)
        old=digest(self.l)
        self.change('edRuling',unit='E02',identity='相符',choice='提及',quote='品牌服务',reason='复核')
        self.assertEqual(digest(self.l),old)
        self.assertEqual(set(ed.changed(self.s,self.e)),{'identity','mind_0'})
        new=self.s['editions'][-1]
        self.assertFalse(ed.changed(self.s,new))
        self.assertEqual(len(ed.diff(self.e,new)),2)
        with self.assertRaises(ValueError):
            self.change('edLock',unit='identity')
        a=ZipFile(io.BytesIO(original))
        b=ZipFile(io.BytesIO(ed.archive(self.c,self.s,rid)))
        self.assertEqual(a.read('诊断报告.html'),b.read('诊断报告.html'))
        data=json.loads(b.read('口径与引用.json'))
        self.assertNotIn('review',data)
        self.assertNotIn('votes',data)
        self.assertNotIn('prompt',original.decode('utf8','ignore'))
        for line in b.read('SHA256.txt').decode().splitlines():
            sha,k=line.split('  ')
            self.assertEqual(sha,hashlib.sha256(b.read(k)).hexdigest())

    def test_ruling_quote_and_seal(self):
        self.publish()
        with self.assertRaises(ValueError):
            self.change('edRuling',unit='E02',identity='相符',choice='提及',quote='伪造',reason='复核')
        self.e['pack']['brand']='肆意改写'
        with self.assertRaises(ValueError):
            ed.audit(self.e)

    def test_chart_and_lock(self):
        r=self.e['chapters'][0]
        for t in ['销量提升30%','涉及二十家','占多数','该现象导致销量下降']:
            with self.assertRaises(ValueError):
                self.change('edEdit',unit=r['key'],content=dict(r,finding=t))
        with self.assertRaises(ValueError):
            self.change('edEdit',unit=r['key'],content=dict(r,picks=[999]))
        self.change('edLock',unit=r['key'])
        with self.assertRaises(ValueError):
            self.change('edMove',unit=r['key'],delta=1)
        with self.assertRaises(ValueError):
            self.change('edEdit',unit=r['key'],content=r)
        with self.assertRaises(ValueError):
            self.change('edPublish',confirmed=True,signature='old')
        self.change('edFork')
        self.assertTrue(self.s['editions'][-1]['chapters'][0]['locked'])

    def test_no_network_by_default(self):
        with self.assertRaises(ValueError):
            self.change('edNew',mode='full',topics=['identity'],calls=2,externalCheck=True)
        with self.assertRaises(ValueError):
            ed.supplement(w,self.s,dict(primary='lab',pages=['S01'],calls=2))
        with self.assertRaises(ValueError):
            ed.supplement(w,self.s,dict(primary='lab',pages=['bad'],calls=2,externalCheck=True))
        self.assertFalse(self.s['cells'])
        ed.supplement(w,self.s,dict(primary='lab',action='edSupplement',pages=['S01'],calls=2,externalCheck=True))
        self.assertEqual([x['kind'] for x in self.s['cells']],['labPage','labVerify'])
        self.assertFalse(ed.changed(self.s,self.e))
        page=self.s['cells'][0]
        lab.merge(self.s,page,dict(at='today',text='品牌服务',title='主页',date='',status='已读取'))
        with patch.object(lab,'ask',return_value={'S01':dict(claim='品牌服务',quote='品牌服务',identity='相符',level='支持')}):
            v=self.s['cells'][1]
            lab.merge(self.s,v,lab.verify(None,self.s,self.s['supplements'][0],v,{}))
        spec=dict(self.spec,batches=[page['lab']],topics=['source'])
        self.assertIn('source_L2',syn.build(self.s,spec)['charts'])

    def test_retest_budget(self):
        b=dict(primary='lab',questions=['q1'],action='edSupplement',calls=6)
        with self.assertRaises(ValueError):
            ed.supplement(w,self.s,dict(b,calls=5))
        self.assertFalse(self.s['cells'])
        ed.supplement(w,self.s,b)
        self.assertEqual(len(self.s['cells']),6)
        self.assertFalse(ed.changed(self.s,self.e))

    def test_rewrite_respects_lock(self):
        self.change('edLock',unit='identity')
        r=self.e['chapters'][1]
        with patch.object(ed,'ask',return_value={'chapters':[dict(r,title='用词核对',gap='未核查其余语义')] } ):
            out=ed.write(None,self.e,'model',{})
        self.assertEqual(out[0],self.e['chapters'][0])
        self.assertEqual(out[1]['title'],'用词核对')
        with patch.object(ed,'ask',return_value={'issues':[dict(key='forged',level='重要',note='不符')]}):
            with self.assertRaises(ValueError):
                ed.review(None,self.e,'model',{})

    def test_automatic_pipeline(self):
        self.change('edWrite',calls=3)
        jobs=self.s['cells']
        self.assertEqual([j['kind'] for j in jobs],['edWrite','edWeave','edReview'])
        self.assertEqual(jobs[2]['afterWrite'],jobs[1]['id'])
        self.assertEqual(jobs[1]['afterWrite'],jobs[0]['id'])
        self.assertEqual(len(self.s['grants']),1)
        self.assertEqual(self.s['grants'][0]['reserved'],3)
        self.assertFalse(self.s.get('supplements'))

    def test_overview_refs_and_compare(self):
        a=self.e
        row=dict(keys=['identity','mind_0'],title='对照',body='原文与用词需要结合主体判断。')
        for keys in (['identity','identity'],['identity','unrelated']):
            with self.assertRaises(ValueError):
                ed.overview(a,[dict(row,keys=keys)])
        self.change('edFork')
        b=self.s['editions'][-1]
        with patch.object(ed,'ask',return_value={'summary':[row]}):
            b['summary']=ed.weave(None,b,'model',{})
        self.assertNotEqual(ed.signature(a),ed.signature(b))
        self.assertEqual(ed.diff(a,b)[0]['key'],'summary')

    def test_delivery_replay(self):
        rid=self.publish()
        a=ed.archive(self.c,self.s,rid)
        self.assertEqual(a,ed.archive(self.c,self.s,rid))
        with self.assertRaises(FileNotFoundError):
            ed.archive(self.c,self.s,'another-report')
        with self.assertRaises(ValueError):
            ed.evidence(self.s,self.e,'unknown')
        code='E01'
        old=ed.evidence(self.s,self.e,code)
        self.s['answers'][old['id']]['answer']='修改原文'
        with self.assertRaises(ValueError):
            ed.evidence(self.s,self.e,code)
