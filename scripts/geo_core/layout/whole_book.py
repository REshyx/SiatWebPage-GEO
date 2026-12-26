"""Expose live matter and measured vector figures to the same page designer as chapters."""
from collections import Counter
from ..study import digest
from . import folio as f,free_page as fp


class Capture(dict):
    """Side channel used for one proof only. Never serialised or shared across projects."""
    def __init__(self):
        super().__init__()
        self.folios={}
        self.sequence=[]


def contents(rows,title='目录',note=''):
    copy=dict(title=title)
    if note:copy['note']=note
    return dict(task='目录',copy=copy,rows=[],items=[
        dict(part=tag,title=name,page='%02d'%page) for tag,name,page in rows],
        targets={'@'+str(i):page for i,(_,_,page) in enumerate(rows)},required=['title','page'])


def register(b,title,line,extra):
    if not getattr(b,'full_design',False):return
    sheet=b.back_matter.setdefault(id(b.operations),[])
    sheet.append(dict(question=title,records='  '.join(t for t in (line,extra) if t)))


def extent(op):
    if op[0]=='text':
        _,x,y,t,size,_,bold=op
        return x,y,x+f.measure(t,size,bold),y+size
    if op[0]=='box':
        _,x,y,w,h,_=op
        return x,y,x+w,y+h
    if op[0]=='poly':
        xs,ys=zip(*op[1])
        return min(xs),min(ys),max(xs),max(ys)
    return tuple(op[1:5])


def special(tag,ops):
    """Reflow paragraphs. Keep each source graphic and its hit regions as one measured object."""
    copy={};figures={};assets={}
    body=[(extent(op),op) for op in ops]
    # Partition at physical gaps. A run of nearby chart labels belongs to the same data figure.
    bands=[]
    for box,op in sorted(body,key=lambda pair:pair[0][1]):
        if not bands or box[1]>bands[-1][1]+1.2:
            bands.append([box[1],box[3],[]])
        band=bands[-1]
        band[1]=max(band[1],box[3]);band[2].append((box,op))
    parts=[]
    for top,bottom,entries in bands:
        text=len(entries)==1 and entries[0][1][0]=='text'
        if parts:
            old=parts[-1]
            if text and old[3]:
                prev=old[2][-1][1];now=entries[0][1]
                if (prev[4:]==now[4:] and abs(prev[1]-now[1])<1 and
                        top-old[1]<=prev[4] and not prev[3].endswith(('。','！','？'))):
                    old[1]=bottom;old[2].extend(entries);continue
            if not text and not old[3] and top-old[1]<30:
                old[1]=bottom;old[2].extend(entries);continue
        parts.append([top,bottom,list(entries),text])
    for i,(top,bottom,entries,text) in enumerate(parts):
        if text:
            copy['t%d'%i]=''.join(op[3] for _,op in entries)
        else:
            x=min(box[0] for box,_ in entries);r=max(box[2] for box,_ in entries)
            key='g%d'%i
            labels=[op[3] for _,op in entries if op[0]=='text']
            from math import ceil
            scale=max([.75]+[min(8.5,op[4]-.01)/op[4] for _,op in entries if op[0]=='text' and op[4]>0])
            figures[key]=dict(minW=ceil((r-x)*scale*100)/100,w=round(r-x,2),h=round(bottom-top,2),labels=labels[:10])
            ids={id(op) for _,op in entries}
            assets[key]=(x,top,r-x,bottom-top,[op for op in ops if id(op) in ids])
    return dict(task=tag,copy=copy,rows=[],figures=figures,_assets=assets)


def finish(b):
    """Run after pagination so that physical numbers, headers and outbound links stay accurate."""
    extra=sum(tag=='阅读目录' for tag,_ in b.pages)-1
    count=max(1,extra+1)
    per=(len(b.contents)+count-1)//count
    serial=Counter()
    capture=getattr(b,'proof_capture',None)
    for num,(tag,ops) in enumerate(b.pages[1:],2):
        if id(ops) in b.article_ops:
            key=b.article_ops[id(ops)]
            if key and hasattr(capture,'sequence'):capture.sequence.append(key)
            continue
        # f.Book.finish appends the same seven running header, footer and return operations.
        body=ops[:-7]
        if tag=='阅读目录':
            base=(num-2)*per
            sheet=contents([(t,x,p+extra) for t,x,p in b.contents[base:base+per]],'目录' if num==2 else '目录 · 续')
            group='toc'
        elif id(ops) in b.back_matter:
            group='appendix'
            sheet=dict(task=tag,copy=dict(title='原问与平台记录',note=b.appendix_note),
                       rows=[],items=b.back_matter[id(ops)],required=['question','records'])
        else:
            group='special_'+digest(tag)[:10]
            sheet=special(tag,body)
        serial[group]+=1
        key='@%s_%d'%(group,serial[group])
        if hasattr(capture,'folios'):
            capture.folios[key]=sheet
            capture.sequence.append(key)
        if not b.folio_plans:continue
        plan=b.d.get('pagePlans',{}).get(key)
        draw,errors=fp.trial(plan,sheet,b.d) if plan else (None,['本页未提供完整方案'])
        b.d['pageProofs'][key]=dict(errors=errors,designed=bool(draw),page=num)
        if draw:ops[:-7]=draw


def extend(book,capture):
    if not capture.folios:return book
    book['sheets'].update(capture.folios)
    book['order']=list(dict.fromkeys(k for k in capture.sequence+list(book['sheets']) if k in book['sheets']))
    return book


def public(book):
    return dict(book,sheets={k:{field:value for field,value in sheet.items() if not field.startswith('_')}
                             for k,sheet in book['sheets'].items()})
