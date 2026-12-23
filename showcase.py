"""Render the three profile variants against the synthetic integration fixture."""
import json,time,shutil,ctypes,subprocess
from pathlib import Path
from test_sequence import ROOT
from timeline import Options
from dna import profiles
import server as app
from contextlib import contextmanager

class Memory(ctypes.Structure):
    _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(key,ctypes.c_size_t) for key in ['peak','current','q1','q2','q3','q4','file','peakfile']]

@contextmanager
def measurements():
    original=subprocess.Popen
    records=[]
    class Tracked(original):
        def __exit__(self,*args):
            try:return super().__exit__(*args)
            finally:
                if hasattr(self,'_handle'):
                    counters=Memory()
                    counters.cb=ctypes.sizeof(counters)
                    h=ctypes.c_void_p(int(self._handle))
                    stamps=[ctypes.c_ulonglong() for _ in range(4)]
                    if ctypes.windll.psapi.GetProcessMemoryInfo(h,ctypes.byref(counters),counters.cb) and ctypes.windll.kernel32.GetProcessTimes(h,*map(ctypes.byref,stamps)):
                        records.append((Path(self.args[0]).name,counters.peak/2**20,(stamps[2].value+stamps[3].value)/1e7))
    subprocess.Popen=Tracked
    try:yield records
    finally:subprocess.Popen=original

if __name__=='__main__':
    app.DATA=ROOT/'test-store'
    app.init()
    template=Path((ROOT/'latest.txt').read_text())
    plan=json.loads((template/'timeline.json').read_text(encoding='utf8'))
    for idx in (3,2,1):
        opt=Options.model_validate(plan['recipe'])
        style=profiles()[idx]
        opt.style=type(opt.style)(**style)
        opt.style.brand='DEV LAB'
        opt.style.outro='Follow for more'
        opt.format='Short' if idx==3 else 'Preview'
        if idx!=3:opt.style.motion='cards'
        opt.noFace=idx==1
        job=app.enqueue(opt.clips[0].id,'render',opt)['id']
        start=time.monotonic()
        with measurements() as records:app.execute(app.one('jobs',job))
        row=app.one('jobs',job)
        if row['status']!='done':raise RuntimeError(row['message'])
        target=ROOT/opt.style.name
        target.mkdir(exist_ok=True)
        for file in (app.DATA/job).iterdir():
            if file.name not in ('video.mp4','quality.json','publish.txt'):shutil.copyfile(file,target/file.name)
        stats=dict(seconds=round(time.monotonic()-start,2),peakChildMiB=round(max((x[1] for x in records),default=0),1),childCPUSeconds=round(sum(x[2] for x in records),2),processCount=len(records))
        print(opt.style.name,stats,flush=True)
        (target/'timing.json').write_text(json.dumps(stats,indent=2))
        subprocess.run(['ffmpeg','-loglevel','error','-y','-i',target/'final_video.mp4','-vf','fps=2,scale=180:320,tile=5x3','-frames:v','1',target/'sheet.jpg'],check=True)
