"""Offline production tests. Real FFmpeg, local fixtures, no provider calls."""
import io
import json
import shutil
import wave
import zipfile
from unittest import TestCase,skipUnless
from unittest.mock import patch

from ..studio import content as c, film as f
from . import test_content


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class Movie(TestCase):
    setUp = test_content.Studio.setUp
    stage = test_content.Studio.stage

    def prepare(self):
        g,p = self.g,self.p
        for color in ['blue','yellow']:
            blob = f.ff('-f','lavfi','-i','color=c='+color+':size=320x180','-frames:v',1,'-threads',1,
                        '-f','image2pipe','-c:v','png','pipe:1')
            g.save_source_upload(p,color+'.png',blob,media_only=True)
        self.ids = list(c.uploads(g,p))
        self.cfg = dict(op='render',title='本地短片',ratio='16:9',mode='mute',voice='anna',speed=1,burn=True,
            scenes=[dict(asset=k,seconds=1,subtitle='第'+str(i)+'镜',voiceover='介绍手工陶杯。') for i,k in enumerate(self.ids)])

    def launch(self,opts):
        q=f.dispatch(self.g,self.p,self.s,dict(opts,action='quote'))['quote']
        body=dict(opts,action='start',confirm=q['key'],request=f.uuid.uuid4().hex)
        with patch.object(f.threading,'Thread') as thread:
            r=f.dispatch(self.g,self.p,self.s,body)['job']
            self.assertEqual(r['id'],f.dispatch(self.g,self.p,self.s,body)['job']['id'])
            thread.assert_called_once()
        f.execute(self.g,self.p,self.sid,r['id'])
        j=f.job_for(self.g.media_load(self.p),self.sid,r['id'])
        self.assertEqual(j['status'],'done',j)
        return j

    @property
    def sid(self):
        return self.s['id']

    def test_render_cut_reuse(self):
        self.prepare()
        with patch.object(f,'remote',side_effect=AssertionError('network disabled')):
            job=self.launch(self.cfg)
            self.assertEqual(job['info']['duration'],2)
            video=c.find(self.g.media_load(self.p),self.sid,job['output'])
            z=zipfile.ZipFile(io.BytesIO(c.package(self.g,self.p,self.s,c.public_item(video,{}))))
            self.assertIn('音轨.wav',z.namelist())
            self.assertIn('00:00:02,000',z.read('字幕.srt').decode())
            shot=self.launch(dict(op='cut',source=video['id']))
            self.assertEqual(len(shot['shots']),2)
            self.assertEqual(shot['shots'][1]['start'],1)
            with self.assertRaises(FileNotFoundError):
                f.job_for(self.g.media_load(self.p),'wrong',shot['id'])
            self.cfg.update(burn=False,mode='original',scenes=[dict(asset=video['id'],seconds=.75,offset=1.0)])
            self.assertAlmostEqual(self.launch(self.cfg)['info']['duration'],.76,places=2)

    def test_preview_reuse_and_price(self):
        self.prepare()
        self.cfg.update(op='preview',mode='tts')
        data=io.BytesIO()
        with wave.open(data,'wb') as wav:
            wav.setparams((1,2,24000,0,'NONE','not compressed'))
            wav.writeframes(b'\0'*48000)
        with patch.object(self.g,'media_ready',return_value=True),patch.object(f,'remote',return_value=data.getvalue()) as req:
            j=self.launch(self.cfg)
            self.assertGreater(j['quote']['cost'],0)
            self.cfg.update(op='render')
            r=self.launch(self.cfg)
            self.assertEqual(r['quote']['calls'],0)
            self.assertAlmostEqual(r['info']['duration'],2.4)
            req.assert_called_once()
            self.cfg.update(speed=1.15)
            quote=f.dispatch(self.g,self.p,self.s,dict(self.cfg,action='quote'))['quote']
            self.assertEqual(quote['calls'],1)
            with self.assertRaises(ValueError):
                f.dispatch(self.g,self.p,self.s,dict(self.cfg,action='start',request='unique-request',confirm=j['quote']['key']))

    def test_link_clip_to_script_version(self):
        def save(**fields):
            return c.mutate(self.g,self.p,self.s,dict(fields,action='save'))['item']
        script = save(kind='script',prompt='3.08｜推近｜无｜无')
        clip = dict(kind='video',prompt='推近主体',parent=script['id'],shotIndex=0,scriptVersion=script['version'])
        with self.assertRaises(ValueError):
            save(**dict(clip,shotIndex=1))
        item = save(**clip)
        self.assertEqual(item['shotIndex'],0)
        save(kind='script',prompt='5｜拉远｜无｜无',id=script['id'],version=script['version'])
        with self.assertRaises(ValueError):
            save(**clip)

    def test_reusable_recipe(self):
        data = {'camera':'缓推至特写','story':'先介绍后演示','tone':'猜测的语气','screen':'原字幕'}
        payload = dict(choices=[dict(message=dict(content=json.dumps(data)))])
        with patch.object(f,'remote',return_value=json.dumps(payload)) as remote:
            got = f.recipe(self.g,[dict(speech='原台词',screen='原字幕',shot='特写',beat='演示',sound='待核')])
            self.assertEqual(got,{'camera':data['camera'],'story':data['story']})
            user = json.loads(remote.call_args.args[2]['messages'][1]['content'])
            self.assertEqual(user,[{'shot':'特写','beat':'演示'}])

    def test_unknown_camera_motion(self):
        sample = dict(op='analyze',status='done',recipe=dict(camera='推近陶杯'),
                      shots=[dict(shot='陶杯中景，平视',move='待核',screen='手工拉坯',speech='来自一把泥。')])
        methods=f.public_job(sample)['recipe']
        self.assertNotIn('陶杯',str(methods))
        self.assertNotIn('推近',methods['camera'])
        self.assertIn('中景、平视',methods['camera'])
        self.assertIn('4 字',methods['captions'])
        self.assertIn('5 字',methods['tone'])

    def test_limits_and_recovery(self):
        self.prepare()
        cfg=self.cfg
        with self.assertRaises(ValueError):
            f.dispatch(self.g,self.p,self.s,dict(cfg,action='quote',scenes=cfg['scenes']*7))
        cfg['scenes'][0]['asset']='../../anything'
        with self.assertRaises(FileNotFoundError):
            f.dispatch(self.g,self.p,self.s,dict(cfg,action='quote'))
        self.g.media_save(self.p,dict(items=[],films=[dict(status='running')]))
        self.g.media_recover()
        self.assertEqual(self.g.media_load(self.p)['films'][0]['status'],'failed')
