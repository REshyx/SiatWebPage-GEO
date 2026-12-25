"""Commission-scoped film plan regression with real local media and simulated voice."""
import io
import shutil
import uuid
import wave
import zipfile
from copy import deepcopy
from unittest import TestCase, skipUnless
from unittest.mock import patch

from ..studio import video_plan as vp, content, film
from . import test_film
from .. import workspace


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class ShortFilm(TestCase):
    setUp=test_film.Movie.setUp
    stage=test_film.Movie.stage
    prepare=test_film.Movie.prepare
    launch=test_film.Movie.launch
    sid=test_film.Movie.sid

    def plan(self):
        self.prepare()
        return dict(title='甲版',goal='演示',product='陶杯',voice='anna',mode='mute',ratio='16:9',burn=True,
            shots=[dict(id='shot-000'+str(i),seconds=t,visual='手工杯',subtitle='第'+str(i)+'镜',
                voiceover='解说'+str(i),start=self.ids[i%2],approved=True) for i,t in enumerate((3,7,5))])

    def save(self,plan,action='save',key=None):
        return vp.mutate(self.g,self.p,self.s,dict(action=action,id=plan.get('id'),rev=plan.get('rev'),
            request=key or uuid.uuid4().hex,plan=plan),'consultant')['plan']

    def test_branch_tts_cache_delivery(self):
        a=self.plan()
        a['mode']='tts'
        a['pace']=True
        a=self.save(a)
        fake=io.BytesIO()
        with wave.open(fake,'wb') as wav:
            wav.setparams((1,2,24000,0,'NONE','not compressed'))
            wav.writeframes(b'\0'*48000)
        with patch.object(self.g,'media_ready',return_value=True),patch.object(film,'remote',return_value=fake.getvalue()) as req:
            ja=self.launch(dict(op='render',planId=a['id'],planRev=a['rev']))
            self.assertEqual(req.call_count,3)
            self.assertAlmostEqual(ja['info']['duration'],15,delta=.05)
            with self.assertRaises(ValueError):
                self.save(a)
            a['title']='乙版'
            b=self.save(a,'branch')
            b['shots'][0].update(start=self.ids[1],subtitle='新开场')
            b=self.save(b)
            jb=self.launch(dict(op='render',planId=b['id'],planRev=b['rev']))
            self.assertEqual(jb['quote']['calls'],0)
            self.assertEqual(req.call_count,3)
            self.assertEqual(a['shots'][1:],b['shots'][1:])
            self.assertEqual(b['parent'],a['id'])
            data=self.g.media_load(self.p)
            self.assertNotEqual(ja['output'],jb['output'])
            row=content.find(data,self.sid,jb['output'])
            def decoded(key,t):
                path=self.g.media_file_path(self.p,content.find(data,self.sid,key)['file'])
                return film.ff('-ss',str(t),'-i',path,'-frames:v',1,'-threads',1,'-f','rawvideo','pipe:1')
            self.assertEqual([decoded(ja['output'],t)==decoded(jb['output'],t) for t in (1,6,12)],[False,True,True])
            with zipfile.ZipFile(io.BytesIO(vp.delivery(self.g,self.p,self.sid,data,row['id']))) as z:
                self.assertEqual(set(z.namelist()),{'短片.mp4','字幕.srt'})
                self.assertIn('新开场',z.read('字幕.srt').decode())
            with zipfile.ZipFile(io.BytesIO(content.package(self.g,self.p,self.s,content.public_item(row,{})))) as z:
                self.assertIn('短片方案.json',z.namelist())

    def test_conflict_and_approval(self):
        a=self.plan()
        key=uuid.uuid4().hex
        x=self.save(a,key=key)
        self.assertEqual(x,self.save(a,key=key))
        with self.assertRaises(FileNotFoundError):
            vp.locate(self.g.media_load(self.p),'other',x['id'])
        y=deepcopy(x)
        y['shots'][0]['visual']='全景'
        with self.assertRaises(ValueError):
            self.save(y)
        y['shots'][0].update(rechecked=True,approved=False)
        y=self.save(y)
        with self.assertRaises(workspace.Conflict):
            self.save(x)
        with self.assertRaises(ValueError):
            film.dispatch(self.g,self.p,self.s,dict(op='render',action='quote',planId=y['id'],planRev=y['rev']))
        y['shots'].reverse()
        z=self.save(y)
        self.assertEqual(y['shots'][0],z['shots'][0])
        self.assertTrue(vp.used(self.g.media_load(self.p),set(self.ids)))
        z['shots']*=2
        with self.assertRaises(ValueError):
            self.save(z)

    def test_csv_cohorts(self):
        header='标题,网址,作者,行业,类型,统计日期,发布日期,指标口径,投流,平台,互动量,数据出处,示例\n'
        lines=[f'样片{i},https://example.org/{i},a,b,c,2026-12-21,2026-12-20,赞,否,d,{10 if i==0 else 0},人工,{"是" if i==6 else "否"}' for i in range(7)]
        body=dict(action='import',csv=header+'\n'.join(lines))
        rows=vp.mutate(self.g,self.p,self.s,body,'actor')['references']
        self.assertIn('中位数为零',rows[-1]['rankNote'])
        self.assertIn('第 1 / 6',rows[-1]['rankNote'])
        self.assertIn('不足 5',rows[0]['rankNote'])
        with self.assertRaises(ValueError):
            vp.mutate(self.g,self.p,self.s,body,'actor')
        self.assertEqual(len(vp.rank_references(self.g.media_load(self.p),self.sid)),7)

    def test_limits_and_reference_words(self):
        p=self.plan()
        p['shots']=[dict(p['shots'][0],id='shot-000'+str(i),seconds=15) for i in range(12)]
        p['avoid']='手工杯'
        x=self.save(p)
        self.assertEqual(len(vp.issues(x)),12)
        x['shots'][0]['seconds']=15.1
        with self.assertRaises(ValueError):
            self.save(x)

    def test_quote_replay_and_revocation(self):
        x=self.save(self.plan())
        row=content.mutate(self.g,self.p,self.s,dict(self.body,planId=x['id'],planRev=x['rev'],shotId=x['shots'][0]['id']))['item']
        x['shots'][1]['subtitle']='其他镜改字'
        self.save(x)
        body=dict(action='run',id=row['id'],version=row['version'],request=uuid.uuid4().hex,confirmedCost=row['cost'])
        with patch.object(self.g,'media_ready',return_value=True),patch.object(content.threading,'Thread') as worker:
            with self.assertRaises(ValueError):
                content.mutate(self.g,self.p,self.s,dict(body,confirmedCost=-1))
            content.mutate(self.g,self.p,self.s,body)
            content.mutate(self.g,self.p,self.s,body)
            worker.assert_called_once()
        def revoke():
            raise ValueError('授权已撤销')
        with patch.object(self.g.studio.frames,'generate') as generate:
            self.g.media_run_job(self.p,row['id'],revoke)
            generate.assert_not_called()
        self.assertEqual(content.find(self.g.media_load(self.p),self.sid,row['id'])['status'],'failed')

    def test_revoke_before_and_during_render(self):
        a=self.plan()
        clip=self.launch(self.cfg)['output']
        def register(record):
            return vp.mutate(self.g,self.p,self.s,dict(action='reference',record=record),'actor')['record']
        ref=register(dict(title='标杆',asset=clip,allowed=True,reusable=True))
        a['shots'][0].update(clip=clip)
        a=self.save(a)
        cfg=dict(op='render',planId=a['id'],planRev=a['rev'])

        def queue():
            quote=film.dispatch(self.g,self.p,self.s,dict(cfg,action='quote'))['quote']
            with patch.object(film.threading,'Thread'):
                return film.dispatch(self.g,self.p,self.s,dict(cfg,action='start',
                    confirm=quote['key'],request=uuid.uuid4().hex))['job']['id']

        def check_blocked(key):
            data=self.g.media_load(self.p)
            job=film.job_for(data,self.sid,key)
            self.assertEqual(job['status'],'failed')
            self.assertIn('成片使用授权',job['error'])
            self.assertFalse(vp.locate(data,self.sid,a['id'])['frozen'])
            self.assertFalse(any(x.get('job')==key for x in data['items']))
            self.assertFalse((film.job_dir(self.g,self.p,key)/'movie.mp4').exists())

        key=queue()
        ref=register(dict(ref,reusable=False))
        with patch.object(film,'render') as render:
            film.execute(self.g,self.p,self.sid,key)
            render.assert_not_called()
        check_blocked(key)

        ref=register(dict(ref,reusable=True))
        key=queue()
        def revoke(g,p,sid,cfg,paths,td,progress):
            register(dict(ref,reusable=False))
            for name in ('movie.mp4','mix.wav','captions.srt'):
                (td/name).write_bytes(b'test')
            return dict(info=dict(duration=1),scenes=[],notes=[],subtitles=False)
        with patch.object(film,'render',side_effect=revoke) as render:
            film.execute(self.g,self.p,self.sid,key)
            render.assert_called_once()
        check_blocked(key)

    def test_reference_and_mapping(self):
        a=self.plan()
        original=self.launch(self.cfg)['output']
        rec=dict(title='测试标杆',asset=original,interactions=50)
        with self.assertRaises(ValueError):
            vp.mutate(self.g,self.p,self.s,dict(action='reference',record=rec),'actor')
        rec.update(allowed=True,reusable=True,sourceNote='模拟',observed='2026-12-21')
        vp.mutate(self.g,self.p,self.s,dict(action='reference',record=rec),'actor')
        cut=self.launch(dict(op='cut',source=original))
        a.update(job=cut['id'],methods=['rhythm'],guidance=dict(rhythm='展示转场'))
        a['shots'][0].update(methods=['rhythm'],segments=[1],fact='杯身')
        x=self.save(a)
        self.assertEqual(len(vp.issues(x)),2)
        x.update(refs=['D1'],evidence=content.sources(self.s))
        x['shots'][0].update(refs=['D1'],adaptation='杯身特写',rechecked=True)
        x=self.save(x)
        self.assertFalse(vp.issues(x))
        x['shots'][0]['clip']=original
        with self.assertRaises(ValueError):
            self.save(x)
        x.update(job='',methods=[])
        x['shots'][0].update(methods=[],segments=[])
        x=self.save(x)
        sample=self.launch(dict(op='sample',target=original,shotId=x['shots'][0]['id'],planId=x['id'],planRev=x['rev']))
        self.assertTrue(sample['samples'])
