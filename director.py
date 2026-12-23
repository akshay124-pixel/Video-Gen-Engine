"""Non-destructive edit decisions in output frames. Media IDs never become commands."""
from pathlib import Path
from collections import Counter
from statistics import median
from typing import Literal
import json,math,re,hashlib,shutil
from pydantic import Field,model_validator
from timeline import Clip,Options,Strict,Word,ordered
import engine as e

class Shot(Strict):
    source:str=Field(pattern='^[0-9a-f]{32}$')
    first:int=Field(ge=0)
    frames:int=Field(gt=0)
    sourceIn:float=Field(ge=0)
    sourceOut:float=Field(gt=0)
    speed:float=Field(ge=.5,le=2.)
    focus:float=Field(ge=.05,le=.95)
    support:str=''
    supportIn:float=Field(default=0,ge=0)
    supportDelay:float=Field(default=0,ge=0)
    supportDuration:float=Field(default=0,ge=0)
    layout:Literal['main','screen','circle','stack','rounded','split','voice']
    transition:Literal['cut','fade','soft']
    variant:int=Field(default=0,ge=0,le=10000)
    @model_validator(mode='after')
    def positive(self):
        if self.sourceOut<=self.sourceIn:raise ValueError('Invalid trim')
        return self
class Sequence(Strict):
    version:Literal[2]=2
    fps:Literal[24,25,30,50,60]
    shots:list[Shot]=Field(min_length=1,max_length=360)
    @model_validator(mode='after')
    def contiguous(self):
        cursor=0
        for s in self.shots:
            if cursor!=s.first or abs((s.sourceOut-s.sourceIn)*self.fps/s.speed-s.frames)>.501:raise ValueError('Timeline discontinuity')
            cursor+=s.frames
        if cursor>self.fps*3600:raise ValueError('Maximum combined duration is one hour')
        return self
class Brief(Strict):
    category:str
    topic:str
    audience:str
    opening:str
    structure:list[str]
    talkingPoints:list[str]
    visualOpportunities:list[str]
    footage:list[str]
    graphics:list[str]
    secondsPerBeat:float
    reference:str
    captions:str
    ending:str

def creative(p,opt):
    terms=p['keywords']
    words=[w['text'] for w in p['words']]
    text=' '.join(words)
    agents=bool(re.search(r'\b(agent[s]?|workflow|automation|mcp)\b',text,re.I))
    code=bool(re.search(r'\b(api|python|react|node.js|codex|code|terminal|git)\b',text,re.I))
    mode='diagram' if agents else 'terminal' if code else 'cards'
    if opt.style.motion!='auto':mode=opt.style.motion
    topics=terms or [w.strip('.,!?') for w in words if len(w)>4][:3]
    points=[x.strip() for x in re.split(r'(?<=[?!।.])\s+',text) if x.strip()]
    return Brief(category='AI workflows' if agents else 'Developer tutorial' if code else 'Demonstration',
        topic=' · '.join(topics[:3]) or 'Untitled',audience='Developers' if code else 'Technology viewers',
        opening=' '.join(words[:7]),structure=[s['layout'] for s in p.get('sequence',{}).get('shots',[])] or ['source'],
        talkingPoints=points[:8],visualOpportunities=topics[:8],footage=[x['name'] for x in p.get('mediaAnalysis',[]) if x['id'] in {q['support'] for q in p.get('sequence',{}).get('shots',[])}]+[a['name'] for a in p['credits']],
        graphics=[] if mode=='off' or not topics else [mode],secondsPerBeat=opt.style.rhythm,
        reference=opt.style.reference or opt.style.name,captions=opt.style.marker+' / '+opt.script,
        ending=opt.style.outro or 'Keep original ending').model_dump()

