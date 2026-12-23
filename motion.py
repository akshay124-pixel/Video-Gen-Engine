"""Vector typography and diagrams compiled to timed libass primitives."""
import re,capsules
from typing import Literal
from pydantic import Field
from timeline import Span,ordered

class Cue(Span):
    kind:Literal['diagram','terminal','cards','stat']
    labels:list[str]=Field(min_length=1,max_length=3)
    y:float=Field(ge=.1,le=.8)
    layer:int=Field(default=3,ge=1,le=8)
    entrance:int=Field(ge=50,le=500)
    exit:int=120
    color:str
    font:str
    width:float=Field(default=.78,le=.86)
    curve:Literal['spring','ease']='spring'

def shots(p):return p.get('sequence',{}).get('shots',[])
def shot_at(p,t):
    return next((x for x in shots(p) if x['first']<=t*p['render']['fps']<x['first']+x['frames']),None)
def caption_y(p,s,t):
    if any(x['placement']=='scene' and x['start']-.05<=t<x['end'] for x in p.get('scenes',[])):return .80 if p['size'][1]>p['size'][0] else .86
    shot=shot_at(p,t)
    if shot and p['size'][1]>p['size'][0]:
        live=shot.get('support') and shot['supportDelay']<=t-shot['first']/p['render']['fps']+.05
        if live and shot['layout'] in ('stack','split'):return .5
        if live and shot['layout'] in ('circle','rounded'):return .625 if s.anchor=='lower' else .775
        if shot['layout']=='screen':return .79
    return s.position/100
UNITS={'gb':'GB','mb':'MB','tb':'TB','%':'%','percent':'%','x':'X','k':'K','lakh':'LAKH','crore':'CRORE','hours':'HOURS','minutes':'MIN','min':'MIN','seconds':'SEC','din':'DIN','saal':'SAAL','rupees':'₹','agents':'AGENTS','users':'USERS'}
def solo(p,a,b):
    """True when no support/screen shot overlaps [a,b): cues sit on presenter-only footage."""
    f=p['render']['fps']
    return not any(x.get('support') and x['first']/f<b and (x['first']+x['frames'])/f>a for x in shots(p))

def cues(p,opt):
    s=opt.style
    kinds=p['brief']['graphics']
    if not opt.intensity or not s.reference:return []
    events=[]
    words=p['words']
    portrait=p['size'][1]>p['size'][0]
    # Stat cards: a spoken number with an optional unit ("14.57 GB", "50 percent", "8 agents").
    for i,w in enumerate(words):
        m=re.fullmatch(r'[₹$]?(\d+(?:[.,]\d+)?)(%|x|k)?[.,!?]?',w['text'].lower())
        if not m:continue
        unit=(m[2] or '').lower()
        nxt=words[i+1]['text'].lower().strip('.,!?') if i+1<len(words) else ''
        if not unit and nxt in UNITS:unit=nxt
        if not unit or float(m[1].replace(',',''))<2:continue
        label=m[1]+' '+UNITS.get(unit,unit.upper())
        a=max(0,w['start']-.05);b=min(p['duration'],a+2.2)
        if s.outro and p['duration']>4:b=min(b,p['duration']-2.3)
        if b-a<.8 or (portrait and not solo(p,a,b)):continue
        if events and a<events[-1].end+.5:continue
        events.append(Cue(start=a,end=b,kind='stat',labels=[label.strip()],y=.2,entrance=s.entry,color=s.accent,font=s.font,curve='spring'))
    if kinds:
        terms=p['brief']['visualOpportunities']
        for i,w in enumerate(words):
            key=w['text'].strip('.,!?।')
            if key not in terms:continue
            a=max(0,w['start']-.12)
            if events and a-max(e.start for e in events)<max(3,s.rhythm*75/opt.intensity):continue
            b=min(p['duration'],a+min(3.,s.rhythm*.82))
            if s.outro and p['duration']>4:b=min(b,p['duration']-2.3)
            if b-a<.7 or any(e.start<b and e.end>a for e in events):continue
            if portrait and not solo(p,a,b):continue
            labels=list(dict.fromkeys(x['text'].strip('.,!?।') for x in words[i:] if x['start']<b+1 and x['text'].strip('.,!?।') in terms))[:3]
            mode=kinds[0]
            if mode=='diagram' and len(labels)<2:mode='cards'
            y=.19 if portrait else (.145 if caption_y(p,s,a)>.33 else .68)
            events.append(Cue(start=a,end=b,kind=mode,labels=labels,y=y,entrance=s.entry,color=s.accent,font=s.font,curve='ease' if s.animation=='fade' else 'spring'))
    events.sort(key=lambda q:q.start)
    ordered(events,p['duration'])
    if events:
        p['overlays']=[o for o in p['overlays'] if o['type']=='cta' or not any(q.start<o['end'] and q.end>o['start'] for q in events)]
    return [q.model_dump() for q in events]

