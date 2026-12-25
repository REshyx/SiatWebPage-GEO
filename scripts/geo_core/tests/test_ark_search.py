"""Exercise both Ark paths with recorded response shapes, no network."""
import importlib
import json
from unittest import TestCase
from unittest.mock import patch
from .. import study


class ArkSearch(TestCase):
    def setUp(self):
        self.g=importlib.import_module('geo-api')
        self.cell=dict(id='A',qid='Q',kind='collect',text='原问',model=self.g.DEFAULT_PLATFORMS[2])
        self.stage=dict(manifests=[dict(arkSearch='ai_search')])
        provider=patch.dict(self.g.PROVIDERS['ark'],key='fake')
        provider.start()
        self.addCleanup(provider.stop)
        http=patch.object(self.g.urllib.request,'urlopen')
        self.call=http.start()
        self.addCleanup(http.stop)

    def run_answer(self,response):
        self.call.return_value.__enter__.return_value.read.return_value=json.dumps(response).encode()
        return study.answer(self.g,self.stage,self.cell,{})

    def test_cards_and_trace(self):
        cards=[dict(text_card=dict(url='https://example.org/'+str(i),title='资料')) for i in range(45)]
        blocks=[dict(type='search',queries=['关键词'],results=cards+cards[:1]),
                dict(type='output_text',text='结论')]
        item=dict(type='doubao_app_call',feature='ai_search',status='completed',blocks=blocks)
        a=self.run_answer(dict(status='completed',output=[item]))
        req=self.call.call_args.args[0]
        self.assertEqual(req.get_header('Ark-beta-doubao-app'),'true')
        data=json.loads(req.data)
        self.assertEqual(data['input'],'原问')
        self.assertEqual(data['tools'],[dict(type='doubao_app',feature=dict(ai_search=dict(type='enabled')))])
        self.assertEqual(a['answer'],'结论')
        self.assertEqual(a['searchMode'],'ai_search')
        self.assertEqual(len(a['refs']),45)
        self.assertTrue(all(x['depth']=='retrieved' and x['start']==-1 for x in a['refs']))
        self.assertEqual(a['trace'][0]['args']['queries'],['关键词'])
        item['blocks']=blocks[1:]
        self.assertEqual(self.run_answer(dict(status='completed',output=[item]))['searchMode'],'ai_search_unconfirmed')

    def test_no_fallback(self):
        with self.assertRaisesRegex(RuntimeError,'ai_search'):
            self.run_answer(dict(status='completed',output=[dict(type='message')]))
        self.assertEqual(self.call.call_count,1)

    def test_control_and_legacy(self):
        for m in [{},dict(arkSearch='web_search')]:
            self.stage['manifests']=[m]
            reply=dict(type='message',content=[dict(text='原答',annotations=[dict(url='https://example.org/')])])
            a=self.run_answer(dict(output=[dict(type='web_search_call',action={}),reply]))
            req=self.call.call_args.args[0]
            self.assertFalse(req.has_header('Ark-beta-doubao-app'))
            self.assertEqual(json.loads(req.data)['tools'],[dict(type='web_search')])
            self.assertEqual(a['searchMode'],'native')
            self.assertEqual(a['refs'][0]['depth'],'cited')
