"""Universal AI provider gateway: Ollama (default, local), OpenAI, Gemini, Anthropic, OpenAI-compatible.

Standard library only. Every call returns JSON validated against a pydantic schema. Secrets live in the
Windows Credential Manager (never in SQLite, logs or the frontend). Cloud providers are used only when the
user explicitly configures and selects them; there is no silent fallback to a paid provider.
"""
import json,os,time,ctypes,urllib.request,urllib.error,threading
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,ValidationError

KINDS=('ollama','openai','gemini','anthropic','compatible')
LOCAL={'ollama'}
DEFAULT_URL={'ollama':'http://127.0.0.1:11434','openai':'https://api.openai.com/v1','gemini':'https://generativelanguage.googleapis.com/v1beta',
             'anthropic':'https://api.anthropic.com/v1','compatible':'http://127.0.0.1:8000/v1'}
TASKS=('media','reference','director','scenes','motion','metadata','review','command')

class ProviderError(Exception):
    """Normalized provider failure. kind: auth|rate|timeout|network|bad_output|unsupported|budget|cancelled|refused|truncated|http"""
    def __init__(self,kind,message):super().__init__(message);self.kind=kind

class Config(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=40,pattern=r'^[A-Za-z0-9 _.-]+$')
    kind:Literal['ollama','openai','gemini','anthropic','compatible']
    url:str=Field(default='',max_length=300)
    model:str=Field(default='',max_length=120)
    vision:bool|None=None
    timeout:int=Field(default=120,ge=5,le=1800)
    retries:int=Field(default=2,ge=0,le=5)
    budgetUSD:float=Field(default=0,ge=0,le=10000)   # 0 = no cloud spend allowed beyond explicit limit tracking
    priceInPerM:float=Field(default=0,ge=0)
    priceOutPerM:float=Field(default=0,ge=0)
    @property
    def local(self):return self.kind in LOCAL or self.url.startswith(('http://127.0.0.1','http://localhost'))
    def base(self):return (self.url or DEFAULT_URL[self.kind]).rstrip('/')

# ---------------- Windows Credential Manager ----------------
class _CRED(ctypes.Structure):
    _fields_=[('Flags',ctypes.c_uint32),('Type',ctypes.c_uint32),('TargetName',ctypes.c_wchar_p),('Comment',ctypes.c_wchar_p),
              ('LastWritten',ctypes.c_uint64),('CredentialBlobSize',ctypes.c_uint32),('CredentialBlob',ctypes.POINTER(ctypes.c_ubyte)),
              ('Persist',ctypes.c_uint32),('AttributeCount',ctypes.c_uint32),('Attributes',ctypes.c_void_p),('TargetAlias',ctypes.c_wchar_p),('UserName',ctypes.c_wchar_p)]
_memory={}
def _target(name):return 'AIEditStudio/provider/'+name
def set_secret(name,value):
    if os.name!='nt':_memory[name]=value;return 'memory'
    blob=value.encode('utf-16-le')
    buf=(ctypes.c_ubyte*len(blob)).from_buffer_copy(blob)
    c=_CRED(Type=1,TargetName=_target(name),CredentialBlobSize=len(blob),CredentialBlob=ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)),Persist=2,UserName='studio')
    if not ctypes.windll.advapi32.CredWriteW(ctypes.byref(c),0):raise ProviderError('auth','Could not store credential in Windows Credential Manager')
    return 'windows-credential-manager'
def get_secret(name):
    if os.name!='nt':return _memory.get(name)
    p=ctypes.POINTER(_CRED)()
    if not ctypes.windll.advapi32.CredReadW(_target(name),1,0,ctypes.byref(p)):return None
    try:
        c=p.contents
        return bytes(c.CredentialBlob[:c.CredentialBlobSize]).decode('utf-16-le')
    finally:ctypes.windll.advapi32.CredFree(p)
def delete_secret(name):
    if os.name!='nt':_memory.pop(name,None);return
    ctypes.windll.advapi32.CredDeleteW(_target(name),1,0)

# ---------------- usage tracking ----------------
_usage_lock=threading.Lock()
USAGE={}
def _record(cfg,tin,tout):
    with _usage_lock:
        u=USAGE.setdefault(cfg.name,dict(calls=0,inputTokens=0,outputTokens=0,estimatedUSD=0.))
        u['calls']+=1;u['inputTokens']+=tin;u['outputTokens']+=tout
        u['estimatedUSD']=round(u['estimatedUSD']+tin/1e6*cfg.priceInPerM+tout/1e6*cfg.priceOutPerM,5)
def _budget_ok(cfg):
    if cfg.local or not (cfg.priceInPerM or cfg.priceOutPerM):return True
    return cfg.budgetUSD<=0 or USAGE.get(cfg.name,{}).get('estimatedUSD',0)<cfg.budgetUSD

