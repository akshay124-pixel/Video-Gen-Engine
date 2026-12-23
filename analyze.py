"""Isolate native inference so memory returns to the OS after each stage."""
import os,sys,json,statistics,re
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",OPENCV_FFMPEG_CAPTURE_OPTIONS="protocol_whitelist;file")
ROOT=Path(__file__).resolve().parent
YUNET=ROOT/'models'/'face_detection_yunet_2023mar.onnx'
# Short conversational Roman-Hinglish prompt. Longer prompts caused repetition loops in testing.
HINGLISH_PROMPT="Haan toh dosto, aaj main aapko dikhata hoon ki maine AI agents ki team kaise banayi. Ye kaafi simple hai, bas dekhiye."

def faces(f,detector,cv2):
    """Return list of (cx,cy,w,score) normalized face boxes."""
    h,w=f.shape[:2]
    if detector is None:return []
    # Second, smaller pass catches extreme close-ups that exceed the detector's anchor sizes.
    for scale in (1,.45):
        img=f if scale==1 else cv2.resize(f,(int(w*scale),int(h*scale)))
        ih,iw=img.shape[:2]
        detector.setInputSize((iw,ih))
        _,found=detector.detect(img)
        if found is not None:
            hits=[(float((x+bw/2)/iw),float((y+bh/2)/ih),float(bw/iw),float(r[-1])) for x,y,bw,bh,*r in found if r[-1]>.6 and bw/iw>.04]
            if hits:return hits
    return []

