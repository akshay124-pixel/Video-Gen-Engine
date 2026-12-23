"""Sample the actual libass raster instead of trusting estimated text widths."""
import re
import captions
from timeline import Word,ordered

def inspect(p,opt,folder,ff):
    ordered([Word(**w) for w in p['words']],p['duration'])
    width,height=(480,270) if opt.format=='Landscape' else (270,480)
    hz=10 if p['duration']<=180 else 2
    for attempt in range(2):
        src=f"color=black:s={width}x{height}:r={hz}:d={p['duration']},ass=captions.ass,bbox=min_val=36"
        log=ff(['-f','lavfi','-i',src,'-f','null','-'],True)
        boxes=[tuple(map(int,m)) for m in re.findall(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)',log)]
        if not boxes:
            if p['words'] and opt.style.caption!='off' and sum(w['end']-w['start'] for w in p['words'])>1:raise ValueError('Captions did not produce visible pixels')
            return dict(samples=0,rate=hz)
        bounds=[min(b[0] for b in boxes),max(b[1] for b in boxes),min(b[2] for b in boxes),max(b[3] for b in boxes)]
        if bounds[0]>=width*.035 and bounds[1]<width*.965 and bounds[2]>=height*.028 and bounds[3]<height*.89:
            return dict(samples=len(boxes),rate=hz,bounds=bounds,raster=[width,height],adjustments=attempt)
        if not attempt:
            small=opt.style.model_copy(update=dict(captionSize=max(45,int(opt.style.captionSize*.8))))
            captions.write(folder,p,opt.model_copy(update=dict(style=small)))
            p['render']['style']['captionSize']=small.captionSize
            p['recipe']['style']['captionSize']=small.captionSize
    raise ValueError('Text extends outside the safe area. Shorten labels or reduce font size.')
