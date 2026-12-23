import asyncio,json,os,sqlite3,threading,time,uuid,shutil,logging,contextlib
from typing import Literal
from fastapi import FastAPI,HTTPException,Request,Query
from fastapi.responses import FileResponse,StreamingResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from timeline import Style,styles,Options,Clip
from dna import profiles
styles=[Style(**x) for x in profiles()]+styles
import engine as e

DATA=e.ROOT/'studio-data'
wake=threading.Event()
stop=threading.Event()
lock=threading.Lock()
LIMIT=4*1024**3
def db(q,*args):
    with contextlib.closing(sqlite3.connect(DATA/'studio.sqlite',timeout=15)) as c:
        c.row_factory=sqlite3.Row
        with c:return [dict(r) for r in c.execute(q,args)]
def init():
    DATA.mkdir(exist_ok=True)
    db('create table if not exists drafts(project text primary key,data text)')
    db('create table if not exists versions(name text,revision int,data text,primary key(name,revision))')
    db('create table if not exists media(id text primary key,name text,kind text,tags text,source text,license text,meta text)')
    db('create table if not exists styles(name text primary key,data text)')
    db('create table if not exists jobs(id text primary key,project text,action text,options text,status text,progress int,message text,created int)')
    db("update jobs set status='queued', progress=0,message='Recovered' where status='running'")
    db("update jobs set status='cancelled' where status='cancelling'")
    for p in DATA.glob('*.part'):p.unlink()
def one(table,id):
    rows=db('select * from '+table+' where id=?',id)
    if not rows:raise HTTPException(404,'Item not found')
    return rows[0]
def media():
    return [dict(r,tags=json.loads(r['tags']),meta=json.loads(r['meta'])) for r in db('select * from media order by rowid desc')]
def update(id,status,n,msg):
    db('update jobs set status=?,progress=?,message=? where id=?',status,n,msg,id)
    logging.getLogger('studio').info(json.dumps(dict(job=id,status=status,progress=n,message=msg)))
def enqueue(project,action,options):
    id=uuid.uuid4().hex
    db('insert into jobs values(?,?,?,?,?,?,?,?)',id,project,action,options.model_dump_json(),'queued',0,'Waiting',int(time.time()))
    wake.set()
    return {'id':id}
def execute(job):
    id=job['id']
    src=DATA/job['project']
    tmp=DATA/(id+'.work')
    final=DATA/id
    def check():
        if stop.is_set() or one('jobs',id)['status']=='cancelling':raise e.Cancelled()
    def step(n,msg):
        with lock:
            check()
            update(id,'running',n,msg)
    try:
        if final.is_dir():
            update(id,'done',100,'Recovered completed output')
            return
        if tmp.exists():shutil.rmtree(tmp)
        assets=[dict(r,path=DATA/r['id']/'source') for r in media() if r['kind'] not in ['project','reference']]
        options=Options.model_validate_json(job['options'])
        action=job['action']
        # Every render goes through the director (layouts, scenes, graphics). A bare project becomes a one-clip sequence.
        if not options.clips and action in ('render','analyze') and one('media',job['project'])['kind']=='project':
            options=options.model_copy(update=dict(clips=[Clip(id=job['project'])]))
        if options.clips and action in ('render','analyze'):
            from director import assemble
            records={r['id']:r for r in media() if r['kind'] in ['project','take','voice','still']}
            source,opts,context=assemble(job['project'],DATA,records,tmp,options,step,check,action)
            e.process(source,tmp/'scratch',tmp,opts,assets,lambda n,msg:step(65+int(n*.34),msg),check,action,context)
            source.unlink()
            shutil.rmtree(tmp/'scratch')
            (tmp/'assembly.json').unlink()
        else:
            e.process(src/'source',src/'cache',tmp,options,assets,step,check,action)
        with lock:
            check()
            tmp.rename(final)
            update(id,'done',100,'Complete')
    except e.Cancelled:
        update(id,'queued' if stop.is_set() and one('jobs',id)['status']!='cancelling' else 'cancelled',0,'Interrupted')
    except Exception as ex:
        import traceback
        logging.getLogger('studio').error(traceback.format_exc())
        update(id,'failed',0,(str(ex) or type(ex).__name__+' at '+traceback.format_exc().strip().splitlines()[-3].strip())[-1400:])
    finally:
        if tmp.exists():
            if os.getenv('STUDIO_KEEP_FAILED'):tmp.rename(tmp.with_suffix('.failed'))
            else:shutil.rmtree(tmp,ignore_errors=True)
