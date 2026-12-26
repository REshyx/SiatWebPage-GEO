"""Reader-oriented A4 reports. Flow text and figures separately from the editing form."""
import io
import math
import re
import os
import threading
from pathlib import Path
from ..paths import RUN
from html import escape
from collections import Counter

INK='273631'
FOREST='376858'
CLAY='A35D45'
OCHRE='B89250'
PLUM='806376'
COLORS=['50816F','BB7659','CEAB65','83718B','80956B','6D8790','B98787']
TEXT='333734'
GRAY='626862'
LINE='D8D8CE'
PALE='F5F4ED'
W=595.28
H=841.89
L=57
R=W-L
SPAN=R-L
LOCK=threading.RLock()


def face(text,bold):
    if text.isascii():
        return 'Helvetica-Bold' if bold else 'Helvetica'
    return 'BookSC'


_FALLBACK=Path('/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf')

def runs(text,bold):
    # Use exactly the same advances when wrapping and drawing. Keep the original
    # Unicode in the PDF text layer, including full-width measurement units.
    name=face(text,bold)
    if name!='BookSC' or not re.search('[㎡㎥㎝㎞㎜㎏㎖㏄㏊]',text):
        yield name,text
        return
    from reportlab.pdfbase import pdfmetrics
    for part in re.split('([㎡㎥㎝㎞㎜㎏㎖㏄㏊])',text):
        if not part:continue
        if len(part)==1 and not pdfmetrics.getFont(name).face.charToGlyph.get(ord(part)):
            if 'GeoSymbols' in pdfmetrics.getRegisteredFontNames() and pdfmetrics.getFont('GeoSymbols').face.charToGlyph.get(ord(part)):
                yield 'GeoSymbols',part
            else:
                yield name,dict(zip('㎡㎥㎝㎞㎜㎏㎖㏄㏊',('平方米','立方米','厘米','千米','毫米','千克','毫升','毫升','公顷')))[part]
        else:yield name,part

def measure(text,size,bold=False):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    return sum(stringWidth(t,font,size) for font,t in runs(text,bold))


def lines(text,width,size,bold=False):
    text=re.sub(r'\s+',' ',str(text)).strip()
    out=[]
    line=''
    for word in re.findall(r'〔S\d{2}[ABC]R?〕|[a-zA-Z0-9]+(?:[./%-][a-zA-Z0-9]+)*[%％]?|.',text):
        for item in ([word] if measure(word,size,bold)<=width else list(word)):
            if line and measure(line+item,size,bold)>width:
                suffix=''
                while line and line[-1] in '“（[《「【〔':
                    suffix=line[-1]+suffix
                    line=line[:-1]
                if line and item in '。，；！？、”）》」】〕％%…：,.)]':
                    tail=re.search(r'〔S\d{2}[ABC]R?〕$',line)
                    cut=tail.start() if tail else len(line)-1
                    suffix=line[cut:]+suffix
                    line=line[:cut]
                if line.strip():
                    out.append(line.strip())
                line=suffix+item.lstrip()
            else:
                line+=item
    if line.strip():
        out.append(line.strip())
    return out


def shorten(text,width,size,bold=False):
    text=str(text).replace('\n',' ')
    if measure(text,size,bold)<=width:
        return text
    return lines(text,width-size,size,bold)[0]+'…'


