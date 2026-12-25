"""Offline evaluation driver. Supply the frozen cases separately, never store customer prompts in source."""
from time import perf_counter
import json
from . import vl_search as vl
from ..study import digest,checked
from ..reports.publication import codes


def benchmark(g,w,s,tests,output):
    # Persist only timings, anonymized rankings and the test definitions. No raw answers.
    bycode={v:s['answers'][k] for k,v in codes(s).items()}
    docs=vl.documents(s)
    first={k:t for k,t in docs.items() if bycode[k]['kind']=='collect'}
    checked(len(first)==120 and len(docs)==144 and len(set(a['qid'] for a in bycode.values() if a['kind']=='collect'))==40,
            '需要标准研究委托')
    run_hash=digest([docs,tests,vl.EMBED,vl.RANK,vl.DIM,vl.TOP,vl.INSTRUCTION])
    result=json.loads(output.read_text('utf8')) if output.exists() else dict(version=run_hash,index=[],tests=[])
    checked(run_hash==result['version'],'基线或试题有变，不能混用')
    def checkpoint():
        tmp=output.with_suffix('.tmp')
        tmp.write_text(json.dumps(result,ensure_ascii=False),'utf8')
        tmp.replace(output)
    def ms(t):
        return round(1000*(perf_counter()-t),3)
    with w.db() as c:
        cached=vl.cache(c,s['id'],docs)
    for group in vl.batches(docs,cached):
        subset=[docs[k] for k in group]
        audit=dict(count=len(group))
        vectors=vl.embed(g,subset,audit)
        with w.db(True) as c:
            vl.save(c,s['id'],subset,vectors)
        result['index'].append(audit)
        checkpoint()
    start=perf_counter()
    with w.db() as c:
        collection=vl.Corpus(first,vl.cache(c,s['id'],first))
    result.setdefault('warm',ms(start))
    checkpoint()
    for query,qids in tests[len(result['tests']):]:
        gold={k for k in first if bycode[k]['qid'] in ['S%02d'%q for q in qids]}
        checked(len(gold)==len(qids)*3,'原题分布异常')
        row=dict(query=query,targets=qids,gold=sorted(gold),embed={},rank={},ms={})
        start=perf_counter()
        lexical=collection.lexical(query)
        row['ms']['lexical']=ms(start)
        start=perf_counter()
        vector=vl.embed(g,[query],row['embed'],True)[0]
        dense=collection.dense(vector)
        row['ms']['dense']=ms(start)
        start=perf_counter()
        fused=vl.fuse(lexical,dense)
        row['ms']['fused']=round(row['ms']['lexical']+row['ms']['dense']+ms(start),3)
        start=perf_counter()
        rank=vl.rerank(g,query,first,fused,row['rank'])
        row['ms']['rerank']=round(row['ms']['fused']+ms(start),3)
        row.update(lexical=lexical[:20],dense=dense[:20],fused=fused[:20],rerank=rank)
        result['tests'].append(row)
        checkpoint()
    return len(result['tests'])
