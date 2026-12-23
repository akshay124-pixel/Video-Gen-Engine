import json,time,os,unittest,zipfile,hashlib,subprocess,shutil
from pathlib import Path
from fastapi.testclient import TestClient
import server as api,engine as e
from timeline import Options,Clip,Style
from director import Shot,Sequence
from dna import profiles
ROOT=e.ROOT/'demo'/'multiclip'

def generate():
    ROOT.mkdir(parents=True,exist_ok=True)
    def make(name,*args):
        if not (ROOT/name).exists():
            e.run(['ffmpeg','-nostdin','-loglevel','error','-filter_threads',2,*args,'-threads',2,'-pix_fmt','yuv420p','-c:v','libx264',name],ROOT)
    cam="gradients=s=540x960:r=30:c0=0x46369D:c1=0x11877D:speed=0.12,drawgrid=w=50:h=50:c=white@0.06,drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='A':fontsize=192:fontcolor=white:x=(w-tw)/2:y=(h-th)/2+14*sin(3*t)"
    make('presenter.mp4','-f','lavfi','-i',cam,'-i',e.ROOT/'sample.wav','-shortest')
    make('screen.mp4','-i',e.ROOT/'sample.mp4','-an')
    make('closing.mp4','-f','lavfi','-i',cam.replace('46369D','341428').replace("text='A'","text='B'"),'-f','lavfi','-i',"flite=text='Now the Python code is ready for review.':voice=slt",'-shortest')

class Integration(unittest.TestCase):
    def test_sequence(self):
        generate()
        original=api.DATA
        api.DATA=ROOT/'test-store'
        try:
            with TestClient(api.app,headers={'x-studio':'local'}) as c:
                def post(url,**kwargs):
                    res=c.post('/api/'+url,**kwargs)
                    self.assertEqual(res.status_code,200,res.text)
                    return res.json()
                ids=[]
                for name in ['presenter.mp4','screen.mp4','closing.mp4']:
                    kind='take' if ids else 'project'
                    blob=(ROOT/name).read_bytes()
                    prior=next((r for r in api.media() if r['name']==name and (api.DATA/r['id']/'source').read_bytes()==blob),None)
                    ids.append((prior or post('import?kind='+kind+'&name='+name,content=blob))['id'])
                opt=dict(clips=[dict(id=ids[0],role='presenter'),dict(id=ids[1]),dict(id=ids[2],role='presenter')],style=profiles()[3],format='Short',language='en')
                opt['style'].update(brand='DEV LAB',outro='Follow for more',motion='diagram')
                def run(action):
                    id=post('jobs/'+ids[0]+'?action='+action,json=opt)['id']
                    last=None
                    for _ in range(1500):
                        job=api.one('jobs',id)
                        if last!=job['message']:print(job['message'],flush=True);last=job['message']
                        if job['status'] in ('done','failed'):break
                        time.sleep(.3)
                    self.assertEqual(job['status'],'done',job['message'])
                    return api.DATA/id
                a=run('analyze')
                plan=json.loads((a/'timeline.json').read_text(encoding='utf8'))
                self.assertTrue(plan['mediaAnalysis'][0]['pauses'])
                self.assertEqual(plan['mediaAnalysis'][1]['type'],'screen')
                self.assertTrue(plan['tracks']['facecam'])
                self.assertTrue(plan['tracks']['secondary'])
                self.assertEqual(plan['sequence']['shots'][-1]['source'],ids[2])
                opt['words']=plan['sourceWords']
                for w in opt['words']:
                    if w['text']=='I' and w['start']<1:w['text']='AI'
                    if w['text']=='-Agent':w['text']='agent'
                output=run('render')
                final=json.loads((output/'timeline.json').read_text(encoding='utf8'))
                self.assertTrue(final['graphics'] or final['chapters'],'expected motion cues or chapter pills')
                self.assertLessEqual(final['words'][-1]['end'],final['duration']+.001)
                self.assertTrue(Sequence(**final['sequence']))
                self.assertEqual(c.get('/api/draft/'+ids[0]).json()['clips'][1]['id'],ids[1])
                with zipfile.ZipFile(output/'package.zip') as z:
                    self.assertIsNone(z.testzip())
                    self.assertTrue({'final_video.mp4','thumbnail.jpg','title.txt','description.txt','hashtags.txt','captions.srt','timeline.json','quality_report.json'}<=set(z.namelist()))
                print('OUTPUT',output)
                (ROOT/'latest.txt').write_text(str(output))
                print((output/'quality_report.json').read_text())
        finally:api.DATA=original

if __name__=='__main__':unittest.main()
