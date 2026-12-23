"""AI editing command center: natural-language instruction -> validated, previewable operations.

Operations (all applied client-side to the project Options, then re-rendered):
  {op:'style', key, value}            change a Style field (validated by the Style model)
  {op:'option', key, value}           change an Options field (allowlisted keys)
  {op:'scene', edit:{...}}            a scene edit consumed by engine.apply_scene_edit (add/remove/retime/props)
With a configured provider the instruction is interpreted by the model (structured JSON, validated here).
Without one a deterministic phrase parser handles common requests and reports what it could not do.
"""
import re
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
import mograph
from timeline import Style,Options

OPTION_KEYS={'intensity','editMode','chapters','autoSfx','denoise','cuts','format','instructions'}
class Op(BaseModel):
    model_config=ConfigDict(extra='forbid')
    op:Literal['style','option','scene']
    key:str=''
    value:object=None
    edit:dict|None=None
    why:str=Field(default='',max_length=160)
class Ops(BaseModel):
    model_config=ConfigDict(extra='forbid')
    summary:str=Field(default='',max_length=300)
    operations:list[Op]=Field(default_factory=list,max_length=20)
    unsupported:list[str]=Field(default_factory=list,max_length=10)

def check(ops,opt,timeline):
    """Validate every operation against the real models; drop invalid ones with a reason."""
    ok=[];bad=list(ops.unsupported)
    style=opt.style.model_dump();d=(timeline or {}).get('duration',0)
    n=len((timeline or {}).get('scenes',[]))
    for o in ops.operations:
        try:
            if o.op=='style':
                if o.key not in style:raise ValueError('unknown style field '+o.key)
                Style(**{**style,o.key:o.value});style[o.key]=o.value
            elif o.op=='option':
                if o.key not in OPTION_KEYS:raise ValueError('option not editable: '+o.key)
                Options(**{**opt.model_dump(),o.key:o.value})
            else:
                e=o.edit or {}
                if e.get('op') in ('remove','retime','props') and not (isinstance(e.get('index'),int) and 0<=e['index']<n):raise ValueError('scene index out of range')
                if e.get('op')=='add':
                    mograph.validate(e['component'],e.get('props',{}))
                    if not (0<=float(e['start'])<float(e['end'])<=max(d,float(e['end']))):raise ValueError('bad scene time')
                elif e.get('op')=='props':
                    sc=timeline['scenes'][e['index']];mograph.validate(sc['component'],{**sc['props'],**e.get('props',{})})
                elif e.get('op') not in ('remove','retime'):raise ValueError('unknown scene op')
            ok.append(o.model_dump())
        except Exception as ex:bad.append(f'{o.op} {o.key or (o.edit or {}).get("op","")}: {str(ex)[:120]}')
    return dict(summary=ops.summary,operations=ok,unsupported=bad)

def find(timeline,component):
    return [i for i,s in enumerate((timeline or {}).get('scenes',[])) if s['component']==component]

def deterministic(text,opt,timeline,profiles):
    t=text.lower();ops=[];todo=[];s=opt.style;d=(timeline or {}).get('duration',0)
    def add(op,**kw):ops.append(Op(op=op,**kw))
    for prof in profiles:
        key=prof['name'].lower().split()[0]
        if re.search(rf'\b{re.escape(key)}\b',t) and ('like' in t or 'reference' in t or 'style' in t):
            for k in ('accent','font','captionSize','marker','layout','faceSize','anchor','position','transition','rhythm','animation','reference','loudness','canvas','centerY'):
                if k in prof and prof[k]!=getattr(s,k,None):add('style',key=k,value=prof[k],why=f'Match {prof["name"]}')
            add('option',key='editMode',value='reference',why='Reference Edit mode')
    if re.search(r'face ?cam.*(small|chhot)',t):add('style',key='faceSize',value=max(16,s.faceSize-5),why='Smaller facecam')
    if re.search(r'face ?cam.*(big|bada|larg)',t):add('style',key='faceSize',value=min(36,s.faceSize+5),why='Larger facecam')
    if re.search(r'caption.*(big|bada|larg)',t):add('style',key='captionSize',value=min(100,s.captionSize+8),why='Larger captions')
    if re.search(r'caption.*(small|chhot)',t):add('style',key='captionSize',value=max(45,s.captionSize-8),why='Smaller captions')
    if re.search(r'cinematic|dramatic|more motion|energetic|engaging',t):add('option',key='intensity',value=min(100,opt.intensity+20),why='More motion and transitions')
    if re.search(r'subscribe|cta|call to action',t):
        if find(timeline,'cta'):todo.append('A CTA scene already exists')
        elif d:add('scene',edit=dict(op='add',component='cta',start=max(0,d-2.3),end=d,props=dict(action='SUBSCRIBE',brand=s.brand[:30],line=s.outro[:44])),why='Branded CTA at the end')
    for comp,words in (('terminal','terminal'),('counter','counter|number|result'),('agent_network','network|agents graphic'),('headline','headline|title'),('before_after','before|comparison')):
        if re.search(rf'(remove|delete|hata|no)\b.*\b({words})',t):
            for i in reversed(find(timeline,comp)):add('scene',edit=dict(op='remove',index=i),why='Removed '+comp)
    if re.search(r'opening|hook|intro',t) and not find(timeline,'headline'):
        todo.append('The opening headline comes from the first spoken words; re-render with intensity raised to strengthen it')
        add('option',key='intensity',value=min(100,opt.intensity+15),why='Stronger opening')
    if re.search(r'result reveal|reveal',t) and not find(timeline,'counter'):
        todo.append('A result reveal needs a spoken number with a unit; none was found in the transcript')
    if not ops and not todo:todo.append('Not understood without an AI provider. Configure Ollama (free, local) in AI settings for free-form instructions.')
    return Ops(summary=f'{len(ops)} operation(s) from the built-in parser',operations=ops,unsupported=todo)

SYSTEM=("You translate a video editor's instruction into JSON operations for the editing engine. Operations: "
        "style (change a Style field), option (intensity|editMode|chapters|autoSfx|denoise|cuts|format|instructions), "
        "scene (edit: {op:add|remove|retime|props, index?, component?, start?, end?, props?}). Use only components from the registry "
        "and only facts that appear in the transcript. List anything you cannot do in 'unsupported'. JSON only.")
def interpret(text,opt,timeline,profiles,cfg=None,check_cancel=lambda:None):
    if cfg is None:return check(deterministic(text,opt,timeline,profiles),opt,timeline)|dict(planner='deterministic')
    import providers,json
    scenes=[dict(index=i,component=s['component'],start=s['start'],end=s['end'],props=s['props']) for i,s in enumerate((timeline or {}).get('scenes',[]))]
    prompt=json.dumps(dict(instruction=text,style=opt.style.model_dump(),options={k:getattr(opt,k) for k in OPTION_KEYS},scenes=scenes,
        duration=(timeline or {}).get('duration'),transcript=' '.join(w['text'] for w in (timeline or {}).get('words',[]))[:6000],
        registry=mograph.schema_summary()),ensure_ascii=False)
    ops,meta=providers.generate(cfg,SYSTEM,prompt,Ops,check=check_cancel,max_tokens=1500)
    return check(ops,opt,timeline)|dict(planner='ai',meta=meta)
