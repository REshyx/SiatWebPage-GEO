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
STYLES={'kicker':(10,SEA,1,12),'title':(23,INK,1,15),'intro':(13,SEA,1,15),
        'head':(14,INK,1,7),'body':(11,INK,0,9),'note':(9,DIM,0,7),'quote':(10,SEA,0,8),'bar':(10,INK,0,6)}


def web(pages,brand,heading='用户提问洞察'):
    h=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>用户提问洞察</title><style>
    *{box-sizing:border-box}body{background:#edf1f3;margin:0;color:#152f42;font:15px/1.6 system-ui,sans-serif}
    article{max-width:800px;margin:24px auto;background:white;padding:6% 6% 4%;box-shadow:0 5px 24px #24405a10}
    header,footer{font-size:12px;color:#4b6373;padding:12px 0;border-bottom:2px solid #047c72;margin-bottom:20px}
    footer{border-top:1px solid #dce6ea;border-bottom:none;margin:20px 0 0}
    p{margin:0;overflow-wrap:anywhere;break-inside:avoid}.bar{border-left:3px solid #047c72;padding:4px 10px}
    @page{size:A4;margin:14mm}@media print{article{padding:0;margin:0;break-after:page;box-shadow:none}article:last-child{break-after:auto}body{background:#fff}p{line-height:1.38}}
    </style>''']
    h[0]=h[0].replace('用户提问洞察',escape(heading))
    for i,page in enumerate(pages):
        h.append('<article><header>GEO &nbsp; / &nbsp; '+escape(heading)+' &nbsp; · &nbsp; '+escape(brand)+'</header>')
        for k,t,*v in page:
            size,col,b,gap=STYLES[k]
            bg='background:linear-gradient(to right,#e6f3f0 '+str(int(v[0]*100))+'%,transparent 0);' if v else ''
            h.append(f'<p class="{k}" style="{bg}font-size:{size}pt;color:#{col};font-weight:{700 if b else 400};margin-bottom:{gap}pt">'+escape(t)+'</p>')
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
        i=0
        def begin(page):
            box(0,0,595,6,SEA)
            text('GEO   /   RESEARCH',44,29,200,9,SEA,True)
            text(heading+'    /    '+brand[:16],280,28,283,10,DIM)
            box(44,55,507,1,'DCE6EA')
            box(44,786,507,1,'DCE6EA')
            text(date+'     ·     研究样本观察',44,801,312,9,DIM)
            text('%02d'%page,530,799,32,11,SEA,True)
            return 79
        try:
            for page in pages:
                i+=1
                y=begin(i)
                for k,t,*v in page:
                    sz,col,b,gap=STYLES[k]
                    off=10 if v else 0
                    h=text(t,44+off,y,507-off,sz,col,b,True)
                    if y+h+(50 if k=='head' else 0)>767:
                        show(cr)
                        i+=1
                        y=begin(i)
                    if v:
                        box(44,y,507, h+8,'F2F6F7')
                        box(44,y,507*v[0],h+8,'CFEAE4')
                        y+=4
                    text(t,44+off,y,507-off,sz,col,b)
                    y+=h+gap+(4 if v else 0)
                show(cr)
        finally:
            bind(obj,'g_object_unref',None,P)(l)
            bind(cairo,'cairo_destroy',None,P)(cr)
            bind(cairo,'cairo_surface_destroy',None,P)(sf)
        with open(path,'rb') as fp:
            return fp.read()
