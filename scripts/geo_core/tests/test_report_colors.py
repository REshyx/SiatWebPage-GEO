import unittest
from unittest.mock import patch
from ..design import report_colors as rc
from .. import workspace as w
from . import test_v6
from ..layout import preflight
from ..design import book_graphics

RAW=[dict(name='球台',reason='来自台呢',colors=['#12503c','FFA312','439783','FF923A'],papers=['F4FFFD','5EAF96']),
     dict(name='街区',reason='商业中心',colors=['422D69','E6B329','62689F','DC6824'],papers=['DAC4E9','FEFCEE']),
     dict(name='球馆',reason='空间',colors=['922040','00BEFF','677931','EC7524'],papers=['8A3048','FFC29B'])]


class ProjectColors(unittest.TestCase):
    setUp=test_v6.Project.setUp
    create=test_v6.Project.create
    read=test_v6.Project.read
    cmd=test_v6.Project.cmd

    def test_discovery_has_one_request(self):
        with patch('geo_core.study.ask',return_value=dict(brief='场馆',colorways=RAW)) as ask:
            self.cmd('discover',calls=1)
            w.drain(self.p.name)
            self.assertEqual(ask.call_count,1)
            self.assertIn('colorways',ask.call_args.args[2])
        self.assertEqual(rc.current(self.read())['name'],'球台')
        self.assertEqual(len(self.read()['cells']),1)

    def test_profile_color_authorization(self):
        with self.assertRaises(ValueError):self.cmd('recommendColors',calls=0)
        with patch.object(rc,'ask',return_value=dict(colorways=RAW)):
            self.cmd('profile',brand='场馆',brief='打球',profileRev=1,files=[],recommendColors=True,calls=1)
            w.drain(self.p.name)
        entries=self.read()['reportColors']['options']
        self.cmd('chooseColors',choice=entries[1]['id'])
        with patch.object(rc,'ask',return_value=dict(colorways=RAW[::-1])):
            self.cmd('recommendColors',calls=1)
            w.drain(self.p.name)
        self.assertEqual(rc.current(self.read())['name'],'街区')
        self.assertEqual(self.read()['profileRev'],2)
        self.cmd('chooseColors',choice='auto')
        self.assertEqual(rc.current(self.read())['name'],'球馆')
        with self.assertRaises(ValueError):self.cmd('chooseColors',choice='missing')
        self.cmd('chooseColors',choice='custom',colors=RAW[0]['colors'],papers=RAW[2]['papers'])
        self.assertEqual(rc.current(self.read())['papers'],RAW[2]['papers'])
        self.assertNotIn('reportColors',w.view(self.create(),'')['workspace'])

    def test_changed_business_retires_old_suggestions(self):
        s={}
        rc.install(s,rc.proposals(dict(colorways=RAW)),'mock')
        rc.choose(s,dict(choice=rc.current(s)['id']))
        rc.changed(s)
        self.assertEqual(rc.current(s)['name'],'球台')
        rc.choose(s,dict(choice='auto'))
        self.assertIsNone(rc.current(s))

    def test_invalid_or_duplicate(self):
        for color in ['BAD','111111;color:red',None, '１２３４５６']:
            self.assertFalse(rc.scheme(dict(RAW[0],papers=[color,'FFFFFF'])))
        self.assertEqual(rc.proposals(dict(colorways=RAW[:1]*3)),[])
        self.assertFalse(rc.proposals(dict(colorways='oops')))

    def test_named_backgrounds_keep_model_order_and_reasons(self):
        opts=[]
        for i,(first,second) in enumerate([('081D29','FEF8DF'),('263344','242323'),('DBEDDF','DBEDDF')]):
            opts.append(dict(RAW[i],covers=dict(strategy=dict(background=second,why='经营现场'),
                                              insight=dict(background=first,why='客户体验'))))
        choices=rc.proposals(dict(colorways=opts))
        self.assertEqual(len(choices),3)
        self.assertEqual(choices[0]['paperReasons'],['客户体验','经营现场'])
        s={}
        rc.install(s,choices,'model')
        self.assertEqual(rc.current(s)['papers'],['081D29','FEF8DF'])
        for row,option in zip(opts,choices):
            rc.choose(s,dict(choice=option['id']))
            for book in ('insight','strategy'):
                plan=book=='strategy'
                for industry in ('天然水源地','洗护','商业空间'):
                    bound=rc.bind(s,dict(palette=RAW[0]['colors'],paper='dark' if plan else 'light'),plan)
                    art=book_graphics.composition(bound,plan,industry)
                    expected=row['covers'][book]['background']
                    self.assertEqual(art['coverColors']['paper'],expected)
                    self.assertEqual(art['coverBackground'],expected)

    def test_legacy_design_has_no_volume_bias(self):
        for state in [dict(paper='dark'),dict(paper='light'),dict(coverBackground='406896'),{}]:
            art=dict(state,palette=RAW[1]['colors'])
            for scene in ('洗护','天然水源地'):
                insight,strategy=[book_graphics.composition(art,k,scene) for k in (False,True)]
                self.assertEqual(insight['coverColors'],strategy['coverColors'])
                self.assertEqual(insight['candidates'],strategy['candidates'])
                if 'coverBackground' in state:self.assertEqual(strategy['coverColors']['paper'],'406896')

    def test_both_volume_backgrounds_survive_style_selection(self):
        s={}
        rc.install(s,rc.proposals(dict(colorways=RAW)),'mock')
        for i,proposal in enumerate(s['reportColors']['options']):
            rc.choose(s,dict(choice=proposal['id']))
            for plan in (False,True):
                a=rc.bind(s,dict(palette=['000000']*4),plan)
                art=book_graphics.composition(a,plan,'天然水源地')
                self.assertEqual(art['palette'],a['palette'])
                cover=art['coverColors']
                self.assertEqual(cover['paper'],RAW[i]['papers'][int(plan)])
                for key in ('ink','accent'):
                    self.assertGreaterEqual(preflight.contrast(cover[key],cover['paper']),4.5)
                for color in art['palette']:
                    self.assertGreaterEqual(preflight.contrast(color,'FFFFFF'),4.5)
