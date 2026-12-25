"""Bounded regular expressions and literal proximity. Positions always refer to original text."""
import heapq
import json
import re
import subprocess
import sys
from pathlib import Path


def regex_matches(pattern,items):
    if not isinstance(pattern,str) or len(pattern)>160 or not pattern.strip():
        raise ValueError('正则长度应为 1 至 160 个字符')
    if sum(len(v) for v in items.values())>3000000:
        raise ValueError('正则扫描过大，请缩小筛选范围')
    try:
        result=subprocess.run([sys.executable,'-I','-S',str(Path(__file__).resolve())],
            input=json.dumps([pattern,items],ensure_ascii=False).encode(),capture_output=True,timeout=1)
    except subprocess.TimeoutExpired:
        raise ValueError('正则超时，请简化表达式') from None
    if result.returncode:
        raise ValueError('正则无效或复杂度超限')
    return json.loads(result.stdout)


def near(text,terms,distance):
    # The maximum distance is measured between match starts, inclusive.
    heap=[]
    for i,w in enumerate(terms):
        pos=text.find(w)
        if pos<0:
            return None
        heap.append((pos,i))
    last=max(heap)[0]
    heapq.heapify(heap)
    while heap:
        first,i=heapq.heappop(heap)
        if last-first<=distance:
            return first
        next_pos=text.find(terms[i],first+1)
        if next_pos<0:
            return None
        last=max(last,next_pos)
        heapq.heappush(heap,(next_pos,i))


def terms(values):
    if not isinstance(values,list) or len(values)>8 or not all(isinstance(x,str) and 0<len(x.strip())<=80 and '\0' not in x for x in values):
        raise ValueError('请提供至多八个非空排除词')
    return [x.casefold().strip() for x in values]


if __name__=='__main__':
    if sys.platform=='linux':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(160<<20,160<<20))
    pattern,items=json.loads(sys.stdin.buffer.read())
    exp=re.compile(pattern,re.I)
    out={}
    for code,text in items.items():
        for m in exp.finditer(text):
            if m.end()>m.start():
                if code not in out:
                    out[code]=[m.start(),0]
                out[code][1]+=1
    print(json.dumps(out))
