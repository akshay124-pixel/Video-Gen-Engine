"""Motion graphics engine: allowlisted, typed components rendered frame-by-frame with Pillow.

Each component has a pydantic props schema and a draw(ctx) function. Frames are RGBA, piped to FFmpeg
and stored as an alpha-capable QuickTime RLE clip (cached by content hash). The planner (AI or
deterministic) can only choose a registered component and pass validated props; no generated code runs.
"""
import math,hashlib,json,subprocess,os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field

FONTS=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
@lru_cache(maxsize=64)
def font(name,size):
    from PIL import ImageFont
    file={'black':'ariblk.ttf','bold':'arialbd.ttf','regular':'arial.ttf','mono':'consola.ttf','monob':'consolab.ttf'}[name]
    return ImageFont.truetype(str(FONTS/file),max(6,int(size)))

# ---------------- easing ----------------
def clamp(x,a=0.,b=1.):return max(a,min(b,x))
def prog(t,start,length):return clamp((t-start)/max(1e-6,length))
def out_cubic(u):return 1-(1-u)**3
def out_back(u,s=1.70158):u-=1;return 1+(s+1)*u**3+s*u**2
def spring(u,damp=6.,freq=11.):return 1-math.exp(-damp*u)*math.cos(freq*u) if u>0 else 0.
def in_out(u):return 3*u*u-2*u*u*u
def fade_io(t,dur,a=.18,b=.22):return clamp(min(t/a if a else 1,(dur-t)/b if b else 1))
def rgb(h,a=255):return tuple(int(h[i:i+2],16) for i in (1,3,5))+(a,)
def mix(c1,c2,u):return tuple(int(a+(b-a)*u) for a,b in zip(c1,c2))

# ---------------- props schemas ----------------
class P(BaseModel):model_config=ConfigDict(extra='forbid')
class Headline(P):
    lines:list[str]=Field(min_length=1,max_length=3)
    accent:str=Field(default='',max_length=40)
class Counter(P):
    value:float=Field(ge=0,le=1e9)
    decimals:int=Field(default=0,ge=0,le=3)
    prefix:str=Field(default='',max_length=4)
    unit:str=Field(default='',max_length=10)
    label:str=Field(default='',max_length=40)
class Terminal(P):
    command:str=Field(min_length=1,max_length=90)
    output:list[str]=Field(default_factory=list,max_length=6)
    title:str=Field(default='Terminal',max_length=30)
class Network(P):
    center:str=Field(min_length=1,max_length=24)
    nodes:list[str]=Field(min_length=2,max_length=8)
class Workflow(P):
    steps:list[str]=Field(min_length=2,max_length=5)
    title:str=Field(default='',max_length=40)
class Features(P):
    title:str=Field(default='',max_length=40)
    items:list[str]=Field(min_length=2,max_length=6)
class Progress(P):
    label:str=Field(min_length=1,max_length=40)
    value:float=Field(ge=0,le=100)
    start:float=Field(default=0,ge=0,le=100)
    caption:str=Field(default='',max_length=40)
class Repo(P):
    repo:str=Field(min_length=1,max_length=60)
    description:str=Field(default='',max_length=90)
    stars:str=Field(default='',max_length=12)
class Compare(P):
    beforeLabel:str=Field(default='Before',max_length=20)
    before:str=Field(min_length=1,max_length=24)
    afterLabel:str=Field(default='After',max_length=20)
    after:str=Field(min_length=1,max_length=24)
class Cta(P):
    action:Literal['SUBSCRIBE','FOLLOW','COMMENT']='SUBSCRIBE'
    brand:str=Field(default='',max_length=30)
    line:str=Field(default='',max_length=44)
class Callout(P):
    box:list[float]=Field(min_length=4,max_length=4)   # normalized x0,y0,x1,y1 within the frame
    label:str=Field(default='',max_length=30)