def worker():
    while not stop.is_set():
        wake.clear()
        with lock:
            jobs=db("select * from jobs where status='queued' order by rowid limit 1")
            if jobs:update(jobs[0]['id'],'running',1,'Starting')
        if jobs:execute(jobs[0])
        else:wake.wait(30)

@contextlib.asynccontextmanager
async def lifespan(app):
    init()
    handler=logging.FileHandler(DATA/'jobs.log',encoding='utf8')
    logger=logging.getLogger('studio')
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    stop.clear()
    thread=threading.Thread(target=worker,daemon=True)
    thread.start()
    try:yield
    finally:
        stop.set()
        wake.set()
        thread.join(10)
        logger.removeHandler(handler)
        handler.close()
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
@app.middleware('http')
async def protect(req,call):
    if req.method!='GET' and (req.headers.get('x-studio')!='local' or req.headers.get('origin') not in (None,'http://'+req.headers['host'])):
        return JSONResponse({'detail':'Local studio requests only'},403)
    res=await call(req)
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['Content-Security-Policy']="default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    return res

@app.post('/api/import')
async def upload(request:Request,name:str=Query(min_length=1,max_length=180),kind:Literal['project','reference','clip','image','music','sfx','take','voice','still']='project',
                 tags:str=Query('',max_length=300),source:str=Query('',max_length=300),license:str=Query('',max_length=300)):
    if kind not in ('reference','project','take','voice','still') and not (source.strip() and license.strip()):raise HTTPException(422,'Provide asset source and license')
    size=int(request.headers.get('content-length','0'))
    if not 0<size<=LIMIT or shutil.disk_usage(DATA).free<size+200000000:raise HTTPException(413,'Check disk space and 4 GiB upload limit')
    id=uuid.uuid4().hex
    tmp=DATA/(id+'.part')
    try:
        with tmp.open('xb') as f:
            async for chunk in request.stream():
                if f.tell()+len(chunk)>size:raise HTTPException(413)
                f.write(chunk)
        fmt={'voice':'music','still':'image'}.get(kind,kind)
        if kind=='project':
            if name.lower().endswith(('.png','.jpeg','.jpg')):fmt='image'
            if name.lower().endswith(('.mp3','.wav','.flac','.aac','.m4a','.ogg')):fmt='music'
        try:meta=await asyncio.to_thread(e.probe,tmp,fmt)
        except Exception as ex:raise HTTPException(422,'Cannot import media. '+str(ex)[-300:])
        (DATA/id).mkdir()
        tmp.replace(DATA/id/'source')
        db('insert into media values(?,?,?,?,?,?,?)',id,name,kind,json.dumps(tags.lower().replace(',',' ').split()),source,license,json.dumps(meta))
        if kind=='reference':enqueue(id,'reference',Options())
        return dict(id=id)
    finally:tmp.unlink(missing_ok=True)

# Contact sheets contain frames of private reference videos, so public clones do not include them.
SHEETS={'AgentsRoom':'AgentsRoom_V5_FINAL','Mole':'Mole_Short_FINAL','StartNowHQ':'StartNowHQ_Short_FINAL'}
def sheet_path(which):return e.ROOT/'reference_analysis'/'contact_sheets'/(SHEETS[which]+'_scenes.jpg')
@app.get('/api/sheets/{which}')
def sheet(which:Literal['AgentsRoom','Mole','StartNowHQ']):
    path=sheet_path(which)
    if not path.is_file():raise HTTPException(404,'Reference sheet is not included in this copy')
    return FileResponse(path)
@app.get('/api/state')
def state():
    return dict(media=media(),styles=styles+[Style.model_validate_json(r['data']) for r in db('select data from styles')],hardware=e.hardware(),sheets=[n for n in SHEETS if sheet_path(n).is_file()])
