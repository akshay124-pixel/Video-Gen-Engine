"""Reference Style Studio analysis: measured facts vs inferred characteristics, with confidence.

Measured (FFmpeg/numpy): duration, size, fps, scene cuts (scene score > threshold), shot lengths,
loudness (EBU R128), dominant palette (k-means on sampled frames), brightness, motion energy.
Inferred (from measurements, labelled with confidence): pacing class, layout tendency, caption colour.
Usage: py -3.14 refstudio.py Samples/Mole_Short_FINAL.mp4 [out_dir]
"""
import json,re,subprocess,sys
from pathlib import Path
import numpy as np

def ff(args,capture=True):
    return subprocess.run(['ffmpeg','-nostdin','-hide_banner',*map(str,args)],capture_output=capture,text=True,encoding='utf8',errors='replace',
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def probe(path):
    r=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,r_frame_rate:format=duration','-of','json',str(path)],capture_output=True,text=True)
    j=json.loads(r.stdout);v=next(s for s in j['streams'] if s['codec_type']=='video');a,b=v['r_frame_rate'].split('/')
    return dict(duration=float(j['format']['duration']),width=v['width'],height=v['height'],fps=round(int(a)/int(b),3))

def cuts(path,threshold=.25):
    log=ff(['-i',path,'-an','-vf',f"select='gt(scene,{threshold})',metadata=print",'-f','null','-']).stderr
    times=[float(t) for t in re.findall(r'pts_time:([0-9.]+)',log)]
    scores=[float(s) for s in re.findall(r'lavfi\.scene_score=([0-9.]+)',log)]
    return [dict(time=round(t,3),score=round(s,3)) for t,s in zip(times,scores)]

def loudness(path):
    log=ff(['-i',path,'-vn','-af','ebur128=peak=true','-f','null','-']).stderr
    i=re.findall(r'I:\s+(-?[0-9.]+) LUFS',log);tp=re.findall(r'Peak:\s+(-?[0-9.]+) dBFS',log);lra=re.findall(r'LRA:\s+([0-9.]+) LU',log)
    return dict(integratedLUFS=float(i[-1]) if i else None,truePeakDBFS=float(tp[-1]) if tp else None,rangeLU=float(lra[-1]) if lra else None)

def frames(path,duration,n=24,w=96,h=170):
    rate=n/max(duration,1)
    raw=ff(['-i',path,'-an','-vf',f'fps={rate:.4f},scale={w}:{h}','-f','rawvideo','-pix_fmt','rgb24','-'],capture=True)
    return None
def sample(path,duration,n=24,w=96,h=170):
    rate=n/max(duration,1)
    p=subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(path),'-an','-vf',f'fps={rate:.4f},scale={w}:{h}','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,
                     creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    a=np.frombuffer(p.stdout,np.uint8)
    return a[:a.size//(w*h*3)*(w*h*3)].reshape(-1,h,w,3)

def palette(px,k=6,iters=12):
    rng=np.random.default_rng(7);x=px.reshape(-1,3).astype(np.float32)
    x=x[rng.choice(len(x),min(len(x),40000),replace=False)]
    c=x[rng.choice(len(x),k,replace=False)]
    for _ in range(iters):
        lab=((x[:,None]-c[None])**2).sum(2).argmin(1)
        c=np.array([x[lab==i].mean(0) if (lab==i).any() else c[i] for i in range(k)])
    share=np.bincount(lab,minlength=k)/len(lab)
    order=share.argsort()[::-1]
    return [dict(hex='#%02X%02X%02X'%tuple(int(v) for v in c[i]),share=round(float(share[i]),3)) for i in order]

def accent(px):
    """Most frequent saturated bright colour = likely caption highlight / brand accent."""
    x=px.reshape(-1,3).astype(np.float32);mx=x.max(1);mn=x.min(1);sat=(mx-mn)/np.maximum(mx,1)
    keep=x[(sat>.55)&(mx>150)]
    if len(keep)<200:return None,0.
    q=(keep//32).astype(int);keys,counts=np.unique(q[:,0]*64+q[:,1]*8+q[:,2],return_counts=True)
    top=keys[counts.argmax()];sel=keep[(q[:,0]*64+q[:,1]*8+q[:,2])==top].mean(0)
    return '#%02X%02X%02X'%tuple(int(v) for v in sel),round(float(counts.max()/len(keep)),3)

def analyze(path,out=None,threshold=.25):
    path=Path(path);m=probe(path);d=m['duration']
    c=cuts(path,threshold)
    bounds=[0.]+[x['time'] for x in c]+[d]
    shots=[round(b-a,3) for a,b in zip(bounds,bounds[1:]) if b-a>.05]
    px=sample(path,d)
    bright=[round(float(f.mean()),1) for f in px]
    motion=[round(float(np.abs(px[i].astype(int)-px[i-1].astype(int)).mean()),2) for i in range(1,len(px))]
    acc,acc_share=accent(px)
    loud=loudness(path)
    mean=float(np.mean(shots)) if shots else d
    facts=dict(duration=round(d,3),size=[m['width'],m['height']],fps=m['fps'],sceneThreshold=threshold,cuts=c,shotCount=len(shots),
               meanShotSeconds=round(mean,2),medianShotSeconds=round(float(np.median(shots)),2) if shots else d,shortestShot=min(shots) if shots else d,
               loudness=loud,palette=palette(px),meanBrightness=round(float(np.mean(bright)),1),motionEnergy=round(float(np.mean(motion)),2) if motion else 0)
    pace='fast' if mean<2.5 else 'moderate' if mean<5 else 'slow'
    inferred=[dict(key='pacing',value=pace,confidence=.8 if len(shots)>=5 else .5,basis=f'mean shot {mean:.2f}s over {len(shots)} shots'),
              dict(key='accent',value=acc,confidence=min(.9,.4+acc_share),basis='most frequent saturated bright colour (captions/graphics)') if acc else None,
              dict(key='darkTheme',value=facts['meanBrightness']<70,confidence=.75,basis=f"mean luma {facts['meanBrightness']}"),
              dict(key='loudnessTarget',value=round(loud['integratedLUFS']) if loud['integratedLUFS'] is not None else None,confidence=.95,basis='EBU R128 integrated loudness')]
    result=dict(source=path.name,measured=facts,inferred=[x for x in inferred if x],
                note='Measured values come from FFmpeg/numpy. Inferred values are estimates with stated confidence; no similarity score is computed.')
    if out:
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        # Scene breakdown sheet: one frame from the middle of each shot.
        mids=[round((a+b)/2,3) for a,b in zip(bounds,bounds[1:]) if b-a>.05][:24]
        if mids:
            expr='+'.join(f'between(t,{t-.02:.3f},{t+.02:.3f})' for t in mids)
            cols=min(8,len(mids));rows=(len(mids)+cols-1)//cols
            ff(['-y','-i',path,'-an','-vf',f"select='{expr}',scale=180:-2,drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='%{{pts\\:hms}}':x=4:y=4:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.5,tile={cols}x{rows}",
                '-frames:v',1,'-update',1,out/(path.stem+'_breakdown.jpg')])
        (out/(path.stem+'_reference.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
    return result

def to_style(result,base):
    """Apply measured/inferred characteristics onto a Style dict (used by the 'Apply to project' action)."""
    s=dict(base);inf={x['key']:x for x in result['inferred']}
    if inf.get('accent',{}).get('confidence',0)>=.5 and inf['accent']['value']:s['accent']=inf['accent']['value']
    lt=inf.get('loudnessTarget',{}).get('value')
    if lt is not None:s['loudness']=max(-22,min(-14,lt))
    s['rhythm']=max(.5,min(3600,result['measured']['meanShotSeconds']))
    s['reference']=result['source'][:60]
    return s

if __name__=='__main__':
    r=analyze(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None)
    m=r['measured'];print(json.dumps(dict(source=r['source'],duration=m['duration'],shots=m['shotCount'],meanShot=m['meanShotSeconds'],loudness=m['loudness'],
        palette=[p['hex'] for p in m['palette']],inferred=r['inferred']),indent=1))
