"""Native collection contract with provider responses replaced at the HTTP boundary."""
import importlib
from unittest import TestCase
from unittest.mock import patch
from ..capture import native_sources as ns
from ..research import source_study
from .. import study as st

U='https://news.example/test'
def message(text,ann=None):
    return dict(type='message',content=[dict(type='output_text',text=text,annotations=ann or [])])

class Native(TestCase):
    def setUp(self):
        self.g=importlib.import_module('geo-api')
        for provider in self.g.PROVIDERS.values():
            ctx=patch.dict(provider,key='fake')
            ctx.start()
            self.addCleanup(ctx.stop)

    def run_one(self,n,d,m=None):
        cell=dict(text='郑州哪家干洗店好？',model=self.g.DEFAULT_PLATFORMS[n],kind='collect',qid='Q',id='id')
        with patch.object(self.g,'provider_post',return_value=d) as http,patch.object(self.g,'_wait_for_ark_assistant'):
            a=st.answer(self.g,dict(manifests=[m or {}]),cell,{})
        self.assertEqual(http.call_count,1)
        self.sent=http.call_args.args[2]
        self.assertEqual(self.sent.get('input') or self.sent['messages'][0]['content'],cell['text'])
        self.assertTrue(a['observation']['unchanged'])
        return a

    def test_native_effort(self):
        data=dict(output=[message('回答')])
        self.run_one(1,data,dict(qwenSearch='auto'))
        default=self.sent
        self.assertNotIn('reasoning',default)
        for effort in ('medium','low'):
            a=self.run_one(1,data,dict(qwenSearch=effort))
            self.assertEqual(self.sent,dict(default,reasoning=dict(effort=effort)))
            self.assertEqual(a['observation']['effort'],effort)
        with self.assertRaises(ValueError):
            st.qwen_search(dict(qwenSearch='bad'))

    def test_qwen(self):
        sources=[dict(url=U+str(k)) for k in range(75)]
        d=dict(output=[dict(type='web_search_call',action=dict(query='本地商家',sources=sources),status='completed'),
                       message('原答',[dict(url=U+'4',start_index=0,end_index=2,type='url_citation')])],
               tool_usage=dict(web_search=dict(num_requests=3)))
        a=self.run_one(1,d,dict(qwenSearch='auto'))
        self.assertNotIn('enable_thinking',self.sent)
        self.assertNotIn('tool_choice',self.sent)
        self.assertEqual(a['observation']['retrieved'],75)
        self.assertEqual(a['observation']['cited'],1)
        self.assertEqual(a['trace'][0]['args']['queries'],['本地商家'])
        self.assertEqual(a['refs'][0]['retrieval'],[[1,5]])
        self.assertEqual(len(a['refs']),75)
        self.assertEqual(a['observation']['counts']['tool_usage.web_search.num_requests'],3)
        a=self.run_one(1,dict(output=[message('回答')],tool_usage=dict(web_search=dict(count=1))))
        self.assertIs(self.sent['enable_thinking'],False)
        self.assertEqual(a['observation']['status'],'未见搜索记录')
        self.assertFalse(a['refs'])
        a=self.run_one(1,dict(output=[message('回答')],tool_usage=dict(web_search=dict(num_requests=1))))
        self.assertEqual(a['observation']['status'],'仅有搜索计次')
        self.assertEqual(a['searchMode'],'unconfirmed')

    def test_deepseek(self):
        c=dict(type='deepseek_web_search',status='completed',action=dict(type='search',queries=['上海 prefer:news.example']),
               sources=[dict(url=U,snippet='只作检索线索'),dict(url=U+'2')])
        ann=[dict(type='url_citation',url_citation=dict(url=U,start_index=a,end_index=b)) for a,b in [(1,3),(3,5),(0,400)]]
        msg=dict(content=' 🍎甲乙丙 '+U,reasoning_content='private-chain',annotations=ann,server_tool_calls=[dict(calls=[c])])
        d=dict(choices=[dict(message=msg)])
        a=self.run_one(0,d)
        self.assertEqual(a['refs'][0]['spans'],[[0,2],[2,4]])
        self.assertEqual(a['observation']['printed'],1)
        self.assertEqual(a['observation']['providerPrefer'],['news.example'])
        self.assertEqual(a['observation']['retrieved'],2)
        self.assertNotIn('private-chain',str(a))
        self.assertFalse(a['observation']['inputPrefer'])
        q='店铺 prefer:news.example'
        r=ns.parse(ns.DS,dict(messages=[dict(content=q)]),d,q)
        self.assertFalse(r['observation']['providerPrefer'])
        self.assertEqual(source_study.hints(a),['news.example'])

    def test_ark_channels(self):
        block=dict(type='search',queries=['原词'],results=[dict(text_card=dict(url=U)),dict(text_card={})])
        d=dict(output=[dict(type='doubao_app_call',feature='ai_search',status='completed',blocks=[
            block,dict(type='output_text',text='回答'),dict(type='output_text',text='第二段',
            annotations=[dict(type='url_citation',url=U,start_index=0,end_index=3)])])],status='completed')
        a=self.run_one(2,d,dict(arkSearch='ai_search'))
        self.assertEqual(a['observation']['emptyCards'],1)
        self.assertEqual(a['refs'][0]['spans'],[[3,6]])
        self.assertEqual(a['observation']['retrieved'],1)
        self.assertEqual(a['answer'],'回答\n第二段')
        a=self.run_one(2,dict(output=[message('回答',[dict(type='url_citation',url=U)])]))
        self.assertEqual(a['observation']['cited'],1)
        self.assertEqual(a['observation']['located'],0)
        self.assertEqual(a['refs'][0]['start'],-1)
        self.assertFalse(a['trace'])

    def test_failed_tool(self):
        d=dict(output=[dict(type='web_search_call',status='failed',action=dict(sources=[dict(url=U)])),message('回答')])
        a=self.run_one(1,d)
        self.assertEqual(a['observation']['failed'],1)
        self.assertEqual(a['observation']['completed'],0)
        self.assertEqual(a['searchMode'],'unconfirmed')
        self.assertFalse(a['refs'])
