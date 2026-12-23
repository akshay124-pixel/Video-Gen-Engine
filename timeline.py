import re
from intelligence import choose,romanize
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False,strict=True)

class Style(Strict):
    version:int=Field(default=1,ge=1)
    reference:str=Field(default='',max_length=60)
    captionSize:int=Field(default=71,ge=45,le=100)
    centerY:float=Field(default=.18,ge=.13,le=.78)
    faceSize:int=Field(default=27,ge=16,le=36)
    anchor:Literal['right','left','lower']='right'
    layout:Literal['auto','stack','circle','rounded','split','screen']='auto'
    marker:Literal['ink','block','violet']='ink'
    canvas:str=Field(default='#10131D',pattern='^#[0-9A-Fa-f]{6}$')
    rhythm:float=Field(default=4.,ge=.5,le=3600)
    entry:int=Field(default=100,ge=50,le=500)
    motion:Literal['auto','diagram','terminal','cards','off']='auto'
    name:str=Field(min_length=1,max_length=48)
    accent:str=Field(pattern='^#[0-9A-Fa-f]{6}$')
    font:Literal['Segoe UI','Bahnschrift','Arial','Nirmala UI','Arial Black','Segoe UI Black']='Segoe UI'
    zoom:float=Field(default=.04,ge=0,le=.12)
    interval:int=Field(default=10,ge=4,le=120)
    animation:Literal['pop','fade','none']='pop'
    caption:Literal['active','clean','off']='active'
    position:int=Field(default=72,ge=20,le=76)
    background:Literal['blur','ink']='blur'
    pause:float=Field(default=.85,ge=.55,le=4)
    loudness:int=Field(default=-16,ge=-22,le=-14)
    hook:bool=True
    brand:str=Field(default='',max_length=30)
    outro:str=Field(default='',max_length=44)
    transition:Literal['cut','soft']='soft'

styles=[Style(name=n,accent=c,font=f,zoom=z,interval=i,animation=a,caption=b,background=g,pause=p,loudness=l,hook=h) for n,c,f,z,i,a,b,g,p,l,h in [
('Flagship AI Tech','#79FBD6','Segoe UI',.045,10,'pop','active','blur',.85,-16,True),
('Cinematic Developer','#FFBF81','Bahnschrift',.03,16,'fade','clean','ink',1.1,-18,True),
('Minimal Professional','#D3E6FF','Segoe UI',0.,60,'none','clean','ink',1.25,-17,False),
('Viral Technology Shorts','#E4FF65','Arial',.075,6,'pop','active','blur',.68,-14,True),
('AI Agents Showcase','#BCA2FF','Bahnschrift',.055,8,'fade','active','blur',.8,-16,True),
('Clean Coding Tutorial','#74CBFF','Segoe UI',0.,24,'fade','clean','ink',1.4,-16,False)]]

class Span(Strict):
    start:float=Field(ge=0)
    end:float
    @model_validator(mode='after')
    def valid(self):
        if self.start>=self.end: raise ValueError('Empty or reversed time range')
        return self
class Word(Span):
    text:str=Field(min_length=1,max_length=60,pattern=r'^[^{}\\\x00-\x1f]+$')
    confidence:float=Field(default=1.,ge=0,le=1)
class Placement(Span):
    asset:str=Field(pattern='^[a-f0-9]{32}$')
class Clip(Strict):
    id:str=Field(pattern='^[0-9a-f]{32}$')
    role:Literal['auto','presenter','screen','support','voice','main']='auto'
    start:float=Field(default=0,ge=0,le=3600)
    end:float|None=Field(default=None,gt=0,le=3600)
    speed:float=Field(default=1.,ge=.5,le=2.)
    offset:float=Field(default=0,ge=-60,le=60)
    enabled:bool=True
    focus:float=Field(default=.5,ge=.05,le=.95)
    @model_validator(mode='after')
    def ranges(self):
        if self.end is not None and self.end<=self.start:raise ValueError('Check clip in/out')
        return self

