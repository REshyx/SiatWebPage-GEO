"""End-to-end through persisted jobs. No real network."""
import traceback
from unittest import TestCase
from unittest.mock import patch
from . import test_complete, briefing, workspace as w, commission as co, source_audit6 as audit
class Commission(TestCase):
    setUp=test_complete.Complete.setUp
    read=test_complete.Complete.read
    create=test_complete.Complete.create
    cmd=test_complete.Complete.cmd
    view=test_complete.Complete.view
    step=test_complete.Complete.step
    def test_quota(self):
        s=self.read()
        cfg=co.size(s,'insight','简版 10 页')
        heavy=co.size(dict(s,material='证据'*4000),'strategy','深度研究')
        self.assertLess(cfg['count'],heavy['count'])
        self.assertLessEqual(heavy['cap'],240)
    def test_quote(self):
        self.assertEqual(audit.span('网站是今天开放的','网站昨日开放'),'')
        self.assertEqual(audit.span('网站是 今天开放的','网站是今天开放'),'网站是 今天开放')
    @patch('geo_core.folio.available',return_value=True)
    def test_one_approval(self,_):
        self.g.log.exception.side_effect=lambda *a:traceback.print_exc()
        briefing.direct(w,self.p,'请从头完成提问仿真、采集和研究，生成一份提问洞察报告。','chat','mock','')
        p=self.view()['plans'][-1]
        self.assertEqual(p['preview']['calls'],p['commission']['cap'])
        with self.assertRaises(ValueError):self.cmd('runStep',position=0,plan=p['id'],confirmed=True,hash='bogus')
        self.step(0)
        orig=w.execute
        def act(s,j,log):
            k=j['kind']
            if k=='discover' and not j.get('failures'):raise ValueError('缺项')
            if k=='discover':return dict(lines=[],brief='品类')
            if k=='qScope':return dict(dimensions=[])
            if k=='generate':return ['同名好不好'+str(i) if i%2 else '哪家牌子比较好'+str(i) for i in range(s['count'])]
            if k=='classify':return [dict(id=q['id'],text=q['text'],named='同名' in q['text'],origin='模拟',
                    phase='发现',members=[q['id']],intent='场景'+str(i%5),score=1) for i,q in enumerate(s['raw'])]
            if k=='qAudit':return dict(add=[])
            if k=='qReview':return dict(priority=[],reject=[],keep=[],checks=[])
            if k=='fieldPairs':return [dict(text='哪家'+x+'品牌合适'+str(i),intent='开放',pair='C'+str(i),factor='当地')
                    for i in range(4) for x in ('','当地')]
            if k=='review':return {a:dict(reviewed=True,label='提及') for a in j['ids']}
            return orig(s,j,log)
        with patch.object(w,'execute',act):
            for _ in range(12):
                s=self.read()
                p=s['plans'][-1]
                if p['index']==8 or s['status']!='queued':break
                w.drain(self.p.name)
        self.assertEqual((p['index'],p['state']),(8,'执行中'),(p.get('warning'),[(j['kind'],j.get('error')) for j in s['cells'] if j['state']!='done'][:6]))
        self.assertEqual(len(p['retries']),1)
        d=p['design']
        self.assertEqual(len(s['answers']),(d['questions']+d['repeat'])*3)
        self.assertEqual(len(s['grants'][-1]['evidence']),len(s['answers']))
        self.assertLessEqual(co.pending(s,p)+1,p['commission']['cap'])
        self.assertEqual(self.view()['plans'][-1]['state'],'执行中')
