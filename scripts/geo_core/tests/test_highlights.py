import unittest
from ..design import highlights as h


class ReportFigures(unittest.TestCase):
    def test_paired_domain_counts(self):
        data={'S01A':dict(trace=True,search='native',hosts={'one':5,'two':2}),
              'S01AR':dict(trace=True,search='native',hosts={'two':1,'three':4,'four':1})}
        self.assertEqual(h.changes(data,'S01A'),(1,1,2))
        data['S01AR']['search']='unconfirmed'
        self.assertIsNone(h.changes(data,'S01A'))
        data['S01A'].update(trace=False,search='unconfirmed')
        self.assertIsNone(h.changes(data,'S01A'))

    def test_topic_limits_and_evidence(self):
        data={}
        s={'answers':{}}
        articles={}
        for n in range(8):
            t='主题%d'%n
            words=['地址','库存','无资料']
            articles[t]=dict(title='库存和地址',body='没有无资料',detail='',end='',lead='',visualTerms=words)
            for i in range(6):
                code='S%02d%s'%(n*2+i//3+1,'ABC'[i%3])
                data[code]=dict(id=code,topic=t,repeat=False,code=code)
                s['answers'][code]=dict(answer='库存库存库存' if i<2 else '地址')
        data['S01AR']=dict(id='r',topic='主题0',repeat=True,code='S01AR')
        s['answers']['r']=dict(answer='库存')
        _,g=h.options(s,data,'主题0',articles['主题0'],False)
        self.assertEqual(g['hits'][1],{'S01A','S01B'})
        self.assertEqual(len(g['terms']),2)
        self.assertFalse(h.select(s,data,list(articles),articles,False,lambda *_:False))
        picked=h.select(s,data,list(articles),articles,False,lambda t,g:t!='主题0')
        self.assertEqual(len(picked),1)
        self.assertNotIn('主题0',picked)
        articles['主题0']['visualTerms']=[]
        self.assertEqual(h.options(s,data,'主题0',articles['主题0'],False),(0,None))
