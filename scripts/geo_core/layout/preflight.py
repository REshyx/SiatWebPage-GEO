"""Output quality checks on the actual report, independent of the copywriting model."""
from . import folio
from ..study import checked

def contrast(a,b):
    def lum(c):
        def channel(v):
            x=v/255
            return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
        return .05+sum(channel(x)*m for x,m in zip(bytes.fromhex(c),(.2126,.7152,.0722)))
    x,y=lum(a),lum(b)
    return max(x,y)/min(x,y)

def voted_score(base,critic,position,sibling):
    # House style can break close calls, never compensate a failed readability grade.
    weakest=min(critic[k] for k in ('contrast','clarity','balance','identity'))
    passed=weakest>=7 and critic['mean']>=8
    return 2*critic['mean']+.3*(1-position)+.025*base-.15*int(sibling)-3*int(not passed)-max(0,7-weakest)

def select_style(art,projection):
    # Retain the layout identifiers used by historical ballots. They select geometry only.
    if not art.get('palette'):return dict(art,projection=projection)
    return dict(art,projection=projection,edition='mineral' if projection=='flow' else 'linen',
                candidates=dict(mineral=9 if projection=='flow' else 8,linen=9 if projection=='orbit' else 8,nocturne=7))

def cover_candidates(b,d,art):
    """Draw independent cover proofs with identical observations. Penalize collisions and cropped labels."""
    from ..design import book_graphics as vg, atelier
    if not art.get('candidates'):
        return vg.cover(b,d,art)
    proofs=[]
    intact={}
    for name,score in art['candidates'].items():
        layout=art['projection']
        if layout=='space' or art.get('plates') or art.get('reportStyle')=='whitepaper':
            proof=dict(art,edition=name)
        else:
            if name!=art['edition'] and not hasattr(b,'proof_capture'):
                layout='orbit' if layout=='flow' else 'flow'
            proof=dict(art,projection=layout,edition=name)
        gallery=type(b)(b.brand,b.title,b.subtitle,b.date,b.edition,b.series)
        if art.get('plates') or art.get('reportStyle')=='whitepaper':
            proof['adjustment']=getattr(b,'critic',{}).get('adjustments',{}).get(name,'keep')
            from ..design import whitepaper
            if d.get('readingMode'):
                from ..design import data_cover
                data_cover.draw(gallery,d,proof)
            else:
                whitepaper.cover(gallery,d,proof)
        else:vg.cover(gallery,d,proof)
        ops=gallery.pages[0][1]
        cuts=sum(x[0]=='text' and x[3].endswith('…') for x in ops)
        cropped=sum(x[0]=='text' and (x[1]<3 or x[1]+folio.measure(x[3],x[4],x[6])>folio.W-3) for x in ops)
        # Count actual silhouette spans at points along the data drawing.
        shapes=[v[1] for v in ops if v[0]=='poly' and len(v[1])>375]
        ys=[y for shape in shapes for x,y in shape]
        span=(max(ys)-min(ys)) if ys else 0
        penalty=20*cropped+cuts*2
        if not cropped:intact[name]=(proof,gallery)
        if not art.get('plates') and art.get('reportStyle')!='whitepaper':penalty+=max(0,200-span)*.006+max(0,span-440)*.02
        if getattr(b,'proof_capture',None) is not None:
            from ..design.visual_review import candidate
            candidate(b.proof_capture,name,gallery)
        critic=getattr(b,'critic',{}).get('scores',{}).get(name)
        if art.get('plates') and not critic and getattr(b,'preferredPlate',None)==name:
            score+=2
        if critic:
            order=b.critic.get('order',[])
            position=order.index(name) if name in order else 1
            score=voted_score(score,critic,position,name==getattr(b,'otherEdition',None))
        elif name==getattr(b,'otherEdition',None):penalty+=.15
        proofs.append((score-penalty,proof,gallery))
    # Among intact proofs, prefer a legible portrayal of the actual offering.
    scores=getattr(b,'critic',{}).get('scores',{})
    def priority(entry):
        score,candidate,_=entry
        grade=scores.get(candidate['edition'],{})
        fit=grade.get('subjectFit')
        ready=fit=='core' and min(grade.get(k,0) for k in ('identity','clarity','contrast','balance'))>=7 and score>0
        return (ready,fit!='incidental' and score>0,score)
    allowed=[entry for entry in proofs if entry[1]['edition'] in intact] if art.get('studyArt') else proofs
    _,win,gallery=max(allowed or proofs,key=priority)
    if art.get('programVersion')==atelier.VERSION:
        # The critic's own order takes precedence over proxy scores. Retain
        # low marks and warnings in the audit, even for the best of three.
        ranked=getattr(b,'critic',{}).get('order') or []
        for key in ranked:
            if key in intact:
                win,gallery=intact[key]
                break
    art.update(edition=win['edition'],projection=win['projection'],paper=win['paper'],
               proofs=[dict(style=a['edition'],projection=a['projection'],score=round(n,2)) for n,a,g in proofs])
    if art.get('plates'):
        art.update(motif=win['plates'][win['edition']]['subject'],adjustment=win.get('adjustment','keep'))
    if hasattr(gallery,'cover_mode'):art['coverMode']=gallery.cover_mode
    if art.get('studyArt'):art['projection']=gallery.cover_mode
    b.pages=gallery.pages
    b.operations=gallery.operations
    b.y=gallery.y
    b.map_links=gallery.map_links

