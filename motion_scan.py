"""Estimate global motion on quarter-second image pairs and locate candidate circular overlays."""
import subprocess,json
from pathlib import Path
import cv2,numpy as np
cv2.setNumThreads(1)
root=Path('reference_analysis')
data=json.loads((root/'motion_patterns.json').read_text())
data['flowColumns']=['seconds','scaleRatio','dxPixels','dyPixels','inlierCount','circleCandidatesNormalizedXYDiameter']
data['flow']={}
for path in sorted(Path('Samples').glob('*.mp4')):
    p=subprocess.Popen(['ffmpeg','-nostdin','-loglevel','error','-threads','2','-i',path,'-an','-filter_threads','1','-vf','fps=4,scale=270:480','-pix_fmt','gray','-f','rawvideo','-'],stdout=subprocess.PIPE)
    last=None;rows=[]
    while buf:=p.stdout.read(270*480):
        g=np.frombuffer(buf,np.uint8).reshape((480,270))
        pts=None if last is None else cv2.goodFeaturesToTrack(last,120,.01,7)
        record=[len(rows)*.25,None,None,None,0,[]]
        if pts is not None and len(pts)>12:
            nextpts,st,err=cv2.calcOpticalFlowPyrLK(last,g,pts,None)
            good=((st==1)&(err<13)).flatten()
            if good.sum()>=12:
                mat,mask=cv2.estimateAffinePartial2D(pts[good],nextpts[good],ransacReprojThreshold=2)
                if mat is not None and mask.sum()>=10 and mask.mean()>.55:
                    record[1:5]=[round(float(np.hypot(*mat[0,:2])),4),round(float(mat[0,2]),2),round(float(mat[1,2]),2),int(mask.sum())]
        circles=cv2.HoughCircles(cv2.GaussianBlur(g,(5,5),1),cv2.HOUGH_GRADIENT,1.2,80,param1=110,param2=54,minRadius=29,maxRadius=48)
        if circles is not None:
            record[5]=[[round(float(x/270),2),round(float(y/480),2),round(float(2*r/270),2)] for x,y,r in circles[0][:2]]
        rows.append(record)
        last=g
    if p.wait():raise ValueError(path)
    data['flow'][path.stem]=rows
    cs=np.array([c for row in rows for c in row[5]])
    print(path.name,len(rows),sum(r[1]!=None for r in rows),sum(r[1]!=None and abs(r[1]-1)>.02 for r in rows),len(cs),np.median(cs,axis=0) if len(cs) else '-')
(root/'motion_patterns.json').write_text(json.dumps(data,indent=2))
