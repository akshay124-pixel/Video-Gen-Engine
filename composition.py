"""Bounded two-input compositor. Cache a frame-addressable edit per shot.

Portrait output uses reference-derived layouts (see ARCHITECTURE.md):
  main    full-bleed presenter, face-centred crop, alternating punch-in and slow push
  circle  zoomed screen panel with ringed circular facecam (top right/left, or lower centre)
  stack   screen top half, presenter bottom half, accent divider
  screen  screen panel alone over the branded background
Landscape output keeps the original fit/fill compositor.
"""
import engine as e
import layers

def _even(x):return max(2,int(round(x/2))*2)
def _clip(v,a,b):return max(a,min(b,v))

def face_of(item,clip):
    vis=item['plan'].get('visualAnalysis',{})
    f=vis.get('face') or {}
    x=clip.focus if abs(clip.focus-.5)>.001 else f.get('x',.5)
    return x,f.get('y',.42),f.get('w',0.)

def cover(sw,sh,tw,th,fx,fy,zoom=1.,eye=.40):
    """Crop rect (w,h,x,y) in source pixels with aspect tw/th, centred on a face at fx,fy."""
    cw=min(sw,sh*tw/th)/zoom
    ch=cw*th/tw
    x=_clip(fx*sw-cw/2,0,sw-cw)
    y=_clip(fy*sh-ch*eye,0,sh-ch)
    return _even(cw),_even(ch),int(x)//2*2,int(y)//2*2

def screen_window(sw,sh,pw,ph,box):
    """Zoom window on the active region of a screen recording, at the panel aspect."""
    a=pw/ph
    x0,y0,x1,y1=box or (0,0,1,1)
    bw,bh=(x1-x0)*sw*1.2,(y1-y0)*sh*1.2
    cw=min(sw,max(bw,bh*a,sw*.45))
    ch=cw/a
    if ch>sh:ch=sh;cw=min(sw,ch*a)
    cx,cy=(x0+x1)/2*sw,(y0+y1)/2*sh
    x=_clip(cx-cw/2,0,sw-cw);y=_clip(cy-ch/2,0,sh-ch)
    return _even(cw),_even(ch),int(x)//2*2,int(y)//2*2

EASE_BACK='(1+2.70158*pow(clip((t-{d})/{len},0,1)-1,3)+1.70158*pow(clip((t-{d})/{len},0,1)-1,2))'
def slide(d,dist=70,length=.26):
    return f"{dist}*pow(max(0,1-(t-{d})/{length}),3)"

def render_shot(s,index,opt,threads,ff,folder=None):
    w,h=opt.size
    if h>w and index[s.source]['type']!='voice':return render_portrait(s,index,opt,threads,ff,folder)
    return render_landscape(s,index,opt,threads,ff)