@app.post('/api/styles')
def save(style:Style):
    if any(s.name==style.name for s in styles):raise HTTPException(422,'Choose a new preset name')
    revision=db('select coalesce(max(revision),0)+1 as n from versions where name=?',style.name)[0]['n']
    style.version=revision
    db('insert into versions values(?,?,?)',style.name,revision,style.model_dump_json())
    db('insert or replace into styles values(?,?)',style.name,style.model_dump_json())
    return style
@app.get('/api/versions')
def versions(name:str):
    return [json.loads(r['data']) for r in db('select data from versions where name=? order by revision desc',name)]
@app.post('/api/reference/{id}')
def reference(id:str):
    if one('media',id)['kind']!='reference':raise HTTPException(422)
    return enqueue(id,'reference',Options())
@app.get('/api/draft/{project}')
def draft(project:str):
    rows=db('select data from drafts where project=?',project)
    return json.loads(rows[0]['data']) if rows else None
@app.post('/api/draft/{project}')
def store(project:str,opt:Options):
    if one('media',project)['kind']!='project':raise HTTPException(422)
    for clip in opt.clips:
        if one('media',clip.id)['kind'] not in ('project','take','voice','still'):raise HTTPException(422)
    db('insert or replace into drafts values(?,?)',project,opt.model_dump_json())
    return opt
@app.post('/api/jobs/{project}')
def submit(project:str,opt:Options,action:Literal['render','analyze','proxy']='render'):
    if one('media',project)['kind']!='project':raise HTTPException(422,'Choose a project')
    if action!='proxy':store(project,opt)
    return enqueue(project,action,opt)
# ---------------- AI providers (secrets in Windows Credential Manager, never returned) ----------------
import providers as prov
from pydantic import BaseModel as _BM
class ProviderIn(prov.Config):
    apiKey:str=''
def _public(c):
    return dict(c.model_dump(),local=c.local,hasKey=bool(prov.get_secret(c.name)),usage=prov.USAGE.get(c.name,{}))
@app.get('/api/providers')
def providers_list():
    return dict(providers=[_public(c) for c in prov.configs()],kinds=list(prov.KINDS),defaults=prov.DEFAULT_URL,tasks=list(prov.TASKS))
@app.post('/api/providers')
def providers_save(body:ProviderIn):
    key=body.apiKey.strip();cfg=prov.Config(**body.model_dump(exclude={'apiKey'}))
    items=[c for c in prov.configs() if c.name!=cfg.name]+[cfg]
    if key:prov.set_secret(cfg.name,key)
    prov.save_configs(items)
    return _public(cfg)
@app.delete('/api/providers/{name}')
def providers_delete(name:str):
    prov.save_configs([c for c in prov.configs() if c.name!=name]);prov.delete_secret(name)
    return {'ok':True}
@app.post('/api/providers/{name}/test')
def providers_test(name:str):
    try:return prov.test(prov.load(name))
    except prov.ProviderError as ex:raise HTTPException(422,str(ex))
@app.get('/api/providers/{name}/models')
def providers_models(name:str):
    try:return prov.list_models(prov.load(name))
    except prov.ProviderError as ex:raise HTTPException(422,f'{ex.kind}: {ex}')
@app.get('/api/mograph')
def mograph_registry():
    import mograph
    return mograph.schema_summary()
class CommandIn(_BM):
    text:str
    options:Options
    job:str=''
@app.post('/api/command')
def command(body:CommandIn):
    import commands
    timeline=None
    if body.job and (DATA/body.job/'timeline.json').exists():timeline=json.loads((DATA/body.job/'timeline.json').read_text(encoding='utf8'))
    try:
        cfg=prov.load(body.options.provider) if body.options.provider else None
        return commands.interpret(body.text[:1200],body.options,timeline,profiles(),cfg)
    except prov.ProviderError as ex:raise HTTPException(422,f'AI provider {ex.kind}: {ex}')

