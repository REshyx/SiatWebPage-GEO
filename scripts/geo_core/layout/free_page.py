"""Bounded interpreter for a single page. No template selection, generated code or mutable copy."""
import math
import re
from ..design import marks, page_design
from ..design.book_graphics import dot, mix, clean
from ..study import checked
from . import folio as f

WIDTH,HEIGHT=480,700
TOP=65
PAINTS={'B':4,'L':5,'D':3,'A':5}
LIMIT=2400
PAGE_FUNCTIONS=dict(marks.FUNCTIONS,floor=math.floor,mod=lambda a,b:a%b)


def bindings(sheet,d,source):
    if source=='items':
        for i,fields in enumerate(sheet['items']):
            yield dict(i=i,n=len(sheet['items']),fields=fields)
        return
    rows=sheet['rows']
    if source=='questions':
        for q,text in enumerate(sheet['questions']):
            yield dict(q=q,no='%02d'%(q+1),question=text)
        return
    checked(source in ('rows','mentions','citations'),'未知数据集合')
    keys=('length','links','hosts','hit','bound','position','M','C')
    maxima={'X'+k:max([1]+[r[k] for r in rows]) for k in keys}
    for r in rows:
        env=dict(r,**maxima,n=len(rows),no='%02d'%(r['q']+1))
        if source=='rows':
            yield env
        else:
            for p in d['records'][r['code']].get(source,[]):
                yield dict(env,t=p/max(1,r['length']))


def color(spec,palette,env,calc):
    key,_,shade=str(spec).partition(':')
    ink=palette.get(key,key.lstrip('#'))
    checked(marks.HEX.fullmatch(ink),'无效颜色 '+key[:30])
    return mix('FFFFFF',ink,calc(shade,env)) if shade else ink


def caption(key,copy,env):
    if key in copy:return copy[key]
    if key.startswith('^') and key[1:] and any(key[1:] in text for text in copy.values()):
        return key[1:]
    checked(key.startswith('=') and 1<len(key)<=112,'找不到文稿 '+key[:28])
    def field(match):
        name=match[1]
        if name in env.get('fields',{}):return str(env['fields'][name])
        checked(name in ('name','code','length','links','hosts','position','hit','bound','M','C','no','question'),
                '无此标注字段 '+name)
        if name in ('hit','bound'):return '有' if env[name] else '无'
        return str(env[name])
    text=re.sub(r'\{(\w+)\}',field,key[1:])
    checked('{' not in text and '}' not in text,'占位符未替换')
    return text