# ---------------- drawing helpers ----------------
class Ctx:
    def __init__(self,W,H,t,dur,theme):
        from PIL import Image,ImageDraw
        self.W,self.H,self.t,self.dur,self.theme=W,H,t,dur,theme
        self.img=Image.new('RGBA',(W,H),(0,0,0,0))
        self.d=ImageDraw.Draw(self.img)
        self.acc=rgb(theme['accent']);self.dark=(14,17,22,235);self.white=(255,255,255,255)
    def layer(self,alpha,fn):
        """Draw fn on a temporary layer composited with global alpha (opacity animation)."""
        from PIL import Image,ImageDraw
        if alpha<=0:return
        lay=Image.new('RGBA',(self.W,self.H),(0,0,0,0))
        fn(ImageDraw.Draw(lay),lay)
        if alpha<1:
            a=lay.getchannel('A').point(lambda v:int(v*alpha));lay.putalpha(a)
        self.img.alpha_composite(lay)
    def text(self,d,xy,s,f,fill,anchor='mm',stroke=0,stroke_fill=(0,0,0,255)):
        d.text(xy,s,font=f,fill=fill,anchor=anchor,stroke_width=stroke,stroke_fill=stroke_fill)
    def fit(self,s,kind,size,maxw):
        while size>10 and font(kind,size).getlength(s)>maxw:size-=2
        return font(kind,size)
    def card(self,d,box,r=26,fill=None,outline=None,width=3):
        d.rounded_rectangle(box,radius=r,fill=fill or self.dark,outline=outline,width=width)
    def glow(self,box,r,color,radius=18):
        from PIL import Image,ImageDraw,ImageFilter
        lay=Image.new('RGBA',(self.W,self.H),(0,0,0,0))
        ImageDraw.Draw(lay).rounded_rectangle(box,radius=r,outline=color[:3]+(170,),width=8)
        self.img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(radius)))

def scaled_box(cx,cy,w,h,s):return (cx-w*s/2,cy-h*s/2,cx+w*s/2,cy+h*s/2)

# ---------------- components ----------------
def top_shade(c,alpha,depth=.42):
    """Dark gradient from the top edge so overlay text reads over live footage."""
    from PIL import Image
    import numpy as np
    h=int(c.H*depth);g=(np.linspace(1,0,h)**1.4*205*alpha).astype(np.uint8)
    lay=Image.new('RGBA',(c.W,h),(6,8,12,0));lay.putalpha(Image.fromarray(np.repeat(g[:,None],c.W,1)))
    c.img.alpha_composite(lay)
def c_headline(c,p):
    lines=p.lines
    top_shade(c,fade_io(c.t,c.dur,.2,.3))
    f=c.fit(max(lines,key=len),'black',round(c.W*.13),c.W*.88)
    lh=f.size*1.1;top=c.H*.13
    k=0
    for li,line in enumerate(lines):
        ws=line.split();total=sum(f.getlength(w) for w in ws)+f.size*.28*(len(ws)-1);x=c.W/2-total/2
        for w in ws:
            u=prog(c.t,.08+k*.09,.42);s=out_back(u) if u<1 else 1
            wx=x+f.getlength(w)/2;y=top+li*lh+(1-out_cubic(u))*60
            acc=p.accent and w.strip('.,!?').lower() in p.accent.lower().split()
            def draw(d,lay,w=w,wx=wx,y=y,acc=acc,s=s):
                fs=font('black',max(8,f.size*(.6+.4*s)))
                c.text(d,(wx,y),w,fs,c.acc if acc else c.white,stroke=max(2,round(f.size*.06)))
            c.layer(min(1,u*2.2)*fade_io(c.t,c.dur,0,.25),draw)
            x+=f.getlength(w)+f.size*.28;k+=1
    u=prog(c.t,.25,.5)
    if u>0:
        bw=c.W*.5*out_cubic(u);y=top+len(lines)*lh-lh*.35
        c.d.rounded_rectangle((c.W/2-bw/2,y,c.W/2+bw/2,y+10),radius=5,fill=c.acc)

