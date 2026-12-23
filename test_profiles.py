import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import server as app
from dna import profiles
from timeline import Options
from director import decide

class Profiles(unittest.TestCase):
    def setUp(self):
        self.prev=app.DATA
        self.tmp=tempfile.TemporaryDirectory()
        app.DATA=Path(self.tmp.name)
        app.init()
        self.c=TestClient(app.app,headers={'x-studio':'local'})
    def tearDown(self):
        self.c.close()
        app.DATA=self.prev
        self.tmp.cleanup()
    def test_versioning(self):
        style=profiles()[1]
        self.assertEqual(self.c.post('/api/styles',json=style).status_code,422)
        style.update(name='My reference')
        for i in [1,2]:
            style['captionSize']-=2
            r=self.c.post('/api/styles',json=style)
            self.assertEqual(r.json()['version'],i)
        self.assertEqual([s['captionSize'] for s in self.c.get('/api/versions?name=My%20reference').json()],[80,82])
        sheets=self.c.get('/api/state').json()['sheets']
        self.assertEqual(self.c.get('/api/sheets/Mole').status_code,200 if 'Mole' in sheets else 404)
        self.assertEqual('Mole' in sheets,app.sheet_path('Mole').is_file())
        for ref in self.c.get('/api/references').json():
            if ref['sheet']:self.assertEqual(self.c.get(ref['sheet']).status_code,200)
        self.assertEqual(self.c.get('/api/sheets/unknown').status_code,422)
    def test_reference(self):
        ref=self.c.post('/api/import?kind=reference&name=ref.mp4',content=Path('sample.mp4').read_bytes()).json()['id']
        job=app.jobs()[0]
        app.stop.clear()
        app.execute(app.one('jobs',job['id']))
        j=app.one('jobs',job['id'])
        self.assertEqual(j['status'],'done',j['message'])
        result=self.c.get('/api/media/'+job['id']+'/reference.json').json()
        self.assertTrue(result['measurements']['motionPercentiles'])
        self.assertEqual(self.c.post('/api/reference/'+ref).status_code,200)
    def test_missing_clip(self):
        p=self.c.post('/api/import?kind=project&name=x.mp4',content=Path('sample.mp4').read_bytes()).json()['id']
        self.assertEqual(self.c.post('/api/draft/'+p,json={'clips':[{'id':'f'*32}]}).status_code,404)
        self.assertEqual(self.c.post('/api/draft/'+p,json={'clips':[{'id':p,'speed':0}]}).status_code,422)
        self.assertEqual(self.c.post('/api/draft/'+p,json={'clips':[{'id':p,'start':1.,'end':3.}]}).status_code,200)
        self.assertEqual(self.c.get('/api/draft/'+p).json()['clips'][0]['end'],3.)
