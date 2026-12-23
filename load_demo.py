"""Optional one-time import of the tested synthetic project. Run with server stopped."""
from pathlib import Path
import shutil,json
from fastapi.testclient import TestClient
import server as app
from timeline import Options
root=Path(__file__).resolve().parent/'demo/multiclip'

def seed():
    app.init()
    name='Editing DNA - synthetic walkthrough.mp4'
    if any(m['name']==name for m in app.media()):return
    recipe=json.loads((root/'StartNowHQ/timeline.json').read_text(encoding='utf8'))['recipe']
    with TestClient(app.app,headers={'x-studio':'local'}) as c:
        for i,clip in enumerate(recipe['clips']):
            src=root/'test-store'/clip['id']
            file=src/'source'
            res=c.post('/api/import',params=dict(name=name if i==0 else ['','Screen demo.mp4','Closing.mp4'][i],kind='project' if i==0 else 'take'),content=file.read_bytes()).raise_for_status()
            clip['id']=res.json()['id']
            cache=app.DATA/clip['id']/'cache'
            cache.mkdir()
            # These copies share the tested source bytes and speech model.
            for pattern in ('words-*.json','pauses.json','vision2.json','voice.wav','metadata.json'):
                for data in (src/'cache').glob(pattern):shutil.copyfile(data,cache/data.name)
        key=recipe['clips'][0]['id']
        app.store(key,Options.model_validate(recipe))
        print('Queued',app.enqueue(key,'render',Options.model_validate(recipe)))

if __name__=='__main__':seed()
