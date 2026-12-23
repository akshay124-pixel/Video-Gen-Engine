import time,json,os,sys,time,subprocess,re,zipfile,shutil,ctypes
from pathlib import Path
from timeline import Options,Word,plan,ordered
import captions,functools
@functools.lru_cache(maxsize=1)
def graphics():
    device='Unknown'
    if os.name=='nt':
        buf=ctypes.create_string_buffer(840)
        ctypes.c_uint.from_buffer(buf).value=840
        if ctypes.windll.user32.EnumDisplayDevicesW(None,0,buf,0):
            device=ctypes.wstring_at(ctypes.addressof(buf)+68,128).split(chr(0))[0]
    try:
        run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=256x256','-frames:v','1','-c:v','h264_nvenc','-f','null','-'],timeout=6)
        return device+' · NVENC available'
    except (RuntimeError,OSError,TimeoutError):return device+' · CPU encoding'


ROOT=Path(__file__).resolve().parent
# setup.bat installs everything in .venv; .speech is the older worker-only environment.
WORKER=next((p for p in (ROOT/'.venv/Scripts/python.exe',ROOT/'.speech/Scripts/python.exe') if p.exists()),Path(sys.executable))
def model_path():
    for p in [ROOT/'models/small',*sorted((Path.home()/'.cache/huggingface/hub').glob('models--*/snapshots/*'),key=lambda p:('small' not in str(p),'turbo' not in str(p)))]:
        if (p.parents[1].name in ['models--Systran--faster-whisper-small','models--mobiuslabsgmbh--faster-whisper-large-v3-turbo','models--Systran--faster-whisper-medium'] or p==ROOT/'models/small') and all((p/n).is_file() for n in ['model.bin','config.json','tokenizer.json']):return p