def classify(meta,analysis):
    if not meta['video']:return 'voice',1.
    if not meta['duration']:return 'still',1.
    v=analysis['visualAnalysis']
    samples=v['samples']
    face=v.get('face')
    # A small face (< 18% of frame width) inside a recording is an embedded webcam bubble, not a presenter shot:
    # punching into it would magnify a few hundred pixels. Treat the clip as a screen recording.
    if face and face.get('ratio',0)>=.5 and 0<face.get('w',1)<.18:return 'screen',.8
    if face and face.get('ratio',0)>=.5:return 'presenter',.95
    if v['center'] is not None and not (face and 0<face.get('w',1)<.18):return 'presenter',.92
    if samples and median(s.get('skin',0) for s in samples)>.14 and meta['height']>=meta['width']:return 'presenter',.68
    if meta['width']>=meta['height']:return 'screen',.73 if samples and median(s.get('edges',0) for s in samples)>.05 else .52
    return 'main',.4

def decide(items,opt):
    fps=opt.fps
    active=[i for i,x in enumerate(items) if x['clip'].enabled]
    if not active:raise ValueError('Enable at least one clip')
    pairs={}; used=set(); matches={}
    def relevance(j,x):
        tokens=set(re.findall(r'[a-z0-9]+',Path(x['name']).stem.lower()))-{'video','take','screen','demo','recording','clip','final'}
        return [w for w in items[j]['plan']['sourceWords'] if w['text'].lower().strip('.,!?') in tokens and len(w['text'])>2]
    for i in active:
        x=items[i]
        c=x['clip']
        if c.role=='support' or c.role=='auto' and x['type'] in ['screen','still'] and x['silent']:
            candidates=[j for j in active if j!=i and j not in pairs and items[j]['role'] in ['voice','presenter','main'] and (j<i or c.role=='support' or len(active)==2 or relevance(j,x))]
            if candidates:
                j=min(candidates,key=lambda j:(not relevance(j,x),abs(j-i)))
                match=relevance(j,x)
                if c.role=='support' or match or abs(j-i)==1:
                    pairs[j]=i;used.add(i)
                    if match:matches[j]=match[0]
    shots=[];words=[];cursor=0;decisions=[]
    previous=''
    supports=0;solo=0
    # Rotate layouts across support shots so long edits alternate like the references.
    rotation={'circle':['circle','circle','stack'],'stack':['stack','circle'],'auto':['circle','stack'],'rounded':['rounded','stack'],'split':['split','circle'],'screen':['screen']}
    for i in active:
        if i in used:continue
        x=items[i];c=x['clip']
        a=x['plan'];support=items[pairs[i]] if i in pairs else None
        end=c.end if c.end is not None else a['source']['duration']
        if end>a['source']['duration']+.002 or end<=c.start:raise ValueError('Invalid trim for '+x['name'])
        transcript=' '.join(w['text'].lower() for w in a['sourceWords'])
        repeat=len(transcript)>20 and transcript==previous
        previous=transcript
        decisions.append(dict(source=c.id,confidence=x['confidence'],reason='Exact repeated speech retained for review' if repeat else 'Preserve supplied narrative order',
                              paired=support['id'] if support else None,pairedBy='manual' if support and support['clip'].role=='support' else 'spoken keyword '+matches[i]['text'] if i in matches else 'adjacent silent visual' if support else None))
        startFrame=cursor
        for r in a['retained']:
            lo=max(c.start,r['start']); hi=min(end,r['end'])
            count=round((hi-lo)*fps/c.speed)
            if count<1:continue
            layout='voice' if x['type']=='voice' else 'screen' if x['role'] in ('screen','support','still') or opt.framing=='fit' else 'main'
            extra={}
            if support:
                sc=support['clip']
                delay=sc.offset
                if not delay and i in matches and sc.role=='auto' and support['type']=='still':
                    cue=matches[i]['start']
                    delay=sum(max(0,min(cue,u['end'])-max(c.start,u['start'])) for u in a['retained'])/c.speed
                offset=(cursor-startFrame)/fps-delay
                available=(sc.end or support['plan']['source']['duration'])-sc.start
                if support['type']=='still' and sc.end is None:available=3600
                length=min(count/fps-max(0,-offset),available-max(0,offset))
                if length>1/fps:
                    cycle=rotation.get(opt.style.layout,['circle'])
                    layout=cycle[supports%len(cycle)]
                    if layout=='stack' and length<2.:layout=cycle[0] if cycle[0]!='stack' else 'stack'
                    supports+=1
                    if x['type']=='voice':layout='screen'
                    extra=dict(support=support['id'],supportIn=0 if support['type']=='still' else sc.start+max(0,offset),
                               supportDelay=max(0,-offset),supportDuration=length)
            if not extra:solo+=1
            shot=Shot(source=c.id,first=cursor,frames=count,sourceIn=lo,sourceOut=hi,speed=c.speed,focus=c.focus,variant=solo,
                     layout=layout,transition='cut' if not cursor or opt.style.transition=='cut' else 'soft' if cursor>startFrame else 'fade',**extra)
            shots.append(shot)
            for w in a['sourceWords']:
                left=max(lo,w['start']);right=min(hi,w['end'])
                begin=cursor/fps+(left-lo)/c.speed
                stop=min((cursor+count)/fps,cursor/fps+(right-lo)/c.speed)
                if stop-begin>=.01:words.append(Word(start=round(begin,4),end=round(stop,4),text=w['text'],confidence=w['confidence']))
            cursor+=count
        if cursor==startFrame:raise ValueError('Trim leaves no usable frames for '+x['name'])
    seq=Sequence(fps=fps,shots=shots)
    ordered(words,cursor/fps)
    return seq,words,decisions

