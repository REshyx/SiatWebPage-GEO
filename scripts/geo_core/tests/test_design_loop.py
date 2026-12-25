"""Exercise the visual handoff without provider calls."""
import unittest
from unittest.mock import patch
from ..design import design_loop as loop
from ..reports import report_pipeline as pp

def design():
    return loop.assemble(dict(palette=['054455','DD3344','553300','603654'],charts=['one']),
        [dict(name='初稿'+k,subject='服务'+k,rationale='说明',layers=[dict(fn='disc',colors=[i])],
              data=dict(mode='base')) for i,k in enumerate('ABC')])

class VisualLoop(unittest.TestCase):
    def setUp(self):
        self.art=design()
        self.edits=dict(plates=[dict(id='B',observation='圆环拥挤',action='revise',name='对比',
                    subject='服务',rationale='缩小',layers=[0,dict(fn='disc',box=[0,0,80,80],colors=[4])],
                    data={'mode':'rim'}),dict(id='A',observation='原样可见',action='keep'),
                    dict(id='C',observation='原样可见',action='keep')])

    def test_keep_or_reject_and_fixed_data(self):
        rev=loop.revision(self.art,self.edits,['abc'])
        self.assertEqual(loop.rows(rev['art'])[0],loop.rows(self.art)[0])
        self.assertEqual(len(loop.rows(rev['art'])[1]['layers']),2)
        for order in [['new','old'],['old','new']]:
            votes=dict(choices=[dict(id=k,take='X',reason='焦点清晰') for k in 'CAB'])
            out=loop.selection(self.art,rev,votes,['b','a'],order)
            self.assertEqual(out['art'],self.art if order[0]=='old' else rev['art'])
            self.assertEqual(out['audit']['notes'][1]['take'],order[0])
            self.assertEqual(out['audit']['notes'][0]['take'],'old')

    def test_invalid_reference_and_missing_votes(self):
        self.edits['plates'][0]['layers']=[-1]
        with self.assertRaises(ValueError):loop.revision(self.art,self.edits,[])
        with self.assertRaises(ValueError):loop.ordered([dict(id='A')]*3)

    def test_image_changed_prevents_unrelated_vote(self):
        with patch.object(loop,'strip',return_value=b'new'),patch.object(pp,'request') as request:
            with self.assertRaises(ValueError):
                loop.compare(None,{},self.art,{'proofHashes':['wrong']},[],[],{})
            request.assert_not_called()

    def test_real_images_in_request_not_log(self):
        log={}
        response=dict(choices=[dict(message=dict(content='{}',reasoning_content='private'))])
        with patch.object(pp,'request',return_value=response) as request:
            loop.ask(None,'draw',[b'proof1',b'proof2'],'designSelection',log)
        content=request.call_args.args[1]['messages'][0]['content']
        self.assertEqual([x['type'] for x in content],['text','image_url','image_url'])
        self.assertNotIn('base64',str(log))
        self.assertNotIn('private',str(log))
        self.assertEqual(len(set(log['proofHashes'])),2)
        self.assertEqual(log['role'],'design')
