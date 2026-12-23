import os,sys,time,tempfile,unittest,json,zipfile,threading
from pathlib import Path
from fastapi.testclient import TestClient
from timeline import *
import engine as e,server as app

SOURCE=e.ROOT/'sample.mp4'
class Timeline(unittest.TestCase):
    def test_options(self):
        for bad in [dict(threads=0),dict(threads=50),dict(mode='server'),dict(fps=120),dict(filter='movie'),dict(music='../')]:
            with self.assertRaises(ValueError):Options(**bad)
        self.assertEqual(len(styles),6)
        self.assertEqual(Options().size,(1080,1920))
        self.assertEqual(Options(format='Landscape').size,(1920,1080))
    def test_invalid_time(self):
        for t in [-1.,float('nan'),3.]:
            with self.assertRaises(ValueError):Word(start=t,end=2.,text='ok')
        w=Word(start=1.,end=2.,text='API')
        for items,d in [([w,w],3.),([w],1.)]:
            with self.assertRaises(ValueError):ordered(items,d)
        with self.assertRaises(ValueError):Word(start=0.,end=1.,text=r'{\pos(0,0)}')
    def test_preserve_words(self):
        w=Word(start=2.,end=3.,text='Claude')
        p=plan(dict(duration=6.),dict(center=None),[w],[(1,4)],Options(),[])
        self.assertFalse(p['removed'])
        self.assertEqual(p['keywords'],['Claude'])
        with self.assertRaises(ValueError):plan(dict(duration=6.),dict(center=None),[],[],Options(music='a'*32),[])
    def test_pause_shrinks_to_word_edge(self):
        words=[Word(start=0.,end=2.4,text='Python'),Word(start=3.86,end=4.3,text='Connect')]
        p=plan(dict(duration=6.),dict(center=None),words,[(2.08,4.12)],Options(),[])
        self.assertEqual(len(p['removed']),1)
        self.assertGreaterEqual(p['removed'][0]['start'],2.4)
        self.assertLessEqual(p['removed'][0]['end'],3.86)
        spanning=[Word(start=1.,end=5.,text='long')]
        self.assertFalse(plan(dict(duration=6.),dict(center=None),spanning,[(2.08,4.12)],Options(),[])['removed'])
    def test_hindi(self):
        self.assertEqual(convert('है','roman'),'hai')
        self.assertEqual(convert('aap','devanagari'),'आप')
        self.assertEqual(convert('nodejs','original'),'Node.js')
    def test_stop_child(self):
        t=time.monotonic()
        def check():
            if time.monotonic()-t>.1:raise e.Cancelled
        with self.assertRaises(e.Cancelled):e.run([sys.executable,'-c','import time;time.sleep(20)'],check=check)
        self.assertLess(time.monotonic()-t,4)

class Jobs(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=app.DATA
        app.DATA=Path(self.tmp.name)
        app.stop.clear()
        app.init()
        self.c=TestClient(app.app,headers={'x-studio':'local'})
    def tearDown(self):
        self.c.close()
        app.DATA=self.old
        self.tmp.cleanup()
    def test_restart(self):
        id=app.enqueue('p','render',Options())['id']
        app.update(id,'running',61,'processing')
        app.init()
        self.assertEqual(app.one('jobs',id)['status'],'queued')
        self.assertEqual(self.c.post('/api/control/'+id+'/cancel').status_code,200)
        self.assertEqual(app.one('jobs',id)['status'],'cancelled')
        self.assertNotEqual(self.c.post('/api/control/'+id+'/retry').json()['id'],id)
    def test_reject(self):
        self.assertEqual(self.c.post('/api/import?name=bad.mp4',content=b'not a video').status_code,422)
        self.assertEqual(self.c.get('/api/media/invalid/source').status_code,404)
        self.assertEqual(self.c.post('/api/import?name=x',headers={'origin':'https://example.com'},content=b'x').status_code,403)
        self.assertEqual(app.media(),[])
    def test_render_api(self):
        original=SOURCE.read_bytes()
        with self.c as c:
            r=c.post('/api/import?name=demo.mp4',content=original)
            self.assertEqual(r.status_code,200,r.text)
            pid=r.json()['id']
            def complete(options,action):
                res=c.post('/api/jobs/'+pid+'?action='+action,json=options)
                self.assertEqual(res.status_code,200,res.text)
                id=res.json()['id']
                for _ in range(1800):
                    j=app.one('jobs',id)
                    if j['status'] in ['failed','done']:break
                    time.sleep(.25)
                self.assertEqual(j['status'],'done',j['message'])
                return id
            opt=dict(language='en',format='Preview',gpu=True)
            a=complete(opt,'analyze')
            p=c.get('/api/media/'+a+'/timeline.json').json()
            # Single projects now render through the director: pauses are trimmed inside the shot sequence.
            kept=[r for m in p.get('mediaAnalysis',[]) for r in m.get('retained') or []]
            gaps=any(y['start']-x['end']>.3 for x,y in zip(kept,kept[1:]))
            self.assertTrue(p['removed'] or gaps,'expected pauses to be removed')
            self.assertGreater(len(p['words']),5)
            self.assertIn('Python',p['keywords'])
            w=p['sourceWords']
            w[2]['text']='AI'
            w[3]['text']='agent'
            id=complete(dict(opt,words=w),'render')
            base='/api/media/'+id+'/'
            srt=c.get(base+'captions.srt').text   # corrected words reach captions (grouping depends on the style)
            self.assertIn('AI',srt);self.assertIn('agent',srt)
            self.assertEqual(c.get(base+'video.mp4',headers={'Range':'bytes=0-30'}).status_code,206)
            self.assertLess(c.get(base+'quality.json').json()['peakDB'],0)
            with zipfile.ZipFile(app.DATA/id/'package.zip') as z:self.assertIsNone(z.testzip())
            self.assertEqual(original,SOURCE.read_bytes())
            self.assertEqual(original,c.get('/api/media/'+pid+'/source').content)
            complete(opt,'proxy')
    def test_assets(self):
        assets=[dict(id=k*32,kind=kind,path=path,tags=['api']) for k,kind,path in [('a','image',e.ROOT/'inspect.jpg'),('b','music',e.ROOT/'sample.wav'),('c','sfx',e.ROOT/'sample.wav')]]
        options=Options(format='Landscape',framing='fill',music='b'*32,sfx='c'*32,denoise=True,words=[Word(start=4.3,end=4.7,text='API')])
        e.process(SOURCE,app.DATA/'cache',app.DATA/'export',options,assets,lambda *_:None,lambda:None)
        self.assertTrue(json.loads((app.DATA/'export/timeline.json').read_text())['broll'])
if __name__=='__main__':unittest.main()
