"""Offline media commands and handoff contracts."""
import importlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from .. import workspace as w
from ..studio import content as c
from ..workbench import consult


class Studio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        g = self.g = importlib.import_module('geo-api')
        self.addCleanup(setattr,g,'V6',g.V6)
        g.V6=False  # historical multi-assignment fixtures
        self.addCleanup(setattr,w,'G',w.G)
        self.addCleanup(setattr,g,'PROJECTS',g.PROJECTS)
        g.PROJECTS = Path(self.tmp.name)/'projects'
        g.PROJECTS.mkdir()
        w.recover(g)
        p = self.p = g.project_dir(g.create_project('测试内容')['id'])
        self.doc = g.save_source(p,'资料.md','公开的产品说明')['name']
        self.s = self.stage('one')
        self.body = dict(action='save',kind='image',prompt='窗边的绿植',title='绿植',refs=['D1'])

    def stage(self,key):
        result = w.command(self.p,dict(action='create',key=key,brand='示例品牌',files=[self.doc]))
        with w.db() as conn:
            return w.get(conn,result['stage'])

    def post(self,**args):
        return c.mutate(self.g,self.p,self.s,args).get('item')

    def test_version_and_scope(self):
        with patch.object(c.threading,'Thread') as thread,patch.object(self.g,'media_ready',return_value=True):
            row = self.post(**self.body,run=True)
            thread.assert_not_called()
            req = dict(action='run',id=row['id'],version=row['version'],confirmedCost=row['cost'])
            with self.assertRaises(FileNotFoundError):
                c.mutate(self.g,self.p,self.stage('two'),req)
            for price in [0,True,None,100]:
                with self.assertRaises(ValueError):
                    self.post(**dict(req,confirmedCost=price))
            self.post(**req)
            with self.assertRaises(ValueError):
                self.post(**req)
            thread.assert_called_once()
            self.g.media_recover()
            self.assertEqual(self.g.media_load(self.p)['items'][0]['status'],'failed')

    def test_file_sources_and_images(self):
        g,p = self.g,self.p
        g.save_source_upload(p,'资料.jpg',b'jpeg',media_only=True)
        g.save_source_upload(p,'片段.mp4',b'mp4',media_only=True)
        img,vid = sorted(c.uploads(g,p).values(),key=lambda r:r['kind'])
        with self.assertRaises(ValueError):
            self.post(**dict(self.body,kind='copy',pictures=[vid['id']]))
        copy = self.post(**dict(self.body,kind='copy',pictures=[img['id']]))
        blob = c.package(g,p,self.s,copy)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            self.assertEqual(z.read('images/1.jpg'),b'jpeg')
            self.assertNotIn('资料.md',z.namelist())
        video = self.post(**dict(self.body,kind='video',ref=img['id']))
        req = dict(action='run',id=video['id'],version=video['version'],confirmedCost=2.5)
        with patch.object(g,'media_ready',return_value=True),patch.object(c.threading,'Thread') as thread:
            with self.assertRaises(ValueError):
                self.post(**req)
            self.post(**req,confirmedUpload=img['id'])
            thread.assert_called_once()
        self.assertIn('data:image/jpeg;base64,',g.media_image_data_url(p,video))
        g.delete_source(p,img['title'])
        with self.assertRaises(ValueError):
            g.media_image_data_url(p,video)

    def test_images_bound_to_ui_not_model(self):
        g,p = self.g,self.p
        g.save_source_upload(p,'参考.png',b'png',media_only=True)
        asset = next(iter(c.uploads(g,p)))
        session = g.SearchSession(p)
        session.creative = dict(kind='image',ref=asset)
        response = json.loads(c.propose(g,p,self.s,session,dict(self.body,ref='made-up'),'owner'))
        row = c.find(g.media_load(p),self.s['id'],response['saved']['id'])
        self.assertEqual(row['ref'],asset)
        self.assertTrue(row['upload'])
        self.assertEqual(row['cost'],0.30)
        self.assertEqual(row['model'],g.MEDIA_DEFAULT_INPUT['image'])
        session.creative = {}
        response = json.loads(c.propose(g,p,self.s,session,dict(self.body,ref=asset),'owner'))
        row = c.find(g.media_load(p),self.s['id'],response['saved']['id'])
        self.assertFalse(row['ref'])

    def test_web_evidence_current_turn_only(self):
        g,p = self.g,self.p
        session = g.SearchSession(p)
        session.bank.add([dict(title='示例',url='https://example.org/',snippet='摘要')],{})
        c.fetched(session,'https://example.org/','网页内容')
        body = dict(self.body,refs=['S1','F1'])
        c.propose(g,p,self.s,session,body,'owner')
        row = g.media_load(p)['items'][0]
        self.assertEqual([r['type'] for r in row['refs']],['检索摘要','网页正文'])
        with self.assertRaises(ValueError):
            c.propose(g,p,self.s,g.SearchSession(p),body,'owner')
        session.creative = dict(web=False)
        with patch.object(g,'fetch_url') as fetch:
            g.run_tool(None,'fetch_url',{},False,session)
            fetch.assert_not_called()

    def test_broken_index_does_not_overwrite(self):
        index = self.g.media_root(self.p)/'index.json'
        index.write_text('{')
        with self.assertRaises(ValueError):
            self.post(**self.body)
        self.assertEqual(index.read_text(),'{')

    def test_media_requests(self):
        g,p = self.g,self.p
        g.save_source_upload(p,'参考.png',b'png',media_only=True)
        ref = next(iter(c.uploads(g,p)))
        calls = []
        def post(path,payload,timeout):
            calls.append((path,payload))
            if path=='/images/generations':
                return dict(images=[dict(url='https://example.org/img.png')])
            if path=='/video/submit':
                return dict(requestId='test')
            return dict(status='Succeed',results=dict(videos=[dict(url='https://example.org/demo.mp4')]))
        with patch.object(g,'media_post',post),patch.object(g,'media_download',return_value=b'test'),patch.object(g.time,'sleep'):
            img = self.post(**self.body,ref=ref)
            g.media_make_image(p,img)
            video = self.post(**dict(self.body,kind='video',ref=ref))
            g.media_make_video(p,video)
            self.assertNotIn('image',calls[0][1])
            self.assertNotIn('image_size',calls[0][1])
            self.assertEqual(calls[0][1]['images'][0]['url'],calls[1][1]['images'][0]['url'])
            self.assertEqual(calls[1][1]['images'][0]['role'],'first_frame')

    def test_script(self):
        row = self.post(**dict(self.body,kind='script',prompt='5｜街景｜欢迎｜欢迎\n8|远景|无|再见'))
        with zipfile.ZipFile(io.BytesIO(c.package(self.g,self.p,self.s,row))) as z:
            ir = json.loads(z.read('content_ir.json'))
            self.assertEqual(ir['platform_versions']['general_script']['video_script'][-1]['end_sec'],13)
            self.assertIn('00:00:13,000',z.read('字幕.srt').decode())
        with self.assertRaises(ValueError):
            self.post(**dict(self.body,kind='script',prompt='0|镜头|无|无'))

    def test_chat(self):
        g,p = self.g,self.p
        cid = g.create_chat(p,stage=self.s['id'])['id']
        def stream(payload):
            self.assertIn('content_draft',[x['function']['name'] for x in payload['tools']])
            if payload['messages'][-1]['role']=='user':
                yield 'done',dict(tools=[dict(name='content_draft',arguments=json.dumps(dict(self.body,run=True)))])
            else:
                yield 'done',dict(content='查看草稿')
        with patch.object(g,'stream_chat',stream),patch.object(g,'media_run_job') as job:
            g.run_round(p,'做一张图',consult.DEFAULT,'low',[],cid,lambda *a:None,self.s['id'])
            link = g.read_chat(p,cid)['messages'][-1]['creations'][0]
            row = c.find(g.media_load(p),self.s['id'],link['id'])
            self.assertEqual(row['refs'][0]['title'],self.doc)
            self.assertEqual(row['status'],'draft')
            job.assert_not_called()
        with self.assertRaises(ValueError):
            self.post(**dict(self.body,refs=['S777']))