def batch_speech(root,records,out,opt,step,check,ff):
    """Transcribe every clip that needs it with one model load, filling the per-clip caches."""
    if opt.words is not None or opt.language=='off':return
    model=e.model_path()
    if not model:return
    todo=[]
    for c in opt.clips:
        if not c.enabled or c.id not in records:continue
        meta=records[c.id]['meta']
        if not meta['audio']:continue
        local=root/c.id/'cache';local.mkdir(exist_ok=True)
        target=local/('words-'+opt.language+'-'+model.name+'.json')
        if target.exists():continue
        wav=local/'voice.wav'
        if not wav.exists():
            ff([*e.input_args(root/c.id/'source',2),'-vn','-af','aresample=16000:async=1:first_pts=0','-ac',1,'-ar',16000,'-t',meta['duration'],'voice.wav'])
            (out/'voice.wav').replace(wav)
        todo.append([str(wav),str(target)])
    if not todo:return
    step(3,f'Transcribing {len(todo)} clips ({opt.language}) with one model load')
    listing=out/'speech_batch.json'
    listing.write_text(json.dumps(todo),encoding='utf8')
    threads=min(4,opt.threads) if opt.mode!='Low' else 2
    for attempt in range(2):
        try:
            e.run([e.WORKER,e.ROOT/'analyze.py','batch',model,opt.language,threads if not attempt else 1,listing],check=check,timeout=7200)
            break
        except RuntimeError as ex:
            if attempt or not re.search('bad allocation|MemoryError|out of memory',str(ex),re.I):raise
    listing.unlink(missing_ok=True)

