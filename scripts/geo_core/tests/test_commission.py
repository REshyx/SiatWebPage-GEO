"""End-to-end through persisted jobs. No real network."""
import traceback,json
from .. import study
from unittest import TestCase
from unittest.mock import patch
from . import test_complete
from ..workbench import briefing
from .. import workspace as w
from ..workbench import commission as co
from ..evidence import source_audit as audit
class Commission(TestCase):
    setUp=test_complete.Complete.setUp
    read=test_complete.Complete.read
    create=test_complete.Complete.create
    cmd=test_complete.Complete.cmd
    view=test_complete.Complete.view
    step=test_complete.Complete.step
    def upload_plan(self,text='请根据上传的 PDF 生成提问报告和洞察报告。'):
        briefing.direct(w,self.p,text,'chat','mock','')
        return self.view()['plans'][-1]['commission']

    def test_single_upload_after_approval(self):
        self.g.list_sources=lambda p:[dict(name='方案.pdf',status='ok')]
        self.g.source_text=lambda p,name:'测试材料内容'
        cfg=self.upload_plan()
        self.assertEqual(cfg['books'],['insight','strategy'])
        self.assertEqual(cfg['attachment']['name'],'方案.pdf')
        self.assertNotIn('测试材料内容',str(cfg))
        self.assertFalse(self.read()['sourceCopies'])
        self.g.source_text=lambda p,name:'修改后'
        with self.assertRaisesRegex(ValueError,'待选资料有变化'):self.step(0)
        self.assertFalse(self.read()['cells'])
        self.upload_plan()
        self.step(0)
        s=self.read()
        self.assertEqual(s['profileRev'],2)
        self.assertEqual(s['sourceCopies'][0]['text'],'修改后')
        co.guard(s,s['plans'][-1])

    def test_no_implicit_selection(self):
        files=[dict(name='方案.pdf',status='pending')]
        self.g.list_sources=lambda p:files
        self.g.source_text=lambda p,name:'材料'
        self.assertTrue(self.upload_plan()['unselected'])
        files[0]['status']='ok'
        self.assertTrue(self.upload_plan('生成提问洞察报告')['unselected'])
        files.append(dict(name='其他.pdf',status='ok'))
        self.assertTrue(self.upload_plan()['unselected'])
        files.pop()
        self.cmd('profile',brand='同名',profileRev=1,files=[])
        self.assertTrue(self.upload_plan()['unselected'])

    def test_keep_gap_representative(self):
        s=self.read()
        text='北城有没有五百平左右带装修的场地可以租？'
        s['pool']=[dict(id=str(i),text='北城哪里有场地'+str(i),named=False,intent='找场地',score=4) for i in range(36)]
        s['pool']+= [dict(id='U',text=text,named=False,intent='找场地',score=1),
                     dict(id='V',text='同名'+text,named=True,intent='找场地',score=1)]
        pairs=[dict(pair='C'+str(i),factor='周末',intent='比较',text='北城'+z+'有哪些场地适合'+v+'？')
               for i,v in enumerate(['团建','聚会']) for z in ('','周末')]
        gap=dict(text=text.replace('可以租','可租'),intent='面积与装修')
        rows,stats=co.sample(s,co.size(s,'strategy','生成双册'),pairs+[gap])
        self.assertEqual(sum(x['id']=='U' for x in rows),1)
        self.assertNotIn(gap['text'],[x['text'] for x in rows])
        self.assertEqual(stats['extras'],4)
        self.assertLessEqual(len(rows)+stats['repeat'],stats['slots'])

    def test_object_details(self):
        s=self.read()
        s.update(brief='北城有六楼带装修的场地',pool=[dict(id=str(i),text='北城活动去哪家比较好'+str(i),
            named=False,intent='选店',phase='发现',score=1) for i in range(35)])
        s['pool'].append(dict(id='N',text='同名六楼还在营业吗？',named=True,intent='核实',score=1))
        design=dict(pairs=[dict(before='北城',factor=k,after='有哪些场地适合'+v+'？')
            for k,v in [('周末','聚会'),('雨天','运动'),('室内','演出')]],
            anchors=['六楼','带装修','不存在','同名',None],gaps=[dict(text='北城带装修的场地可以看哪几家？')])
        with patch.object(study,'ask',return_value=design):
            extra=co.design(self.g,s,dict(brief='生成双册',model='mock'),{})
        rows,stats=co.sample(s,co.size(s,'strategy','生成双册'),extra)
        self.assertIn('N',[q['id'] for q in rows])
        self.assertEqual(stats['verifiedTerms'],['六楼','带装修'])
        self.assertFalse(stats['missingTerms'])
        self.assertEqual(sum(bool(q.get('pair')) for q in rows),2*stats['pairs'])
        self.assertLessEqual(len(rows)+stats['repeat'],stats['slots'])

    def test_quota(self):
        s=self.read()
        cfg=co.size(s,'insight','简版 10 页')
        heavy=co.size(dict(s,material='证据'*4000),'strategy','深度研究')
        self.assertLess(cfg['count'],heavy['count'])
        self.assertLessEqual(heavy['cap'],240)
    def test_quote(self):
        self.assertEqual(audit.span('网站是今天开放的','网站昨日开放'),'')
        self.assertEqual(audit.span('网站是 今天开放的','网站是今天开放'),'网站是 今天开放')
    @patch('geo_core.layout.folio.available',return_value=True)
    def test_one_approval(self,_):
        self.run_commission(False)
    @patch('geo_core.layout.folio.available',return_value=True)
    def test_resume_failed_collection(self,_):
        self.run_commission(True)
    @patch('geo_core.layout.folio.available',return_value=True)
    def test_resume_discovery(self,_):
        self.run_commission('discover')
    def test_alternate_is_explicit_and_scoped(self):
        s=dict(manifests=[dict(id='m',arkSearch='ai_search')])
        j=dict(kind='collect',model='ark/m',manifest='m',error='RuntimeError HTTP 500')
        self.assertTrue(co.alternate_search(s,[j]))
        for bad in [dict(kind='review'),dict(model='qwen/m'),dict(manifest='old'),dict(error='HTTP 403'),dict(alternate='web_search')]:
            self.assertFalse(co.alternate_search(s,[j,dict(j,**bad)]))
        self.assertFalse(co.alternate_search(s,[]))
    def test_split_response(self):
        a='{"brief":"项目","gaps":[]}'
        b='{"industry":[{"buyer":"顾客"}]}'
        for t in (a+'\n'+b,a+','+b[1:]):
            self.assertEqual(study.decode_response(t,True),{**json.loads(a),**json.loads(b)})
            with self.assertRaises(json.JSONDecodeError):study.decode_response(t)
        for t in (a+a,a+'x'+b,a+'{"industry":1}',b+b,a+b+a):
            with self.assertRaises(json.JSONDecodeError):study.decode_response(t,True)
    @patch('geo_core.layout.folio.available',return_value=True)
    def test_new_project_two_volumes(self,_):
        self.run_commission(False,True)

    def run_commission(self,recover,dual=False):
        bad=[]
        self.g.log.exception.side_effect=lambda *a:traceback.print_exc()
        message='请根据已上传的招商方案，自动出题并跨平台采集，生成《提问洞察报告》和《GEO 总体策略报告》，分析不带品牌时三楼约500㎡带装修铺位能否进入候选。' if dual else '请从头完成提问仿真、采集和研究，生成一份提问洞察报告。'
        briefing.direct(w,self.p,message,'chat','mock','')
        p=self.view()['plans'][-1]
        self.assertEqual(p['preview']['calls'],p['commission']['cap'])
        with self.assertRaises(ValueError):self.cmd('runStep',position=0,plan=p['id'],confirmed=True,hash='bogus')
        self.step(0)
        orig=w.execute
        def act(s,j,log):
            k=j['kind']
            if recover=='discover' and k=='discover' and not j.get('retryOf'):
                if not bad:bad.append(j['id'])
                raise json.JSONDecodeError('invalid','',0)
            if recover=='review' and k=='review':
                if not bad:bad.append(j['id'])
                if j['id']==bad[0]:raise ValueError('评审漏答，请重试')
            if recover is True and k=='collect':
                if not bad:bad.append(j['id'])
                if j['id']==bad[0]:raise RuntimeError('HTTP 500')
            if k=='discover' and recover!='discover' and not j.get('failures'):raise ValueError('缺项')
            if k=='discover':return dict(lines=[],brief='品类')
            if k=='qScope':return dict(dimensions=[])
            if dual and k=='generate' and j['model'].startswith('ark/'):raise RuntimeError('HTTP 403')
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
                if recover and p['state']=='需处理':
                    q=self.view()['plans'][-1]['preview']
                    self.assertEqual(q['ids'],bad)
                    self.assertEqual(q['calls'],p['commission']['cap']-co.pending(s,p)-len(p['retries']))
                    with self.assertRaises(ValueError):self.cmd('runStep',position=p['index'],plan=p['id'],confirmed=True,hash='bogus')
                    with self.assertRaises(ValueError):self.cmd('runStep',position=p['index'],plan=p['id'],confirmed=True,hash=q['hash'],arkFallback=True)
                    self.step(p['index'])
                    continue
                if p['index']==8 or s['status']!='queued':break
                w.drain(self.p.name)
        self.assertEqual((p['index'],p['state']),(8,'执行中'),(p.get('warning'),[(j['kind'],j.get('error')) for j in s['cells'] if j['state']!='done'][:6]))
        self.assertEqual(len(p['retries']),2 if recover=='discover' else 3 if recover else 1)
        self.assertEqual(sum(x['action']=='resumeCommission' for x in p['history']),int(bool(recover)))
        d=p['design']
        self.assertEqual(len(s['answers']),(d['questions']+d['repeat'])*(2 if dual else 3))
        if dual:
            self.assertEqual(p['steps'][-1]['inputs']['pages'],25)
            self.assertEqual(p['omitted'],'ark/a')
            self.assertEqual(s['manifests'][-1]['models'],['qwen/q','deepseek/d'])
            self.assertEqual({j['book'] for j in s['cells'] if j['kind']=='geoPrint'},{'insight','strategy'})
            self.assertFalse(any(j.get('model')=='ark/a' for j in s['cells'] if j['kind']!='generate'))
        self.assertEqual(len(s['grants'][-1]['evidence']),len(s['answers']))
        self.assertLessEqual(co.pending(s,p)+1,p['commission']['cap'])
        self.assertEqual(self.view()['plans'][-1]['state'],'执行中')

    def test_recover_incomplete_review_only(self):
        self.run_commission('review')

    def test_review_identifiers(self):
        g=self.g
        ids=['a','b']
        s=dict(answers={k:dict(question='哪个好',answer='需进一步了解') for k in ids},brand='测试甲',brief='配件')
        first=[0,'未提及','','',[],'结束','']
        other=[1]+first[1:]
        for batch in ([first],[first,first],[first,other,first],[[False]+first[1:],other],[first,other[:-1]]):
            with patch.object(study,'ask',return_value=dict(rows=batch)), self.assertRaises(ValueError):
                study.review(g,s,ids,{})
        with patch.object(study,'ask',return_value=dict(rows=[other,first])):
            self.assertEqual(set(study.review(g,s,ids,{})),set(ids))

    def test_one_factor(self):
        self.assertTrue(co.one_change('限定预算三百元，'))
        self.assertTrue(co.one_change('限定同城附近'))
        for clause in ('今天并能开票','含锶且口感清淡','附近能当天自提','要求包邮，送货上门','单价十五元以内且次日达'):
            self.assertFalse(co.one_change(clause))

    def test_adaptive_coverage(self):
        s=self.read()
        s['pool']=[dict(id=str(i),text='分区'+str(i)+'选择哪个品牌',phase='发现' if i%3 else '购买',intent='主题'+str(i%12),
                  named=i%3==0,score=2) for i in range(60)]
        s['questionSkill']=dict(review=dict(checks=[dict(ids=[str(i) for i in range(40,48)],weight=8)]))
        pairs=[dict(pair='C'+str(i),factor='加急',intent='比较',text='独立'+str(i)+z+'找哪家店？')
               for i in range(5) for z in ('','加急')]
        counts=[]
        for b,request in [('insight','生成8页提问洞察报告'),('strategy','生成深度策略报告')]:
            cfg=co.size(s,b,request)
            picked,stats=co.sample(s,cfg,pairs)
            counts.append(len(picked))
            self.assertLessEqual(len(picked)+stats['repeat'],cfg['slots'])
            self.assertEqual(stats['covered'],1)
            self.assertEqual(len({x['text'] for x in picked}),len(picked))
        self.assertGreater(counts[1],counts[0])
    def test_authorization_revoked(self):
        briefing.direct(w,self.p,'请生成一份 GEO 总体策略报告。','chat','mock','')
        self.step(0)
        s=self.read()
        p=s['plans'][0]
        co.guard(s,p)
        s['profileRev']+=1
        with self.assertRaises(ValueError):co.guard(s,p)

    def test_verified_passages(self):
        line='说明与限制只适用于指定地点。\n价格和合同另行约定。'
        slots=audit.passages(line)
        self.assertEqual(audit.cite(line,slots,'0','虚假的承诺'),line.splitlines()[0])
        self.assertEqual(audit.cite(line,slots,9,'价格和合同另行约定。'),'')
        self.assertFalse(audit.passages('a@example.com'))
    def test_role_review(self):
        s=self.read()
        s['brand']='示例品牌'
        s['answers']={'a':dict(question='同类有哪些',answer='可选示例品牌，最终取决于需求。',suggested='候选')}
        j=dict(model='fixture',ids=['a'])
        patchrow=dict(id='a',segment='0',label='候选',why='给出备选')
        with patch('geo_core.study.ask',return_value=dict(items=[patchrow])):
            self.assertTrue(audit.rescue(None,s,j,{})['a']['reviewed'])
            patchrow['label']='明确推荐'
            self.assertFalse(audit.rescue(None,s,j,{}))

    def test_slow_source(self):
        import time
        j=dict(item=dict(url='https://example.com/'))
        with patch.object(audit,'PAGE_SECONDS',.01),patch.object(audit.specialist,'read_page',side_effect=lambda *a:time.sleep(.1)):
            self.assertEqual(audit.load_page(None,j,{})['status'],'单页等待超时')

    def test_no_leading_interview(self):
        from ..reports.book_review import neutral_interview
        from ..design.book_graphics import clean
        it=dict(action='是否因为价格而放弃？',decision='需上线查询系统')
        neutral_interview(it,dict(text='哪家收费合理？'),'品牌')
        self.assertNotIn('放弃',it['action'])
        self.assertIn('总价',it['action'])
        self.assertEqual(clean('甲\u200b乙'),'甲乙')
    def test_roadmap_keeps_real_metric(self):
        from ..layout.studio_layout import trial_decision
        item=dict(question='q',decision='看已核对地址比例，出现无效地址时撤回。')
        draft=dict(agenda=[item],pilot=dict(event='已核对地址',metric='已核对地址比例'))
        self.assertEqual(trial_decision(dict(plan=True),draft,item),item['decision'])
    def test_business_basis(self):
        from ..reports.book_review import pilot_issues,assignment
        self.assertNotIn('提交有效预约',assignment('strategy'))
        p=dict(entry='介绍页',source='预约日志',event='提交有效预约',deliverable='会议接待条件')
        self.assertEqual(len(pilot_issues(p,'包装饮用水','餐饮接待有哪些选择')),2)
        self.assertFalse(pilot_issues(dict(p,deliverable='预约取件时段'),'提供预约取件','可上门取件吗'))
    def test_changed_condition(self):
        from ..layout.studio_layout import focus_heading
        def rows(cond):
            return [dict(q='要'+cond+'的水',pair='p',factor='整箱',model=m,choice=True,hit=bool(cond)) for m in 'abc']
        d=dict(groups=[rows(''),rows('整箱')])
        self.assertIn('整箱',focus_heading(d))
        self.assertIn('0 份变为 3 份',d['coverEvidence'])
        d['groups'][1].pop()
        self.assertFalse(focus_heading(d))
    def test_retry_waits_within_grant(self):
        old=dict(kind='collect',grant='g',planId='p',state='queued',failures=[{}])
        fresh=dict(old,failures=[])
        later=dict(fresh,grant='h')
        s=dict(cells=[old,fresh,later])
        self.assertEqual(w.next_queue(s),[fresh,old,later])
        self.assertEqual(s['cells'][0],old)

    def test_cover_language(self):
        from ..design.book_graphics import composition
        art=dict(projection='flow',motif='包装轮廓')
        self.assertEqual(composition(art,False,'织物清洁')['projection'],'orbit')
        self.assertEqual(composition(dict(art,projection='orbit'),False,'天然水源地')['projection'],'flow')

    def test_readability(self):
        from ..reports.book_review import readable,pilot_spec
        self.assertFalse(readable('不使用标点'*30))
        self.assertTrue(readable('先留底，再比对。'*20))
        self.assertIn('有效预约',pilot_spec(dict(event='有效预约',source='预约日志',guard='错误扣款',entry='预约页',deliverable='验证可约时段'))['metric'])

    def test_mentions_are_not_role_judgments(self):
        from ..design import book_graphics as vg
        q=dict(id='q',text='服务商哪家好',intent='选择',named=False)
        base=dict(id='a',qid='q',kind='collect',refs=[],answer='示例',model='m',question=q['text'],reviewed=False)
        repeat=dict(base,id='b',parent='a',kind='repeat')
        s=dict(brand='示例',manifests=[dict(rows=[q])],answers=dict(a=base,b=repeat))
        art=dict(palette=['112244','699933','884422','998855'],projection='flow')
        with patch('geo_core.reports.publication.codes',return_value=dict(a='E01',b='E02')):
            scene=vg.scene(s,art,False)
            self.assertFalse(scene['pairs'])
            self.assertEqual(len(scene['literalPairs']),1)
            repeat['truncated']=True
            self.assertFalse(vg.scene(s,art,False)['literalPairs'])

    def test_interview_grounding(self):
        from ..reports.book_review import interview_label
        item=interview_label(dict(owner='外地市居民',name='决策障碍'),dict(text='在线买还是到店买',intent='购买渠道'))
        self.assertEqual(item['name'],'购买渠道')
        self.assertEqual(item['owner'],'有过相似选择的顾客')

    def test_evidence_heading(self):
        from ..reports.book_review import verified_heading
        bad='点名才出现'
        self.assertEqual(verified_heading(bad,'insight',33,7),'33 份开放选择首答中，7 份写出品牌全名')
        self.assertNotIn(bad,verified_heading(bad,'strategy',33,7))
        self.assertEqual('优先检查试用规则',verified_heading('优先检查试用规则','strategy',30,0))

    def test_zero_change(self):
        from ..layout.studio_layout import contrasts
        d=dict(first=[dict(topic='品类'+k,hit=False,choice=True) for k in ('甲','乙')])
        self.assertIn('比例相同',contrasts(d))
        self.assertNotIn('差异',contrasts(d))