def render_portrait(s,index,opt,threads,ff,folder):
    w,h=opt.size
    fps=opt.fps
    dur=s.frames/fps
    main=index[s.source]
    st=opt.style
    color='0x'+st.canvas[1:]
    accent='0x'+st.accent[1:]
    folder=folder or main['path'].parent
    args=['-ss',s.sourceIn,*e.input_args(main['path'],threads)]
    count=[1]
    graph=[]
    def node(x):graph.append(x)
    def png(path):
        args.extend(['-loop','1','-framerate',fps,'-t',f'{dur:.4f}','-i',path])
        count[0]+=1
        return count[0]-1
    msrc=main['plan']['source']
    sw,sh=msrc['width'],msrc['height']
    fx,fy,fw=face_of(main,main['clip'])
    node(f'[0:V:0]trim=duration={s.sourceOut-s.sourceIn},setpts=(PTS-STARTPTS)/{s.speed},fps={fps},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={s.frames},setpts=N/({fps}*TB),setsar=1[raw]')
    intensity=opt.intensity/100
    def push(label,out,W,H,z):
        """Smooth sub-pixel push-in: per-frame scale composited onto a fixed canvas."""
        if z<=0:
            node(f'[{label}]scale={W}:{H}:flags=bicubic,setsar=1[{out}]');return
        node(f"[{label}]scale=w='trunc({W}*(1+{z:.4f}*t/{dur:.4f})/2)*2':h='trunc({H}*(1+{z:.4f}*t/{dur:.4f})/2)*2':eval=frame:flags=bicubic[{out}z]")
        node(f'color=c={color}:s={W}x{H}:r={fps}:d={dur:.4f}[{out}c]')
        node(f"[{out}c][{out}z]overlay=x='(W-w)/2':y='(H-h)/2':eval=frame:shortest=1,setsar=1[{out}]")
    if not s.support:
        if main['role'] in ('screen','still','support') or main['type'] in ('screen','still'):
            # Screen with its own narration and no camera: framed panel.
            layout_panel(node,png,s,main,'raw',w,h,fps,dur,st,color,accent,folder,intensity,y0=round(h*.13),ph=round(h*.58),scene_label='scene',delay=0,stop=dur)
        else:
            punch=1.13 if s.variant%2 and fw<.45 else 1.
            cw,ch,x,y=cover(sw,sh,w,h,fx,fy,punch,eye=.36)
            node(f'[raw]crop={cw}:{ch}:{x}:{y}[pc]')
            push('pc','scene',w,h,(st.zoom or .04)*intensity*1.4)
    else:
        sub=index[s.support]
        still=sub['type']=='still'
        if still:args+=['-loop','1','-framerate',fps,*e.input_args(sub['path'].parent.parent/'source',1)]
        else:args+=['-ss',s.supportIn,*e.input_args(sub['path'],1)]
        count[0]+=1
        node(f'[1:V:0]trim=duration={s.supportDuration},setpts=PTS-STARTPTS,fps={fps},setsar=1,setpts=PTS+{s.supportDelay}/TB[demo]')
        delay=s.supportDelay
        stop=min(dur,delay+s.supportDuration)
        # Base under the demo: the presenter full frame (visible before/after a delayed support).
        cw,ch,x,y=cover(sw,sh,w,h,fx,fy,1.,eye=.36)
        node('[raw]split=3[rawA][rawB][rawC]')
        node(f'[rawA]crop={cw}:{ch}:{x}:{y},scale={w}:{h},setsar=1[pres]')
        bg=png(layers.background(folder,w,h,st.canvas,st.accent))
        node(f'[{bg}:v]format=yuv420p,setsar=1[bgv]')
        node(f"[pres][bgv]overlay=0:0:enable='between(t,{delay},{stop})':shortest=1[base]")
        lower=st.anchor=='lower'
        if s.layout in ('stack','split'):
            half=_even(h*.5)
            pw,ph=w,half
            box=sub['plan'].get('visualAnalysis',{}).get('activity')
            ssrc=sub['plan']['source']
            qw,qh,qx,qy=screen_window(ssrc['width'],ssrc['height'],pw,ph,box)
            node(f'[demo]crop={qw}:{qh}:{qx}:{qy}[dc]')
            push('dc','panel',pw,ph,.05*intensity)
            node(f"[base][panel]overlay=0:'-{slide(delay,90)}':eval=frame:enable='between(t,{delay},{stop})'[top]")
            bw,bh,bx,by=cover(sw,sh,w,h-half,fx,fy,1.,eye=.42)
            node(f'[rawB]crop={bw}:{bh}:{bx}:{by},scale={w}:{h-half},setsar=1[bottom]')
            node(f"[top][bottom]overlay=0:'{half}+{slide(delay,90)}':eval=frame:enable='between(t,{delay},{stop})'[tb]")
            node(f"[tb]drawbox=x=0:y={half-4}:w={w}:h=8:c={accent}:t=fill:enable='between(t,{delay},{stop})'[scene]")
            node('[rawC]nullsink')
        else:
            if lower:
                pw,ph=_even(w*.9),_even(h*.5)
                layout_panel(node,png,s,sub,'demo',w,h,fps,dur,st,color,accent,folder,intensity,y0=round(h*.055),ph=ph,pw=pw,scene_label='withpanel',delay=delay,stop=stop,base='base')
                D=_even(w*max(.22,st.faceSize/100))
                cx,cy=w//2,round(h*.795)
            else:
                layout_panel(node,png,s,sub,'demo',w,h,fps,dur,st,color,accent,folder,intensity,y0=round(h*.105),ph=_even(h*.6),pw=w,scene_label='withpanel',delay=delay,stop=stop,base='base',rounded=False)
                D=_even(w*max(.24,st.faceSize/100))
                cx=w-D//2-round(w*.045) if st.anchor!='left' else D//2+round(w*.045)
                cy=round(h*.105+D*.5+h*.025)
            # Circular facecam: face-centred square crop, ring baked in, masked, popped in.
            size=min(sw,sh,max(min(sw,sh)*.28,fw*sw*2.4 if fw else min(sw,sh)*.62))
            qx=int(_clip(fx*sw-size/2,0,sw-size))//2*2;qy=int(_clip(fy*sh-size*.46,0,sh-size))//2*2
            size=_even(size)
            ring=png(layers.circle_ring(folder,D))
            mask=png(layers.circle_mask(folder,D))
            node(f'[rawB]crop={size}:{size}:{qx}:{qy},scale={D}:{D}:flags=bicubic,setsar=1,format=yuv420p[cf]')
            node(f'[cf][{ring}:v]overlay=0:0:shortest=1,format=yuva420p[cfr]')
            node(f'[{mask}:v]format=gray[cm]')
            node('[cfr][cm]alphamerge[cam]')
            ease=EASE_BACK.format(d=delay,len=.32)
            node(f"[cam]scale=w='max(2,trunc({D}*{ease}/2)*2)':h=-2:eval=frame[camp]")
            node(f"[withpanel][camp]overlay=x='{cx}-w/2':y='{cy}-h/2':eval=frame:enable='between(t,{delay+.02},{stop})'[scene]")
            node('[rawC]nullsink')
    effects=[]
    if s.transition=='fade' and dur>.4:effects.append('fade=in:d=0.10:color='+color)
    node('[scene]'+','.join(effects+['format=yuv420p','setsar=1'])+'[picture]')
    voice=f'[0:a:0]atrim=duration={s.sourceOut-s.sourceIn},asetpts=PTS-STARTPTS,aresample=48000,atempo={s.speed}' if main['plan']['source']['audio'] else f'anullsrc=r=48000:cl=stereo:d={dur}'
    node(voice+f',aformat=channel_layouts=stereo,apad,atrim=end_sample={round(dur*48000)},afade=in:d=0.009,afade=out:st={max(0,dur-.012)}:d=0.012[sound]')
    ff([*args,'-filter_complex',';'.join(graph),'-map','[picture]','-map','[sound]','-t',f'{dur:.4f}','-c:v','libx264','-threads',threads,'-preset','veryfast','-crf',14 if opt.mode=='Quality' else 17,'-video_track_timescale',48000,'-c:a','pcm_s16le','part.mov'])

