import re,motion,capsules
from pathlib import Path
def clock(t,srt=False):
    rate=1000 if srt else 100
    sec,sub=divmod(round(t*rate),rate)
    return f'{sec//3600:02}:{sec//60%60:02}:{sec%60:02}'+(f',{sub:03}' if srt else f'.{sub:02}')

def write(folder,p,opt):
    s=opt.style
    W,H=p['size']
    accent='&H00'+s.accent[5:7]+s.accent[3:5]+s.accent[1:3]
    size=round(min(W*s.captionSize/1000,H*.064))
    ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{s.font},{size},&H00FFFFFF,{accent},&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{size*(.085 if s.reference else .056):.2f},{3 if s.reference else 2},5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def event(a,b,text,y,fs,effect=''):
        nonlocal ass
        if round(a*100)>=round(b*100):return
        if not .08<=y<=.82 or fs<8:raise ValueError('Unsafe caption position or word too long')
        ass+=f'Dialogue: 0,{clock(a)},{clock(b)},Main,,0,0,0,,{{\\pos({W//2},{round(y*H)})\\fs{fs}{effect}}}{text}\n'
    def safe(t):return re.sub(r'[{}\\\r\n]','',t)
    words=p['words']
    srt=''
    for n,ids in enumerate(p['captions'],1):
        a,b=words[ids[0]]['start'],words[ids[-1]]['end']
        ts=[words[i]['text'] for i in ids]
        srt+=f'{n}\n{clock(a,True)} --> {clock(b,True)}\n{" ".join(ts)}\n\n'
        if s.caption=='off':continue
        split=min(range(1,len(ts)),key=lambda k:abs(len(' '.join(ts[:k]))-len(' '.join(ts[k:])))) if len(' '.join(ts))>13 and len(ts)>1 else len(ts)
        length=max(len(' '.join(ts[:split])),len(' '.join(ts[split:])))
        fs=min(size,int(.87*W/max(1,length)))
        for k,i in enumerate(ids if s.caption=='active' else ids[:1]):
            if s.marker!='ink' and s.caption=='active':
                start=words[i]['start']
                stop=words[ids[k+1]]['start'] if k+1<len(ids) else b
                if round(start*100)>=round(stop*100):continue
                fragment=capsules.draw(ts,split,k,fs,motion.caption_y(p,s,start),s,W,H,clock(start),clock(stop),accent)
                if fragment:
                    ass+=fragment
                    continue
            parts=[]
            for j,t in enumerate(ts):
                color=s.caption=='active' and k==j or s.caption=='clean' and t.strip('.,!?') in p['keywords']
                if color and s.marker!='ink':
                    fg=r'&H171209&' if s.marker=='block' else r'&HFFFFFF&'
                    parts.append(r'{\1c'+fg+r'\3c'+accent+r'&\bord'+str(round(fs*.095))+r'\shad0}'+t+r'{\rMain\fs'+str(fs)+'}')
                    continue
                parts.append((r'{\1c'+accent+'&}'+t+r'{\1c&HFFFFFF&}' if color else t))
            line=' '.join(parts[:split])+(r'\N'+' '.join(parts[split:]) if split<len(parts) else '')
            effect='' if k or s.animation=='none' else r'\fad(55,0)' if s.animation=='fade' else r'\fscx94\fscy94\t(0,100,\fscx100\fscy100)'
            event(words[i]['start'],words[ids[k+1]]['start'] if s.caption=='active' and k+1<len(ids) else b,line,motion.caption_y(p,s,words[i]['start']),fs,effect.replace('0,100,',f'0,{s.entry},'))
    if s.brand and not s.reference:event(0,p['duration'],safe(s.brand),.094,min(round(size*.46),int(.8*W/len(s.brand))),r'\alpha&H33&')
    for o in p['overlays']:
        if s.reference and o['type'] in ('cta','hook'):continue
        t=safe(o['text'])
        y=.16 if s.position>30 else .69
        if o['type']=='cta' and s.reference:
            fs=min(round(size*.72),int(.78*W/max(1,len(t))))
            event(o['start'],o['end'],capsules.plate(min(.84*W,fs*(len(t)*.53+1.6)),fs*1.5),y,fs,r'\bord0\shad0\1c'+accent+r'&\fad(120,160)\p1')
            event(o['start'],o['end'],t,y,fs,r'\bord0\shad0\1c&H17130D&\fad(120,160)')
            continue
        if s.animation!='none':
            # Animated rule under the topical label, rendered as an ASS vector.
            width=round(W*.072)
            effect=r'\bord0\shad0\1c'+accent+r'&\fscx5\t(0,280,\fscx100)\fad(70,180)\p1'
            event(o['start'],o['end'],f'm 0 0 l {width} 0 {width} 4 0 4',y+min(.048,size/H*.69),size,effect)
        event(o['start'],o['end'],t,y,min(size,int(.83*W/max(1,len(t)))),r'\1c'+accent+r'&\fad(120,160)\fsp2')
    ass+=motion.compile_ass(p,clock)
    ass+=motion.compile_extras(p,clock,opt)
    (folder/'captions.ass').write_text(ass,encoding='utf-8-sig')
    (folder/'captions.srt').write_text(srt,encoding='utf-8')
