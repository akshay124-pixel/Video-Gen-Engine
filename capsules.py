"""Caption plates use local font metrics and per-word anchoring."""
from functools import lru_cache
from pathlib import Path
import os,re
@lru_cache(maxsize=32)
def metrics(font,fs):
    from PIL import ImageFont
    name={'Arial':'arialbd.ttf','Segoe UI':'segoeuib.ttf','Bahnschrift':'bahnschrift.ttf','Nirmala UI':'NirmalaB.ttf','Arial Black':'ariblk.ttf','Segoe UI Black':'seguibl.ttf'}[font]
    f=ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name),fs)
    return f,fs/sum(f.getmetrics())

def plate(w,h):
    x=round(w/2);y=round(h/2);r=max(2,round(h*.17))
    return f'm 0 {r} b 0 0 0 0 {r} 0 l {2*x-r} 0 b {2*x} 0 {2*x} 0 {2*x} {r} l {2*x} {2*y-r} b {2*x} {2*y} {2*x} {2*y} {2*x-r} {2*y} l {r} {2*y} b 0 {2*y} 0 {2*y} 0 {2*y-r}'

def draw(ts,split,k,fs,y,s,W,H,a,b,accent):
    if any(re.search('[ऀ-ॿ]',t) for t in ts):return ''
    try:f,scale=metrics(s.font,fs)
    except (ImportError,OSError):return ''
    lines=[list(range(split))]
    if split<len(ts):lines.append(list(range(split,len(ts))))
    result=''
    def add(level,x,y,body,style):
        return f'Dialogue: {level},{a},{b},Main,,0,0,0,,{{\\pos({round(x)},{round(y)})\\fs{fs}'+style+'}'+body+'\n'
    for line,indices in enumerate(lines):
        widths=[f.getlength(ts[j])*scale for j in indices]
        gap=fs*.34
        total=sum(widths)+gap*(len(indices)-1)
        if total>W*.85:return ''
        left=W/2-total/2
        cy=y*H+(line-(len(lines)-1)/2)*fs*1.05
        for j,width in zip(indices,widths):
            cx=left+width/2
            left+=width+gap
            if j==k:
                intro=rf'\fscx88\fscy88\t(0,{s.entry},\fscx100\fscy100)' if s.animation!='none' else ''
                result+=add(1,cx,cy,plate(width+fs*.23,fs*.91),rf'\bord0\shad0\1c{accent}&\blur1'+intro+r'\p1')
                ink='&H15110D&' if s.marker=='block' else '&HFFFFFF&'
                result+=add(2,cx,cy,ts[j],rf'\bord0\shad0\1c{ink}'+intro)
            else:result+=add(2,cx,cy,ts[j],r'\blur0.45')
    return result