def layout_panel(node,png,s,item,label,w,h,fps,dur,st,color,accent,folder,intensity,y0,ph,pw=None,scene_label='scene',delay=0,stop=None,base=None,rounded=True):
    """Place a zoomed screen window as a panel. Rounded panels get an accent stroke and glow."""
    pw=_even(pw or w*.9);ph=_even(ph)
    stop=dur if stop is None else stop
    x0=(w-pw)//2
    ssrc=item['plan']['source']
    box=item['plan'].get('visualAnalysis',{}).get('activity')
    qw,qh,qx,qy=screen_window(ssrc['width'],ssrc['height'],pw,ph,box)
    tag=scene_label+'_'
    node(f'[{label}]crop={qw}:{qh}:{qx}:{qy}[{tag}c]')
    z=.06*intensity
    node(f"[{tag}c]scale=w='trunc({pw}*(1+{z:.4f}*t/{dur:.4f})/2)*2':h='trunc({ph}*(1+{z:.4f}*t/{dur:.4f})/2)*2':eval=frame:flags=bicubic[{tag}z]")
    node(f'color=c={color}:s={pw}x{ph}:r={fps}:d={dur:.4f}[{tag}k]')
    node(f"[{tag}k][{tag}z]overlay=x='(W-w)/2':y='(H-h)/2':eval=frame:shortest=1,setsar=1[{tag}p]")
    if base is None:
        bg=png(layers.background(folder,w,h,st.canvas,st.accent))
        node(f'[{bg}:v]format=yuv420p,setsar=1[{tag}bg]')
        base=tag+'bg'
    move=slide(delay,70)
    if rounded:
        r=max(18,round(w*.026))
        m=png(layers.rounded_mask(folder,pw,ph,r))
        pad=18
        fr=png(layers.panel_frame(folder,pw,ph,r,st.accent,pad))
        node(f'[{m}:v]format=gray[{tag}m]')
        node(f'[{tag}p]format=yuva420p[{tag}pa]')
        node(f'[{tag}pa][{tag}m]alphamerge[{tag}r]')
        node(f"[{base}][{tag}r]overlay=x={x0}:y='{y0}+{move}':eval=frame:enable='between(t,{delay},{stop})'[{tag}o]")
        node(f"[{tag}o][{fr}:v]overlay=x={x0-pad}:y='{y0-pad}+{move}':eval=frame:enable='between(t,{delay},{stop})'[{scene_label}]")
    else:
        node(f"[{base}][{tag}p]overlay=x={x0}:y='{y0}+{move}':eval=frame:enable='between(t,{delay},{stop})'[{tag}o]")
        node(f"[{tag}o]drawbox=x=0:y={y0+ph-3}:w={w}:h=5:c={accent}:t=fill:enable='between(t,{delay},{stop})'[{scene_label}]")

