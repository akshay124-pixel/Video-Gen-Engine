"""Import only the synthetic fixture into the running local studio."""
import httpx,time,json
from pathlib import Path
with httpx.Client(base_url='http://127.0.0.1:8765/api/',headers={'x-studio':'local'},trust_env=False,timeout=45) as c:
    project=c.post('import?name=Python%20agent%20demo.mp4',content=Path('sample.mp4').read_bytes()).raise_for_status().json()['id']
    def submit(action,options):
        job=c.post('jobs/'+project+'?action='+action,json=options).raise_for_status().json()['id']
        prev=None
        for _ in range(600):
            j=next(j for j in c.get('jobs').json() if j['id']==job)
            if j!=prev: print(j['message'],flush=True)
            if j['status']=='done':return job
            if j['status']=='failed':raise RuntimeError(j['message'])
            prev=j
            time.sleep(.5)
        raise TimeoutError()
    style=c.get('state').json()['styles'][0]
    style['brand']='DEV   /   LAB'
    opt=dict(language='en',style=style,format='Short')
    a=submit('analyze',opt)
    words=c.get('media/'+a+'/timeline.json').json()['sourceWords']
    # Known spoken script. Correct only this fixture.
    if [w['text'] for w in words[2:4]]==['I','-Agent']:
        words[2]['text']='AI'
        words[3]['text']='agent'
    job=submit('render',dict(opt,words=words))
    print(job,c.get('media/'+job+'/quality.json').json())
    target=Path('demo/short')
    target.mkdir(parents=True,exist_ok=True)
    for file in ['video.mp4','package.zip','timeline.json','quality.json','captions.srt','captions.ass','thumbnail.jpg']:
        (target/file).write_bytes(c.get('media/'+job+'/'+file).raise_for_status().content)
