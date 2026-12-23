"""End-to-end Auto Edit test on the pseudo-raw clips from realtest_inputs.py.

Usage: py -3.14 realtest.py [ProfileName] [label]
Imports the clips through the real HTTP API (TestClient), runs analyze then render, copies the
package to demo/realtest/<label>, writes a frame sheet, timing and a reference comparison.
"""
import json,sys,time,shutil,subprocess
from pathlib import Path
from fastapi.testclient import TestClient
import server as api,engine as e
from dna import profiles
from showcase import measurements
from realtest_inputs import OUT as INPUTS,CLIPS,SETS,main as make_inputs,narrated

BASE=e.ROOT/'demo'/'realtest'

def run(profile='AgentsRoom',label=None,language='hinglish',script='roman',clipset='base',extra=None):
    if not all((INPUTS/c[0]).exists() for c in CLIPS):make_inputs()
    narrated()
    label=label or profile.replace(' ','')
    original=api.DATA
    api.DATA=BASE/'store'
    try:
        with TestClient(api.app,headers={'x-studio':'local'}) as c:
            def post(url,**kw):
                r=c.post('/api/'+url,**kw)
                if r.status_code!=200:raise RuntimeError(r.text)
                return r.json()
            ids=[]
            for name in SETS[clipset]:
                blob=(INPUTS/name).read_bytes()
                prior=next((r for r in api.media() if r['name']==name and (api.DATA/r['id']/'source').read_bytes()==blob),None)
                ids.append((prior or post('import?kind='+('take' if ids else 'project')+'&name='+name,content=blob))['id'])
            style=next(p for p in profiles() if p['name']==profile)
            style=dict(style,brand='Techin',outro='Follow for more')
            opt=dict(clips=[dict(id=i) for i in ids],style=style,format='Short',language=language,script=script,mode='Balanced',threads=4,**(extra or {}))
            def job(action):
                id=post('jobs/'+ids[0]+'?action='+action,json=opt)['id']
                last=None;t0=time.monotonic()
                with measurements() as rec:
                    while True:
                        j=api.one('jobs',id)
                        if last!=j['message']:print(f'{time.monotonic()-t0:6.1f}s',j['progress'],j['message'],flush=True);last=j['message']
                        if j['status'] in ('done','failed','cancelled'):break
                        time.sleep(.3)
                if j['status']!='done':raise RuntimeError(j['message'])
                return api.DATA/id,dict(seconds=round(time.monotonic()-t0,2),peakChildMiB=round(max((x[1] for x in rec),default=0),1),childCPUSeconds=round(sum(x[2] for x in rec),2),processes=len(rec))
            a,ta=job('analyze')
            plan=json.loads((a/'timeline.json').read_text(encoding='utf8'))
            print('ANALYZE',ta)
            print('WORDS',' '.join(w['text'] for w in plan['words']))
            print('SHOTS',[(s['source'][:6],s['layout'],s['frames']) for s in plan['sequence']['shots']])
            out,tr=job('render')
            print('RENDER',tr)
    finally:api.DATA=original
    target=BASE/label
    if target.exists():shutil.rmtree(target)
    target.mkdir(parents=True)
    for f in out.iterdir():
        if f.name not in ('video.mp4','quality.json','publish.txt'):shutil.copyfile(f,target/f.name)
    (target/'timing.json').write_text(json.dumps(dict(analyze=ta,render=tr),indent=2))
    d=json.loads((target/'timeline.json').read_text(encoding='utf8'))['duration']
    rate=max(1,round(15/d*100))/100
    subprocess.run(['ffmpeg','-v','error','-y','-i',target/'final_video.mp4','-vf',f"fps={rate},scale=216:384,drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='%{{pts\\:hms}}':x=4:y=4:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.6,tile=5x3",'-frames:v','1',target/'sheet.jpg'],check=True)
    print('OUTPUT',target)
    print((target/'quality_report.json').read_text(encoding='utf8')[:1800])
    return target

if __name__=='__main__':
    a=sys.argv[1:]
    run(a[0] if a else 'AgentsRoom',a[1] if len(a)>1 else None,clipset=a[2] if len(a)>2 else 'base')