def render_landscape(s,index,opt,threads,ff):
    w,h=opt.size
    fps=opt.fps
    dur=s.frames/fps
    main=index[s.source]
    st=opt.style
    color='0x'+st.canvas[1:]
    accent='0x'+st.accent[1:]
    args=['-ss',s.sourceIn,*e.input_args(main['path'],threads)]
    graph=[]
    def node(expr):graph.append(expr)
    def fit(i,x,y,label):
        node(f'[{i}]scale={x}:{y}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={x}:{y}:(ow-iw)/2:(oh-ih)/2:{color},setsar=1[{label}]')
    def fill(i,x,y,label):
        node(f"[{i}]scale={x}:{y}:force_original_aspect_ratio=increase,crop={x}:{y}:'clip(iw*{s.focus}-ow/2,0,iw-ow)':(ih-oh)/2,setsar=1[{label}]")
    node(f'[0:V:0]trim=duration={s.sourceOut-s.sourceIn},setpts=(PTS-STARTPTS)/{s.speed},fps={fps},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={s.frames},setpts=N/({fps}*TB)[raw]')
    if not s.support:
        if s.layout=='main' and (main['role']=='presenter' or opt.framing=='fill'):
            fill('raw',w,h,'scene')
        elif st.background=='blur':
            node('[raw]split[sceneFG][sceneBG]')
            node(f'[sceneBG]scale={w//8}:{h//8},boxblur=10:2,eq=brightness=-0.17:saturation=0.65,scale={w}:{h},setsar=1[blur]')
            node(f'[sceneFG]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2[fit]')
            node('[blur][fit]overlay=(W-w)/2:(H-h)/2:shortest=1[scene]')
        else:fit('raw',w,h,'scene')
    else:
        sub=index[s.support]
        still=sub['type']=='still'
        if still:args+=['-loop','1','-framerate',fps,*e.input_args(sub['path'].parent.parent/'source',1)]
        else:args+=['-ss',s.supportIn,*e.input_args(sub['path'],1)]
        node(f'[1:V:0]trim=duration={s.supportDuration},setpts=PTS-STARTPTS,fps={fps},setsar=1[demo]')
        stop=s.supportDelay+s.supportDuration
        entrance='fade=in:d=0.13:alpha=1,' if s.supportDelay>.01 else ''
        leave=f'fade=out:st={max(.05,s.supportDuration-.16)}:d=0.14:alpha=1,' if stop<dur-.04 else ''
        if s.layout in ['stack','split']:
            sw,sh=w//2,h
            node(f'color={color}:s={w}x{h}:r={fps}:d={dur}[bg]')
            fit('raw',sw,sh,'cam')
            node(f'[bg][cam]overlay={w-sw}:0:shortest=1[base]')
            fit('demo',sw,sh,'panel')
            node(f"[panel]format=yuva420p,{entrance}{leave}setpts=PTS+{s.supportDelay}/TB[delayed]")
            node(f"[base][delayed]overlay=0:0:enable='between(t,{s.supportDelay},{stop})':eof_action=pass,drawbox=x={sw-1}:y=0:w=3:h={h}:c={accent}:t=fill[scene]")
        else:
            bubble=s.layout in ['circle','rounded']
            if bubble:node('[raw]split[full][portrait]')
            fit('full' if bubble else 'raw',w,h,'base')
            fit('demo',w,h,'panel')
            node(f'[panel]format=yuva420p,{entrance}{leave}setpts=PTS+{s.supportDelay}/TB[screen]')
            node(f"[base][screen]overlay=0:0:eof_action=pass:enable='between(t,{s.supportDelay},{stop})'[{'under' if bubble else 'scene'}]")
            if bubble:
                size=int(min(w,h)*st.faceSize/200)*2
                fill('portrait',size,size,'square')
                r=size//2
                node(f"[square]format=yuva444p,geq=lum='if(gt(hypot(X-{r},Y-{r}),{r-3}),235,lum(X,Y))':cb='cb(X,Y)':cr='cr(X,Y)':a='clip(({r}-hypot(X-{r},Y-{r}))*255,0,255)'[round]")
                x=round(w*.05) if st.anchor=='left' else w-size-round(w*.05)
                node(f"[under][round]overlay={x}:{round(h*.06)}:enable='between(t,{s.supportDelay},{stop})'[scene]")
    effects=[]
    if s.transition=='fade' and dur>.4:effects.append('fade=in:d=0.10:color='+color)
    node('[scene]'+','.join(effects+['format=yuv420p','setsar=1'])+'[picture]')
    voice=f'[0:a:0]atrim=duration={s.sourceOut-s.sourceIn},asetpts=PTS-STARTPTS,aresample=48000,atempo={s.speed}' if main['plan']['source']['audio'] else f'anullsrc=r=48000:cl=stereo:d={dur}'
    node(voice+f',aformat=channel_layouts=stereo,apad,atrim=end_sample={round(dur*48000)},afade=in:d=0.009,afade=out:st={max(0,dur-.012)}:d=0.012[sound]')
    ff([*args,'-filter_complex',';'.join(graph),'-map','[picture]','-map','[sound]','-c:v','libx264','-threads',threads,'-preset','veryfast','-crf',14 if opt.mode=='Quality' else 17,'-video_track_timescale',48000,'-c:a','pcm_s16le','part.mov'])
