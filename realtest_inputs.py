"""Build pseudo-raw test clips from the reference Shorts (read-only) for end-to-end testing.

No camera originals were supplied, so these clips are cut from the finished references and cropped
to exclude most burned-in captions. They give real faces, real Hinglish speech and real UI footage.
Outputs go to demo/realtest/inputs. The Samples folder is only read.
"""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
S=ROOT/'Samples'
OUT=ROOT/'demo'/'realtest'/'inputs'
# name, source, start, duration, crop (y0,y1 as fraction of height), keep audio
CLIPS=[
 ('01_presenter_hook.mp4','AgentsRoom_V5_FINAL.mp4',2.0,2.95,(0,.62),True),
 ('02_screen_dashboard.mp4','StartNowHQ_Short_FINAL.mp4',26.2,5.2,(.06,.56),False),
 ('03_presenter_wide.mp4','StartNowHQ_Short_FINAL.mp4',21.0,1.6,(.58,1.),True),
 ('04_screen_shop.mp4','StartNowHQ_Short_FINAL.mp4',16.1,3.6,(.03,.50),False),
 ('05_presenter_closeup.mp4','StartNowHQ_Short_FINAL.mp4',22.95,1.5,(0,.62),True),
 ('06_presenter_outro.mp4','AgentsRoom_V5_FINAL.mp4',37.0,4.4,(0,.55),True),
]
# Screen footage + local Windows SAPI narration (synthetic, clearly labelled) so the planner has spoken
# facts (a command, before/after values) that the reference-derived clips do not contain.
NARRATED=[
 ('07_screen_terminal_vo.mp4','Mole_Short_FINAL.mp4',18.7,(.03,.48),'vo_install.wav'),
 ('08_screen_storage_vo.mp4','Mole_Short_FINAL.mp4',12.7,(.04,.47),'vo_result.wav'),
]
SETS={'base':[c[0] for c in CLIPS],
      'v3':['01_presenter_hook.mp4','07_screen_terminal_vo.mp4','03_presenter_wide.mp4','08_screen_storage_vo.mp4','02_screen_dashboard.mp4','06_presenter_outro.mp4']}
def narrated():
    for name,src,ss,(y0,y1),vo in NARRATED:
        if (OUT/name).exists():continue
        h0,h1=int(1920*y0)//2*2,int(1920*y1)//2*2
        import wave
        with wave.open(str(OUT/vo)) as w:dur=w.getnframes()/w.getframerate()+.3
        subprocess.run(['ffmpeg','-v','error','-y','-ss',str(ss),'-t','1.9','-i',str(S/src),'-i',str(OUT/vo),
            '-vf',f'crop=1080:{h1-h0}:0:{h0},setsar=1,loop=-1:size=57,trim=duration={dur:.2f},setpts=N/30/TB','-af','apad','-t',f'{dur:.2f}','-map','0:v','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
            '-c:a','aac','-b:a','160k',str(OUT/name)],check=True)
        print(name)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for name,src,ss,t,(y0,y1),audio in CLIPS:
        h0,h1=int(1920*y0)//2*2,int(1920*y1)//2*2
        vf=f'crop=1080:{h1-h0}:0:{h0},setsar=1'
        cmd=['ffmpeg','-v','error','-y','-ss',str(ss),'-t',str(t),'-i',str(S/src),'-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p']
        cmd+=['-c:a','aac','-b:a','160k'] if audio else ['-an']
        subprocess.run(cmd+[str(OUT/name)],check=True)
        print(name)
if __name__=='__main__':main();narrated()
