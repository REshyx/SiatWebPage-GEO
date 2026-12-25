"""Selected input order, explicit consent and per-shot review isolation."""
import json
import shutil
from unittest import TestCase,skipUnless
from unittest.mock import patch

from ..studio import content as c, film as f, frames
from . import test_content


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class Frames(TestCase):
    stage=test_content.Studio.stage
    post=test_content.Studio.post

    def setUp(self):
        test_content.Studio.setUp(self)
        for col in ('red','blue','yellow'):
            buf=f.ff('-f','lavfi','-i','color=c='+col+':size=80x80','-frames:v',1,
                     '-threads',1,'-f','image2pipe','-c:v','png','pipe:1')
            self.g.save_source_upload(self.p,col+'.png',buf,media_only=True)
        self.a,self.b,self.d=list(c.uploads(self.g,self.p))
        self.body.update(ref=self.a,ref2=self.b,ref3=self.d,role2='细节',role3='场景',keep='杯身的横纹')
        self.script=self.post(action='save',kind='script',prompt='1｜全景｜无｜无',subject=self.a,ref2=self.b)
        self.frame=dict(action='frame',id=self.script['id'],version=self.script['version'],shotIndex=0,
                        ref=self.a,ref2=self.b,start=self.d)

    def test_order_and_consent(self):
        img=self.post(**self.body)
        with patch.object(self.g,'media_ready',return_value=True),patch.object(c.threading,'Thread') as thread:
            req=dict(action='run',id=img['id'],version=img['version'],confirmedCost=img['cost'])
            for selected in [[self.b,self.a,self.d],[self.a],[]]:
                with self.assertRaises(ValueError):
                    self.post(**req,confirmedInputs=selected)
            thread.assert_not_called()
            self.post(**req,confirmedInputs=[self.a,self.b,self.d])
            thread.assert_called_once()
        with patch.object(self.g,'media_post',return_value={'images':[{'url':'demo'}]}) as post,patch.object(self.g,'media_download',return_value=b'img'):
            _,_,meta=frames.generate(self.g,self.p,img)
            payload=post.call_args.args[1]
            self.assertEqual([r['url'] for r in payload['images']],
                [self.g.media_image_data_url(self.p,dict(img,ref=v)) for v in (self.a,self.b,self.d)])
            self.assertNotIn('image_size',payload)
            self.assertIn('杯身的横纹',payload['prompt'])
            self.assertEqual(meta['provider'],'siliconflow')

    def test_workspace_transfers_shot_with_approved_inputs(self):
        session=self.g.SearchSession(self.p)
        session.creative=dict(kind='image',ref=self.a,ref2=self.b,role2='角度',ref3=self.d,
                              parent=self.script['id'],scriptVersion=self.script['version'],shotIndex=0,frameRole='end')
        result=json.loads(c.propose(self.g,self.p,self.s,session,dict(self.body,ref2='untrusted',ref3='wrong'),'test'))
        img=c.find(self.g.media_load(self.p),self.s['id'],result['saved']['id'])
        self.assertEqual(img['shotIndex'],0)
        self.assertEqual(img['frameRole'],'end')
        self.assertEqual(frames.inputs(img),[(self.a,'主体'),(self.b,'角度'),(self.d,'场景')])

    def test_invalid_inputs(self):
        for args in [dict(ref2=self.a),dict(ref=''),dict(ref2=''),dict(ref3='../../x'),dict(role2='bad')]:
            with self.assertRaises((ValueError,FileNotFoundError)):
                self.post(**dict(self.body,**args))
        with self.assertRaises(ValueError):
            self.post(**dict(self.frame,end=self.d))
        with self.assertRaises(ValueError):
            self.post(**dict(self.frame,shotIndex=1))

    def test_slot_review_and_version(self):
        item=self.post(**self.frame)
        slot=item['frames']['0']
        self.assertEqual({self.a,self.b,self.d},frames.dependencies(item))
        with self.assertRaises(ValueError):
            self.post(**self.frame)
        req=dict(op='review',action='quote',parent=item['id'],version=item['version'],rev=slot['rev'],shotIndex=0,target=self.d)
        with patch.object(self.g,'media_ready',return_value=True):
            q=f.dispatch(self.g,self.p,self.s,req)['quote']
            self.assertEqual(q['calls'],1)
            with self.assertRaises(ValueError):
                f.dispatch(self.g,self.p,self.s,dict(req,target=self.a))
            with self.assertRaises(FileNotFoundError):
                f.dispatch(self.g,self.p,self.stage('other'),req)
            self.post(**dict(self.frame,rev=slot['rev'],start=self.b))
            with self.assertRaises(ValueError):
                f.dispatch(self.g,self.p,self.s,dict(req,action='start',confirm=q['key'],request='review-job-abc123'))
        change=dict(action='save',id=item['id'],version=item['version'],kind='script',prompt='2｜新景｜无｜无')
        with self.assertRaises(ValueError):
            self.post(**change)
        self.assertFalse(self.post(**change,resetFrames=True).get('frames'))

    def test_video_payload_and_sample(self):
        vid=self.post(action='save',kind='video',ref=self.a,endRef=self.b,prompt='推近')
        with patch.object(self.g,'media_post',side_effect=[{'requestId':'test'},dict(status='Succeed',results={'videos':[{'url':'demo'}]})]) as post,patch.object(self.g,'media_download',return_value=b'v'),patch.object(self.g.time,'sleep'):
            frames.generate(self.g,self.p,vid)
            self.assertEqual([x['role'] for x in post.call_args_list[0].args[1]['images']],['first_frame','last_frame'])
        path=self.p/'fixture.mp4'
        f.ff('-f','lavfi','-i','color=c=red:size=80x80:d=2',path)
        samples=frames.sample_video(path,self.p)
        self.assertEqual(len(samples['samples']),6)
        self.assertTrue((self.p/'5.jpg').is_file())
        self.assertFalse(samples['motionNote'])

    def test_model_advice(self):
        path=self.g.source_file(self.p,'blue.png')
        obj=dict(detail={'status':'看不清','evidence':'被遮挡'},other={'status':'100%','evidence':'猜测'})
        msg=dict(choices=[dict(message=dict(content=json.dumps(obj)))])
        with patch.object(f,'remote',return_value=json.dumps(msg)):
            got=frames.inspect(self.g,[('主体',path)],path,False,'','')
            self.assertEqual([r['status'] for r in got['checks']],['看不清'])