FILLER=set('toh to aur ki ka ke ko hai hain tha thi the main maine mein ye yeh wo woh us is jo se par bhi hi na nahi kya kaise ek apne apni aap hum mujhe humko ab bas jaise so and the a an is it that this of to in on for with i you we my your our it\'s was were be have has do did um uh okay ok basically matlab kiya kiye karo karna karte karta kar diya diye hua hui hota hoti jiska jiski jinka naam banaya banayi banao bana dekho dekhiye chahiye raha rahe rahi wala wali waala sab kuch koi abhi phir lekin agar yaar bhai daa tha'.split())
def phrase(words,limit=4,chars=24):
    out=[]
    for w in words:
        t=w['text'].strip('.,!?।:;"\'')
        if not t or t.lower() in FILLER or len(t)<2:continue
        if t.lower() in [o.lower() for o in out]:continue
        if sum(len(o)+1 for o in out)+len(t)>chars:break
        out.append(t)
        if len(out)>=limit:break
    return out

def chapters(p,opt):
    """Numbered chapter pills over each run of screen/support shots, titled from its speech."""
    if not opt.chapters or not opt.style.reference or p['size'][1]<=p['size'][0]:return []
    f=p['render']['fps'];runs=[]
    for x in shots(p):
        if not x.get('support'):continue
        a=x['first']/f+x['supportDelay'];b=a+x['supportDuration']
        if runs and a-runs[-1][1]<.1 and runs[-1][2]==x['support']:runs[-1][1]=b
        else:runs.append([a,b,x['support']])
    out=[]
    end=p['duration']-(2.3 if opt.style.outro and p['duration']>4 else 0)
    hook=hookline(p,opt)
    for a,b,_ in runs:
        b=min(b,end)
        if hook and a<hook['end']+.1:a=hook['end']+.1
        if b-a<1.2:continue
        words=[w for w in p['words'] if a-.3<=w['start']<b]
        title=phrase(words,4,22)
        if not title:continue
        text=' '.join(title)
        text=text[0].upper()+text[1:]
        out.append(dict(start=round(a+.08,3),end=round(b,3),number=len(out)+1,text=text))
    return out

def hookline(p,opt):
    """Uppercase opening title from the first spoken clause (AgentsRoom-style)."""
    if not opt.style.hook or not opt.style.reference or not opt.intensity:return None
    words=[w for w in p['words'] if w['start']<3.2]
    title=phrase(words,4,20)
    if len(title)<2:return None
    end=min(2.3,p['duration']*.4)
    first=shots(p)[0] if shots(p) else None
    if first and first['frames']/p['render']['fps']>1.2:end=min(end,first['frames']/p['render']['fps'])
    return dict(start=0.,end=round(end,3),text=' '.join(title).upper())

def sfx_cues(p,opt):
    """Procedural SFX placement: whoosh into layout changes, pop on graphic entrances."""
    f=p['render']['fps'];cues=[];prev=None
    for x in shots(p):
        t=x['first']/f+(x['supportDelay'] if x.get('support') else 0)
        layout=(x['layout'] if x.get('support') else 'main')
        if prev is not None and layout!=prev and t>.2:cues.append((round(max(0,t-.18),3),'whoosh'))
        prev=layout
    for sc in p.get('scenes',[]):
        if sc['placement']=='scene' and sc['start']>.25:cues.append((round(sc['start']-.15,3),'whoosh'))
        cues.append((round(sc['start']+.12,3),'pop'))
    for c in p.get('chapters',[]):cues.append((c['start'],'pop'))
    for g in p.get('graphics',[]):cues.append((g['start'],'pop'))
    if p.get('hook'):cues.append((0.05,'hit'))
    for o in p.get('overlays',[]):
        if o['type']=='cta':cues.append((o['start'],'pop'))
    cues.sort()
    kept=[]
    for t,k in cues:
        if kept and t-kept[-1][0]<.35:continue
        kept.append((t,k))
    return kept[:48]

