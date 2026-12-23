import unittest,json,shutil
from pathlib import Path
from test_sequence import ROOT,generate
import server as api,engine as e
from timeline import Options,Clip,Style
from director import Sequence,Shot
from dna import profiles
class LayoutTests(unittest.TestCase):
    def test_overlap(self):
        s=Shot(first=0,frames=30,source='a'*32,sourceIn=0.,sourceOut=1.,speed=1.,focus=.5,layout='main',transition='cut')
        with self.assertRaises(ValueError):Sequence(fps=30,shots=[s,s])
        with self.assertRaises(ValueError):Clip(id='../source')
    def test_layouts(self):
        generate()
        original=api.DATA
        api.DATA=ROOT/'test-store'
        try:
            api.init()
            api.stop.clear()
            def add(name,kind,path):
                from uuid import uuid4
                id=uuid4().hex
                target=api.DATA/id
                target.mkdir()
                shutil.copyfile(path,target/'source')
                meta=e.probe(target/'source',kind)
                api.db('insert into media values(?,?,?,?,?,?,?)',id,name,kind,'[]','','',json.dumps(meta))
                return id
            cam=add('camera','project',ROOT/'presenter.mp4')
            screen=add('screen','take',ROOT/'screen.mp4')
            still=add('still','image',e.ROOT/'inspect.jpg')
            api.db('update media set kind=? where id=?','still',still)
            voice=add('voice','music',e.ROOT/'sample.wav')
            api.db('update media set kind=? where id=?','voice',voice)
            for mode in ['stack','rounded','voice']:
                with self.subTest(mode=mode):
                    opt=Options(style=Style(**profiles()[2]),format='Preview',language='off',noFace=True,package=False)
                    opt.style.layout='screen' if mode=='voice' else mode
                    opt.clips=[Clip(id=voice if mode=='voice' else cam,role='voice' if mode=='voice' else 'presenter',end=2.),Clip(id=still if mode=='voice' else screen,role='support',offset=.15)]
                    id=api.enqueue(cam,'render',opt)['id']
                    api.execute(api.one('jobs',id))
                    j=api.one('jobs',id)
                    self.assertEqual(j['status'],'done',j['message'])
                    self.assertTrue((api.DATA/id/'thumbnail.jpg').exists())
                    self.assertEqual(e.probe(api.DATA/id/'video.mp4')['width'],720)
                    print(mode,id)
        finally:api.DATA=original
