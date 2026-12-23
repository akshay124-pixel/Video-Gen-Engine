from pathlib import Path
import numpy as np,cv2,json,subprocess
root=Path('reference_analysis')
report={}
for p in sorted(Path('Samples').glob('*.mp4')):
    wave=subprocess.check_output(['ffmpeg','-v','error','-i',p,'-vn','-ac','1','-ar','16000','-f','f32le','-'])
    x=np.frombuffer(wave,np.float32)
    chunks=x[:len(x)//800*800].reshape(-1,800)
    db=20*np.log10(np.maximum(.000001,np.mean(chunks**2,axis=1)**.5))
    grad=np.diff(db)
    f=cv2.imread(str(root/'contact_sheets'/(p.stem+'_scenes.jpg')))
    b,g,r=f.astype('int16').transpose(2,0,1)
    mask=((b>160)&(b>r+54)&(b>g+45)) if 'Start' in p.name else ((g>150)&(g>r+75)&(g>b+26))
    report[p.stem]=dict(accentMedianRGB=np.median(f[mask][:,::-1],axis=0).astype(int).tolist(),rmsDBpercentiles=np.percentile(db,[10,50,90]).round(2).tolist(),
        attackCandidatesSeconds=[float(round(.05*(i+1),2)) for i in grad.argsort()[-7:]],quietFraction=round(float((db<-45).mean()),4))
print(report)
(root/'signal_details.json').write_text(json.dumps(report,indent=2))
