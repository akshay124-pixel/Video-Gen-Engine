"""Scene planner (Creative Director / Motion Designer roles).

Produces executable scene definitions: {start,end,component,props,placement,purpose,evidence,source}.
Two planners share one validator:
  * AI planner  - any configured provider (providers.generate) returns JSON against PlanSchema.
  * Deterministic planner - transcript pattern analysis; labelled 'deterministic' (reduced capability).
Every factual value (numbers, commands, repo names, roles) must be traceable to the transcript or the
user's brief; the validator rejects scenes whose evidence is not found. No generated code is executed.
"""
import re,json
from pydantic import BaseModel,ConfigDict,Field
import mograph

class PlannedScene(BaseModel):
    model_config=ConfigDict(extra='forbid')
    start:float=Field(ge=0)
    end:float=Field(gt=0)
    component:str
    props:dict
    purpose:str=Field(default='',max_length=160)
    evidence:str=Field(default='',max_length=200)   # transcript words that justify the facts shown
class PlanSchema(BaseModel):
    model_config=ConfigDict(extra='forbid')
    story:str=Field(default='',max_length=400)
    scenes:list[PlannedScene]=Field(default_factory=list,max_length=12)

ROLES={'cto':'CTO','ceo':'CEO','backend':'Backend','frontend':'Frontend','qa':'QA','tester':'Tester','devops':'DevOps','designer':'Designer','developer':'Developer',
       'researcher':'Researcher','writer':'Writer','reviewer':'Reviewer','manager':'Manager','planner':'Planner','coder':'Coder','architect':'Architect','analyst':'Analyst','security':'Security'}
TOOLS={'claude':'Claude','codex':'Codex','cursor':'Cursor','gemini':'Gemini','chatgpt':'ChatGPT','docker':'Docker','vscode':'VS Code','github':'GitHub','copilot':'Copilot',
       'ollama':'Ollama','python':'Python','react':'React','node':'Node.js','xcode':'Xcode','chrome':'Chrome','slack':'Slack','notion':'Notion','figma':'Figma','supabase':'Supabase','vercel':'Vercel'}
CMD=re.compile(r'^(npx|npm|pip|pip3|git|brew|curl|winget|uv|pnpm|yarn|docker|ollama|python|cargo|go)$',re.I)
UNIT={'gb':'GB','mb':'MB','tb':'TB','%':'%','percent':'%','pratishat':'%','x':'x','k':'K','lakh':'Lakh','crore':'Crore','hours':'hours','ghante':'hours','minutes':'min','minute':'min',
      'seconds':'sec','second':'sec','din':'days','days':'days','saal':'years','years':'years','rupees':'₹','rupaye':'₹','agents':'agents','users':'users','stars':'stars','files':'files','apps':'apps'}
RESULT={'recovered':'recovered','saved':'saved','freed':'freed','free':'free','cleaned':'cleaned','reduced':'reduced','increased':'increase','growth':'growth',
        'bacha':'saved','bachaya':'saved','saaf':'cleaned','profit':'profit','views':'views','users':'users','faster':'faster','revenue':'revenue','sales':'sales','downloads':'downloads'}
