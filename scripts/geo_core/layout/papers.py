"""Paginated HTML and PDF from one text model. ctypes bindings to system Cairo/Pango."""
import ctypes as C
from html import escape
import os
import tempfile

INK='152F42'
SEA='047C72'
DIM='4B6373'
LIGHT='E6F3F0'
PAPER='FAFBFC'
STYLES={'kicker':(9,SEA,1,8),'title':(22,INK,1,15),'intro':(12,SEA,1,12),
        'metrics':(12,SEA,1,14),'sample':(10,INK,0,6),'action':(10,INK,0,8),'insight':(11,INK,0,12),
        'head':(13,INK,1,7),'body':(11,INK,0,9),'note':(9,DIM,0,7),'quote':(10,SEA,0,6),'bar':(10,INK,0,5)}


def web(pages,brand,heading='用户提问洞察'):
    h=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>用户提问洞察</title><style>
    *{box-sizing:border-box}body{background:#edf1f3;margin:0;color:#152f42;font:15px/1.6 system-ui,sans-serif}
    article{max-width:800px;margin:24px auto;background:white;padding:6% 6% 4%;box-shadow:0 5px 24px #24405a10}
    header,footer{font-size:12px;color:#4b6373;padding:12px 0;border-bottom:2px solid #047c72;margin-bottom:20px}
    footer{border-top:1px solid #dce6ea;border-bottom:none;margin:20px 0 0}
    p{margin:0;overflow-wrap:anywhere;break-inside:avoid}.bar{border-left:3px solid #047c72;padding:4px 10px}
    .metrics,.sample{display:flex;align-items:center;background:#eff5f5;padding:10px;gap:12px}
    .metrics span{flex:1}.sample span:first-child{width:18%}.sample span:nth-child(2){width:22%;color:#047c72}.sample span:last-child{flex:1}
    .insight,.action{border-left:3px solid #047c72;background:#edf7f5;padding:12px}.action{background:#faf4e9;border-color:#bd771c}
    .head{padding-top:6px}.title{letter-spacing:.01em}.kicker{letter-spacing:.09em}
    @page{size:A4;margin:14mm}@media print{article{padding:0;margin:0;break-after:page;box-shadow:none}article:last-child{break-after:auto}body{background:#fff}p{line-height:1.38}}
    </style>''']
    h[0]=h[0].replace('用户提问洞察',escape(heading))
    for i,page in enumerate(pages):
        h.append('<article><header>GEO &nbsp; / &nbsp; '+escape(heading)+' &nbsp; · &nbsp; '+escape(brand)+'</header>')
        for k,t,*v in page:
            size,col,b,gap=STYLES[k]
            bg='background:linear-gradient(to right,#e6f3f0 '+str(int(v[0]*100))+'%,transparent 0);' if v else ''
            content=''.join('<span>'+escape(x)+'</span>' for x in t.split(' | ',2 if k=='sample' else 3)) if k in ('sample','metrics') else escape(t)
            h.append(f'<p class="{k}" style="{bg}font-size:{size}pt;color:#{col};font-weight:{700 if b else 400};margin-bottom:{gap}pt">'+content+'</p>')
        h.append(f'<footer>研究样本观察　 /　 {i+1:02d} </footer></article>')
    return ''.join(h)+'</html>'


def pdf(pages,brand,date,heading='用户提问洞察'):
    cairo=C.CDLL('libcairo.so.2')
    pan=C.CDLL('libpangocairo-1.0.so.0')
    obj=C.CDLL('libgobject-2.0.so.0')
    P,D,I,S=C.c_void_p,C.c_double,C.c_int,C.c_char_p
    def bind(lib,name,result,*args):
        fn=getattr(lib,name)
        fn.restype=result
        fn.argtypes=args
        return fn
    surface=bind(cairo,'cairo_pdf_surface_create',P,S,D,D)
    create=bind(cairo,'cairo_create',P,P)
    color=bind(cairo,'cairo_set_source_rgb',None,P,D,D,D)
    rect=bind(cairo,'cairo_rectangle',None,P,D,D,D,D)
    move=bind(cairo,'cairo_move_to',None,P,D,D)
    fill=bind(cairo,'cairo_fill',None,P)
    show=bind(cairo,'cairo_show_page',None,P)
    layout=bind(pan,'pango_cairo_create_layout',P,P)
    font=bind(pan,'pango_font_description_from_string',P,S)
    free=bind(pan,'pango_font_description_free',None,P)
    absolute=bind(pan,'pango_font_description_set_absolute_size',None,P,D)
    apply=bind(pan,'pango_layout_set_font_description',None,P,P)
    width=bind(pan,'pango_layout_set_width',None,P,I)
    spacing=bind(pan,'pango_layout_set_spacing',None,P,I)
    set_text=bind(pan,'pango_layout_set_text',None,P,S,I)
    measure=bind(pan,'pango_layout_get_pixel_size',None,P,C.POINTER(I),C.POINTER(I))
    draw=bind(pan,'pango_cairo_show_layout',None,P,P)
    with tempfile.TemporaryDirectory() as tmp:
        path=os.path.join(tmp,'study.pdf')
        sf=surface(path.encode(),595,842)
        cr=create(sf)
        l=layout(cr)
        def paint(c):
            color(cr,*[int(c[i:i+2],16)/255 for i in (0,2,4)])
        def box(x,y,w,h,c):
            paint(c)
            rect(cr,x,y,w,h)
            fill(cr)
        def text(t,x,y,w,sz,c,b=False,measure_only=False):
            d=font(b'DejaVu Sans Bold' if b else b'DejaVu Sans')
            absolute(d,sz*1024)
            apply(l,d)
            free(d)
            width(l,w*1024)
            spacing(l,round(sz*.32*1024))
            set_text(l,t.encode(),-1)
            height=I()
            measure(l,None,C.byref(height))
            if not measure_only:
                paint(c)
                move(cr,x,y)
                draw(cr,l)
            return height.value
        def begin(number,first):
            if first:
                box(0,0,595,63,INK)
                box(0,0,9,63,'12B59A')
                text('GEO    /    RESEARCH',42,23,200,12,'FFFFFF',True)
                text(heading[:20],349,23,213,10,'ACDFD7',True)
            else:
                box(42,28,7,13,SEA)
                text('GEO    /    RESEARCH',57,27,180,10,INK,True)
                text(heading[:13]+'    /    '+brand[:12],281,27,272,9,DIM)
                box(42,53,511,1,'DCE6EA')
            box(42,784,511,1,'D6E3E5')
            text(date+'     /     模型接口样本研究',42,797,350,9,DIM)
            text('%02d'%number,530,795,32,11,SEA,True)
            return 84 if first else 70

        def block(row,y,paint_block=False):
            k,t,*v=row
            size,col,b,gap=STYLES[k]
            def line(t,x,y,w,sz,c,b=False):
                return text(t,x,y,w,sz,c,b,not paint_block)
            def rect(x,y,w,h,c):
                if paint_block:
                    box(x,y,w,h,c)
            if k=='metrics':
                items=t.split(' | ',3)
                rect(42,y,511,57,'E8F4F1')
                for n,item in enumerate(items):
                    num,_,label=item.partition(' ')
                    x=42+n*128
                    if n:
                        rect(x,y+11,1,35,'C0DBD7')
                    line(num,x+15,y+5,100,19,SEA,True)
                    line(label,x+15,y+33,107,9,INK)
                return 57+gap
            if k=='sample':
                cells=t.split(' | ',2)
                dims=[(51,98,INK),(154,93,SEA),(253,289,INK)]
                h=max(text(v,x,y,w,10,c,i==0,True) for i,(v,(x,w,c)) in enumerate(zip(cells,dims)))
                rect(42,y,511,h+13,'F1F6F7')
                rect(42,y,2,h+13,'B4D8D1')
                for i,(v,(x,w,c)) in enumerate(zip(cells,dims)):
                    line(v,x,y+6,w,10,c,i==0)
                return h+13+gap
            if k=='bar' and v:
                label,sep,num=t.rpartition('  ')
                if not sep:
                    label,num=t,''
                h=max(14,text(label.strip(),42,y,283,size,INK,False,True))
                line(label.strip(),42,y,283,size,INK)
                rect(331,y+h/2-3,142,6,'E0ECEC')
                rect(331,y+h/2-3,142*min(1,max(0,v[0])),6,SEA)
                line(num.strip(),485,y,68,10,INK,True)
                return h+gap
            if k in ('insight','action'):
                h=text(t,55,y,484,size,col,b,True)
                rect(42,y,511,h+18,'EAF6F3' if k=='insight' else 'FCF5E9')
                rect(42,y,3,h+18,SEA if k=='insight' else 'CF8C34')
                line(t,55,y+8,484,size,col,b)
                return h+18+gap
            offset=12 if k in ('head','quote') else 0
            pad=5 if k=='head' else 0
            if k=='head':
                rect(42,y+pad+3,4,13,SEA)
            if k=='quote':
                rect(43,y+4,3,6,'8CBFB6')
            return pad+line(t,42+offset,y+pad,511-offset,size,col,b)+gap
        i=0
        try:
            for page in pages:
                heights=[block(row,0) for row in page]
                i+=1
                y=begin(i,i==1)
                for n,row in enumerate(page):
                    extra=0
                    if row[0] in ('head','kicker','title'):
                        extra=sum(heights[n+1:n+2])
                        if n+1<len(page) and page[n+1][0]=='note':
                            extra+=sum(heights[n+2:n+3])
                    if y+heights[n]+extra>777 and y>90:
                        show(cr)
                        i+=1
                        y=begin(i,False)
                        text('续页    /    '+page[1][1][:32],42,y,511,10,SEA,True)
                        y+=28
                    y+=block(row,y,True)
                show(cr)
        finally:
            bind(obj,'g_object_unref',None,P)(l)
            bind(cairo,'cairo_destroy',None,P)(cr)
            bind(cairo,'cairo_surface_destroy',None,P)(sf)
        with open(path,'rb') as fp:
            return fp.read()