def fmt_num(v,dec):return f'{v:,.{dec}f}'
def c_counter(c,p):
    cx,cy=c.W/2,c.H*.32
    u=prog(c.t,.1,1.1);v=p.value*out_cubic(u)
    s=out_back(prog(c.t,0,.35))
    text=p.prefix+fmt_num(v,p.decimals)
    f=c.fit(p.prefix+fmt_num(p.value,p.decimals)+'  '+p.unit,'black',round(c.W*.2),c.W*.88)
    def draw(d,lay):
        fs=font('black',max(8,f.size*(.7+.3*s)))
        unitf=font('black',max(8,fs.size*.42))
        tw=fs.getlength(text);uw=unitf.getlength(' '+p.unit) if p.unit else 0
        x0=cx-(tw+uw)/2
        c.text(d,(x0,cy),text,fs,c.acc,anchor='lm',stroke=4,stroke_fill=(0,0,0,200))
        if p.unit:c.text(d,(x0+tw+uw/2+8,cy+fs.size*.18),p.unit,unitf,c.white,anchor='mm',stroke=3)
    c.layer(fade_io(c.t,c.dur,.12,.25),draw)
    if p.label:
        lu=prog(c.t,.5,.35)
        c.layer(lu*fade_io(c.t,c.dur,0,.25),lambda d,l:c.text(d,(cx,cy+f.size*.95+(1-out_cubic(lu))*30),p.label.upper(),c.fit(p.label.upper(),'black',round(c.W*.055),c.W*.8),c.white,stroke=3))
    bu=prog(c.t,.35,1.)
    if bu>0:
        bw=c.W*.62;y=cy+f.size*1.6
        c.d.rounded_rectangle((cx-bw/2,y,cx+bw/2,y+18),radius=9,fill=(40,44,52,230))
        c.d.rounded_rectangle((cx-bw/2,y,cx-bw/2+max(18,bw*out_cubic(bu)*min(1,p.value/max(p.value,1))),y+18),radius=9,fill=c.acc)

def c_terminal(c,p):
    W,H=c.W,c.H;w=W*.88;h=W*(.3+.07*len(p.output));cx,cy=W/2,H*.3
    s=out_back(prog(c.t,0,.4))
    box=scaled_box(cx,cy,w,h,.85+.15*s)
    a=fade_io(c.t,c.dur,.15,.25)
    def draw(d,lay):
        d.rounded_rectangle(box,radius=24,fill=(10,12,16,245),outline=c.acc[:3]+(255,),width=3)
        for i,col in enumerate([(255,95,86),(255,189,46),(39,201,63)]):
            d.ellipse((box[0]+W*(.026+i*.031),box[1]+W*.022,box[0]+W*(.044+i*.031),box[1]+W*.04),fill=col+(255,))
        c.text(d,((box[0]+box[2])/2,box[1]+W*.031),p.title,font('bold',W*.028),(170,176,190,255))
        fs=c.fit('$ '+p.command+'_','monob',round(W*.042),w*.88)
        n=int(len(p.command)*clamp((c.t-.45)/max(.3,min(1.6,c.dur*.45))))
        y=box[1]+W*.093
        cursor='_' if int(c.t*3)%2==0 or n<len(p.command) else ' '
        d.text((box[0]+W*.031,y),'$ ',font=fs,fill=c.acc)
        d.text((box[0]+W*.031+fs.getlength('$ '),y),p.command[:n]+cursor,font=fs,fill=(240,242,245,255))
        if n>=len(p.command):
            for i,line in enumerate(p.output):
                lu=prog(c.t,.45+min(1.6,c.dur*.45)+.15+i*.18,.2)
                if lu>0:d.text((box[0]+W*.031,y+(i+1)*fs.size*1.35),line[:60],font=font('mono',fs.size*.85),fill=(150,220,170,int(255*lu)))
    c.glow(box,24,c.acc)
    c.layer(a,draw)