class Options(Strict):
    schemaVersion:Literal[2]=2
    clips:list[Clip]=Field(default_factory=list,max_length=40)
    noFace:bool=False
    style:Style=Field(default_factory=lambda:Style(**__import__('dna').profiles()[0]))
    format:Literal['Short','Reel','Landscape','Preview']='Short'
    fps:Literal[24,25,30,50,60]=30
    mode:Literal['Low','Balanced','Quality']='Low'
    threads:int=Field(default=2,ge=1,le=12)
    gpu:bool=False
    intensity:int=Field(default=65,ge=0,le=100)
    framing:Literal['auto','fit','fill']='auto'
    language:Literal['hinglish','auto','hi','en','off']='hinglish'
    script:Literal['original','roman','devanagari']='roman'
    denoise:bool=False
    cuts:bool=True
    package:bool=True
    autoSfx:bool=True
    chapters:bool=True
    music:str=Field(default='',pattern='^([0-9a-f]{32})?$')
    sfx:str=Field(default='',pattern='^([0-9a-f]{32})?$')
    words:list[Word]|None=Field(default=None,max_length=12000)
    editMode:Literal['quick','flagship','reference']='flagship'
    instructions:str=Field(default='',max_length=1200)
    provider:str=Field(default='',max_length=40,pattern=r'^[A-Za-z0-9 _.-]*$')
    sceneEdits:list[dict]=Field(default_factory=list,max_length=40)
    @property
    def size(self):
        return {'Landscape':(1920,1080),'Preview':(720,1280)}.get(self.format,(1080,1920))

def ordered(items,d):
    last=0.
    for item in items:
        if item.start<last or item.end>d+.001: raise ValueError('Check overlapping or out-of-bounds timestamps')
        last=item.end

terms={x.lower():x for x in 'Claude Codex Gemini React Next.js Node.js MCP API AI Agents Python GitHub ChatGPT OpenAI JavaScript TypeScript Docker VSCode'.split()}
terms.update({'क्लॉड':'Claude','जेमिनी':'Gemini','एआई':'AI','एपीआई':'API','रिएक्ट':'React','पाइथन':'Python','कोडेक्स':'Codex','nextjs':'Next.js','nodejs':'Node.js'})
roman=dict(zip('है हैं आप ये यह और से को में का की के एक नहीं कैसे हम लिए कर सकते आज अब इस क्या तो पर भी चलिए बहुत साथ करना अपने देखिए यहाँ'.split(),
               'hai hain aap ye yeh aur se ko mein ka ki ke ek nahi kaise hum liye kar sakte aaj ab is kya toh par bhi chaliye bahut saath karna apne dekhiye yahan'.split()))
def convert(t,script):
    key=t.lower().strip('.,?!।:;')
    if key in terms: return t.replace(t.strip('.,?!।:;'),terms[key])
    if script=='original': return t
    lex=roman if script=='roman' else {v:k for k,v in roman.items()}
    if key in lex:return t.replace(t.strip('.,?!।:;'),lex[key])
    if script=='roman' and re.search('[ऀ-ॿ]',t):
        # Casual Hinglish spelling reads like the references; ITRANS ("maiM") does not.
        return romanize(t)
    return t