def tracks(p,opt):
    fps=opt.fps
    video=shots(p) or [dict(first=0,frames=round(p['duration']*fps),layout='source')]
    return dict(main=video,secondary=[s for s in video if s.get('support')],facecam=[s for s in video if s['layout'] in ('circle','stack','split','rounded')],
                screen=[s for s in video if s.get('support') or s['layout']=='screen'],assets=p['broll'],motion=p['graphics'],text=p['overlays'],
                captionGroups=p['captions'],voice=[dict(first=s['first'],frames=s['frames'],fadeMs=9) for s in video],
                music=opt.music,sfx=opt.sfx,branding=opt.style.brand,transitions=p['transitions'])

def compile_ass(p,clock):
    W,H=p['size']
    out=[]
    for number,item in enumerate(p['graphics'],1):
        cue=Cue(**item)
        end=cue.end
        color='&H'+cue.color[5:7]+cue.color[3:5]+cue.color[1:3]+'&'
        Y=round(H*cue.y)
        width=min(W*cue.width,H*.77)
        if H<=W and p['render']['style']['anchor']!='lower' and any(s['layout'] in ('circle','rounded') and s['first']/p['render']['fps']<cue.end and (s['first']+s['frames'])/p['render']['fps']>cue.start for s in shots(p)):
            width=min(width,W*.48)
            X=round(W*(.67 if p['render']['style']['anchor']=='left' else .33))
        else:X=W//2
        unit=max(10,round(width*.075))
        def emit(delay,x,y,body,style,z=0):
            a=cue.start+delay
            if a>=end-.09:return
            tags=rf'\pos({round(x)},{round(y)})\bord0\shad0\fad(55,{cue.exit})'
            out.append(f'Dialogue: {cue.layer+z},{clock(a)},{clock(end)},Main,,0,0,0,,{{'+tags+style+'}'+body+'\n')
        def rect(delay,x,y,w,h,ink,z=0,extra=''):
            w,h=max(1,round(w)),max(1,round(h))
            r=min(h//3,w//4,12)
            path=f'm {r} 0 l {w-r} 0 b {w} 0 {w} 0 {w} {r} l {w} {h-r} b {w} {h} {w} {h} {w-r} {h} l {r} {h} b 0 {h} 0 {h} 0 {h-r} l 0 {r} b 0 0 0 0 {r} 0'
            emit(delay,x,y,path,rf'\1c{ink}{extra}\p1',z)
        spring=rf'\fscx88\fscy88\t(0,{cue.entrance},\fscx104\fscy104)\t({cue.entrance},{cue.entrance+95},\fscx100\fscy100)' if cue.curve=='spring' else rf'\fscx85\t(0,{cue.entrance},\fscx100)'
        dark='&H191410&'
        profile=p['render']['style']['reference']
        if cue.kind=='stat':
            # Mole-style result card: huge accent number, uppercase label, accent meter.
            big=round(W*.15);label=cue.labels[0]
            num,_,unit=label.partition(' ')
            pop=r'\fscx70\fscy70\t(0,170,\fscx108\fscy108)\t(170,260,\fscx100\fscy100)'
            emit(0,X,Y,num,rf'\fnArial Black\fs{big}\1c{color}\3c&H000000&\bord3\shad0\blur0.6'+pop,2)
            if unit:emit(.12,X,Y+big*.78,unit,rf'\fnArial Black\fs{round(big*.32)}\1c&HFFFFFF&\bord2\3c&H000000&'+pop,2)
            bar=W*.56
            rect(.2,X,Y+big*1.25,bar,10,'&H302A26&',0)
            rect(.24,X-bar*.5+bar*.36,Y+big*1.25,bar*.72,10,color,1,rf'\fscx4\t(0,600,\fscx100)')
            continue
        if profile=='AgentsRoom' and cue.kind=='cards':
            label=str(number)+'   '+cue.labels[0]
            span=min(width,unit*(3+len(label)*.63))
            rect(0,X,Y,span+5,unit*1.62,color,0,spring)
            rect(0,X,Y,span,unit*1.62-5,dark,1,spring)
            emit(.04,X,Y,label,rf'\fs{unit}'+spring,2)
            emit(.16,X+span*.48,Y+unit*.97,'m 0 0 l 28 7 18 12 39 31 33 37 12 16 7 26',rf'\1c{color}\fscx56\fscy56\t(0,180,\fscx100\fscy100)\p1',3)
        elif profile=='Mole' and cue.kind=='cards' and len(cue.labels)>1:
            for i,t in enumerate(cue.labels):
                # Keep the evidence visible. Use a reserved strip above the screen.
                span=width/len(cue.labels)
                x=X+(i-(len(cue.labels)-1)*.5)*span
                rect(i*.16,x,Y,span*.95,unit*1.18,color if i==0 else dark,0,spring)
                ink=dark if i==0 else '&HFFFFFF&'
                fs=min(unit*.84,span*1.25/max(len(t),1))
                emit(i*.16,x,Y,t,rf'\fs{fs:.1f}\1c{ink}'+spring,1)
        elif cue.kind=='diagram':
            n=len(cue.labels)
            rect(.04,X,Y,width*.72,4,color,0,r'\fscx2\t(0,520,\fscx100)')
            for i,t in enumerate(cue.labels):
                x=X+width*.72*(i/(n-1)-.5)
                span=width*.32
                rect(i*.14,x,Y,span,unit*1.56,color,1,spring+r'\blur3')
                rect(i*.14,x,Y,span-5,unit*1.56-5,dark,2,spring)
                emit(i*.14,x,Y,t,rf'\fs{int(min(unit*.96,span*1.35/len(t)))}'+spring,3)
        else:
            terminal=cue.kind=='terminal'
            label=cue.labels[0]
            width=min(width,unit*(4+len(label)*.85))
            rect(0,X,Y,width+6,unit*1.8+6,color,0,spring+r'\blur5')
            rect(0,X,Y,width,unit*1.8,dark,1,spring)
            if terminal:
                emit(0,X-width*.37,Y,'>',rf'\fnConsolas\fs{unit}\1c{color}',2)
                for k,ch in enumerate(label):
                    emit(.05+k*.042,X+(k-(len(label)-1)/2)*unit*.49,Y,ch,rf'\fnConsolas\fs{unit}',2)
                rect(.15,X+width*.39,Y,unit*.27,unit*.9,color,2)
            else:
                emit(0,X,Y,label,rf'\fs{unit}\1c{color}'+spring,2)
                rect(.08,X,Y+unit*.86,width*.74,4,color,2,rf'\fscx2\t(0,{int((end-cue.start)*900)},\fscx100)')
    return ''.join(out)


def ass_color(h):return '&H'+h[5:7]+h[3:5]+h[1:3]+'&'
def compile_extras(p,clock,opt):
    """Chapter pills, hook title and CTA lockup for reference (DNA) styles."""
    st=opt.style
    if not st.reference:return ''
    W,H=p['size']
    out=[]
    acc=ass_color(st.accent);dark='&H120F0C&';white='&HFFFFFF&'
    def ev(layer,a,b,tags,body):
        if b-a>=.05:out.append(f'Dialogue: {layer},{clock(a)},{clock(b)},Main,,0,0,0,,{{{tags}}}{body}\n')
    def rr(w,h,r):
        w,h=round(w),round(h);r=min(r,h//2,w//2)
        return f'm {r} 0 l {w-r} 0 b {w} 0 {w} 0 {w} {r} l {w} {h-r} b {w} {h} {w} {h} {w-r} {h} l {r} {h} b 0 {h} 0 {h} 0 {h-r} l 0 {r} b 0 0 0 0 {r} 0'
    def circ(d):
        k=d*.5523/2;r=d/2
        return f'm {r} 0 b {r+k} 0 {d} {r-k} {d} {r} b {d} {r+k} {r+k} {d} {r} {d} b {r-k} {d} 0 {r+k} 0 {r} b 0 {r-k} {r-k} 0 {r} 0'
    def width(text,font,fs):
        try:
            f,sc=capsules.metrics(font,fs)
            return f.getlength(text)*sc
        except Exception:return len(text)*fs*.6
    heavy='Arial Black'
    # Chapter pills: accent outline, number disc, white label; slide in from the left.
    for c in p.get('chapters',[]):
        fs=round(W*.033);hgt=round(fs*1.75);pad=round(fs*.55)
        disc=hgt-14
        tw=width(c['text'],'Arial',fs)
        pw=pad+disc+pad*.8+tw+pad*1.2
        x=round(W*.065);lower=st.anchor=='lower'
        y=round(H*(.036 if lower else .052))
        def mv(px,py,an=7):return rf'\an{an}\move({px-20:.0f},{py:.0f},{px:.0f},{py:.0f},0,240)\fad(140,160)'
        a,b=c['start'],c['end']
        ev(6,a,b,mv(x-3,y-3)+rf'\bord0\shad0\1c{acc}\p1',rr(pw+6,hgt+6,hgt//2+3))
        ev(7,a,b,mv(x,y)+rf'\bord0\shad0\1c{dark}\1a&H18&\p1',rr(pw,hgt,hgt//2))
        ev(8,a,b,mv(x+7,y+7)+rf'\bord0\shad0\1c{acc}\p1',circ(disc))
        ev(9,a,b,mv(x+7+disc/2,y+hgt/2,5)+rf'\fn{heavy}\fs{round(fs*.92)}\bord0\shad0\1c{dark}',str(c['number']))
        ev(9,a,b,mv(x+7+disc+pad*.8,y+hgt/2,4)+rf'\fnArial\b1\fs{fs}\bord0\shad0\1c{white}',c['text'])
    hook=p.get('hook')
    if hook:
        text=hook['text'];fs=round(W*.078)
        while fs>W*.045 and width(text,heavy,fs)>W*.80:fs-=2
        y=round(H*.075)
        pop=r'\fscx72\fscy72\t(0,200,\fscx106\fscy106)\t(200,300,\fscx100\fscy100)'
        ev(10,hook['start'],hook['end'],rf'\an5\pos({W//2},{y})\fn{heavy}\fs{fs}\1c{white}\3c&H000000&\bord{max(3,round(fs*.07))}\shad2\4c&H000000&\fad(0,180)'+pop,text)
        bw=min(W*.86,width(text,heavy,fs))
        ev(9,hook['start']+.15,hook['end'],rf'\an5\pos({W//2},{round(y+fs*.72)})\bord0\shad0\1c{acc}\fscx3\t(0,320,\fscx100)\fad(0,180)\p1',rr(bw,max(6,fs*.09),3))
    for o in p.get('overlays',[]):
        if o['type']!='cta':continue
        a,b=o['start'],o['end']
        brand=st.brand.strip();outro=o['text']
        y=round(H*.085);cx=W//2
        sub='SUBSCRIBE' if not brand else 'SUBSCRIBE'
        fs=round(W*.042);pw=width(sub,heavy,fs)+fs*1.6;ph=fs*1.7
        pop=r'\fscx60\fscy60\t(0,180,\fscx108\fscy108)\t(180,280,\fscx100\fscy100)'
        ev(11,a,b,rf'\an5\pos({cx},{y})\bord0\shad3\4c&H000000&\4a&H80&\1c&H272DE5&\fad(80,160)'+pop+r'\p1',rr(pw,ph,ph//2))
        ev(12,a,b,rf'\an5\pos({cx},{y})\fn{heavy}\fs{fs}\bord0\shad0\1c{white}\fad(80,160)'+pop,sub)
        if brand:
            bf=round(W*.085)
            while bf>W*.05 and width(brand,heavy,bf)>W*.8:bf-=2
            ev(11,a+.12,b,rf'\an5\pos({cx},{round(y+ph*.5+bf*.62)})\fn{heavy}\fs{bf}\1c{acc}\3c&H000000&\bord{max(3,round(bf*.06))}\shad0\fad(120,160)'+pop,brand)
            ly=round(y+ph*.5+bf*1.25+fs*.5)
        else:ly=round(y+ph*.5+fs*.9)
        if outro:ev(11,a+.25,b,rf'\an5\pos({cx},{ly})\fnArial\b1\fs{round(fs*.8)}\1c{white}\3c&H000000&\bord3\shad0\fad(160,160)',outro)
    return ''.join(out)
