"""V3 engine tests: provider gateway (against a local mock server), scene planning + fact checks,
motion component rendering, scene edits and the command center. No network or paid API is used."""
import json,threading,unittest,tempfile,subprocess
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import providers,scenes,mograph,commands,engine
from timeline import Options

def words(text,step=.4):return [dict(text=w,start=round(i*step,3),end=round(i*step+.35,3)) for i,w in enumerate(text.split())]
def timeline(text,d=None):
    w=words(text);return dict(duration=d or w[-1]['end']+3,size=(1080,1920),hook=None,brief={'topic':''},words=w,scenes=[])

class Mock(BaseHTTPRequestHandler):
    reply={}
    def log_message(self,*a):pass
    def do_GET(self):
        body=json.dumps(dict(data=[dict(id='mock-model')])).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)
    def do_POST(self):
        n=int(self.headers['Content-Length']);req=json.loads(self.rfile.read(n))
        Mock.last=dict(req=req,auth=self.headers.get('Authorization'))
        body=json.dumps(dict(choices=[dict(message=dict(content=json.dumps(Mock.reply)))],usage=dict(prompt_tokens=100,completion_tokens=50))).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)

class Gateway(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv=HTTPServer(('127.0.0.1',0),Mock);threading.Thread(target=c.srv.serve_forever,daemon=True).start()
        c.cfg=providers.Config(name='unittest-mock',kind='compatible',url=f'http://127.0.0.1:{c.srv.server_port}/v1',model='mock-model',retries=0,timeout=10)
    @classmethod
    def tearDownClass(c):c.srv.shutdown();providers.delete_secret('unittest-mock')
    def test_models_and_test(self):
        self.assertEqual(providers.list_models(self.cfg)[0]['id'],'mock-model')
        r=providers.test(self.cfg);self.assertTrue(r['ok']);self.assertTrue(r['modelFound']);self.assertTrue(r['local'])
    def test_secret_roundtrip_and_header(self):
        providers.set_secret('unittest-mock','sk-test-123')
        self.assertEqual(providers.get_secret('unittest-mock'),'sk-test-123')
        Mock.reply=dict(story='s',scenes=[])
        providers.generate(self.cfg,'sys','prompt',scenes.PlanSchema)
        self.assertEqual(Mock.last['auth'],'Bearer sk-test-123')
        self.assertNotIn('sk-test-123',json.dumps(Mock.last['req']))
    def test_ai_plan_validated_and_fact_checked(self):
        t=timeline('Maine npx skills add tw93/Mole chalaya aur 14.57 GB free hua')
        Mock.reply=dict(story='cleanup',scenes=[
            dict(start=.5,end=3,component='terminal',props=dict(command='npx skills add tw93/mole'),purpose='cmd',evidence='npx skills add tw93/Mole'),
            dict(start=3.5,end=6,component='counter',props=dict(value=99,unit='GB'),purpose='fake',evidence='none'),
            dict(start=6.5,end=8,component='hologram',props={},purpose='bad')])
        opt=Options(provider='unittest-mock')
        plan,meta=scenes.ai_plan(t,opt,self.cfg,lambda:None)
        ok,bad=scenes.validate(plan.scenes,t,opt,'ai')
        self.assertEqual([s['component'] for s in ok],['terminal'])
        reasons=' '.join(b['reason'] for b in bad)
        self.assertIn('not found in transcript',reasons);self.assertIn('Unknown component',reasons)
        self.assertEqual(meta['model'],'mock-model')
    def test_invalid_json_is_rejected(self):
        Mock.reply=dict(scenes='not a list')
        with self.assertRaises(providers.ProviderError) as cm:providers.generate(self.cfg,'s','p',scenes.PlanSchema)
        self.assertEqual(cm.exception.kind,'bad_output')
    def test_missing_cloud_key_fails_fast(self):
        cfg=providers.Config(name='unittest-nokey',kind='anthropic',model='x')
        with self.assertRaises(providers.ProviderError) as cm:providers.generate(cfg,'s','p',scenes.PlanSchema)
        self.assertEqual(cm.exception.kind,'auth')

class ClaudeMock(BaseHTTPRequestHandler):
    reply={}
    def log_message(self,*a):pass
    def do_POST(self):
        ClaudeMock.calls+=1;ClaudeMock.last=dict(path=self.path,key=self.headers.get('x-api-key'),req=json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        body=json.dumps(ClaudeMock.reply).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)

class Claude(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv=HTTPServer(('127.0.0.1',0),ClaudeMock);threading.Thread(target=c.srv.serve_forever,daemon=True).start()
        c.cfg=providers.Config(name='unittest-claude',kind='anthropic',url=f'http://127.0.0.1:{c.srv.server_port}/v1',model='claude-opus-5-6',retries=2,timeout=10)
        providers.set_secret('unittest-claude','test-key')
    @classmethod
    def tearDownClass(c):c.srv.shutdown();c.srv.server_close();providers.delete_secret('unittest-claude')
    def setUp(self):ClaudeMock.calls=0
    def test_thinking_blocks_and_token_floor(self):
        ClaudeMock.reply=dict(stop_reason='end_turn',usage=dict(input_tokens=10,output_tokens=5),content=[dict(type='thinking',thinking='{x}'),dict(type='text',text='{"story":"s","scenes":[]}')])
        plan,meta=providers.generate(self.cfg,'s','p',scenes.PlanSchema,max_tokens=3000)
        self.assertEqual((plan.story,meta['outputTokens'],ClaudeMock.last['path'],ClaudeMock.last['key']),('s',5,'/v1/messages','test-key'))
        self.assertGreaterEqual(ClaudeMock.last['req']['max_tokens'],16000);self.assertNotIn('temperature',ClaudeMock.last['req'])
    def test_refusal_and_truncation_are_not_retried(self):
        for stop,kind in (('refusal','refused'),('max_tokens','truncated')):
            ClaudeMock.calls=0;ClaudeMock.reply=dict(stop_reason=stop,content=[],usage=dict(input_tokens=10,output_tokens=5))
            with self.assertRaises(providers.ProviderError) as cm:providers.generate(self.cfg,'s','p',scenes.PlanSchema)
            self.assertEqual((cm.exception.kind,ClaudeMock.calls),(kind,1))

class Planner(unittest.TestCase):
    def test_deterministic_facts(self):
        t=timeline('First I ran npx skills add tw93 slash mole. Before, I had 4.4 GB free. After the clean up, I have 19 GB free. That is 14.57 GB recovered',30)
        r=scenes.plan(t,Options())
        comps={s['component']:s['props'] for s in r['scenes']}
        self.assertEqual(comps['terminal']['command'],'npx skills add tw93/mole')
        self.assertEqual((comps['before_after']['before'],comps['before_after']['after']),('4.4 GB','19 GB'))
        self.assertEqual((comps['counter']['value'],comps['counter']['label']),(14.57,'RECOVERED'))
        self.assertEqual(r['planner']['kind'],'deterministic')
    def test_quick_mode_has_no_scenes(self):
        self.assertEqual(scenes.plan(timeline('14 GB saved today'),Options(editMode='quick'))['scenes'],[])
    def test_no_fabrication(self):
        r=scenes.plan(timeline('aaj hum ek nayi cheez dekhenge jo kaafi useful hai'),Options())
        self.assertFalse([s for s in r['scenes'] if s['component'] in ('counter','terminal','before_after','github_card')])

class Motion(unittest.TestCase):
    def test_every_component_renders_alpha(self):
        props=dict(headline=dict(lines=['HELLO']),counter=dict(value=12),terminal=dict(command='git status'),agent_network=dict(center='Hub',nodes=['A','B']),
                   workflow=dict(steps=['A','B']),feature_list=dict(items=['A','B']),progress=dict(label='Disk',value=80),github_card=dict(repo='a/b'),
                   before_after=dict(before='1',after='2'),cta=dict(brand='X'),callout=dict(box=[.1,.1,.5,.3]))
        self.assertEqual(set(props),set(mograph.REGISTRY))
        with tempfile.TemporaryDirectory() as d:
            for name,p in props.items():
                f=mograph.render(name,p,180,320,10,1.0,dict(accent='#40F98B',canvas='#0D1218'),d)
                info=json.loads(subprocess.run(['ffprobe','-v','error','-show_entries','stream=pix_fmt,nb_frames','-of','json',str(f)],capture_output=True,text=True).stdout)['streams'][0]
                self.assertEqual(info['pix_fmt'],'argb',name)
    def test_props_are_strict(self):
        with self.assertRaises(Exception):mograph.validate('counter',dict(value=1,script='alert(1)'))

class Edits(unittest.TestCase):
    def test_scene_edits(self):
        p=dict(duration=10.)
        items=engine.apply_scene_edit([],dict(op='add',component='counter',start=1,end=3,props=dict(value=5,unit='GB')),p,None)
        items=engine.apply_scene_edit(items,dict(op='props',index=0,props=dict(label='SAVED')),p,None)
        items=engine.apply_scene_edit(items,dict(op='retime',index=0,start=2,end=4),p,None)
        self.assertEqual((items[0]['start'],items[0]['props']['label']),(2.,'SAVED'))
        self.assertEqual(engine.apply_scene_edit(items,dict(op='remove',index=0),p,None),[])
    def test_command_center(self):
        t=timeline('That is 14.57 GB recovered',12);t['scenes']=[dict(component='terminal',start=1,end=3,props=dict(command='ls'))]
        opt=Options()
        r=commands.interpret('make the facecam smaller, remove the terminal and add a subscribe CTA',opt,t,[])
        kinds=[(o['op'],o.get('key') or o['edit']['op']) for o in r['operations']]
        self.assertIn(('style','faceSize'),kinds);self.assertIn(('scene','remove'),kinds);self.assertIn(('scene','add'),kinds)
        self.assertEqual(r['planner'],'deterministic')

if __name__=='__main__':unittest.main()