class Book:
    def __init__(self,brand,title,subtitle,date,edition='研究报告',series='用户搜索研究'):
        self.brand,self.title,self.subtitle,self.date=brand,title,subtitle,date
        self.edition,self.series=edition,series
        self.pages=[]
        self.contents=[]
        self.fig=0
        self.section=''
        self.accent=FOREST
        self.y=0
        self.operations=[]

    def label(self,x,y,t,size=11,color=TEXT,bold=False,align='left'):
        t=str(t)
        shift=0 if align=='left' else measure(t,size,bold)*(1 if align=='right' else .5)
        self.operations.append(('text',x-shift,y,t,size,color,bold))

    def rect(self,x,y,w,h,c):
        if w>0 and h>0:
            self.operations.append(('box',x,y,w,h,c))

    def polygon(self,points,c):
        self.operations.append(('poly',points,c))

    def arc(self,x,y,r,thick,start,end,c):
        n=max(3,int(abs(end-start)*r/2))
        aa=[start+(end-start)*i/n for i in range(n+1)]
        self.polygon([(x+rr*math.cos(a),y+rr*math.sin(a)) for rr,angles in [(r,aa),(r-thick,aa[::-1])] for a in angles],c)

    def page(self,key):
        self.operations=[]
        self.pages.append((key,self.operations))
        self.y=73

    def cover(self,deck,design=None):
        if design:
            from ..design import cover
            cover.draw(self,design,self.brand,self.date,self.title)
            return
        self.page('')
        self.rect(L,58,SPAN,1.4,INK)
        self.label(L,73,self.series,10,FOREST,True)
        self.label(R,73,self.date,10,GRAY,False,'right')
        self.label(L,152,shorten(self.brand,SPAN,21,True),21,CLAY,True)
        self.label(L,197,shorten(self.title,SPAN,35,True),35,INK,True)
        for i,v in enumerate(lines(self.subtitle,SPAN,15)[:2]):
            self.label(L,256+24*i,v,15,GRAY)
        # A text-only edition may not have any measured responses to visualize.
        self.rect(L,378,52,2,CLAY)
        self.y=408
        self.para(deck,14,25,INK)
        self.rect(L,757,SPAN,.8,LINE)
        self.label(L,772,shorten(self.edition,SPAN,10,True),10,INK,True)
        self.page('阅读目录')

    def section_start(self,tag,title,subtitle=''):
        self.section=tag
        self.accent=(FOREST,CLAY,PLUM,'786129')[len(self.contents)%4]
        self.page(tag)
        self.contents.append((tag,title,len(self.pages)))
        self.label(L,self.y,tag,10,self.accent,True)
        self.y+=24
        for t in lines(title,SPAN,20,True):
            self.label(L,self.y,t,20,INK,True)
            self.y+=30
        self.rect(L,self.y+3,40,2,self.accent)
        self.y+=23
        if subtitle:
            self.lead(subtitle)

    def need(self,h):
        if self.y+h>774 and self.y>80:
            self.page(self.section+' · 续')

    def para(self,t,size=11.6,leading=21.2,color=TEXT,bold=False,after=12):
        if not t:
            return
        buf=lines(t,SPAN,size,bold)
        while buf:
            take=int((774-self.y)/leading)
            if take<len(buf) and take<3:
                self.page(self.section+' · 续')
                continue
            if take==len(buf)-1 and take>=3:
                take-=1
            for row in buf[:take]:
                self.label(L,self.y,row,size,color,bold)
                self.y+=leading
            buf=buf[take:]
        self.y+=after

    def lead(self,t):
        self.para(t,13.2,23.6,INK,True,16)

    def sub(self,t):
        self.need(85)
        self.y+=4
        self.para(t,13.2,21,self.accent,True,6)

    def note(self,t):
        self.para(t,9.2,15,GRAY,False,10)

    def quote(self,t):
        buf=lines(t,SPAN-22,11.3)
        if len(buf)>30:
            return self.para(t,11.3,20,INK)
        self.need(21*len(buf)+13)
        self.rect(L,self.y,2,20*len(buf),self.accent)
        for row in buf:
            self.label(L+14,self.y,row,11.3,INK)
            self.y+=20
        self.y+=13

    def figure(self,title,caption,h):
        self.fig+=1
        self.need(h+60+14*len(lines(caption,SPAN,9.2)))
        self.y+=3
        self.label(L,self.y,'图 %02d'%self.fig,10,self.accent,True)
        self.label(L+47,self.y,shorten(title,SPAN-48,11.2,True),11.2,INK,True)
        self.y+=25
        start=self.y
        self.y+=h+6
        self.rect(L,self.y,SPAN,.65,LINE)
        self.y+=8
        self.note(caption)
        self.y+=6
        return start

    def ring(self,title,pairs,caption,unit='条'):
        pairs=[(str(k),n) for k,n in pairs if n>0]
        if not pairs:
            return
        if len(pairs)>7:
            pairs=pairs[:6]+[('余下类别合计',sum(n for _,n in pairs[6:]))]
        total=sum(n for _,n in pairs)
        h=max(178,26*len(pairs)+12)
        y=self.figure(title,caption,h)
        cx=L+98
        cy=y+h/2
        a=-math.pi/2
        for i,(k,n) in enumerate(pairs):
            b=a+2*math.pi*n/total
            gap=min(.014,(b-a)/6) if len(pairs)>1 else 0
            self.arc(cx,cy,82,23,a+gap,b-gap,COLORS[i])
            a=b
            pos=cy-len(pairs)*13+i*26+5
            self.rect(L+217,pos+3,9,9,COLORS[i])
            self.label(L+235,pos,shorten(k,125,10.6),10.6)
            self.label(R-65,pos,str(n),11,INK,True,'right')
            self.label(R-5,pos,'%.1f%%'%(100*n/total),11,GRAY,False,'right')
        self.label(cx,cy-23,str(total),23,INK,True,'center')
        self.label(cx,cy+10,unit,10,GRAY,False,'center')

    def bars(self,title,rows,caption,*,share=False,hue=FOREST,spacing=25,palette=None):
        rows=list(rows)
        for offset in range(0,len(rows),13):
            chunk=rows[offset:offset+13]
            y=self.figure(title+('（续）' if offset else ''),caption,spacing*len(chunk)+5)
            limit=max([1]+[v[1] for v in rows])
            labelw=min(212,max(95,max(measure(str(v[0]),10.3) for v in chunk)+15))
            barw=SPAN-labelw-93
            for j,(name,num,den) in enumerate(chunk):
                pos=y+j*spacing+4
                self.label(L,pos,shorten(name,labelw-7,10.3),10.3)
                self.rect(L+labelw,pos+3,barw,8,'EDEDE6')
                self.rect(L+labelw,pos+3,barw*(num/den if den and share else num/limit),8,
                          palette[j%len(palette)] if palette else hue)
                val=str(num) if not den else ('%s / %s'%(num,den) if share else '%s    %.1f%%'%(num,num*100/den))
                self.label(R,pos,val,10.4,INK,True,'right')

    def sources(self,data):
        caption='长条表示返回的链接记录数，圆点表示不同域名数。仅展示有记录的首答。检索结果与正文引用分开解释，域名数量不能用来判断来源权威性。'
        if not getattr(self,'reading',False):
            caption=caption.replace('，圆点','，陶红圆点')
        for offset in range(0,len(data),12):
            group=data[offset:offset+12]
            y=self.figure('各份回答返回的链接和域名',caption,30+26*len(group))
            self.label(L,y,'编号与模型',9,GRAY)
            self.label(L+147,y,'链接记录与域名分布',9,GRAY)
            self.label(R,y,'记录 / 域名',9,GRAY,False,'right')
            maximum=max(n for k,n,d in group)
            for i,(k,n,d) in enumerate(group):
                yy=y+23+i*26
                self.label(L,yy,shorten(k,139,9.5),9.5)
                self.rect(L+147,yy+3,250,8,'EDEDE6')
                self.rect(L+147,yy+3,250*n/maximum,8,FOREST)
                if d:
                    self.arc(L+147+250*d/maximum,yy+7,6,6,0,math.tau,'FFFFFF')
                    self.arc(L+147+250*d/maximum,yy+7,4.6,4.6,0,math.tau,CLAY)
                self.label(R,yy,f'{n}  /  {d}',10,INK,True,'right')

    def matrix(self,title,columns,rows,legend):
        if not rows or not columns:
            return
        w=(SPAN-142)/len(columns)
        y=self.figure(title,legend,31+34*len(rows))
        for j,label in enumerate(columns):
            self.label(L+142+w*(j+.5),y+2,shorten(label,w-5,10,True),10,INK,True,'center')
        for i,(name,cells) in enumerate(rows):
            pos=y+25+i*34
            self.label(L,pos+8,shorten(name,139,10.4),10.4)
            for j,(t,level) in enumerate(cells):
                left=L+142+j*w
                color=['F1F0EA','D6E5DB',FOREST,'F3DCC5','E2DCE7'][level]
                self.rect(left+1,pos,w-3,31,color)
                self.label(left+w/2,pos+8,shorten(t,w-8,10,True),10,'FFFFFF' if level==2 else INK,True,'center')

    def table(self,cols,rows,widths,*,size=10,lead=15,pad=7):
        widths=[v*SPAN/sum(widths) for v in widths]
        def header():
            self.rect(L,self.y,SPAN,26,'E8EDE6')
            x=L
            for w,label in zip(widths,cols):
                self.label(x+6,self.y+6,shorten(label,w-11,9.5,True),9.5,INK,True)
                x+=w
            self.y+=26
        for i,row in enumerate(rows):
            cells=[lines(v,w-13,size) for v,w in zip(row,widths)]
            height=max(1,max(map(len,cells)))*lead+pad*2
            if height>660:
                self.para('　'.join(str(v) for v in row))
                continue
            if i==0 or self.y+height>774:
                self.need(height+26)
                header()
            x=L
            if i%2:
                self.rect(x,self.y,SPAN,height,'F7F6F1')
            for j,(w,cell) in enumerate(zip(widths,cells)):
                for u,v in enumerate(cell):
                    self.label(x+6,self.y+pad+u*lead,v,size,FOREST if j==0 else TEXT)
                x+=w
            self.y+=height
            self.rect(L,self.y,SPAN,.5,LINE)
        self.y+=15


    def finish(self):
        # The cover reserves an empty contents page. Never paint over the first chapter.
        if len(self.pages)<2 or self.pages[1][1]:
            raise ValueError('排版缺少独立目录页，请检查封面与第一章的分页')
        # Additional contents pages are inserted before chapter starts are numbered.
        per_page=getattr(self,'contents_limit',18) if getattr(self,'compact_contents',False) else 16
        extra=(max(1,len(self.contents))-1)//per_page
        if getattr(self,'compact_contents',False):
            per_page=(len(self.contents)+extra)//(extra+1)
        pitch=min(38,614/max(1,per_page))
        gap=137 if getattr(self,'compact_contents',False) else 100
        for box,page in getattr(self,'cover_targets',[]):
            self.pages[0][1].append(('link',*box,page+extra))
        for i in range(extra):
            self.pages.insert(2,('阅读目录',[]))
        for i in range(extra+1):
            self.operations=self.pages[1+i][1]
            self.label(L,85,'目录' if not i else '目录 · 续',24,INK,True)
            self.label(R,97,'CONTENTS',10,FOREST,True,'right')
            self.rect(L,129,SPAN,1.2,INK)
            for k,(tag,name,page) in enumerate(self.contents[i*per_page:(i+1)*per_page]):
                y=152+k*pitch
                self.label(L,y,shorten(tag,gap-10,10.3,True),10.3,FOREST,True)
                self.label(L+gap,y,shorten(name,445-gap,11.6),11.6,INK)
                self.label(R,y,'%02d'%(page+extra),11.2,INK,True,'right')
                self.rect(L,y+26,SPAN,.6,LINE)
                self.operations.append(('link',L,y-4,R,y+22,page+extra))
        for i,(tag,ops) in enumerate(self.pages,1):
            if i==1:
                continue
            self.operations=ops
            self.label(L,30,shorten(self.brand+'   /   '+self.series,310,9),9,GRAY)
            self.label(R,30,shorten(tag,153,9),9,FOREST,False,'right')
            self.rect(L,50,SPAN,.6,LINE)
            self.rect(L,790,SPAN,.7,LINE)
            self.label(L,804,shorten(self.edition,245,9),9,GRAY)
            self.label(R,803,'%02d   /   %02d'%(i,len(self.pages)),10,INK,True,'right')
            self.operations.append(('link',L,24,R,51,2))
        if getattr(self,'palette',None) or getattr(self,'theme','auto')!='auto':
            from ..reports.depth import apply
            apply(self)
        return self