def c_network(c,p):
    W,H=c.W,c.H;cx,cy=W/2,H*.33;R=W*.33
    n=len(p.nodes);a=fade_io(c.t,c.dur,.1,.25)
    pts=[(cx+R*math.cos(-math.pi/2+2*math.pi*i/n),cy+R*.9*math.sin(-math.pi/2+2*math.pi*i/n)) for i in range(n)]
    def draw(d,lay):
        for i,(x,y) in enumerate(pts):
            u=prog(c.t,.35+i*.12,.35)
            if u<=0:continue
            ex,ey=cx+(x-cx)*out_cubic(u),cy+(y-cy)*out_cubic(u)
            d.line((cx,cy,ex,ey),fill=c.acc[:3]+(200,),width=5)
            if u>=1:   # pulse travelling along the connector
                q=((c.t*.9+i*.17)%1)
                d.ellipse((cx+(x-cx)*q-9,cy+(y-cy)*q-9,cx+(x-cx)*q+9,cy+(y-cy)*q+9),fill=(255,255,255,230))
        cs=out_back(prog(c.t,0,.4));cw=W*.36*cs;ch=W*.13*cs
        if cs>0:
            d.rounded_rectangle((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2),radius=int(ch/2),fill=c.acc)
            c.text(d,(cx,cy),p.center,c.fit(p.center,'black',round(W*.045*max(.3,cs)),cw*.86),(12,14,18,255))
        for i,(x,y) in enumerate(pts):
            u=prog(c.t,.55+i*.12,.35)
            if u<=0:continue
            s=out_back(u);bw=W*.27*s;bh=W*.1*s
            d.rounded_rectangle((x-bw/2,y-bh/2,x+bw/2,y+bh/2),radius=int(max(2,bh/2.6)),fill=(16,20,26,245),outline=c.acc,width=3)
            c.text(d,(x,y),p.nodes[i],c.fit(p.nodes[i],'bold',round(W*.036*max(.3,s)),bw*.86),c.white)
    c.layer(a,draw)

def c_workflow(c,p):
    W,H=c.W,c.H;n=len(p.steps);a=fade_io(c.t,c.dur,.1,.25)
    top=H*.13;gap=(H*.5)/n;bw,bh=W*.66,gap*.62
    def draw(d,lay):
        if p.title:c.text(d,(W/2,top-10),p.title.upper(),c.fit(p.title.upper(),'black',round(W*.05),W*.86),c.white,stroke=3)
        for i,st in enumerate(p.steps):
            u=prog(c.t,.15+i*.35,.35);s=out_back(u)
            if u<=0:continue
            y=top+60+i*gap+bh/2;x=W/2+(1-out_cubic(u))*-80
            d.rounded_rectangle((x-bw/2,y-bh/2,x+bw/2,y+bh/2),radius=22,fill=(16,20,26,245),outline=c.acc,width=3)
            d.ellipse((x-bw/2+20,y-bh*.3,x-bw/2+20+bh*.6,y+bh*.3),fill=c.acc)
            c.text(d,(x-bw/2+20+bh*.3,y),str(i+1),font('black',bh*.32),(12,14,18,255))
            c.text(d,(x-bw/2+bh*.95,y),st,c.fit(st,'bold',round(bh*.34),bw-bh*1.2),c.white,anchor='lm')
            if i<n-1:
                au=prog(c.t,.35+i*.35,.25)
                if au>0:
                    y1=y+bh/2+6;y2=y1+(gap-bh-12)*out_cubic(au)
                    d.line((W/2,y1,W/2,y2),fill=c.acc,width=6)
                    if au>=1:d.polygon([(W/2-14,y2-6),(W/2+14,y2-6),(W/2,y2+10)],fill=c.acc)
    c.layer(a,draw)