# ---------------- HTTP ----------------
def _http(method,url,body=None,headers=None,timeout=60,check=lambda:None):
    check()
    data=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request(url,data=data,method=method,headers={'Content-Type':'application/json',**(headers or {})})
    result={}
    def go():
        try:
            with urllib.request.urlopen(req,timeout=timeout) as r:result['data']=r.read()
        except Exception as ex:result['error']=ex
    t=threading.Thread(target=go,daemon=True);t.start()
    start=time.monotonic()
    while t.is_alive():
        t.join(.25)
        try:check()
        except Exception:raise ProviderError('cancelled','Cancelled')
        if time.monotonic()-start>timeout+2:raise ProviderError('timeout',f'No response within {timeout}s')
    ex=result.get('error')
    if isinstance(ex,urllib.error.HTTPError):
        detail=ex.read()[:400].decode(errors='replace')
        kind={401:'auth',403:'auth',404:'unsupported',429:'rate'}.get(ex.code,'http')
        raise ProviderError(kind,f'HTTP {ex.code}: {detail}')
    if isinstance(ex,(TimeoutError,)) or (ex and 'timed out' in str(ex)):raise ProviderError('timeout',str(ex))
    if ex:raise ProviderError('network',str(ex)[:300])
    try:return json.loads(result['data'])
    except ValueError:raise ProviderError('bad_output','Provider returned non-JSON HTTP body')

def _headers(cfg):
    key=get_secret(cfg.name)
    if cfg.kind in ('openai','compatible'):return {'Authorization':'Bearer '+key} if key else {}
    if cfg.kind=='anthropic':
        if not key:raise ProviderError('auth','No API key stored for '+cfg.name)
        return {'x-api-key':key,'anthropic-version':'2023-06-01'}
    if cfg.kind=='gemini':
        if not key:raise ProviderError('auth','No API key stored for '+cfg.name)
        return {'x-goog-api-key':key}
    return {}

# ---------------- discovery ----------------
def list_models(cfg,check=lambda:None):
    """Return [{'id','vision'}] using each provider's own listing API. Vision flags are best-effort."""
    b=cfg.base();h=_headers(cfg)
    if cfg.kind=='ollama':
        out=[]
        for m in _http('GET',b+'/api/tags',headers=h,timeout=10,check=check).get('models',[]):
            fam=' '.join(m.get('details',{}).get('families') or [])
            out.append(dict(id=m['name'],vision=any(k in (fam+m['name']).lower() for k in ('clip','vision','llava','vl','gemma3','mllama','moondream')),sizeGB=round(m.get('size',0)/1e9,2)))
        return out
    if cfg.kind in ('openai','compatible'):
        return [dict(id=m['id'],vision=None) for m in _http('GET',b+'/models',headers=h,timeout=20,check=check).get('data',[])]
    if cfg.kind=='anthropic':
        return [dict(id=m['id'],vision=True) for m in _http('GET',b+'/models',headers=h,timeout=20,check=check).get('data',[])]
    if cfg.kind=='gemini':
        return [dict(id=m['name'].split('/')[-1],vision=True) for m in _http('GET',b+'/models',headers=h,timeout=20,check=check).get('models',[])
                if 'generateContent' in m.get('supportedGenerationMethods',[])]
    raise ProviderError('unsupported',cfg.kind)

def test(cfg):
    t=time.monotonic()
    try:
        models=list_models(cfg)
        ok=not cfg.model or any(m['id']==cfg.model or m['id'].split(':')[0]==cfg.model for m in models)
        return dict(ok=True,models=len(models),modelFound=ok,latencyMs=round((time.monotonic()-t)*1000),local=cfg.local)
    except ProviderError as ex:return dict(ok=False,error=ex.kind,message=str(ex),local=cfg.local)

# ---------------- structured generation ----------------
def _extract(text):
    text=text.strip()
    if text.startswith('```'):text=text.split('\n',1)[1].rsplit('```',1)[0]
    a=text.find('{');b=text.rfind('}')
    if a<0 or b<a:raise ProviderError('bad_output','No JSON object in response')
    return json.loads(text[a:b+1])

