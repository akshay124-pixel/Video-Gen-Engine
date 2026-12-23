"""Static raster layers for the portrait compositor, generated locally with Pillow and cached.

Masks and frames are cheap PNG overlays instead of per-pixel geq expressions, which keeps
shot rendering fast on CPU.
"""
from pathlib import Path
from functools import lru_cache
import hashlib

def _rgb(h):return tuple(int(h[i:i+2],16) for i in (1,3,5))

def _name(folder,kind,*args):
    key=hashlib.sha1(repr((kind,)+args).encode()).hexdigest()[:12]
    return Path(folder)/f'{kind}_{key}.png'

def background(folder,w,h,canvas,accent,glow=.16):
    """Dark canvas with a soft accent radial wash near the lower centre and a vignette."""
    path=_name(folder,'bg',w,h,canvas,accent,glow)
    if path.exists():return path
    from PIL import Image,ImageChops
    import numpy as np
    y,x=np.mgrid[0:h,0:w].astype('float32')
    base=np.array(_rgb(canvas),dtype='float32')
    acc=np.array(_rgb(accent),dtype='float32')
    # Wash: elliptical falloff centred low on the canvas.
    d=np.sqrt(((x-w*.5)/(w*.75))**2+((y-h*.82)/(h*.42))**2)
    wash=np.clip(1-d,0,1)**2*glow
    # Vignette darkens corners slightly.
    v=np.sqrt(((x-w/2)/(w*.8))**2+((y-h/2)/(h*.8))**2)
    vig=1-np.clip(v-.55,0,1)*.45
    img=(base*(1-wash[...,None])+acc*wash[...,None])*vig[...,None]
    Image.fromarray(np.clip(img,0,255).astype('uint8'),'RGB').save(path)
    return path

def circle_mask(folder,d):
    path=_name(folder,'cmask',d)
    if path.exists():return path
    from PIL import Image,ImageDraw
    s=4
    m=Image.new('L',(d*s,d*s),0)
    ImageDraw.Draw(m).ellipse((0,0,d*s-1,d*s-1),fill=255)
    m.resize((d,d),Image.LANCZOS).save(path)
    return path

def circle_ring(folder,d,ring='#FFFFFF',width=None):
    """Ring drawn on the inner edge of a d×d circle, with a faint inner shadow."""
    width=width or max(4,round(d*.022))
    path=_name(folder,'ring',d,ring,width)
    if path.exists():return path
    from PIL import Image,ImageDraw,ImageFilter
    import numpy as np
    s=4
    img=Image.new('RGBA',(d*s,d*s),(0,0,0,0))
    shade=Image.new('RGBA',(d*s,d*s),(0,0,0,0))
    ImageDraw.Draw(shade).ellipse((width*s,width*s,d*s-width*s,d*s-width*s),outline=(0,0,0,90),width=width*s*2)
    shade=shade.filter(ImageFilter.GaussianBlur(width*s))
    img.alpha_composite(shade)
    ImageDraw.Draw(img).ellipse((s,s,d*s-s,d*s-s),outline=_rgb(ring)+(255,),width=width*s)
    mask=Image.new('L',(d*s,d*s),0)
    ImageDraw.Draw(mask).ellipse((0,0,d*s-1,d*s-1),fill=255)
    img.putalpha(Image.fromarray(np.minimum(np.array(img.getchannel('A')),np.array(mask))))
    img.resize((d,d),Image.LANCZOS).save(path)
    return path

def rounded_mask(folder,w,h,r):
    path=_name(folder,'rmask',w,h,r)
    if path.exists():return path
    from PIL import Image,ImageDraw
    s=3
    m=Image.new('L',(w*s,h*s),0)
    ImageDraw.Draw(m).rounded_rectangle((0,0,w*s-1,h*s-1),radius=r*s,fill=255)
    m.resize((w,h),Image.LANCZOS).save(path)
    return path

def panel_frame(folder,w,h,r,accent,pad=18,stroke=3,glow=True):
    """Accent stroke and outer glow around a w×h rounded panel. Output is (w+2pad)×(h+2pad)."""
    path=_name(folder,'frame',w,h,r,accent,pad,stroke,glow)
    if path.exists():return path
    from PIL import Image,ImageDraw,ImageFilter
    W,H=w+2*pad,h+2*pad
    img=Image.new('RGBA',(W,H),(0,0,0,0))
    c=_rgb(accent)
    if glow:
        g=Image.new('RGBA',(W,H),(0,0,0,0))
        ImageDraw.Draw(g).rounded_rectangle((pad-2,pad-2,pad+w+1,pad+h+1),radius=r+2,outline=c+(150,),width=stroke+6)
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(pad*.45)))
    ImageDraw.Draw(img).rounded_rectangle((pad-stroke//2,pad-stroke//2,pad+w+stroke//2-1,pad+h+stroke//2-1),radius=r,outline=c+(255,),width=stroke)
    # Keep the panel interior transparent so the video shows through.
    hole=Image.new('L',(W,H),255)
    ImageDraw.Draw(hole).rounded_rectangle((pad+stroke//2+1,pad+stroke//2+1,pad+w-stroke//2-2,pad+h-stroke//2-2),radius=max(1,r-stroke),fill=0)
    import numpy as np
    a=np.minimum(np.array(img.getchannel('A')),np.array(hole))
    img.putalpha(Image.fromarray(a))
    img.save(path)
    return path