def c_features(c,p):
    W,H=c.W,c.H;n=len(p.items);a=fade_io(c.t,c.dur,.1,.25)
    top=H*.12;rowh=min(W*.13,(H*.5)/n)
    def draw(d,lay):
        y0=top
        if p.title:
            c.text(d,(W/2,y0),p.title.upper(),c.fit(p.title.upper(),'black',round(W*.055),W*.86),c.white,stroke=3);y0+=rowh*.9
        for i,it in enumerate(p.items):
            u=prog(c.t,.12+i*.22,.3)
            if u<=0:continue
            x=W*.09+(1-out_cubic(u))*W*.4;y=y0+i*rowh*1.12;w=W*.82
            first=i==0
            d.rounded_rectangle((x,y,x+w,y+rowh),radius=18,fill=c.acc if first else (18,22,28,240),outline=None if first else c.acc[:3]+(150,),width=2)
            ink=(12,14,18,255) if first else c.white
            d.ellipse((x+22,y+rowh*.28,x+22+rowh*.44,y+rowh*.72),fill=ink if first else c.acc)
            d.line((x+22+rowh*.1,y+rowh*.5,x+22+rowh*.2,y+rowh*.6,x+22+rowh*.34,y+rowh*.38),fill=c.acc if first else (12,14,18,255),width=5)
            c.text(d,(x+rowh*.8,y+rowh/2),it,c.fit(it,'bold',round(rowh*.4),w-rowh),ink,anchor='lm')
    c.layer(a,draw)

def c_progress(c,p):
    W,H=c.W,c.H;cx=W/2;y=H*.34;bw=W*.8;a=fade_io(c.t,c.dur,.1,.25)
    u=out_cubic(prog(c.t,.3,1.));v=p.start+(p.value-p.start)*u
    def draw(d,lay):
        c.text(d,(cx,y-W*.16),p.label.upper(),c.fit(p.label.upper(),'black',round(W*.06),W*.86),c.white,stroke=3)
        d.rounded_rectangle((cx-bw/2,y-30,cx+bw/2,y+30),radius=30,fill=(30,34,42,240),outline=(70,76,88,255),width=3)
        col=(229,57,53,255) if v>85 else c.acc
        d.rounded_rectangle((cx-bw/2+6,y-24,cx-bw/2+6+max(48,(bw-12)*v/100),y+24),radius=24,fill=col)
        c.text(d,(cx,y+W*.12),f'{v:.0f}%',font('black',round(W*.1)),col,stroke=3)
        if p.caption:c.text(d,(cx,y+W*.23),p.caption,c.fit(p.caption,'bold',round(W*.04),W*.86),(210,214,222,255))
    c.layer(a*out_cubic(prog(c.t,0,.25)),draw)

def c_repo(c,p):
    W,H=c.W,c.H;cx,cy=W/2,H*.32;w,h=W*.86,W*.46;u=W/100
    s=out_back(prog(c.t,0,.4));a=fade_io(c.t,c.dur,.12,.25)
    box=scaled_box(cx,cy,w,h,.8+.2*s)
    def draw(d,lay):
        d.rounded_rectangle(box,radius=int(2.6*u),fill=(13,17,23,248),outline=(48,54,61,255),width=max(2,int(.3*u)))
        x0,y0=box[0]+4*u,box[1]+4*u;bh=box[3]-box[1]
        d.ellipse((x0,y0,x0+7*u,y0+7*u),fill=(240,246,252,255));d.ellipse((x0+1.4*u,y0+1.4*u,x0+5.6*u,y0+5.6*u),fill=(13,17,23,255))
        c.text(d,(x0+9.5*u,y0+3.5*u),p.repo,c.fit(p.repo,'bold',round(4.5*u),w-17*u),(88,166,255,255),anchor='lm')
        if p.description:c.text(d,(x0,box[1]+bh*.52),p.description,c.fit(p.description,'regular',round(3.4*u),w-8*u),(201,209,217,255),anchor='lm')
        su=prog(c.t,.45,.3)
        if p.stars and su>0:
            c.text(d,(x0,box[1]+bh*.8),'Stars '+p.stars,font('bold',round(4*u*(.7+.3*out_back(su)))),(227,179,65,int(255*min(1,su))),anchor='lm')
    c.glow(box,int(2.6*u),c.acc,14)
    c.layer(a,draw)