@app.get('/api/references')
def references():
    """Bundled sample analyses plus every imported reference with a finished analysis job."""
    out=[]
    for f in sorted((e.ROOT/'reference_analysis'/'v3').glob('*_reference.json')):
        out.append(dict(key='sample:'+f.stem.replace('_reference',''),name=f.stem.replace('_reference',''),analysis=json.loads(f.read_text(encoding='utf8')),
                        sheet='/api/refsheet/'+f.stem.replace('_reference','') if f.with_name(f.stem.replace('_reference','_breakdown.jpg')).is_file() else None))
    for m in media():
        if m['kind']!='reference':continue
        j=db("select id from jobs where project=? and action='reference' and status='done' order by created desc limit 1",m['id'])
        r=DATA/j[0]['id']/'reference.json' if j else None
        if r and r.exists():
            d=json.loads(r.read_text(encoding='utf8'))
            if 'studio' in d:out.append(dict(key='media:'+m['id'],name=m['name'],analysis=d['studio'],sheet=f"/api/media/{j[0]['id']}/source_breakdown.jpg"))
        else:out.append(dict(key='media:'+m['id'],name=m['name'],analysis=None,pending=True))
    return out
@app.get('/api/refsheet/{name}')
def refsheet(name:Literal['AgentsRoom_V5_FINAL','Mole_Short_FINAL','StartNowHQ_Short_FINAL']):
    path=e.ROOT/'reference_analysis'/'v3'/(name+'_breakdown.jpg')
    if not path.is_file():raise HTTPException(404,'Breakdown sheet is not included in this copy')
    return FileResponse(path)
class ApplyIn(_BM):
    key:str
    style:Style
@app.post('/api/references/apply')
def reference_apply(body:ApplyIn):
    import refstudio
    item=next((r for r in references() if r['key']==body.key and r.get('analysis')),None)
    if not item:raise HTTPException(404,'Reference analysis not found')
    return Style(**refstudio.to_style(item['analysis'],body.style.model_dump()))

@app.post('/api/control/{id}/{action}')
def control(id:str,action:Literal['cancel','retry']):
    with lock:
        j=one('jobs',id)
        if action=='cancel' and j['status'] in ('queued','running'):
            update(id,'cancelled' if j['status']=='queued' else 'cancelling',0,'Cancellation requested')
            return {'id':id}
        if action=='retry' and j['status'] in ('failed','cancelled'):
            return enqueue(j['project'],j['action'],Options.model_validate_json(j['options']))
        raise HTTPException(409,'Job state has changed')
@app.get('/api/jobs')
def jobs():
    return db('select id,project,action,status,progress,message,created from jobs order by rowid desc')
@app.get('/api/events')
async def events():
    async def stream():
        prev=None
        while not stop.is_set():
            current=await asyncio.to_thread(jobs)
            if current!=prev:
                yield 'data: '+json.dumps(current)+'\n\n'
                prev=current
            await asyncio.sleep(.75 if any(x['status']=='running' for x in current) else 2)
    return StreamingResponse(stream(),media_type='text/event-stream')
@app.get('/api/media/{id}/{name}')
def file(id:str,name:str):
    if name=='source':
        meta=json.loads(one('media',id)['meta'])
        mime=({'png':'image/png','mjpeg':'image/jpeg'}.get(meta['video']['codec_name'],'video/mp4') if meta['video'] else {'pcm_s16le':'audio/wav','flac':'audio/flac'}.get(meta['audio']['codec_name'],'audio/mpeg'))
    else:
        if name not in ['final_video.mp4','title.txt','description.txt','hashtags.txt','brief.json','quality_report.json','proxy.mp4','thumbnail.jpg','captions.srt','captions.ass','timeline.json','video.mp4','package.zip','publish.txt','quality.json','reference.json','source_breakdown.jpg'] or one('jobs',id)['status']!='done':raise HTTPException(404)
        mime=None
    path=DATA/id/name
    if not path.is_file():raise HTTPException(404)
    return FileResponse(path,media_type=mime)
@app.post('/api/shutdown')
def shutdown():
    if __name__!='__main__':raise HTTPException(409)
    stop.set()
    server.should_exit=True
    return {'stopping':True}

if (e.ROOT/'dist').exists():app.mount('/',StaticFiles(directory=e.ROOT/'dist',html=True))
if __name__=='__main__':
    import uvicorn
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8765,timeout_graceful_shutdown=3))
    def launch():
        import webbrowser
        while not server.started:time.sleep(.15)
        webbrowser.open('http://127.0.0.1:8765')
    if not os.getenv('STUDIO_NO_BROWSER'):threading.Thread(target=launch,daemon=True).start()
    server.run()
