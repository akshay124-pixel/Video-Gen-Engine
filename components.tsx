import React from 'react'
import {ArrowUpFromLine, PictureInPicture, Sparkles, Film, Captions, AudioLines} from 'lucide-react'
export const seconds=(v:number)=>Math.floor(v/60)+':'+String(Math.floor(v%60)).padStart(2,'0')
export function ImportArea({open,busy}:{open:()=>void,busy:boolean}){
 return <button className="drop" disabled={busy} onClick={open}>
 <svg viewBox="0 0 252 142" width="240" aria-hidden>
 <defs><linearGradient id="film" x2="0.9" y2="1"><stop stopColor="#aa96ff"/><stop offset="1" stopColor="#5339c2"/></linearGradient>
 <pattern id="perf" width="14" height="10" patternUnits="userSpaceOnUse"><rect x="3" y="2" width="7" height="5" rx="1.5" fill="#171327"/></pattern></defs>
 {[[-15,13,-15],[20,9,13],[0,0,-4]].map(([x,y,r],i)=><g key={i} transform={'translate('+x+' '+y+') rotate('+r+' 126 70)'}><rect x="62" y="23" width="128" height="92" rx="10" fill={['#372e5e','#514485','url(#film)'][i]} stroke="#bcaeff" strokeOpacity=".55"/>
 <path d="M70 30H182V40H70ZM70 100H182V110H70Z" fill="url(#perf)"/></g>)}
 <path d="M114 54Q114 50 118 52L144 67Q148 69 144 72L118 87Q114 89 114 84Z" fill="white"/>
 <path d="M206 12Q207 28 222 29Q207 30 206 46Q205 30 190 29Q205 28 206 12M39 79Q40 90 50 91Q40 92 39 103Q38 92 28 91Q38 90 39 79" fill="#d4c9ff"/></svg>
 <strong>{busy?'Importing footage…':'Drop your clips here'}</strong>
 <span>Video, narration and images · up to 4 GiB per file</span>
 <b className="primary"><ArrowUpFromLine/>Choose videos</b></button>
}
export function Timeline({plan,time,seek}:{plan:any,time:number,seek:(t:number)=>void}){
 const d=plan?.duration||0
 return <section className="timeline"><div className="flex justify-between"><strong>Timeline</strong><span className="mono">{seconds(time)} / {seconds(d)}</span></div>
 <div className="tracks" onClick={e=>{const b=e.currentTarget.getBoundingClientRect();if(d)seek(d*(e.clientX-b.left)/b.width)}}>
 <div className="ticks">{d>0&&[0,1,2,3,4].map(n=><span key={n}>{seconds(n*d/5)}</span>)}</div>
 {[Film,Captions,AudioLines].map((Icon,k)=><div key={k} className={'track tr'+k}><Icon/>{plan&&(k===1?plan.captions.map((g:number[],i:number)=><i key={i} style={{left:100*plan.words[g[0]].start/d+'%',width:100*(plan.words[g[g.length-1]].end-plan.words[g[0]].start)/d+'%'}}>{g.map(j=>plan.words[j].text).join(' ')}</i>):(plan.sequence?.shots.map((s:any)=>({start:0,end:s.frames/plan.sequence.fps,label:s.layout}))||plan.retained).map((r:any,i:number)=><b key={i} style={{width:100*(r.end-r.start)/d+'%'}}>{k?'Voice':(i+1)+' · '+(r.label||'Clip')}</b>))}</div>)}
 {plan?.tracks?.secondary?.length>0&&<div className="track tr3"><PictureInPicture/>{plan.tracks.secondary.map((s:any,i:number)=><i key={i} style={{left:100*(s.first/plan.sequence.fps+s.supportDelay)/d+'%',width:100*s.supportDuration/d+'%'}}>{s.layout} · demo</i>)}</div>}
 {plan?.graphics?.length>0&&<div className="track tr4"><Sparkles/>{plan.graphics.map((c:any,i:number)=><i key={i} style={{left:100*c.start/d+'%',width:100*(c.end-c.start)/d+'%'}}>{c.kind} · {c.labels.join(' / ')}</i>)}</div>}
 {d>0&&<div className="cursor" style={{left:100*time/d+'%'}}/>}</div></section>
}
