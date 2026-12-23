"""Exercise the Windows launchers on loopback without opening a browser."""
import subprocess,os,time,http.client,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
    def request(path):
        c=http.client.HTTPConnection('127.0.0.1',8765,timeout=8)
        c.request('GET',path)
        r=c.getresponse()
        assert r.status==200,r.status
        return r.read()
    try:request('/')
    except OSError:pass
    else:raise SystemExit('Close the running studio before the startup test')
    p=subprocess.Popen(['cmd.exe','/c',str(ROOT/'start.bat')],env=dict(os.environ,STUDIO_NO_BROWSER='1'))
    for _ in range(80):
        if p.poll() is not None:raise SystemExit('Server exited during startup')
        try:
            assert b'AI Edit Studio' in request('/')
            break
        except OSError:time.sleep(.25)
    else:raise SystemExit('Startup timed out')
    try:
        print(json.loads(request('/api/state'))['hardware'])
        print('Jobs',len(json.loads(request('/api/jobs'))))
    finally:
        subprocess.run(['cmd.exe','/c',str(ROOT/'stop.bat')],check=True)
        assert p.wait(timeout=20)==0
    print('Startup, HTTP and shutdown passed')
