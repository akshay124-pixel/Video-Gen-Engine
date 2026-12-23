from pathlib import Path
import json,os,re,zipfile
import engine as e
from dna import directory

def meter_audio(ff):
    meter=ff(['-i','video.mp4','-vn','-af','loudnorm=print_format=json','-f','null','-'],True)
    metrics={k:float(x) for k,x in re.findall(r'"input_(i|tp|lra)" : "(-?[0-9.]+)"',meter)}
    return metrics if 'i' in metrics and 'tp' in metrics else {}

def deliver(out,p,opt,ff,check,report):
    words=p['words']
    s=opt.style
    metrics=meter_audio(ff) if report['adjustmentDB'] else report['inputMix']
    if metrics.get('tp',-1)>=0:raise ValueError('Inter-sample overload. Lower the target loudness.')
    log=ff(['-i','video.mp4','-vf',"fps=10,scale=180:320,select='gt(scene,0.22)',showinfo",'-af','silencedetect=n=-48dB:d=1.5','-f','null','-'],True)
    silences=re.findall(r'silence_start: ([0-9.]+)',log)
    times=re.findall(r'pts_time:\s*([0-9.]+)',log)
    # Use the very same scan for reference comparisons on short DNA projects.
    comparison={}
    if s.reference and p['duration']<181:
        scan=json.loads(e.run([e.WORKER,e.ROOT/'measure.py',out/'video.mp4'],check=check))
        comparison=dict(meanInterval=scan['meanShot'],referenceInterval=s.rhythm,medianBackground=scan['background'],
                        referenceCanvas=s.canvas,changes=scan['cutCandidates'],medianMotion=scan['motionPercentiles'][1])
    warnings=[]
    if not words:warnings.append('No caption words. Review speech settings if voice is expected.')
    if silences:warnings.append('Check quiet sections at '+', '.join(silences[:10]))
    if metrics and abs(metrics['i']-s.loudness)>2:warnings.append('Integrated loudness differs from target by over 2 LU.')
    if any(w['confidence']<.65 for w in words):warnings.append('Review low-confidence recognition.')
    report.update(loudness=metrics,targetLUFS=s.loudness,comparison=comparison,sceneCandidates=times,
                  warnings=warnings,captionWords=len(words),graphicsEvents=len(p.get('graphics',[])),
                  frameRate=opt.fps,sourceDuration=p['duration'],safeArea='Sampled libass bounds. Review short events and important UI manually.')
    e.atomic(out/'quality_report.json',report)
    e.atomic(out/'quality.json',report)
    try:os.link(out/'video.mp4',out/'final_video.mp4')
    except OSError:
        import shutil
        shutil.copyfile(out/'video.mp4',out/'final_video.mp4')
    text=' '.join(w['text'] for w in words)
    title=re.split(r'[?!।]|\.(?=\s|$)',text,maxsplit=1)[0].strip() or s.brand or 'Video highlights'
    if len(title)>85:title=title[:86].rsplit(' ',1)[0][:85]
    # Hashtags: recognized terms, then frequent content words, then format tags. Deduplicated.
    from motion import FILLER
    from collections import Counter
    freq=Counter(w['text'].strip('.,!?।:;').lower() for w in words)
    content=[t for t,_ in freq.most_common() if len(t)>3 and t not in FILLER and re.fullmatch(r'[a-z0-9-]+',t)]
    pool=list(p['keywords'])+[c['text'] for c in p.get('chapters',[])]+content+(['hinglish'] if opt.language=='hinglish' else [])+['shorts','tech']
    seen=[]
    for k in pool:
        k=re.sub(r'[^0-9A-Za-z]','',k.title() if ' ' in k else k)
        if k and k.lower() not in [x.lower() for x in seen]:seen.append(k)
    tags=' '.join('#'+k for k in seen[:10])
    if p.get('hook'):title=' '.join(w if len(w)<=3 else w.capitalize() for w in p['hook']['text'].split())+(' | '+s.brand if s.brand else '')+' — '+title[:60]
    desc=text[:900]+'\n'+'\n'.join(x['name']+' — '+x['source']+' ('+x['license']+')' for x in p['credits'])
    for name,value in [('title',title),('description',desc),('hashtags',tags),('publish',title+'\n\n'+desc+'\n\n'+tags)]:
        (out/(name+'.txt')).write_text(value,encoding='utf8')
    if opt.noFace:
        w,h=p['size']
        label=re.sub(r'[{}\\\n\r]','',p['brief']['topic'][:28])
        base=(out/'captions.ass').read_text(encoding='utf-8-sig').split('Dialogue:')[0]
        (out/'poster.ass').write_text(base+f'Dialogue: 0,0:00:00.00,0:00:02.00,Main,,0,0,0,,{{\\fs{int(w*.81/max(6,len(label)))}\\pos({w//2},{h//2})}}{label}\n',encoding='utf8')
        args=['-f','lavfi','-i',f'color=c=0x{s.canvas[1:]}:s={w}x{h}:d=1','-vf',f'drawbox=x=iw*0.42:y=ih*0.57:w=iw*0.16:h=8:c=0x{s.accent[1:]}:t=fill,ass=poster.ass']
    else:args=['-ss',min(.7,p['duration']/3),'-i','video.mp4']
    ff([*args,'-frames:v',1,'-q:v',2,'thumbnail.jpg'])
    (out/'poster.ass').unlink(missing_ok=True)
    if opt.package:
        with zipfile.ZipFile(out/'package.zip','w') as z:
            for name in ['final_video.mp4','thumbnail.jpg','title.txt','description.txt','hashtags.txt','captions.ass','captions.srt','timeline.json','quality_report.json','brief.json']:
                with (out/name).open('rb') as media,z.open(name,'w',force_zip64=True) as packaged:
                    while chunk:=media.read(2**20):
                        check()
                        packaged.write(chunk)