def vision(path):
    import cv2,numpy as np
    cv2.setNumThreads(1)
    cv2.setLogLevel(2) if hasattr(cv2,'setLogLevel') else None
    cap=cv2.VideoCapture(path,cv2.CAP_FFMPEG)
    detector=None
    if YUNET.is_file() and hasattr(cv2,'FaceDetectorYN'):
        try:detector=cv2.FaceDetectorYN.create(str(YUNET),'',(320,320),0.6,0.3,20)
        except cv2.error:detector=None
    frames=[]
    count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps=max(1,cap.get(cv2.CAP_PROP_FPS))
    last=None
    activity=None
    for i in range(0,count,max(1,count//36)):
        cap.set(cv2.CAP_PROP_POS_FRAMES,i)
        ok,f=cap.read()
        if not ok: break
        f=cv2.resize(f,(320,int(320*f.shape[0]/f.shape[1])))
        g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
        found=faces(f,detector,cv2)
        big=max(found,key=lambda x:x[2]*x[3],default=None)
        # Secondary composition signals when no face model is installed.
        ycc=cv2.cvtColor(f,cv2.COLOR_BGR2YCrCb)
        skin=cv2.inRange(ycc,(36,138,75),(255,175,127))
        centerPatch=skin[:int(len(g)*.65),64:256]
        edges=float(cv2.Canny(g,80,160).mean()/255)
        m=cv2.moments(skin[:int(len(g)*.8)],True)
        skinX=round(m['m10']/m['m00']/skin.shape[1],3) if m['m00']>skin.size*.03 else None
        skinY=round(m['m01']/m['m00']/skin.shape[0],3) if m['m00']>skin.size*.03 else None
        if last is not None:
            diff=cv2.absdiff(last,g)
            activity=diff.astype('float32') if activity is None else activity+diff
        frames.append(dict(time=round(i/fps,3),kind='speaker' if big else 'screen/scene',
                           skin=round(float(centerPatch.mean()/255),3),edges=round(edges,3),face=round(big[0],3) if big else None,
                           faceY=round(big[1],3) if big else None,skinX=skinX,skinY=skinY,faceW=round(big[2],3) if big else None,
                           brightness=round(float(g.mean())),change=0 if last is None else round(float(cv2.absdiff(last,g).mean()))))
        last=g
    cap.release()
    hits=[f for f in frames if f['face'] is not None]
    centers=[f['face'] for f in hits]
    # Activity box: where the picture changes (cursor, typing, scrolling), as normalized x0,y0,x1,y1.
    box=None
    if activity is not None and activity.max()>0:
        a=cv2.GaussianBlur(activity,(0,0),6)
        mask=a>max(a.max()*.5,1)
        ys,xs=np.nonzero(mask)
        if len(xs):
            H,W=a.shape
            box=[round(float(np.percentile(xs,10))/W,3),round(float(np.percentile(ys,10))/H,3),round(float(np.percentile(xs,90))/W,3),round(float(np.percentile(ys,90))/H,3)]
    face=None
    if hits and len(hits)>=max(2,len(frames)*.5):
        face=dict(x=round(statistics.median(centers),3),y=round(statistics.median(f['faceY'] for f in hits),3),
                  w=round(statistics.median(f['faceW'] for f in hits),3),ratio=round(len(hits)/len(frames),2))
    elif frames and statistics.median(f['skin'] for f in frames)>.14:
        xs=[f['skinX'] for f in frames if f['skinX'] is not None]
        ys=[f['skinY'] for f in frames if f['skinY'] is not None]
        if len(xs)>=len(frames)*.5:face=dict(x=round(statistics.median(xs),3),y=round(statistics.median(ys),3),w=0.,ratio=0.,source='skin')
    stable=face is not None and face['ratio']>0 and len(hits)>=max(3,len(frames)*.7) and max(centers)-min(centers)<.2
    return dict(samples=frames,center=face['x'] if stable else None,face=face,activity=box,detector='yunet' if detector is not None else 'none')

def clean(words):
    """Drop Whisper repetition loops (same 2-4 word n-gram repeated 3+ times in a row)."""
    out=list(words)
    for n in (4,3,2,1):
        i=0
        while i+3*n<=len(out):
            key=[w['text'].lower().strip('.,!?') for w in out[i:i+n]]
            j=i+n
            reps=1
            while j+n<=len(out) and [w['text'].lower().strip('.,!?') for w in out[j:j+n]]==key:
                reps+=1;j+=n
            if reps>=3:del out[i+n:j]
            i+=1
    return out

def speech(path,model,language,threads,engine=None):
    from faster_whisper import WhisperModel
    engine=engine or WhisperModel(model,device="cpu",compute_type="int8",cpu_threads=int(threads),local_files_only=True)
    import wave,numpy as np
    with wave.open(path) as f:
        data=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
    hinglish=language=='hinglish'
    segments,info=engine.transcribe(data,word_timestamps=True,vad_filter=True,language='hi' if hinglish else None if language=='auto' else language,
        beam_size=2,condition_on_previous_text=False,initial_prompt=HINGLISH_PROMPT if hinglish else None,
        no_repeat_ngram_size=3 if hinglish else 0,compression_ratio_threshold=2.2,
        vad_parameters=dict(min_silence_duration_ms=550))
    words=[]
    for seg in segments:
        if seg.no_speech_prob>.7: continue
        for w in seg.words:
            if w.end>w.start and w.word.strip():
                words.append(dict(start=w.start,end=w.end,text=w.word.strip(),confidence=round(w.probability,3)))
    return dict(language='hinglish' if hinglish else info.language,words=clean(words))

def batch(model,language,threads,listfile):
    """Transcribe several clips with one model load. listfile holds [[wav,outjson],...]."""
    from faster_whisper import WhisperModel
    engine=WhisperModel(model,device="cpu",compute_type="int8",cpu_threads=int(threads),local_files_only=True)
    done=[]
    for wav,target in json.loads(Path(listfile).read_text(encoding='utf8')):
        result=speech(wav,model,language,threads,engine)
        tmp=Path(target).with_suffix('.tmp')
        tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
        tmp.replace(target)
        done.append(target)
    return dict(done=done)

if __name__=="__main__":
    fn={'vision':vision,'speech':speech,'batch':batch}[sys.argv[1]]
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(fn(*sys.argv[2:]),ensure_ascii=False))