def plan(meta,analysis,words,silences,opt,assets):
    d=meta['duration']
    s=opt.style
    ordered(words,d)
    removed=[]
    # Snap inwards to whole video frames so many cuts do not accumulate sync drift.
    import math
    for a,b in silences:
        a,b=math.ceil((a+.18)*opt.fps)/opt.fps,math.floor((b-.22)*opt.fps)/opt.fps
        # Model word edges can drift slightly into silence. Shrink the cut to them instead of dropping it.
        for w in words:
            if w.start<=a<w.end:a=math.ceil(w.end*opt.fps)/opt.fps
            if w.start<b<=w.end:b=math.floor(w.start*opt.fps)/opt.fps
        if (opt.cuts and b-a>s.pause-.4 and b-a<d-.6 and
            not any(w.start<b and w.end>a for w in words) and len(removed)<150):
            removed.append(Span(start=a,end=b))
    ordered(removed,d)
    kept=[]
    last=0.
    for r in removed:
        kept.append(Span(start=last,end=r.start))
        last=r.end
    kept.append(Span(start=last,end=d))
    duration=round(sum(k.end-k.start for k in kept),4)
    mapped=[]
    for w in words:
        shift=sum(r.end-r.start for r in removed if r.end<=w.start)
        mapped.append(Word(start=round(w.start-shift,4),end=round(w.end-shift,4),text=convert(w.text,opt.script),confidence=w.confidence))
    ordered(mapped,duration)
    groups=[]
    for i,w in enumerate(mapped):
        if not groups or w.start-mapped[i-1].end>.42 or len(groups[-1])>=(3 if s.reference else 4) or sum(len(mapped[j].text)+1 for j in groups[-1])+len(w.text)>(17 if s.reference else 21) or re.search('[.?!।]$',mapped[i-1].text):
            groups.append([])
        groups[-1].append(i)
    keys=[(w.start,w.text.strip('.,?!।:;')) for w in mapped if w.text.strip('.,?!।:;').lower() in terms]
    placements=[]
    for w in mapped:
        if len(placements)>=10 or not opt.intensity or w.start<2 or duration-w.start<1 or placements and w.start<placements[-1].start+s.interval: continue
        for asset in assets:
            if asset['kind'] in ('clip','image') and w.text.lower().strip('.,!?') in asset['tags']:
                placements.append(Placement(start=w.start,end=min(duration,w.start+2.4),asset=asset['id']))
                break
    ordered(placements,duration)
    for k in ('music','sfx'):
        if getattr(opt,k) and not any(a['id']==getattr(opt,k) and a['kind']==k for a in assets):raise ValueError('Missing '+k)
    zoom=s.zoom*opt.intensity/100 if opt.framing=='fill' or (opt.framing=='auto' and analysis['center'] is not None) else 0.
    phrases=[' '.join(mapped[j].text for j in group) for group in groups]
    overlays=[]
    used=False
    if s.hook and keys and opt.intensity:
        keyword,used=choose(list(dict.fromkeys(k for _,k in keys)),mapped)
        overlays.append(dict(start=0,end=min(2.,duration),text=keyword,type='hook'))
    for t,key in keys:
        if opt.intensity>=60 and t>3 and t<duration-2 and (not overlays or t-overlays[-1]['end']>s.interval):
            overlays.append(dict(start=t,end=t+1.45,text=key,type='keyword'))
    if s.outro and duration>4: overlays.append(dict(start=duration-2,end=duration,text=s.outro,type='cta'))
    return dict(mixedScript=bool(re.search('[ऀ-ॿ]',' '.join(phrases)) and re.search('[A-Za-z]',' '.join(phrases))),ollamaUsed=used,source=meta,visualAnalysis=analysis,retained=[k.model_dump() for k in kept],removed=[r.model_dump() for r in removed],
        duration=duration,words=[w.model_dump() for w in mapped],captions=groups,keywords=list(dict.fromkeys(k for _,k in keys)),
        repeatedPhrases=[p for i,p in enumerate(phrases) if i and p==phrases[i-1] and len(p)>10],
        topics=[w.start for i,w in enumerate(mapped) if i and w.start-mapped[i-1].end>.65],
        broll=[p.model_dump() for p in placements],overlays=overlays,motion=s.animation,
        zoom=[dict(time=i,scale=1+(zoom if i%6 else 0)) for i in range(0,int(duration)+1,3)],
        transitions=[dict(time=round(sum(x.end-x.start for x in kept[:i]),4),type=s.transition) for i in range(1,len(kept))],
        audio=['source']+[a for a in (opt.music,opt.sfx) if a],render=opt.model_dump(exclude={'words'}),size=opt.size)