STOP={'hai','tha','thi','toh','maine','humne','that','this','have','had','after','before','with','from','then'}
NUMWORDS={'ek':1,'do':2,'teen':3,'char':4,'chaar':4,'paanch':5,'panch':5,'chhe':6,'saat':7,'aath':8,'nau':9,'das':10,'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}

def norm(t):return t.lower().strip('.,!?।:;"\'()')
def text_of(words):return ' '.join(w['text'] for w in words)

# ---------------- validation (shared) ----------------
def facts(props):
    """Factual strings that must be traceable: numbers, commands, repos."""
    out=[]
    for k,v in props.items():
        if k in ('value','start') and isinstance(v,(int,float)):out.append(v)
        if k in ('command','repo','before','after','stars'):out.append(v)
    return out
def traceable(fact,corpus):
    if isinstance(fact,(int,float)):
        nums=[float(x.replace(',','')) for x in re.findall(r'\d+(?:[.,]\d+)?',corpus)]+list(map(float,NUMWORDS.values() if re.search(r'\b('+'|'.join(NUMWORDS)+r')\b',corpus) else []))
        return any(abs(n-fact)<1e-6 for n in nums) or fact==0
    toks=[t for t in re.findall(r'[\w.+/-]+',str(fact).lower()) if t]
    c=re.sub(r'\s*\bslash\b\s*','/',corpus.lower())
    return all(t in c or t.rstrip('s') in c for t in toks)

def validate(plan,p,opt,source):
    """Clamp, de-overlap and fact-check scenes. Returns (accepted, rejected)."""
    d=p['duration'];corpus=text_of(p['words'])+' '+opt.instructions+' '+opt.style.brand+' '+opt.style.outro
    ok=[];bad=[]
    outro=2.4 if opt.style.outro and d>5 else 0
    for sc in sorted(plan,key=lambda s:s.start):
        try:
            model=mograph.validate(sc.component,sc.props)
            placement=mograph.REGISTRY[sc.component][2]
            a=max(0.,round(sc.start,3));b=min(d,round(sc.end,3))
            if sc.component!='cta' and outro:b=min(b,d-outro)
            if b-a<1.0:raise ValueError('shorter than 1 s after clamping')
            if b-a>4.5:b=a+4.5
            for f in facts(model.model_dump()):
                if not traceable(f,corpus):raise ValueError(f'fact {f!r} not found in transcript or brief')
            if any(x['start']<b and x['end']>a and (x['placement']=='scene')==(placement=='scene') for x in ok):raise ValueError('overlaps another scene')
            ok.append(dict(start=a,end=b,component=sc.component,props=model.model_dump(),placement=placement,purpose=sc.purpose,evidence=sc.evidence,source=source))
        except Exception as ex:
            bad.append(dict(component=sc.component,start=sc.start,reason=str(ex)[:200],source=source))
    return ok,bad

# ---------------- deterministic planner ----------------
def spoken_command(tokens):
    """Turn dictated tokens into a command line: 'tw93 slash mole' -> 'tw93/mole', 'dot' -> '.'."""
    t=' '.join(tokens).lower()
    t=re.sub(r'\s*\b(slash|forward slash)\b\s*','/',t)
    t=re.sub(r'\s*\bdot\b\s*','.',t)
    t=re.sub(r'\s*\b(dash|hyphen)\b\s*',' -',t)
    return t.strip()[:90]

def _span(words,i,j=None):
    j=i if j is None else j
    return words[i]['start'],words[j]['end']

def deterministic(p,opt):
    words=p['words'];n=len(words);d=p['duration'];out=[]
    s=opt.style;W,H=p['size']
    if not n:return out
    low=[norm(w['text']) for w in words]
    def add(a,length,component,props,purpose,evidence):
        out.append(PlannedScene(start=max(0,a-.1),end=min(d,a-.1+length),component=component,props=props,purpose=purpose,evidence=evidence))
    # 1. Hook headline from the opening statement (portrait shorts only; landscape keeps the ASS hook).
    hook=p.get('hook')
    if hook and hook.get('text') and H>W:
        lines=hook['text'].split();split=(len(lines)+1)//2
        acc=max(lines,key=len)
        add(.1,min(2.4,max(1.6,hook['end']+.3)),'headline',dict(lines=[' '.join(lines[:split]),' '.join(lines[split:])] if len(lines)>2 else [' '.join(lines)],accent=acc),'Open with the promise of the video','opening words')
    # 2. Terminal commands spoken aloud ("npx skills add ...").
    for i,t in enumerate(low):
        if CMD.match(t) and i+1<n:
            j=i;cmd=[words[i]['text'].strip('.,!?')]
            while j+1<n and len(cmd)<6 and words[j+1]['start']-words[j]['end']<.6 and not re.search(r'[.!?।]$',words[j]['text']):
                j+=1;cmd.append(words[j]['text'].strip('.,!?'))
            if len(cmd)>=2:
                add(words[i]['start'],max(2.2,words[j]['end']-words[i]['start']+1.2),'terminal',dict(command=spoken_command(cmd),title='Terminal'),'Show the exact command the presenter types',' '.join(cmd))
    # 3. Numbers with units -> counter; two numbers with before/after language -> comparison.
    nums=[]
    for i,t in enumerate(low):
        m=re.fullmatch(r'[₹$]?(\d+(?:[.,]\d+)?)(%|x|k|gb|mb|tb)?',t)
        if not m:continue
        unit=m[2] or (low[i+1] if i+1<n and low[i+1] in UNIT else '')
        v=float(m[1].replace(',',''))
        if not unit or v<2:continue
        nums.append((i,v,UNIT.get(unit,unit),m[1]))
    text=' '.join(low)
    compare=re.search(r'\b(pehle|before|tha|thi)\b.*\b(ab|after|now|baad)\b',text)
    if len(nums)>=2 and compare and nums[0][2]==nums[1][2]:
        (i1,v1,u1,r1),(i2,v2,u2,r2)=nums[:2]
        add(words[i1]['start'],max(2.6,words[i2]['end']-words[i1]['start']+.7),'before_after',dict(before=f'{r1} {u1}',after=f'{r2} {u2}'),'Prove the change with both measured values',f'{r1} … {r2}')
        nums=nums[2:]
    for i,v,u,raw in nums:
        dec=len(raw.split('.')[1]) if '.' in raw else 0
        near=low[i+1:i+6]+low[max(0,i-4):i][::-1]
        hit=[x for x in near if x in RESULT]
        ctx=[RESULT[hit[0]].upper()] if hit else [x for x in low[max(0,i-5):i] if len(x)>3 and x not in STOP][-2:]
        if u=='%' and re.search(r'storage|disk|full|space|memory|ram|battery',' '.join(low[max(0,i-8):i+4])):
            add(words[i]['start'],2.6,'progress',dict(label=' '.join(ctx).title() or 'Usage',value=min(100,v)),'Visualise the measured usage level',raw+'%')
        else:
            add(words[i]['start'],2.4,'counter',dict(value=v,decimals=min(dec,2),unit=u[:10],label=' '.join(ctx).upper()[:40]),'Dedicated reveal for a spoken number',f'{raw} {u}')
    # 4. Agent team / network: two or more roles mentioned close together.
    roles=[(i,ROLES[t]) for i,t in enumerate(low) if t in ROLES]
    if len({r for _,r in roles})>=2:
        i0=roles[0][0];names=list(dict.fromkeys(r for _,r in roles))[:6]
        centre=next((words[k]['text'].strip('.,!?') for k in range(max(0,i0-12),min(n,i0+12)) if words[k]['text'][:1].isupper() and low[k] not in ROLES and len(low[k])>3),'AI Agents')
        add(words[i0]['start'],3.2,'agent_network',dict(center=centre[:24],nodes=names if len(names)>=2 else names+['Agent']),'Explain how the agents relate',' '.join(names))
    elif any(re.search(r'agents?$',t) for t in low):
        i0=next(i for i,t in enumerate(low) if re.search(r'agents?$',t))
        tools=list(dict.fromkeys(TOOLS[t] for t in low if t in TOOLS))
        if len(tools)>=2:add(words[i0]['start'],3.,'agent_network',dict(center='AI Agents',nodes=tools[:6]),'Show which tools the agents connect',' '.join(tools))
    # 5. Tool list: three or more named tools -> feature list.
    tools=[(i,TOOLS[t]) for i,t in enumerate(low) if t in TOOLS]
    uniq=list(dict.fromkeys(t for _,t in tools))
    if len(uniq)>=3:
        add(words[tools[0][0]]['start'],min(3.4,1.2+.45*len(uniq)),'feature_list',dict(title=(p['brief'].get('topic') or '').split(' · ')[0][:40],items=uniq[:6]),'List the tools named in the narration',', '.join(uniq))
    # 6. Repository mentioned as owner/name.
    for i,w in enumerate(words):
        m=re.fullmatch(r'([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)[.,]?',w['text'])
        if m and 'github' in text:
            add(w['start'],2.8,'github_card',dict(repo=m[1]),'Show the repository being discussed',m[1]);break
    # 7. Step sequence: "pehle/first ... phir/then ... last".
    steps=[i for i,t in enumerate(low) if t in ('pehle','first','phir','then','next','finally','uske','last')]
    if len(steps)>=3:
        labels=[]
        for i in steps[:5]:
            cand=[words[k]['text'].strip('.,!?') for k in range(i+1,min(n,i+5)) if len(low[k])>3 and low[k] not in ('baad','hum','main','aapko','hota','karte','karna')]
            if cand:labels.append(cand[0].title()[:20])
        labels=list(dict.fromkeys(labels))
        if len(labels)>=3:add(words[steps[0]]['start'],min(4.,1.2+.6*len(labels)),'workflow',dict(steps=labels[:5]),'Show the process step by step',' / '.join(labels))
    # 8. Branded CTA at the end.
    if s.outro and d>5:
        add(max(0,d-2.3),2.3,'cta',dict(action='SUBSCRIBE',brand=s.brand[:30],line=s.outro[:44]),'Close with the brand call to action',s.brand)
    return out

# ---------------- AI planner ----------------
SYSTEM=("You are the creative director and motion designer of a short-form video editor. You receive a timed transcript "
        "of the already-cut video, its shot layouts and the component registry. Choose motion-graphic scenes that make the "
        "story clearer. Rules: use only registered components and their exact props; every number, command, repo, role or "
        "value you show must appear in the transcript or the brief (quote it in 'evidence'); do not invent statistics, UI or "
        "results; scenes must not overlap; 1-4.5 s each; leave at least 2 s of plain footage between scenes; at most one scene "
        "per 4 s of video. Return JSON only.")
def ai_plan(p,opt,cfg,check):
    import providers
    words=p['words']
    lines=[];cur=[];t0=0
    for w in words:
        if not cur:t0=w['start']
        cur.append(w['text'])
        if len(cur)>=8 or re.search(r'[.!?।]$',w['text']):lines.append(f'[{t0:.2f}-{w["end"]:.2f}] '+' '.join(cur));cur=[]
    if cur:lines.append(f'[{t0:.2f}-{words[-1]["end"]:.2f}] '+' '.join(cur))
    shots=[dict(start=round(s['first']/opt.fps,2),end=round((s['first']+s['frames'])/opt.fps,2),layout=s['layout'],screen=bool(s.get('support'))) for s in p.get('sequence',{}).get('shots',[])]
    prompt=json.dumps(dict(duration=round(p['duration'],2),size=p['size'],brand=opt.style.brand,cta=opt.style.outro,instructions=opt.instructions,
        reference=opt.style.reference or opt.style.name,shots=shots,transcript=lines,components=mograph.schema_summary()),ensure_ascii=False)
    plan,meta=providers.generate(cfg,SYSTEM,prompt,PlanSchema,check=check,max_tokens=3000)
    return plan,meta

def plan(p,opt,check=lambda:None,config=None):
    """Returns dict(scenes, rejected, planner) — planner says which role produced the plan and how."""
    if opt.editMode=='quick':return dict(scenes=[],rejected=[],planner=dict(kind='none',reason='Quick Edit: motion scenes disabled by mode'))
    proposals=[];meta=dict(kind='deterministic',reason='No AI provider selected; transcript pattern planner (reduced capability)')
    if config:
        plan_,m=ai_plan(p,opt,config,check)   # failures propagate: never silently downgrade a flagship request
        proposals=plan_.scenes;meta=dict(kind='ai',**m,story=plan_.story)
    else:proposals=deterministic(p,opt)
    ok,bad=validate(proposals,p,opt,meta['kind'])
    # Pacing: keep scene density within the reference rhythm (one scene per ~4 s, CTA exempt).
    budget=max(1,int(p['duration']/4)+1);kept=[];last=-9
    for sc in ok:
        if sc['component']!='cta' and sc['start']-last<.9 and sc['end']-(last+.9)>=1.4:sc['start']=round(last+.9,3)   # slide later instead of dropping
        if sc['component']=='cta' or (sc['start']-last>=.89 and sum(x['component']!='cta' for x in kept)<budget):
            kept.append(sc)
            if sc['component']!='cta':last=sc['end']
        else:bad.append(dict(component=sc['component'],start=sc['start'],reason='dropped by pacing budget',source=sc['source']))
    return dict(scenes=kept,rejected=bad,planner=meta)
