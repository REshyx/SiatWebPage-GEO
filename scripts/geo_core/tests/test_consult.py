"""Read-only collaboration. No network requests."""
import logging
from unittest import TestCase
from types import SimpleNamespace
from ..workbench import consult

class Consultation(TestCase):
    def setUp(self):
        rows=[dict(id=m,provider=m.split('/')[0],label=m,tier=t,secret='secret')
              for m,t in [(consult.DEFAULT,'light'),('ark/lite','light'),('qwen/flash','light'),('qwen/max','flagship')]]
        self.events=[]
        self.sent=[]
        def post(url,key,body,timeout):
            self.sent.append(body)
            return dict(choices=[dict(message=dict(content='依据不足'))],usage=dict(total_tokens=32))
        self.g=SimpleNamespace(model_route=lambda m:dict(provider=m.split('/')[0],base='mock',key='private',model=m),
                               MODEL_CATALOG=rows,provider_post=post,log=logging.getLogger('test'))
        self.request=lambda model:dict(model=model,role='反例检查',task='检查判断')
    def desk(self,mode):
        return consult.Desk(self.g,consult.DEFAULT,mode,lambda e,d:self.events.append((e,d)))
    def test_single(self):
        rows=self.g.MODEL_CATALOG
        self.assertEqual(consult.choice({},rows),(consult.DEFAULT,'off'))
        self.assertEqual(consult.choice(dict(models=['ark/lite']),rows)[0],'ark/lite')
        for b in [dict(models=[]),dict(models=['ark/lite','qwen/max']),dict(models=['ark/lite'],model='ark/lite'),dict(model='other'),dict(consult='unknown')]:
            with self.assertRaises(ValueError):consult.choice(b,rows)
    def test_off(self):
        d=self.desk('off')
        self.assertEqual(d.tools(),[])
        d.call(self.request('qwen/flash'))
        self.assertEqual(self.sent,[])
    def test_light(self):
        d=self.desk('light')
        for m in ['qwen/max',consult.DEFAULT,'other','ark/lite','ark/lite','qwen/flash']:
            d.call(self.request(m))
        self.assertEqual(len(self.sent),2)
        self.assertEqual([r['status'] for r in d.log],['ok','ok'])
        self.assertFalse(d.tools())
        self.assertTrue(all('tools' not in b and len(b['messages'])==2 for b in self.sent))
        self.assertEqual(self.events[0][1]['item']['status'],'running')
        self.assertEqual(d.log[1]['tokens'],32)
    def test_all_bounded(self):
        d=self.desk('all')
        self.assertNotIn('secret',str(d.tools()))
        d.call(dict(self.request('qwen/max'),task='x'*1601))
        self.assertEqual(self.sent,[])
        for m in ['qwen/max','qwen/flash','ark/lite']:d.call(self.request(m))
        self.assertEqual([r['model'] for r in d.log],['qwen/max','qwen/flash'])
    def test_errors_count_and_stay_private(self):
        d=self.desk('light')
        def fail(*a,**k):raise ValueError('secret')
        self.g.provider_post=fail
        with self.assertLogs('test',level='WARNING'):
            out=d.call(self.request('ark/lite'))
        self.assertNotIn('secret',out)
        self.assertEqual(d.log[0]['status'],'failed')
        self.assertNotIn('ark/lite',d.available())


class Manual(TestCase):
    def test_bounded_local_only(self):
        m=consult.Handbook()
        self.assertEqual(m.tools()[0]['function']['name'],'read_manual')
        for n in (-1,False,'../',99):
            m.read({'chapter':n})
        self.assertFalse(m.used)
        self.assertIn('基准样本',m.read({'chapter':4}))
        for n in (4,5,6,7):m.read({'chapter':n})
        self.assertEqual(m.used,[4,5,6])
        self.assertFalse(m.tools())


class Conversation(TestCase):
    def test_single_owner_and_scoped_history(self):
        import importlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        g=importlib.import_module("geo-api")
        self.addCleanup(setattr,g,'V6',g.V6)
        g.V6=False  # historical multi-assignment fixtures
        owner=consult.DEFAULT
        other="qwen/qwen3.8-flash"
        requests=[]
        def stream(payload):
            requests.append(payload['model'])
            if len(requests)==1:
                yield 'done',dict(content='',tools=[
                    dict(id='one',name='read_manual',arguments='{"chapter":4}'),
                    dict(id='two',name='consult_model',arguments=consult.json.dumps(dict(
                        role='反例检查',model=other,task='描述等于推荐吗？')))])
            else:
                yield 'content','只算提及。'
                yield 'done',dict(content='只算提及。')
        with TemporaryDirectory() as work,patch.object(g,'PROJECTS',Path(work)),patch.object(g,'stream_chat',stream),patch.object(
                consult,'review',return_value=('需明确的建议。',50)) as peer:
            p=g.project_dir(g.create_project('模拟对话')['id'])
            cid=g.create_chat(p)['id']
            g.run_round(p,'请核对',owner,'low',[],cid,lambda *a:None,mode='light',turn_id='test-turn-12345')
            rows=g.read_chat(p,cid)['messages']
            self.assertEqual(rows[1]['turnId'],'test-turn-12345')
            self.assertEqual(g.list_chats(p)[0]['lastTurnId'],'test-turn-12345')
            self.assertEqual(requests,[owner,owner])
            self.assertEqual(peer.call_count,1)
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[1]['model'],owner)
            self.assertEqual(rows[1]['chapters'],[4])
            self.assertEqual(rows[1]['consultations'][0]['model'],other)
            self.assertEqual(rows[1]['agentRef']['id'], 'desk.primary')
            self.assertEqual(rows[1]['consultations'][0]['agent']['id'], 'consult.counter')
            self.assertEqual(g.prior_messages(rows)[1],dict(role='assistant',content='只算提及。'))
