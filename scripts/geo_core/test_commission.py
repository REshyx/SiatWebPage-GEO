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

    def test_cover_language(self):
        from .book_graphics import composition
        art=dict(projection='flow',motif='包装轮廓')
        self.assertEqual(composition(art,False,'织物清洁')['projection'],'orbit')
        self.assertEqual(composition(dict(art,projection='orbit'),False,'天然水源地')['projection'],'flow')

    def test_readability(self):
        from .book_review import readable,pilot_spec
        self.assertFalse(readable('不使用标点'*30))
        self.assertTrue(readable('先留底，再比对。'*20))
        self.assertIn('有效预约',pilot_spec(dict(event='有效预约',source='预约日志',guard='错误扣款',entry='预约页',deliverable='验证可约时段'))['metric'])

    def test_zero_change(self):
        from .studio_layout import contrasts
        d=dict(first=[dict(topic='品类'+k,hit=False,choice=True) for k in ('甲','乙')])
        self.assertIn('比例相同',contrasts(d))
        self.assertNotIn('差异',contrasts(d))