def assemble(project,root,records,out,opt,step,check,action):
    from composition import render_shot
    cache=root/project/'cache'
    cache.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    items=[]
    threads=min(2,opt.threads) if opt.mode=='Low' else opt.threads
    def ff(args,cwd=out):
        return e.run(['ffmpeg','-nostdin','-v','error','-xerror','-y','-filter_threads',threads,'-filter_complex_threads',threads,*args],cwd,check)
    if not any(c.enabled for c in opt.clips):raise ValueError('Enable at least one clip')
    batch_speech(root,records,out,opt,step,check,ff)
    for i,c in enumerate(opt.clips):
        check()
        if not c.enabled:continue
        if c.id not in records:raise ValueError('Missing clip '+c.id)
        row=records[c.id];meta=row['meta']
        path=root/c.id/'source'
        local=path.parent/'cache';local.mkdir(exist_ok=True)
        if not meta['video'] or not meta['duration']:
            # Give voiceovers and stills a clock without inventing a demonstration.
            target=local/'carrier.mp4'
            if not target.exists():
                if not meta['video']:
                    args=['-f','lavfi','-i','color=c=0x10121A:s=360x640:r=24',*e.input_args(path,1),'-map','0:v','-map','1:a','-t',meta['duration']]
                else:args=['-loop','1',*e.input_args(path,1),'-t','4','-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2']
                ff([*args,'-threads',threads,'-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','carrier.mp4'])
                (out/'carrier.mp4').replace(target)
            path=target
        def progress(n,msg):step(2+int(38*(i+n/55)/len(opt.clips)),f'{i+1}/{len(opt.clips)} · {msg}')
        scratch=out/'analysis'
        # Reuse the single-file analysis cache including the original recognition.
        e.process(path,local,scratch,opt.model_copy(update=dict(clips=[],words=None,music='',sfx='',package=False,sceneEdits=[],editMode='quick')),[],progress,check,'analyze')
        a=json.loads((scratch/'timeline.json').read_text(encoding='utf8'))
        kind,conf=classify(meta,a)
        silent=not meta['audio'] or sum(b-a0 for a0,b in a['pauses'])>=.98*meta['duration']
        role=kind if c.role=='auto' else c.role
        if c.end is not None and c.end>a['source']['duration']+.002:raise ValueError('Out point exceeds clip duration')
        if role=='support' and not meta['video']:raise ValueError('Use a visual clip as support')
        items.append(dict(id=c.id,name=row['name'],plan=a,clip=c,type=kind,role=role,confidence=conf if c.role=='auto' else 1.,silent=silent,path=path))
    if (out/'analysis').is_dir():shutil.rmtree(out/'analysis')
    seq,words,decisions=decide(items,opt)
    duration=sum(s.frames for s in seq.shots)/opt.fps
    if shutil.disk_usage(out).free<max(250e6,duration*11e6):raise ValueError('Free additional space for assembly and exports')
    index={x['id']:x for x in items}
    manifest=[]
    for j,s in enumerate(seq.shots):
        step(41+int(j*24/len(seq.shots)),f'Composing shot {j+1} of {len(seq.shots)}')
        key=hashlib.sha256(json.dumps([8,s.model_dump(),opt.size,opt.fps,opt.style.model_dump(),opt.mode,opt.framing,opt.intensity],sort_keys=True).encode()).hexdigest()[:28]
        target=cache/(key+'.mov')
        if not target.exists():
            render_shot(s,index,opt,threads,ff,cache)
            (out/'part.mov').replace(target)
        manifest.append("file '"+target.name+"'")
    (cache/'assembly.ffconcat').write_text('\n'.join(manifest)+'\n',encoding='ascii')
    tmp=out/'assembly.mov'
    ff(['-f','concat','-safe','1','-i','assembly.ffconcat','-c','copy',tmp],cache)
    context=dict(sequence=seq.model_dump(),decisions=decisions,
        mediaAnalysis=[dict(id=x['id'],name=x['name'],type=x['type'],role=x['role'],confidence=x['confidence'],silent=x['silent'],
                       pauses=x['plan']['pauses'],speech=x['plan']['sourceWords'],retained=x['plan']['retained'],samples=x['plan']['visualAnalysis']['samples']) for x in items],
        recipe=opt.model_dump(),duration=duration)
    e.atomic(out/'assembly.json',context)
    return tmp,opt.model_copy(update=dict(words=opt.words if opt.words is not None else words,cuts=False,framing='fit')),context