def inner_gap(ops):
    """Measure continuous blank bands between body items, including actual figure marks."""
    ranges=[]
    for op in ops:
        if op[0]=='text' and op[3].strip():
            y,end=op[2],op[2]+op[4]
        elif op[0]=='poly' and op[1]:
            ys=[p[1] for p in op[1]]
            y,end=min(ys),max(ys)
        elif op[0]=='box' and op[4]<280 and not (op[3]>420 and op[4]>40):
            y,end=op[2],op[2]+op[4]
        else:continue
        if 56<=y<=780:ranges.append((y,end))
    if not ranges:return 0
    ranges.sort()
    bottom=ranges[0][1]
    widest=0
    for top,end in ranges[1:]:
        widest=max(widest,top-bottom)
        bottom=max(bottom,end)
    return round(widest,1)


def audit_pages(book,pdf):
    """Open the completed PDF, render every page and measure ink, margins and label geometry."""
    from . import folio as f
    try:
        import pypdfium2 as engine
    except ImportError:
        engine=None
    checked(pdf.startswith(b'%PDF') and pdf.rstrip().endswith(b'%%EOF'),'PDF 文件未完整生成')
    doc=engine.PdfDocument(pdf) if engine else None
    sparse=[]
    gaps={}
    issues=[]
    densities=[]
    try:
        if doc is not None:checked(len(doc)==len(book.pages),'PDF 页数与排版不符')
        for n,(title,ops) in enumerate(book.pages,1):
            labels=[]
            for i,op in enumerate(ops):
                if op[0]=='link':checked(1<=op[-1]<=len(book.pages),'报告跳转页码错误')
                if op[0]!='text':continue
                _,x,y,t,size,color,bold=op
                if not t.strip():continue
                right=x+f.measure(t,size,bold)
                if x<-.5 or right>f.W+.5 or y<0 or y+size>f.H:issues.append((n,i,'edge',0))
                for left,top,r,sz,idx in labels:
                    overlap=min(right,r)-max(left,x)
                    vertical=min(y+size,top+sz)-max(top,y)
                    if vertical>min(sz,size)*.52 and overlap>2.4:
                        issues.append((n,i,'clash',idx))
                labels.append((x,y,right,size,i))
            checked(labels,'报告出现空白页')
            if n>2:gaps[str(n)]=inner_gap(ops)
            if n>2 and max((top for x,top,r,sz,i in labels if 60<top<780),default=0)<315:sparse.append(n)
            if doc is not None:
                page=doc[n-1]
                try:
                    bitmap=page.render(scale=.48,grayscale=True)
                    try:
                        pixels=bytes(bitmap.buffer)
                        dark=sum(pixels.count(i) for i in range(0,185))
                        density=round(dark/len(pixels),4)
                        checked(density>.0004,'成品渲染出现空白页')
                        densities.append(density)
                    finally:bitmap.close()
                finally:page.close()
    finally:
        if doc is not None:doc.close()
    return dict(renderer='PDFium' if engine else 'vector',pages=len(book.pages),rendered=len(densities),
                sparse=sparse,innerGapPt=gaps,ink=densities,issues=issues)

def repair(book,issues):
    for n,i,kind,j in issues:
        ops=book.pages[n-1][1]
        _,x,y,t,size,color,bold=ops[i]
        if kind=='edge':
            size=min(size,(folio.W-8)/max(1,folio.measure(t,1,bold)))
            x=max(3,min(x,folio.W-3-folio.measure(t,size,bold)))
            y=max(1,min(y,folio.H-size-1))
            ops[i]=('text',x,y,t,size,color,bold)
        else:
            left,right=sorted((j,i),key=lambda k:ops[k][1])
            _,xx,yy,tt,zz,cc,bb=ops[left]
            available=ops[right][1]-xx-3
            if available>=folio.measure(tt,8.4,bb):
                ops[left]=('text',xx,yy,tt,min(zz,available/folio.measure(tt,1,bb)),cc,bb)
            elif abs(yy-y)>3:
                lower=max([i,j],key=lambda k:ops[k][2])
                op=list(ops[lower]);op[2]+=4;ops[lower]=tuple(op)

def publish(b,pdf,html):
    with folio.LOCK:
        first=audit_pages(b,pdf)
        report=first
        for _ in range(2):
            if not report['issues']:break
            repair(b,report['issues'])
            html,pdf=folio.draw(b)
            report=audit_pages(b,pdf)
        report['repairs']=len(first['issues'])-len(report['issues'])
        checked(not report['issues'],'排版出现冲突，需重新排版 '+str(report['issues'][:2]))
        return html,pdf,report