def draw(book):
    """The print file and offline HTML share text breaks, vector coordinates and links."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    buf=io.BytesIO()
    pdf=canvas.Canvas(buf,pagesize=(W,H),pageCompression=1)
    pdf.setTitle(book.brand+' · '+book.title)
    pdf.setAuthor('GEO')
    html=['<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(book.brand+' · '+book.title)+'</title>',
          '<style>body{margin:0;background:#e9e8e2}svg{display:block;margin:18px auto;width:min(100%,840px);background:white}text{white-space:pre}a:hover rect{fill:#426855;opacity:.06}@page{size:A4;margin:0}@media print{svg{margin:0;width:210mm;height:296.9mm;break-after:page}svg:last-of-type{break-after:auto}}</style><body>']
    for i,(section,ops) in enumerate(book.pages,1):
        anchor='p'+str(i)
        pdf.bookmarkPage(anchor)
        if '· 续' not in section:
            pdf.addOutlineEntry(section or book.title,anchor,0)
        html.append(f'<svg id="{anchor}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">')
        for op in ops:
            if op[0]=='link':
                _,x,y,r,b,num=op
                pdf.linkRect('','p'+str(num),(x,H-b,r,H-y),relative=0,thickness=0)
                html.append(f'<a href="#p{num}"><rect x="{x}" y="{y}" width="{r-x}" height="{b-y}" fill="transparent"/></a>')
            elif op[0]=='url':
                _,x,y,r,b,url=op
                if url.startswith(('https://','http://')) and not any(ord(c)<32 for c in url):
                    pdf.linkURL(url,(x,H-b,r,H-y),relative=0,thickness=0)
                    html.append(f'<a href="{escape(url,quote=True)}" target="_blank" rel="noopener noreferrer"><rect x="{x}" y="{y}" width="{r-x}" height="{b-y}" fill="transparent"/></a>')
            elif op[0]=='text':
                _,x,y,t,sz,color,bold=op
                name=face(t,bold)
                pdf.setFillColor(HexColor('#'+color))
                obj=pdf.beginText(x,H-y-sz)
                obj.setFont(name,sz)
                if bold and name=='BookSC':
                    pdf.setStrokeColor(HexColor('#'+color))
                    pdf.setLineWidth(sz*.033)
                    obj.setTextRenderMode(2)
                for font,part in runs(t,bold):
                    obj.setFont(font,sz)
                    obj.textOut(part)
                obj.setTextRenderMode(0)
                pdf.drawText(obj)
                family='Arial,sans-serif' if name!='BookSC' else 'Noto Serif SC,Songti SC,SimSun,serif'
                html.append(f'<text x="{x:.2f}" y="{y+sz:.2f}" font-size="{sz}" font-weight="{700 if bold else 400}" font-family="{family}" fill="#{color}">{escape(t)}</text>')
            elif op[0]=='box':
                _,x,y,w,h,c=op
                pdf.setFillColor(HexColor('#'+c))
                pdf.rect(x,H-y-h,w,h,stroke=0,fill=1)
                html.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="#{c}"/>')
            elif op[0]=='poly':
                _,pts,c=op
                path=pdf.beginPath()
                for k,(x,y) in enumerate(pts):
                    (path.lineTo if k else path.moveTo)(x,H-y)
                path.close()
                pdf.setFillColor(HexColor('#'+c))
                pdf.drawPath(path,stroke=0,fill=1)
                html.append('<polygon fill="#'+c+'" points="'+' '.join('%.2f,%.2f'%pt for pt in pts)+'"/>')
        pdf.showPage()
        html.append('</svg>')
    pdf.save()
    return ''.join(html)+'</body></html>',buf.getvalue()


ROOT = RUN / 'typography'


def available():
    return (ROOT/'SerifSC.ttf').is_file() and (ROOT/'reportlab'/'__init__.py').is_file()


def publish(compose,font=None):
    import sys
    with LOCK:
        if available() and str(ROOT) not in sys.path:
            sys.path.append(str(ROOT))
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        if 'BookSC' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('BookSC',str(font or ROOT/'SerifSC.ttf')))
        if _FALLBACK.is_file() and 'GeoSymbols' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('GeoSymbols',str(_FALLBACK)))
        return draw(compose().finish())



def edition_book(e,date,title,links=(),design=None):
    from ..study import short,SEARCH
    from ..research.insights import compact
    from ..research.synthesis import TOPICS
    p=e['pack']
    brand=p['brand']
    ev=p['evidence']
    charts=p['charts']
    groups={}
    for k,a in ev.items():
        if a['batch']=='首答':
            groups.setdefault(a['qid'],[]).append((k,a))
    n=sum(map(len,groups.values()))
    subtitle=e['spec'].get('focus') or '用户如何提问，模型给出哪些答案，还有什么需要核实？'
    b=Book(brand,title,subtitle,date,'第 %d 版    /    '%e['number']+title,'用户搜索与回答研究')
    target=e['spec'].get('delivery',{}).get('pages',999)
    deck=f'本版覆盖 {len(groups)} 道首答原题、{n} 份独立首答。' if n else ''
    deck+=f'各章共关联 {len(ev)} 份去重回答，完整依据保留在证据快照中。' if ev else '本版整理候选问句，未使用回答样本。'
    b.cover(deck,design)
    b.section_start('研究摘要','从用户的问题看品牌选择')
    if e['spec']['focus']:
        b.quote(e['spec']['focus'])
    if e.get('summary'):
        for item in e['summary']:
            b.sub(item['title'])
            b.para(item['body'])
            b.note('参见  '+ '、'.join(dict.fromkeys(TOPICS[charts[k]['topic']] for k in item['keys'])))
    else:
        for row in e['chapters'][:3]:
            b.sub(row['title'])
            b.para(row['finding'])
    b.note(deck+' 模型接口样本反映当时的回答，问句频次不代表真实搜索量。')
    if groups and target>10:
        b.section_start('同题对照','同一道问题，回答给了用户什么选择？')
        models=list(dict.fromkeys(a['model'] for items in groups.values() for _,a in items))
        if len(models)<=4:
            rows=[]
            for q,items in list(groups.items())[:9]:
                by={a['model']:(code,a) for code,a in items}
                cells=[]
                for m in models:
                    if m not in by:
                        cells.append(('未纳入',0))
                        continue
                    code,a=by[m]
                    label=a['label'] or '待核'
                    level=3 if any(w in label for w in ('存疑','不明','待核','待复核','混合','错位')) else 0 if '未提及' in label else 2 if '推荐' in label and '不推荐' not in label else 1
                    cells.append((label.split(' · ')[-1],level))
                rows.append((q+'  '+compact(items[0][1]['question'],11),cells))
            b.matrix('回答中的品牌角色',[short(x) for x in models],rows,'按题目顺序展示前 %d 道。浅杏色表示待核或角色不明，深绿表示带推荐的标签。原文可按编号回查。'%len(rows))
        if links:
            if b.y+26*min(len(links),9)+128>774:
                b.section_start('检索线索','引用和检索结果来自哪些地方？')
            b.sources(links[:9])
        else:
            for _,items in list(groups.items())[:3]:
                b.need(86)
                b.sub(items[0][1]['question'])
                b.para('　'.join('%s（%s）给出的判断为“%s”。'%(short(a['model']),code,a['label'] or '待核') for code,a in items),size=10.8,leading=18)
    # Adjacent sections on related topics share a page whenever space permits.
    last=None
    for i,r in enumerate(e['chapters'],1):
        c=charts[r['key']]
        topic=c['topic']
        if last==topic and b.y<530:
            b.sub(r['title'])
        else:
            b.section_start('%02d   %s'%(i,TOPICS[topic]),r['title'])
        last=topic
        rows=c['rows']
        ids=c['ids']
        b.para(r['finding'])
        selected=[c['examples'][j] for j in r['picks']]
        if topic=='query' and selected:
            b.quote('　'.join('“'+compact(t,72)+'”  ['+code+']' for code,t in selected[:3]))
        if rows:
            caption=c['basis']+'  '+c['limit']
            if topic in ('identity','query','source') and len(rows)<=7 and len({d for _,_,d in rows})==1 and sum(n for _,n,_ in rows)==rows[0][2]:
                b.ring(c['title'],[(k,n) for k,n,d in rows],caption,'条记录')
            elif topic=='find' and c.get('source',{}).get('groups'):
                data=[]
                for (name,count,total),arr in zip(rows,c['source']['groups']):
                    models='、'.join(dict.fromkeys(short(ev[k]['model']) for k in arr))
                    data.append([models,name,str(count)+' / '+str(total),' '.join(arr)])
                b.sub(c['title'])
                b.table(['模型','问题与检索条件','全名出现','回答编号'],data,[20,36,16,28],size=9.3)
                b.note(caption)
            elif len(rows)<=2 or not any(n for _,n,d in rows):
                b.sub(c['title'])
                b.table(['观测分组','符合 / 样本','组内比例'],[[k,f'{n} / {d}',f'{100*n/d:.1f}%'] for k,n,d in rows],[53,25,22])
                b.note(caption)
            else:
                b.bars(c['title'],rows,caption,share=True,spacing=26,hue=FOREST if i%2 else CLAY)
        if topic=='query':
            phases=Counter(x.get('phase') or '未标注' for x in c['source']['questions'])
            if 2<=len(phases)<=7 and b.y<510:
                b.bars('问句所处阶段',[(k,n,sum(phases.values())) for k,n in phases.items()],'同一批候选题按阶段归类，分布不能还原同一顾客的行为顺序。',spacing=20,hue=PLUM)
        b.para(r['impact'])
        if topic!='query' and selected:
            b.quote('　'.join('['+key+']  '+compact(text,85) for key,text in selected))
        if not rows:
            b.note(c['limit'])
        if e['spec']['mode']=='brief':
            b.para(r['gap'])
    if e['spec']['mode']!='brief':
        b.section_start('核验建议','下一次研究应当怎样验证这些判断？')
        for r in e['chapters']:
            b.sub(r['title'])
            b.para(r['gap'])
    queries=[(c,c['source']['questions']) for c in charts.values() if c['topic']=='query']
    if len(b.pages)>=target:
        return b
    if queries:
        b.section_start('附录 A','候选问句与来源')
        b.note('按来源分列。模拟与补题用于设计研究，不并入真实用户搜索量。')
        for c,qs in queries:
            limit=max(1,(target-len(b.pages)+1)*10)
            b.sub(c['title']+'  /  共 '+str(len(qs))+' 条，列出前 '+str(min(limit,len(qs)))+' 条')
            qs=qs[:limit]
            b.table(['编号','候选问句','意图','阶段'],[[q['id'],compact(q['text'],165),q.get('intent','—'),q.get('phase','—')] for q in qs],[11,57,20,12],size=9.3,lead=13,pad=4.4)
    if ev and len(b.pages)<target:
        b.section_start('附录 B' if queries else '附录 A','原答摘录与检索记录')
        b.note('引文选自复核片段或原文开头。检索未确认表示接口没有返回足够的轨迹。不同检索条件下的回答不能直接用于模型排名。')
        grouped={}
        for code,a in ev.items():
            grouped.setdefault((a['batch'],a['qid']),[]).append((code,a))
        for (batch,qid),items in grouped.items():
            if len(b.pages)>=target and b.y>420:
                break
            question=items[0][1]['question']
            for off in range(0,len(items),4):
                chunk=items[off:off+4]
                rows=[[code,short(a['model']),SEARCH.get(a['search'],a['search']),compact(a['preview'],105)] for code,a in chunk]
                widths=[14,16,21,49]
                head=batch+'  /  '+qid+'    '+question+('（续）' if off else '')
                height=sum(9+13.5*max(len(lines(v,w*SPAN/100-13,9.4)) for w,v in zip(widths,row)) for row in rows)
                b.need(36+21*len(lines(head,SPAN,13.2,True))+height)
                b.sub(head)
                b.table(['编号','模型','检索情况','回答摘录'],rows,widths,size=9.4,lead=13.5,pad=4.5)
    return b


def standard_book(pages,brand,date,title,design=None):
    """Turn existing quick reports and specialist observations into flowing sections."""
    book=Book(brand,title,'用户需求、模型回答与研究证据',date,'GEO 研究报告',title)
    book.cover('本报告的判断范围以正文所列样本为限。数据和问句均来自本次研究记录。',design)
    section=0
    for i,page in enumerate(pages):
        name=page[1][1]
        if i==0:
            name='研究范围与主要发现'
        if '（续）' not in name:
            section+=1
            book.section_start('第 %02d 节'%section,name)
        j=2
        while j<len(page):
            k,t,*v=page[j]
            if k=='bar':
                rows=[]
                while j<len(page) and page[j][0]=='bar':
                    value=page[j][1]
                    m=re.match(r'(.+?)\s+(\d+)\s*/\s*(\d+)$',value)
                    if m and int(m[3]):
                        rows.append((m[1],int(m[2]),int(m[3])))
                    else:
                        book.note(value)
                    j+=1
                if rows:
                    book.bars(name,rows,'按各行实际分母展示，分组之间不累加。',share=True)
                continue
            method={'head':book.sub,'note':book.note,'quote':book.quote,'intro':book.lead}.get(k,book.para)
            method(t)
            j+=1
    return book