class Print:
    def __init__(self,plan,sheet,d):
        self.copy=sheet['copy']
        self.ops=plan['ops']
        self.readable=plan.get('readable')
        self.functions=PAGE_FUNCTIONS if plan.get('mathVersion')==2 else marks.FUNCTIONS
        self.d=d
        self.sheet=sheet
        self.palette=dict(page_design.palette(d),paper='FFFFFF')
        self.b=f.Book('','','','')
        self.b.page('')
        self.labels=[]
        self.links={}
        self.used=[]
        self.fields=set()
        self.placed=set()
        self.errors=[]
        self.forms={}
        self.count=0
        self.points=0

    def calc(self,x,env):
        # A scale such as width * answerLength / maxLength can have a large numerator.
        if x not in self.forms:self.forms[x]=marks.expression(x,self.functions,intermediate=1e9)
        return marks.number(self.forms[x](env))

    def check(self,a,b,c,d):
        checked(min(a,c)>=-1 and min(b,d)>=-1 and max(a,c)<=WIDTH+1 and max(b,d)<=HEIGHT+1,
                '越出版心 '+str(tuple(round(n,1) for n in (a,b,c,d))))

    def label(self,op,env):
        _,key,x,y,w,size,lead,ink,style=op
        t=clean(caption(key,self.copy,env))
        x,y,w,size,lead=(self.calc(v,env) for v in (x,y,w,size,lead))
        if not w or not size:return
        anchor=key
        if 'fields' in env:
            for name in env['fields']:
                if '{'+name+'}' in key:
                    self.fields.add((env['i'],name))
                    anchor='@'+str(env['i'])
        if key in self.copy:self.used.append(key)
        long_copy=key in self.copy and (key in ('body','contrast','next') or len(t)>=55)
        size=max(11 if self.readable and long_copy else 9,size)
        checked(size<=110 and w>=1 and lead>=0,'文字尺寸异常')
        style=str(style).upper()
        bold='B' in style
        factor=.5 if 'C' in style else 1 if 'R' in style else 0
        shade=color(ink,self.palette,env,self.calc)
        ls=f.lines(t,w,size,bold)
        checked(ls and len(ls)<=64,'文字为空或过长')
        for j,line in enumerate(ls):
            width=f.measure(line,size,bold)
            a=x+(w-width)*factor
            top=y+j*max(lead,size*1.12)
            self.check(a,top,a+width,top+size)
            for left,up,right,down,other in self.labels:
                if min(right,a+width)-max(left,a)>1.6 and min(down,top+size)-max(up,top)>1.4:
                    self.errors.append('文字相撞 %s 和 %s，坐标 %d,%d'%(other[:12],key[:12],a,top))
                    break
            self.labels.append((a,top,a+width,top+size,key))
            self.b.label(f.L+a,TOP+top,line,size,shade,bold)
            self.links.setdefault(anchor,[]).append((f.L+a,TOP+top,f.L+a+width,TOP+top+size+2))

    def graphic(self,op,env):
        kind=op[0]
        checked(len(op)==PAINTS[kind]+2,'图元缺参数')
        shade=color(op[-1],self.palette,env,self.calc)
        x,y,*args=[self.calc(v,env) for v in op[1:-1]]
        u,v=f.L+x,TOP+y
        if kind=='B':
            w,h=args
            if w<=0 or h<=0:return
            self.check(x,y,x+w,y+h)
            self.b.rect(u,v,w,h,shade)
        elif kind=='L':
            a,b,weight=args
            if weight<=0:return
            checked(weight<=72,'线条过粗')
            self.check(x,y,a,b)
            marks.line(self.b,u,v,f.L+a,TOP+b,weight,shade)
        else:
            r=args[0]
            if r<=0:return
            self.check(x-r,y-r,x+r,y+r)
            self.points+=max(8,math.ceil(2*math.pi*r))
            checked(self.points<=90000,'曲线点过多')
            if kind=='D':dot(self.b,u,v,r,shade)
            else:
                _,thick,start,end=args
                checked(0<=thick<=r and abs(end-start)<=360.01,'弧段范围有误')
                if thick:self.b.arc(u,v,r,thick,math.radians(start),math.radians(end),shade)

    def figure(self,op):
        _,key,x,y,w=op
        checked(key not in self.placed,'图表重复 '+str(key))
        left,top,width,height,parts=self.sheet['_assets'][key]
        x,y,w=(self.calc(a,{}) for a in [x,y,w])
        minimum=self.sheet['figures'][key].get('minW',0)
        # Source folios span 481.28 pt. Use the existing 1 pt edge tolerance
        # for full-width legends, without shrinking type below its measured floor.
        if self.readable and minimum<=WIDTH+1 and 0<w and minimum-12<=w<=WIDTH+2:
            w=min(WIDTH+1,max(w,minimum))
            x=min(x,max(0,WIDTH-w))
        scale=w/max(width,1)
        checked(.75<=scale<=1.35,'原图缩放影响阅读')
        self.check(x,y,x+w,y+height*scale)
        self.placed.add(key)
        def pt(a,b):
            return f.L+x+(a-left)*scale,TOP+y+(b-top)*scale
        for part in parts:
            kind=part[0]
            if kind=='poly':
                self.b.polygon([pt(*p) for p in part[1]],part[2])
            elif kind=='text':
                _,a,b,t,z,ink,bold=part
                checked(z*scale>=min(8.5,z-.01),'原图图例太小')
                self.b.label(*pt(a,b),t,z*scale,ink,bold)
            elif kind=='box':
                self.b.rect(*pt(*part[1:3]),part[3]*scale,part[4]*scale,part[5])
            elif kind in ('link','url'):
                self.b.operations.append((kind,*pt(*part[1:3]),*pt(*part[3:5]),part[5]))
            else:raise ValueError('未知的原图指令')
        for a,b,c,e,k in self.labels:
            checked(min(c,x+w)-max(a,x)<1 or min(e,y+height*scale)-max(b,y)<1,'图文相撞 '+k)
        self.labels.append((x,y,x+w,y+height*scale,key))

    def apply(self,ops,env=None):
        checked(type(ops) is list and 1<=len(ops)<=160,'指令数量异常')
        for idx,op in enumerate(ops):
            self.count+=1
            checked(self.count<=LIMIT and len(self.labels)<=600,'页面过于复杂')
            try:
                checked(type(op) is list and op,'指令格式有误')
                if op[0]=='each':
                    checked(env is None and len(op)==3,'数据循环不可嵌套')
                    for row in bindings(self.sheet,self.d,op[1]):
                        self.apply(op[2],row)
                elif op[0]=='T':self.label(op,env or {})
                elif op[0]=='F' and env is None:self.figure(op)
                else:self.graphic(op,env or {})
            except (ValueError,TypeError,IndexError,KeyError,SyntaxError,ArithmeticError,RecursionError) as exc:
                self.errors.append('第%d项 %s'%(idx+1,str(exc)[:96]))
            if len(self.errors)>=12:return

    def run(self):
        self.apply(self.ops)
        if self.placed!=set(self.sheet.get('figures',{})):self.errors.append('原图须逐项排入')
        for i,item in enumerate(self.sheet.get('items',[])):
            for name in self.sheet.get('required',[]):
                if (i,name) not in self.fields:self.errors.append('缺少第%d项的 %s'%(i+1,name))
        for k in self.copy:
            if self.used.count(k)!=1:self.errors.append(k+' 应排入一次')
        self.errors=list(dict.fromkeys(self.errors))[:10]
        return self

    def fit(self):
        """Optional proportional enlargement selected by the designer, including link targets."""
        bounds=[(x+f.L,y+TOP,r+f.L,b+TOP) for x,y,r,b,_ in self.labels]
        for op in self.b.operations:
            if op[0]=='box':
                _,x,y,w,h,_=op
                bounds.append((x,y,x+w,y+h))
            if op[0]=='poly':
                xs,ys=zip(*op[1])
                bounds.append((min(xs),min(ys),max(xs),max(ys)))
        if not bounds:return
        left,top,right,base=zip(*bounds)
        x,y,r,b=min(left),min(top),max(right),max(base)
        scale=min(WIDTH/max(1,r-x),HEIGHT/max(1,b-y))
        if scale<=1:return
        def pt(a,c):
            return f.L+WIDTH/2+(a-(x+r)/2)*scale,TOP+HEIGHT/2+(c-(y+b)/2)*scale
        for i,op in enumerate(self.b.operations):
            if op[0] in ('link','url'):
                new=(op[0],*pt(*op[1:3]),*pt(*op[3:5]),op[5])
            elif op[0]=='poly':
                new=('poly',[pt(*p) for p in op[1]],op[2])
            elif op[0]=='text':
                new=('text',*pt(op[1],op[2]),op[3],op[4]*scale,op[5],op[6])
            else:
                new=('box',*pt(op[1],op[2]),op[3]*scale,op[4]*scale,op[5])
            self.b.operations[i]=new
        for k,boxes in self.links.items():
            self.links[k]=[(*pt(a,c),*pt(u,v)) for a,c,u,v in boxes]


def compose(plan,sheet,d):
    result=Print(plan,sheet,d).run()
    if plan.get('fit') is True and not result.errors:result.fit()
    for key,target in sheet.get('targets',{}).items():
        for box in result.links.get(key,[]):
            result.b.operations.append(('link',*box,target))
    return result


def trial(plan,sheet,d):
    try:
        result=compose(plan,sheet,d)
        if result.errors:return None,result.errors
        from ..design.visual_review import label_contrast
        if min(label_contrast(result.b.operations),default=21)<3:
            return None,['文字与底色对比度不足']
        return result.b.operations,[]
    except (ValueError,TypeError,KeyError,IndexError,ArithmeticError,RecursionError) as exc:
        return None,[str(exc)[:120]]


def place(b,row,tag):
    d=b.d
    key=row.get('sheetKey',row['key'])
    plan=d['pagePlans'].get(key)
    ops,errors=trial(plan,page_design.chapter(d,row),d) if plan else (None,['未收到本页设计稿'])
    d['pageProofs'][key]=dict(errors=errors,designed=bool(ops))
    if not ops:return False
    b.page(tag)
    b.section=tag
    b.contents.append((tag,row['title'],len(b.pages)))
    b.operations.extend(ops)
    return True
