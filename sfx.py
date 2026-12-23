"""Procedural sound effects synthesized with FFmpeg lavfi. No samples, no licences, deterministic.

whoosh  filtered pink-noise swell for layout changes
pop     short pitched blip for graphic and pill entrances
hit     soft low thump with a noise tail for the opening title
"""
from pathlib import Path
import engine as e

DIR=e.ROOT/'.cache'/'sfx'
RECIPES={
 'whoosh':"anoisesrc=c=pink:r=48000:a=0.9:d=0.5:seed=7,highpass=f=350,lowpass=f=5200,aphaser=type=t:speed=1.6:decay=0.5,afade=in:st=0:d=0.24:curve=exp,afade=out:st=0.24:d=0.26:curve=qsin,volume=0.9",
 'pop':"sine=f=1250:r=48000:d=0.09,asetrate=48000*0.92,aresample=48000,afade=in:d=0.004,afade=out:st=0.012:d=0.075:curve=exp,volume=0.8",
 'hit':"sine=f=62:r=48000:d=0.5,afade=in:d=0.005,afade=out:st=0.02:d=0.45:curve=exp,volume=1.4[a];anoisesrc=c=brown:r=48000:a=0.5:d=0.5:seed=3,lowpass=f=900,afade=in:d=0.005,afade=out:st=0.02:d=0.4:curve=exp,volume=0.6[b];[a][b]amix=inputs=2:normalize=0",
}
LEVEL={'whoosh':0.16,'pop':0.11,'hit':0.20}

def path(kind):
    DIR.mkdir(parents=True,exist_ok=True)
    target=DIR/(kind+'.wav')
    if not target.exists():
        tmp=DIR/(kind+'.tmp.wav')
        e.run(['ffmpeg','-nostdin','-v','error','-y','-filter_complex',RECIPES[kind]+',aformat=sample_fmts=s16:channel_layouts=stereo','-ar',48000,tmp])
        tmp.replace(target)
    return target