def c_compare(c,p):
    W,H=c.W,c.H;a=fade_io(c.t,c.dur,.1,.25);w,h=W*.4,W*.5;y=H*.33
    def panel(d,x,label,value,col,u):
        s=out_back(u);box=scaled_box(x,y,w,h,.8+.2*s)
        d.rounded_rectangle(box,radius=26,fill=(16,20,26,245),outline=col,width=4)
        c.text(d,(x,box[1]+60),label.upper(),c.fit(label.upper(),'black',round(W*.04),w*.86),(200,204,212,255))
        c.text(d,(x,y+20),value,c.fit(value,'black',round(W*.085),w*.86),col,stroke=2)
    def draw(d,lay):
        u1=prog(c.t,.05,.35);u2=prog(c.t,.55,.35)
        if u1>0:panel(d,W*.27,p.beforeLabel,p.before,(229,57,53,255),u1)
        au=prog(c.t,.35,.25)
        if au>0:
            x1=W*.47;x2=x1+W*.06*out_cubic(au);d.line((x1,y,x2,y),fill=c.white,width=8)
            if au>=1:d.polygon([(x2,y-16),(x2,y+16),(x2+20,y)],fill=c.white)
        if u2>0:panel(d,W*.73,p.afterLabel,p.after,c.acc,u2)
    c.layer(a,draw)

def c_cta(c,p):
    W,H=c.W,c.H;cx=W/2;y=H*.1;a=fade_io(c.t,c.dur,.1,.2)
    s=out_back(prog(c.t,0,.35))
    def draw(d,lay):
        f=font('black',round(W*.05*(.6+.4*s)));tw=f.getlength(p.action)
        red=(229,45,39,255) if p.action!='COMMENT' else c.acc
        d.rounded_rectangle((cx-tw/2-50,y-f.size*.85,cx+tw/2+50,y+f.size*.85),radius=int(f.size*.85),fill=red)
        c.text(d,(cx,y),p.action,f,(255,255,255,255) if p.action!='COMMENT' else (12,14,18,255))
        bu=prog(c.t,.18,.35)
        if p.brand and bu>0:
            c.text(d,(cx,y+W*.13+(1-out_cubic(bu))*30),p.brand,c.fit(p.brand,'black',round(W*.095),W*.82),c.acc,stroke=4)
        lu=prog(c.t,.35,.35)
        if p.line and lu>0:c.text(d,(cx,y+W*.23),p.line,c.fit(p.line,'bold',round(W*.042),W*.86),(255,255,255,int(255*lu)),stroke=3)
    c.layer(a,draw)

def c_callout(c,p):
    W,H=c.W,c.H;x0,y0,x1,y1=[v*(W if i%2==0 else H) for i,v in enumerate(p.box)]
    u=prog(c.t,.15,.45);a=fade_io(c.t,c.dur,0,.25)
    def draw(d,lay):
        per=2*((x1-x0)+(y1-y0));L=per*out_cubic(u)
        pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)];left=L
        for (ax,ay),(bx,by) in zip(pts,pts[1:]):
            seg=math.hypot(bx-ax,by-ay)
            if left<=0:break
            q=min(1,left/seg);d.line((ax,ay,ax+(bx-ax)*q,ay+(by-ay)*q),fill=c.acc,width=7);left-=seg
        if p.label and u>=1:
            lu=prog(c.t,.6,.25);f=font('black',round(W*.032));tw=f.getlength(p.label)
            ly=y0-f.size*1.2 if y0>H*.15 else y1+f.size*1.2
            d.rounded_rectangle((x0,ly-f.size*.75,x0+tw+40,ly+f.size*.75),radius=int(f.size*.75),fill=c.acc[:3]+(int(255*lu),))
            c.text(d,(x0+20+tw/2,ly),p.label,f,(12,14,18,int(255*lu)))
    c.glow((x0,y0,x1,y1),8,c.acc,10) if u>=1 else None
    c.layer(a,draw)

REGISTRY={
 'headline':(Headline,c_headline,'overlay'),'counter':(Counter,c_counter,'scene'),'terminal':(Terminal,c_terminal,'scene'),
 'agent_network':(Network,c_network,'scene'),'workflow':(Workflow,c_workflow,'scene'),'feature_list':(Features,c_features,'scene'),
 'progress':(Progress,c_progress,'scene'),'github_card':(Repo,c_repo,'scene'),'before_after':(Compare,c_compare,'scene'),
 'cta':(Cta,c_cta,'overlay'),'callout':(Callout,c_callout,'overlay'),
}
def schema_summary():
    return {k:dict(props=v[0].model_json_schema()['properties'],placement=v[2]) for k,v in REGISTRY.items()}
