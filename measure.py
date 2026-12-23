"""Offline, bounded-memory reference scan. Run with the speech interpreter."""
import cv2,numpy as np,subprocess as sp,json,re,sys,hashlib
from pathlib import Path
cv2.setNumThreads(1)
def scan(path,folder=None):
    path=Path(path)
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',path]))['streams']
    v=next(s for s in streams if s['codec_type']=='video')
    d=float(v.get('duration',0))
    log=sp.run(['ffmpeg','-nostdin','-hide_banner','-threads','2','-i',path,'-vn','-af','loudnorm=print_format=json,astats=metadata=0','-f','null','-'],stderr=sp.PIPE).stderr.decode(errors='replace')
    meter={k:float(x) for k,x in re.findall(r'"input_(i|tp|lra)" : "(-?[0-9.]+)"',log)}
    proc=sp.Popen(['ffmpeg','-v','error','-nostdin','-threads','2','-i',path,'-an','-filter_threads','1','-vf','fps=10,scale=180:320','-pix_fmt','bgr24','-f','rawvideo','-'],stdout=sp.PIPE)
    prev=None
    rows=[]; sheets=[]; motion=[]; colors=[]; bands=[]; cuts=[]
    while buf:=proc.stdout.read(180*320*3):
        frame=np.frombuffer(buf,dtype=np.uint8).reshape(320,180,3)
        t=len(rows)/10
        g=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        diff=cv2.absdiff(g,prev) if prev is not None else g*0
        shift=round(float(diff.mean()),2)
        edge=cv2.Canny(g,65,145)
        changes=[round(float(x.mean()),2) for x in np.split(diff,4)]
        rows.append([t,shift,*changes])
        if shift>26 and (not cuts or t-cuts[-1]>=.45):cuts.append(t)
        prev=g
        if len(rows)%5==1:
            colors.append(np.median(frame.reshape(-1,3),axis=0))
            bands.append([float((x>0).mean()) for x in np.split(edge,8)])
        if folder and (len(rows)%20==1 or (d-t<.3 and d-t>=.2)):
            shot=frame.copy()
            cv2.rectangle(shot,(0,0),(52,16),(0,0,0),-1)
            cv2.putText(shot,str(t),(3,12),0,.4,(255,255,255),1,cv2.LINE_AA)
            sheets.append(shot)
        if folder and len(motion)<12 and t>=.3:motion.append(frame.copy())
    if proc.wait() or not rows:raise ValueError('Reference decode failed')
    if not d:d=len(rows)/10
    if folder:
        folder.mkdir(exist_ok=True,parents=True)
        for group,n,suffix in [(sheets,6,'scenes'),(motion,6,'motion')]:
            while len(group)%n:group.append(np.zeros_like(group[0]))
            cv2.imwrite(str(folder/(path.stem+'_'+suffix+'.jpg')),np.vstack([np.hstack(group[i:i+n]) for i in range(0,len(group),n)]))
        for j,stamp in enumerate([.6,d*.35,d*.7,d-.45]):
            sp.run(['ffmpeg','-loglevel','error','-y','-ss',str(stamp),'-i',path,'-frames:v','1','-vf','scale=540:-2',folder/f'{path.stem}_{j}.jpg'],check=True)
    rgb=np.median(colors,axis=0)[::-1]
    return dict(duration=d,width=v['width'],height=v['height'],fps=v['avg_frame_rate'],audio=meter,
        background='#'+''.join('%02X'%int(x) for x in rgb),edgeBands=np.mean(bands,axis=0).round(4).tolist(),
        cutCandidates=cuts,cutsPerMinute=round(len(cuts)*60/d,2),meanShot=round(d/(1+len(cuts)),2),
        motionPercentiles=np.percentile(np.array(rows)[:,1],[25,50,90,98]).round(2).tolist(),samples=rows)
if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(scan(sys.argv[1])))
    else:
        out=Path('reference_analysis')
        data={}; patterns={}
        for path in sorted(Path('Samples').glob('*.mp4')):
            result=scan(path,out/'contact_sheets')
            patterns[path.stem]=result.pop('samples')
            result['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            data[path.stem]=result
            print(path.name,result,flush=True)
            for name,obj in [('scene_breakdowns',data),('motion_patterns',dict(columns=['time','mean absolute luma change','top','upper center','lower center','bottom'],videos=patterns))]:
                (out/(name+'.json')).write_text(json.dumps(obj,indent=2))