def _call(cfg,system,prompt,schema,images,check,max_tokens):
    b=cfg.base();h=_headers(cfg);js=schema.model_json_schema()
    if cfg.kind=='ollama':
        msg=dict(role='user',content=prompt)
        if images:msg['images']=images
        r=_http('POST',b+'/api/chat',dict(model=cfg.model,stream=False,format=js,keep_alive=0,options=dict(temperature=.2,num_predict=max_tokens,num_ctx=8192),
                messages=[dict(role='system',content=system),msg]),h,cfg.timeout,check)
        return r['message']['content'],r.get('prompt_eval_count',0),r.get('eval_count',0)
    if cfg.kind in ('openai','compatible'):
        content=[dict(type='text',text=prompt)]+[dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+i)) for i in images]
        body=dict(model=cfg.model,messages=[dict(role='system',content=system),dict(role='user',content=content if images else prompt)],temperature=.2,max_tokens=max_tokens,
                  response_format=dict(type='json_object'))
        r=_http('POST',b+'/chat/completions',body,h,cfg.timeout,check)
        u=r.get('usage',{})
        return r['choices'][0]['message']['content'],u.get('prompt_tokens',0),u.get('completion_tokens',0)
    if cfg.kind=='anthropic':
        content=[dict(type='image',source=dict(type='base64',media_type='image/jpeg',data=i)) for i in images]+[dict(type='text',text=prompt+'\nReply with one JSON object only.')]
        r=_http('POST',b+'/messages',dict(model=cfg.model,max_tokens=max(max_tokens,16000),system=system,messages=[dict(role='user',content=content)]),h,cfg.timeout,check)
        u=r.get('usage',{});stop=r.get('stop_reason')   # max_tokens above also covers Claude's own thinking
        if stop in ('refusal','max_tokens'):
            _record(cfg,u.get('input_tokens',0),u.get('output_tokens',0))
            if stop=='refusal':raise ProviderError('refused','Claude declined this request ('+str((r.get('stop_details') or {}).get('category') or 'no category given')+')')
            raise ProviderError('truncated','Claude ran out of output tokens before finishing')
        return ''.join(x.get('text','') for x in r.get('content',[]) if x.get('type')=='text'),u.get('input_tokens',0),u.get('output_tokens',0)
    if cfg.kind=='gemini':
        parts=[dict(text=prompt)]+[dict(inline_data=dict(mime_type='image/jpeg',data=i)) for i in images]
        r=_http('POST',f'{b}/models/{cfg.model}:generateContent',dict(systemInstruction=dict(parts=[dict(text=system)]),contents=[dict(role='user',parts=parts)],
                generationConfig=dict(temperature=.2,maxOutputTokens=max_tokens,responseMimeType='application/json')),h,cfg.timeout,check)
        u=r.get('usageMetadata',{})
        return ''.join(p.get('text','') for p in r['candidates'][0]['content']['parts']),u.get('promptTokenCount',0),u.get('candidatesTokenCount',0)
    raise ProviderError('unsupported',cfg.kind)

def generate(cfg,system,prompt,schema,images=(),check=lambda:None,max_tokens=4096,context_chars=24000):
    """Structured JSON generation with schema validation, retry/backoff and one repair round."""
    if not cfg.model:raise ProviderError('unsupported','No model selected for '+cfg.name)
    if images and cfg.vision is False:images=()
    if not _budget_ok(cfg):raise ProviderError('budget','Cloud spending limit reached for '+cfg.name)
    prompt=prompt[:context_chars]
    prompt+='\n\nJSON schema to follow exactly:\n'+json.dumps(schema.model_json_schema())[:6000]
    last=None
    for attempt in range(cfg.retries+1):
        try:
            text,tin,tout=_call(cfg,system,prompt,schema,list(images),check,max_tokens)
            _record(cfg,tin,tout)
            try:return schema.model_validate(_extract(text)),dict(provider=cfg.name,kind=cfg.kind,model=cfg.model,local=cfg.local,attempts=attempt+1,inputTokens=tin,outputTokens=tout)
            except (ValidationError,ValueError,ProviderError) as ex:
                last=ProviderError('bad_output',f'Invalid structured output: {str(ex)[:500]}')
                prompt+=f'\n\nYour previous answer was invalid ({str(ex)[:300]}). Return corrected JSON only.'
        except ProviderError as ex:
            last=ex
            if ex.kind in ('auth','unsupported','budget','cancelled','refused','truncated'):raise
            time.sleep(min(8,1.5*2**attempt))
    raise last

# ---------------- persisted configuration (no secrets) ----------------
from pathlib import Path
STORE=Path(__file__).resolve().parent/'studio-data'/'providers.json'
def configs():
    try:return [Config(**c) for c in json.loads(STORE.read_text(encoding='utf8'))]
    except FileNotFoundError:return []
def save_configs(items):
    STORE.parent.mkdir(exist_ok=True)
    tmp=STORE.with_suffix('.tmp');tmp.write_text(json.dumps([c.model_dump() for c in items],indent=2),encoding='utf8');tmp.replace(STORE)
def load(name):
    for c in configs():
        if c.name==name:return c
    raise ProviderError('unsupported',f'Provider "{name}" is not configured')