class Cancelled(Exception):pass
def run(cmd,cwd=None,check=lambda:None,timeout=3600,logs=False):
    check()
    with subprocess.Popen([str(x) for x in cmd],cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
        start=time.monotonic()
        try:
            while True:
                try:
                    out,err=proc.communicate(timeout=.35)
                    break
                except subprocess.TimeoutExpired:
                    check()
                    if time.monotonic()-start>timeout:raise TimeoutError(f'{cmd[0]} timed out')
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        log=err.decode(errors='replace')
        if proc.returncode:
            # Surface real error lines instead of trailing encoder statistics.
            noise=re.compile(r'^\[(libx264|aac)[^\]]*\] (frame|mb|consecutive|8x8|coded|i16|i8|i4|i8c|Weighted|kb/s|Qavg|ref|final|using|profile|264 -)')
            lines=[l for l in log.splitlines() if l.strip() and not noise.match(l)]
            key=[l for l in lines if re.search(r'error|invalid|failed|no such|cannot|unable|not found|unknown|mismatch',l,re.I)]
            raise RuntimeError(('\n'.join(dict.fromkeys(key[-8:]+lines[-4:])))[-1400:] or f'{cmd[0]} failed ({proc.returncode})')
        return log if logs else out.decode(errors='replace')

def probe(path,kind='video',check=lambda:None):
    data=json.loads(run(['ffprobe','-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,avi,wav,mp3,flac,ogg,aac,png_pipe,jpeg_pipe',
        '-show_entries','format=duration,format_name:stream=index,codec_type,codec_name,width,height,duration,start_time,avg_frame_rate:stream_disposition=attached_pic:stream_side_data=rotation','-of','json',path],check=check,timeout=25))
    streams=data['streams']
    v=next((x for x in streams if x['codec_type']=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    a=next((x for x in streams if x['codec_type']=='audio'),None)
    if kind in ['music','sfx'] and not a or kind not in ['music','sfx'] and not v: raise ValueError('Missing required media stream')
    if len(streams)>16:raise ValueError('Too many streams')
    w,h=(v['width'],v['height']) if v else (0,0)
    if v and (not 16<=min(w,h) or max(w,h)>8192 or w*h>17000000 or max(w,h)/min(w,h)>8):raise ValueError('Unsupported dimensions')
    if v and any(x.get('rotation',0)%180 for x in v.get('side_data_list',[])):w,h=h,w
    d=float((v or {}).get('duration',data['format'].get('duration',0)))
    if kind!='image' and not .25<=d<=3600:raise ValueError('Duration must be between 0.25 seconds and one hour')
    if kind=='image' and v['codec_name'] not in ('png','mjpeg'):raise ValueError('PNG and JPEG only')
    return dict(width=w,height=h,duration=d,audio=a,video=v)

def atomic(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)

def hardware():
    ram=0
    if os.name=='nt':
        buf=(ctypes.c_ulonglong*8)()
        buf[0]=64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):ram=round(buf[1]/2**30,1)
    return dict(graphics=graphics(),cpu=os.cpu_count(),ram=ram,free=round(shutil.disk_usage(ROOT).free/2**30,1),model=str(model_path() or 'Unavailable'))

def input_args(path,threads):
    return ['-threads',threads,'-protocol_whitelist','file','-i',path]

def graph(p,opt,assets):
    W,H=p['size']
    d=p['duration']
    s=opt.style
    fps=opt.fps
    extra=[]
    byid={a['id']:a for a in assets}
    def add(id,loop=False):
        a=byid[id]
        if not Path(a['path']).is_file():raise ValueError('Missing asset '+id)
        if loop:extra.extend(['-stream_loop','-1'])
        extra.extend(input_args(a['path'],1))
        return extra.count('-i')
    # Evaluate both streams on the same clock. Collapse gaps only after selection.
    cuts=p['removed']
    cond='+'.join(f"gte(t,{r['start']})*lt(t,{r['end']})" for r in cuts) or '0'
    video=f"[0:{p['source']['video']['index']}]fps={fps},select='not({cond})',setpts=N/({fps}*TB),setsar=1"
    center=p['visualAnalysis']['center']
    fill=opt.framing=='fill' or opt.framing=='auto' and center is not None
    if 'sequence' in p:pass
    elif fill:
        video+=f",scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:'clip(iw*{center or .5}-ow/2,0,iw-ow)':(ih-oh)/2"
        if len(p['zoom'])>1 and p['zoom'][1]['scale']>1:
            z=p['zoom'][1]['scale']-1
            video+=f",zoompan=z='1+{z}*(1-cos(on*PI/{3*fps}))/2':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={W}x{H}:fps={fps}"
    else:
        fit=f'scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2'
        if s.background=='blur':
            video+=f',split[bg][fg];[bg]scale={W//8}:{H//8},boxblur=10:2,eq=brightness=-0.19:saturation=0.65,scale={W}:{H},setsar=1[base];[fg]{fit}[front];[base][front]overlay=(W-w)/2:(H-h)/2:shortest=1'
        else:video+=f',{fit},pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:0x10131D'
    video+=',setsar=1,eq=contrast=1.018:saturation=1.035'
    for i,b in enumerate(p['broll']):
        n=add(b['asset'])
        a,e=b['start'],b['end']
        video+=f"[v{i}];[{n}:V:0]scale={int(W*.8)}:{int(H*.38)}:force_original_aspect_ratio=decrease,format=yuva420p,fade=in:d=0.18:alpha=1,setpts=PTS-STARTPTS+{a}/TB[b{i}];[v{i}][b{i}]overlay=(W-w)/2:(H-h)/2:enable='between(t,{a},{e})'"
    if s.transition=='soft' and opt.intensity and p['transitions']:
        # Blend only the first frame after each cut.
        enable='+'.join("eq(n,"+str(round(x['time']*fps))+")" for x in p['transitions'])
        video+=f",tmix=frames=2:weights='1 3':enable='{enable}'"
    for i,sc in enumerate(p.get('scenes',[])):
        if not sc.get('file'):raise ValueError(f"Planned scene {sc['component']} at {sc['start']}s has no rendered file")
        extra.extend(['-i',sc['file']]);n=extra.count('-i')
        a,e=sc['start'],sc['end']
        video+=f"[mv{i}];[{n}:v]format=yuva420p,setpts=PTS-STARTPTS+{a}/TB[mg{i}];[mv{i}][mg{i}]overlay=0:0:eof_action=pass:enable='between(t,{a},{e})'"
    video+=',ass=captions.ass,format=yuv420p[v]'
    audio=p['source']['audio']
    if audio:
        af=f"[0:{audio['index']}]aresample=48000:async=1:first_pts=0,apad,atrim=duration={p['source']['duration']},asetnsamples=n=80,aselect='not({cond})',asetpts=N/SR/TB,highpass=f=68,"
        if opt.denoise:af+='afftdn=nr=7:nf=-40,'
        af+=f'equalizer=f=3200:t=q:w=1:g=1.4,loudnorm=I={s.loudness}:TP=-2:LRA=9,aresample=48000'
    else:af=f'anullsrc=r=48000:cl=stereo:d={d}'
    if opt.music:
        n=add(opt.music,True)
        af+=f'[voice];[voice]asplit[talk][key];[{n}:a]atrim=duration={d},loudnorm=I=-29:TP=-9:LRA=8,aresample=48000[bed];[bed][key]sidechaincompress=threshold=0.025:ratio=8:attack=15:release=360[duck];[talk][duck]amix=duration=first:normalize=0'
    if opt.sfx:
        n=add(opt.sfx)
        times=[]
        for t in sorted([g['start'] for g in p.get('graphics',[])]+[r['time'] for r in p.get('transitions',[]) if r['type']=='fade']):
            if not times or t-times[-1]>=4:times.append(t)
        times=times[:6] or [0]
        af+=f'[mix];[{n}:a]atrim=duration=1.1,afade=out:st=0.8:d=0.3,volume=0.065,asplit={len(times)}'+''.join(f'[snd{i}]' for i in range(len(times)))
        for i,t in enumerate(times):af+=f';[snd{i}]adelay={round(t*1000)}:all=1[fx{i}]'
        af+=';[mix]'+''.join(f'[fx{i}]' for i in range(len(times)))+f'amix=inputs={len(times)+1}:duration=first:normalize=0'
    elif p.get('sfxCues'):
        import sfx
        # Procedural SFX bed: one input per effect kind, split and delayed per cue, mixed under voice.
        kinds=sorted({k for _,k in p['sfxCues']})
        af+='[mix]'
        labels=[]
        for kind in kinds:
            extra.extend(input_args(sfx.path(kind),1))
            n=extra.count('-i')
            times=[t for t,k in p['sfxCues'] if k==kind]
            af+=f';[{n}:a]volume={sfx.LEVEL[kind]},asplit={len(times)}'+''.join(f'[{kind}{i}]' for i in range(len(times)))
            for i,t in enumerate(times):
                af+=f';[{kind}{i}]adelay={round(t*1000)}:all=1[{kind}d{i}]'
                labels.append(f'[{kind}d{i}]')
        af+=';[mix]'+''.join(labels)+f'amix=inputs={len(labels)+1}:duration=first:normalize=0'
    af+=f',alimiter=limit=0.85:latency=1,aresample=48000,asetpts=N/SR/TB,apad,atrim=duration={round(d*fps)/fps},afade=in:d=0.025,afade=out:st={max(0,d-.12)}:d=0.12[a]'
    # Video and audio graphs are rendered in separate passes (see process.encode).
    return video,af,extra

def quality(path,p,ff,source,check):
    m=probe(path,check=check)
    if [m['width'],m['height']]!=list(p['size']) or not m['audio'] or m['audio']['codec_name']!='aac' or m['video']['codec_name']!='h264':raise ValueError('Unexpected output streams')
    if abs(m['duration']-p['duration'])>.14 or abs(float(m['audio']['duration'])-m['duration'])>.06 or abs(float(m['audio']['start_time'])-float(m['video']['start_time']))>.08:raise ValueError('Duration or A/V sync check failed')
    vf='scale=240:-2,blackdetect=d=0.45:pix_th=0.06,freezedetect=n=-55dB:d=1.5'
    log=ff(['-xerror',*input_args(path,2),'-vf',vf,'-af','volumedetect','-f','null','-'],True)
    peak=re.search(r'max_volume: ([\d.-]+)',log)
    if not peak or float(peak[1])>=-.1:raise ValueError('Audio peak check failed')
    flags=['black_start:','freeze_start:']
    if any(k in log for k in flags):
        baseline=ff([*input_args(source,2),'-vf',vf,'-an','-f','null','-'],True)
        for k in flags:
            if log.count(k)>baseline.count(k):raise ValueError('New black or frozen interval detected. Review source or retry with Fit framing.')
    return dict(peakDB=float(peak[1]),duration=m['duration'],audioDuration=float(m['audio']['duration']),black=log.count(flags[0]),freeze=log.count(flags[1]))

def process(source,cache,out,opt,assets,step,check,action='render',context=None):
    source,cache,out=source.resolve(),cache.resolve(),out.resolve()
    cache.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    threads=min(opt.threads,2 if opt.mode=='Low' else os.cpu_count() or 2)
    def ff(args,logs=False):
        return run(['ffmpeg','-nostdin','-hide_banner','-y','-filter_threads',threads,'-filter_complex_threads',threads,*args],out,check,logs=logs)
    def cached(name,fn):
        path=cache/(name+'.json')
        if not path.exists():atomic(path,fn())
        return json.loads(path.read_text(encoding='utf8'))
    step(3,'Validating media')
    m=cached('metadata',lambda:probe(source,check=check))
    d=m['duration']
    if context:
        if abs(d-context['duration'])>.08:raise ValueError('Assembly timing mismatch')
        m['duration']=d=context['duration']
    if shutil.disk_usage(out).free<max(150e6,3e6*d*(2 if opt.package else 1)):raise ValueError('Free more disk space before rendering')
    # Concatenated shots must keep one filter graph; a reinit resets N-based timestamps.
    inp=(['-reinit_filter','0'] if context else [])+input_args(source,threads)
    if not m['audio'] and opt.language!='off' and opt.words is None:
        step(6,'No audio stream. Generating silent audio.')
    if action=='proxy':
        step(25,'Encoding proxy')
        ff([*inp,'-vf','scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2','-c:v','libx264','-threads',threads,'-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','proxy.mp4'])
        return
    step(9,'Sampling composition')
    visual=dict(samples=[],center=None) if context else cached('vision3',lambda:json.loads(run([WORKER,ROOT/'analyze.py','vision',source],check=check)))
    if action=='reference':
        from dna import profile
        measures=json.loads(run([WORKER,ROOT/'measure.py',source],check=check))
        measures.pop('samples')
        measures['meanShot']=max(.5,measures['meanShot'])
        samples=visual['samples']
        import refstudio
        step(40,'Scene breakdown, palette and loudness')
        studio=refstudio.analyze(source,out)
        atomic(out/'reference.json',dict(**visual,studio=studio,measurements=measures,style=profile('Reference '+source.parent.name[:6],measures),meanLuma=round(sum(x['brightness'] for x in samples)/max(1,len(samples))),largeChanges=sum(x['change']>32 for x in samples),duration=d))
        return
    wav=cache/'voice.wav'
    silences=[]
    words=opt.words or []
    lang='manual' if opt.words is not None else 'off'
    if m['audio'] and not context:
        step(16,'Extracting voice')
        if not wav.exists():
            ff([*inp,'-vn','-af','aresample=16000:async=1:first_pts=0','-ac',1,'-ar',16000,'-t',d,'voice.wav'])
            (out/'voice.wav').replace(wav)
        step(22,'Measuring pauses')
        def pauses():
            log=ff(['-i',wav,'-af','silencedetect=n=-42dB:d=0.5','-f','null','-'],True)
            return [(float(a),min(d,float(b))) for a,b in zip(re.findall(r'silence_start: ([0-9.]+)',log),re.findall(r'silence_end: ([0-9.]+)',log))]
        silences=cached('pauses',pauses)
        if opt.words is None and opt.language!='off' and sum(b-a for a,b in silences)<.985*d:
            step(30,'Silero VAD and Whisper transcription')
            model=model_path()
            if not model:raise ValueError('Run download-model.bat or select speech Off')
            def recognize():
                for attempt in range(2):
                    try:return json.loads(run([WORKER,ROOT/'analyze.py','speech',wav,model,opt.language,threads if not attempt else 1],check=check))
                    except RuntimeError as ex:
                        if not re.search('bad allocation|MemoryError|out of memory',str(ex),re.I):raise
                        if attempt:raise ValueError('Insufficient memory for speech. Close unused apps or run download-model.bat to install the smaller model.') from ex
                        step(31,'Memory pressure. Retrying with one thread')
                        for _ in range(12):check();time.sleep(.25)
            result=cached('words-'+opt.language+'-'+model.name,recognize)
            lang=result['language']
            merged=[]
            for w in result['words']:
                # Whisper often splits hyphenated terms ("multi" + "-agent"); rejoin them.
                if merged and ((w['text'].startswith('-') or merged[-1]['text'].endswith('-')) or (re.match(r'^[.,]\d',w['text']) and re.search(r'\d$',merged[-1]['text']))) and w['start']-merged[-1]['end']<.25:
                    merged[-1]=dict(merged[-1],text=(merged[-1]['text']+w['text']).replace('--','-'),end=w['end'],confidence=min(merged[-1]['confidence'],w['confidence']))
                else:merged.append(dict(w))
            for w in merged:
                w['start']=max(w['start'],words[-1].end if words else 0.)
                w['end']=min(d,w['end'])
                if w['end']-w['start']>=.01:words.append(Word(**w))
    step(46,'Planning cuts and matching assets')
    p=plan(m,visual,words,silences,opt,assets)
    p.update(language=lang,sourceWords=[w.model_dump() for w in words],pauses=silences)
    chosen={x['asset'] for x in p['broll']}|set(p['audio'][1:])
    p['credits']=[{k:a.get(k,'') for k in ['id','name','license','source']} for a in assets if a['id'] in chosen]
    from director import creative
    import motion
    if context:
        p.update(context)
        p['transitions']=[dict(time=q['first']/opt.fps,type=q['transition']) for q in context['sequence']['shots'][1:]]
    p['version']=2
    p.setdefault('recipe',opt.model_dump())
    p['brief']=creative(p,opt)
    p['graphics']=motion.cues(p,opt)
    p['chapters']=motion.chapters(p,opt)
    p['hook']=motion.hookline(p,opt)
    if p['hook'] or opt.style.reference:p['overlays']=[o for o in p['overlays'] if o['type']!='hook']
    # Creative direction: executable motion-graphic scenes (AI provider or labelled deterministic planner).
    import scenes as planner
    step(48,'Directing scenes and motion graphics')
    cfg=None
    if opt.provider:
        import providers
        cfg=providers.load(opt.provider)
    plan_=planner.plan(p,opt,check,cfg)
    p['scenes']=plan_['scenes'];p['scenePlan']=dict(planner=plan_['planner'],rejected=plan_['rejected'])
    for edit in opt.sceneEdits:   # manual overrides from the timeline editor / AI command center
        p['scenes']=apply_scene_edit(p['scenes'],edit,p,opt)
    if p['scenes']:
        busy=lambda a,b:any(x['start']<b and x['end']>a for x in p['scenes'])
        p['graphics']=[g for g in p['graphics'] if not busy(g['start'],g['end'])]
        p['chapters']=[c for c in p['chapters'] if not busy(c['start'],c['end'])]
        if any(x['component']=='headline' for x in p['scenes']):p['hook']=None
        if any(x['component']=='cta' for x in p['scenes']):p['overlays']=[o for o in p['overlays'] if o['type']!='cta']
    p['sfxCues']=motion.sfx_cues(p,opt) if opt.autoSfx and not opt.sfx else []
    p['tracks']=motion.tracks(p,opt)
    atomic(out/'brief.json',p['brief'])
    atomic(out/'timeline.json',p)
    step(51,'Typesetting captions')
    captions.write(out,p,opt)
    if action=='analyze':return
    step(53,'Checking rendered text bounds')
    from preflight import inspect
    bounds=inspect(p,opt,out,ff)
    atomic(out/'timeline.json',p)
    step(55,'Rendering motion graphics')
    render_scenes(p,opt,cache,check)
    atomic(out/'timeline.json',p)
    step(56,'Composing motion and mastering voice')
    vgraph,agraph,extra=graph(p,opt,assets)
    (out/'filters.txt').write_text(vgraph)
    (out/'audio_filters.txt').write_text(agraph)
    # FFmpeg 9.x can emit non-monotonic audio DTS when resampling audio and video share one
    # complex graph, so audio is mastered to PCM first and muxed with the encoded picture.
    step(58,'Mastering audio')
    ff(['-xerror',*inp,*extra,'-/filter_complex','audio_filters.txt','-map','[a]','-c:a','pcm_s16le','-ar',48000,'-ac',2,'mix.wav'])
    def encode(gpu):
        codec=['-c:v','h264_nvenc','-cq',20] if gpu else ['-c:v','libx264','-preset',{'Low':'ultrafast','Balanced':'veryfast','Quality':'medium'}[opt.mode],'-crf',18 if opt.mode=='Quality' else 21]
        n=extra.count('-i')+1
        ff(['-xerror',*inp,*extra,'-i','mix.wav','-/filter_complex','filters.txt','-map','[v]','-map',f'{n}:a',*codec,'-threads',threads,'-c:a','aac','-ac',2,'-b:a','160k','-shortest','-movflags','+faststart','video.mp4'])
    step(61,'Rendering H.264')
    try:encode(opt.gpu)
    except RuntimeError:
        if not opt.gpu:raise
        step(64,'Retrying on CPU')
        encode(False)
    step(85,'Decoding and checking export')
    from publishing import meter_audio
    before=meter_audio(ff)
    correction=0.
    if before and (abs(before['i']-opt.style.loudness)>.7 or before['tp']>-1.5):
        correction=min(opt.style.loudness-before['i'],-1.7-before['tp'],5.)
        if abs(correction)>.5:
            step(87,'Correcting loudness without re-encoding video')
            ff(['-i','video.mp4','-map','0:v','-map','0:a','-c:v','copy','-af',f"volume={correction}dB,atrim=duration={p['duration']}",'-c:a','aac','-b:a','192k','-movflags','+faststart','adjusted.mp4'])
            (out/'adjusted.mp4').replace(out/'video.mp4')
        else:correction=0.
    report=quality(out/'video.mp4',p,ff,source,check)
    report.update(subtitleRaster=bounds,inputMix=before,adjustmentDB=round(correction,2))
    step(91,'Checking loudness and reference pacing')
    from publishing import deliver
    deliver(out,p,opt,ff,check,report)
    for name in ('filters.txt','audio_filters.txt','mix.wav'):(out/name).unlink(missing_ok=True)
def render_scenes(p,opt,cache,check):
    """Render every planned scene with the motion engine. Any failure fails the job (no silent downgrade)."""
    import mograph
    W,H=p['size'];folder=Path(cache)/'mograph';folder.mkdir(parents=True,exist_ok=True)
    theme=dict(accent=opt.style.accent,canvas=getattr(opt.style,'canvas','#0D1218') or '#0D1218')
    log=[]
    for sc in p.get('scenes',[]):
        t=time.monotonic()
        sc['file']=str(mograph.render(sc['component'],sc['props'],W,H,opt.fps,round(sc['end']-sc['start'],3),theme,folder,check))
        log.append(dict(component=sc['component'],start=sc['start'],end=sc['end'],status='rendered',seconds=round(time.monotonic()-t,2)))
    p['renderLog']=log

def apply_scene_edit(items,edit,p,opt):
    """Validated manual scene operations: remove, retime, set props, add."""
    import mograph
    items=[dict(x) for x in items];op=edit.get('op');i=edit.get('index')
    if edit.get('component') and op!='add':   # stable targeting: component + approximate time survives re-planning
        cands=[k for k,x in enumerate(items) if x['component']==edit['component']]
        if not cands:raise ValueError(f"Scene edit {op}: no {edit['component']} scene in the current plan")
        i=min(cands,key=lambda k:abs(items[k]['start']-float(edit.get('at',items[k]['start']))))
    try:return _apply(items,op,i,edit,p)
    except Exception as ex:
        name=items[i]['component'] if isinstance(i,int) and 0<=i<len(items) else edit.get('component','?')
        raise ValueError(f'Scene edit {op} on {name}: {str(ex).splitlines()[0][:160]} {str(ex).splitlines()[-1][:160]}')
def _apply(items,op,i,edit,p):
    import mograph
    if op=='remove' and isinstance(i,int) and 0<=i<len(items):items.pop(i)
    elif op=='retime' and isinstance(i,int) and 0<=i<len(items):
        a=max(0.,float(edit['start']));b=min(p['duration'],float(edit['end']))
        if b-a>=.6:items[i].update(start=a,end=b)
    elif op=='props' and isinstance(i,int) and 0<=i<len(items):
        items[i]['props']=mograph.validate(items[i]['component'],{**items[i]['props'],**edit.get('props',{})}).model_dump()
    elif op=='add':
        c=edit['component'];a=max(0.,float(edit['start']));b=min(p['duration'],float(edit['end']))
        if b-a>=.6:items.append(dict(start=a,end=b,component=c,props=mograph.validate(c,edit.get('props',{})).model_dump(),placement=mograph.REGISTRY[c][2],purpose='Manual scene',evidence='user',source='manual'))
    items.sort(key=lambda x:x['start'])
    return items

def sbrand(opt):return opt.style.brand or 'Video highlights'