def validate(name,props):
    if name not in REGISTRY:raise ValueError('Unknown component '+name)
    return REGISTRY[name][0].model_validate(props)

@lru_cache(maxsize=4)
def _backdrop(w,h,canvas,accent):
    import numpy as np
    from PIL import Image
    y,x=np.mgrid[0:h,0:w].astype(np.float32)
    bg=np.array(rgb(canvas)[:3],np.float32)*.8
    ac=np.array(rgb(accent)[:3],np.float32)
    glow=np.exp(-(((x-w*.5)/(w*.75))**2+((y-h*.3)/(h*.32))**2))[...,None]*.20
    cool=np.exp(-(((x-w*.05)/(w*.6))**2+((y-h*.95)/(h*.35))**2))[...,None]*np.array([20,60,120],np.float32)*.35
    img=np.clip(bg*(1-glow)+ac*glow+cool,0,255)
    vig=1-.45*(((x-w/2)/(w*.75))**2+((y-h/2)/(h*.75))**2)[...,None]
    img=np.clip(img*np.clip(vig,.35,1),0,255).astype(np.uint8)
    a=np.full((h,w,1),255,np.uint8)
    return Image.fromarray(np.concatenate([img,a],2),'RGBA')
def backdrop(w,h,theme):return _backdrop(w,h,theme.get('canvas','#0D1218'),theme['accent'])
def ambient(c,base):
    """Dedicated scene background: gradient + drifting grid dots, faded in/out over the footage."""
    a=fade_io(c.t,c.dur,.16,.2)
    if a<=0:return
    lay=base.copy()
    from PIL import ImageDraw
    d=ImageDraw.Draw(lay);step=c.W/9;off=(c.t*step*.25)%step
    for gy in range(-1,int(c.H/step)+2):
        for gx in range(0,10):
            x=gx*step+(step/2 if gy%2 else 0);y=gy*step+off
            r=max(1,c.W/360)
            d.ellipse((x-r,y-r,x+r,y+r),fill=c.acc[:3]+(38,))
    if a<1:lay.putalpha(lay.getchannel('A').point(lambda v:int(v*a)))
    c.img.alpha_composite(lay)

def render(name,props,W,H,fps,dur,theme,folder,check=lambda:None):
    """Render a component to an alpha .mov (qtrle). Cached by content hash. Returns path."""
    model=validate(name,props)
    key=hashlib.sha256(json.dumps([6,name,model.model_dump(),W,H,fps,round(dur,3),theme],sort_keys=True).encode()).hexdigest()[:24]
    target=Path(folder)/f'mg_{name}_{key}.mov'
    if target.exists():return target
    tmp=target.with_suffix('.tmp.mov')
    frames=max(1,round(dur*fps))
    # Render at a reduced scale and let FFmpeg upscale: keeps CPU/RAM bounded on 8 GB machines.
    sc=.5 if W*H>1280*720 else 1.
    w,h=int(W*sc)//2*2,int(H*sc)//2*2
    proc=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-r',str(fps),'-i','-',
                           '-vf',f'scale={W}:{H}:flags=lanczos','-c:v','qtrle','-pix_fmt','argb',str(tmp)],stdin=subprocess.PIPE,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        fn=REGISTRY[name][1]
        scene=REGISTRY[name][2]=='scene'
        base=backdrop(w,h,theme) if scene else None
        for i in range(frames):
            if i%15==0:check()
            c=Ctx(w,h,i/fps,dur,theme)
            if scene:ambient(c,base)
            fn(c,model)
            proc.stdin.write(c.img.tobytes())
        proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError('Motion graphics encode failed for '+name)
    except BaseException:
        proc.kill();tmp.unlink(missing_ok=True);raise
    tmp.replace(target)
    return target
