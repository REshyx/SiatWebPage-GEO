"""End-to-end reading-column proof with invented, deliberately uneven samples."""
import unittest
from ..layout import folio as f, reading, studio_layout, preflight


def sample():
    names=['甲','乙','丙']
    groups=[]
    for j in range(6):
        group=[]
        for i,m in enumerate(names):
            if j==1 and i==2:continue
            hit=j>1 or (i==1 and j==0)
            pos=7+i*11 if hit else -1
            group.append(dict(qid=j,q='哪家有可核对的收费单？',topic='条件%d'%j,
                name=m,code='E%02d'%(j*3+i),hit=hit,named=j>1,choice=j==1,
                role='待核' if i==0 else ('提及' if hit else '未提及'),
                length=100+20*i,position=pos,bound=i==0,links=3+i,repeat=False,
                hosts={'shared.example','origin%d.example'%i}))
        groups.append(group)
    first=sum(groups,[])
    pairs=[(x,dict(x,role='候选',repeat=True)) for x in first[:4]]
    return dict(groups=groups,first=first,pairs=pairs,records={x['code']:x for x in first},
        platforms=names,readingMode=True,plan=False,primary='264C4A',secondary='8D3916',
        ink='172938',third='646114',fourth='725436',muted='5D645D',line='D9E1DA',pale='EDEEEB')


def article(key):
    return dict(key=key,refs=['E06','E07','E08'],title='只有明细表能说明收费条件吗？',
        body='只比较相同条件下的报价。'+'还要检查原始收费单与网页是否一致。'*9,
        contrast='对照时需先核实服务对象。'+'单份记录无法证明各家的承诺相同。'*8,
        next='请按同一口径验证。'+'向顾客核对原始票据列出的服务内容和收费条件。'*7)


def text(ops):
    return ''.join(x[3] for x in ops if x[0]=='text')


@unittest.skipUnless(f.available(),'requires server typography')
class ReadingProof(unittest.TestCase):
    def render(self,rows,chart=True):
        def compose():
            b=studio_layout.Issue('样稿','试印','说明','2026')
            b.d=sample()
            b.d['interpretations']={'roles':{'finding':'另一个问题的结论。'}}
            b.d['bycode']={'E06':dict(answer='这里是一般性的项目介绍。请检查原始收费单与网页是否一致，核实签章。'),
                           'E09':dict(answer='别的问题即使提到原始收费单也不能混入本题。')}
            b.page('')
            b.label(f.L,72,'试印',22)
            b.page('阅读目录')
            for n,row in enumerate(rows):
                reading.chapter(b,row,'研究',n,chart)
            self.book=b
            return b
        _,pdf=f.publish(compose)
        self.assertEqual([],preflight.audit_pages(self.book,pdf)['issues'])
        return [text(ops) for _,ops in self.book.pages[2:]]

    def test_all_axes(self):
        rows=[article(key) for key in ('behavior','recall','roles','evidence','strategy','special')]
        pages=self.render(rows)
        self.assertEqual(len(pages),len(rows))
        self.assertEqual(self.book.fig,len(rows))
        for row,t in zip(rows,pages):
            for key in ('title','body','contrast','next'):self.assertIn(row[key],t)
            for code in row['refs']:self.assertIn(code,t)
        self.assertIn('未点名的 5 份中有 1 份',pages[1])
        self.assertIn('开放选择题的 2 份，则为 0 份',pages[1])
        self.assertIn('相差 22 个字符',pages[2])
        self.assertNotIn('另一个问题',pages[2])
        self.assertIn('17 份返回 shared.example',pages[3])
        self.assertIn('4 组角色改变',pages[5])

    def test_quote_is_contiguous_and_on_topic(self):
        row=dict(article('behavior'),refs=['E06','E09'])
        page,=self.render([row],False)
        self.assertIn('请检查原始收费单与网页是否一致，核实签章。',page)
        self.assertNotIn('别的问题',page)
        self.assertNotIn('一般性的项目介绍',page)
        self.assertIn('E09',page)

    def test_overflow_preserves_argument_and_sources(self):
        row=article('evidence')
        row['body']*=6
        row['next']*=5
        pages=self.render([row],True)
        self.assertGreater(len(pages),1)
        self.assertIn(row['next'][-40:],pages[-1])
        self.assertIn('原答',pages[-1])
        self.assertIn('E08',pages[-1])
        self.assertEqual(row['body'].count('网页是否一致'),''.join(pages).count('网页是否一致'))
