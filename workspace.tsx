import React,{useState} from 'react'
import {ArrowUp,ArrowDown,Scissors,Eye,EyeOff,Undo2,Save,Plus,Play} from 'lucide-react'

export function SequenceEditor({clips,media,change,save,append,plan,restore,watch}:any){
 const [history,H]=useState<any[]>([])
 function commit(v:any[]){H([...history.slice(-15),clips]);change(v)}
 function update(i:number,k:string,v:any){commit(clips.map((c:any,j:number)=>i===j?{...c,[k]:v}:c))}
 function move(i:number,d:number){const a=[...clips];a.splice(i+d,0,...a.splice(i,1));commit(a)}
 return <><div className="actions"><label className="button"><Plus/>Add clips<input type="file" multiple hidden accept="video/*,audio/*,image/png,image/jpeg" onChange={e=>{append(Array.from(e.target.files||[]));e.target.value=''}}/></label>
 <button disabled={!history.length} onClick={()=>{change(history.at(-1));H(history.slice(0,-1))}}><Undo2/>Undo</button>
 <button onClick={save}><Save/>Save</button></div>
 <p>Order sets the story. Support uses the previous narration or presenter. Set a positive delay to introduce a demonstration later. Changes reset word corrections.</p>
 {clips.map((c:any,i:number)=>{
 const item=media.find((m:any)=>m.id===c.id)
 const end=c.end??(item?.meta.duration||4)
 const insight=plan?.mediaAnalysis?.find((a:any)=>a.id===c.id)
 return <article key={i+c.id} style={{opacity:c.enabled===false?.5:1}}>
 <strong>{i+1}　{item?.name}</strong>
 {insight&&<p>{insight.type} · {Math.round(insight.confidence*100)}% rule confidence · {insight.pauses.length} pauses</p>}
 <div className="actions">
 <button title="Preview source" onClick={()=>watch(c.id,c.start||0)}><Play/></button>
 <button title="Move up" disabled={!i} onClick={()=>move(i,-1)}><ArrowUp/></button>
 <button title="Move down" disabled={i===clips.length-1} onClick={()=>move(i,1)}><ArrowDown/></button>
 <button title="Split at midpoint" disabled={end-(c.start||0)<.3||c.role==='support'} onClick={()=>{let a=[...clips];let m=+(((c.start||0)+end)/2).toFixed(3);a.splice(i,1,{...c,end:m},{...c,start:m});commit(a)}}><Scissors/></button>
 <button title="Toggle clip" onClick={()=>update(i,'enabled',c.enabled===false)}>{c.enabled===false?<EyeOff/>:<Eye/>}</button>
 </div>
 <label className="row">Role<select value={c.role||'auto'} onChange={e=>update(i,'role',e.target.value)}>{['auto','presenter','screen','voice','support','main'].map(v=><option key={v}>{v}</option>)}</select></label>
 <details><summary>Trim and sync</summary>
 {['start','end','speed','offset','focus'].map((k,j)=><label key={k} className="row">{['In (s)','Out (s)','Speed ×','Support delay (s)','Crop center'][j]}<input type="number" step=".05" value={c[k]??[0,end,1,0,.5][j]} onChange={e=>update(i,k,+e.target.value)}/></label>)}
 </details></article>})}
 {plan?.recipe&&<button onClick={()=>restore(plan.recipe)}>Restore rendered settings</button>}</>
}

export function DNA({style,setStyle,api,refresh,fail,field,styles}:any){
 const [old,R]=useState<any>(),[name,N]=useState(''),[versions,V]=useState<any[]>([])
 function apply(delta:any){R(style);setStyle({...style,...delta})}
 const changes:any={
 'Smaller captions':{captionSize:Math.max(45,style.captionSize-7)},
 'More graphics':{motion:'cards',rhythm:Math.max(1,style.rhythm*.75)},
 'Emphasize hook':{hook:true,animation:'pop',entry:110},
 'Reduce zoom':{zoom:style.zoom*.6},
 'Simpler cuts':{transition:'cut'},
 'Smaller facecam':{faceSize:Math.max(16,style.faceSize-4)},
 'Smoother entry':{entry:Math.min(500,style.entry+75)},
 'AgentsRoom look':styles.find((s:any)=>s.name==='AgentsRoom')}
 async function save(){
 try{const s=await api('styles',{...style,name:name||style.name});setStyle(s);refresh();V(await api('versions?name='+encodeURIComponent(s.name)))}catch(ex){fail(ex)}}
 return <><p>{style.reference||style.name} · v{style.version} · {style.rhythm.toFixed(2)} s per beat</p>
 {field('Layout','layout',['auto','circle','rounded','stack','split','screen'],true)}
 {field('Camera anchor','anchor',['right','left','lower'],true)}
 {field('Camera %','faceSize',undefined,true,16,36)}
 {field('Graphics','motion',['auto','cards','diagram','terminal','off'],true)}
 {field('Entry ms','entry',undefined,true,50,500)}
 {field('Caption size','captionSize',undefined,true,45,100)}
 {field('Word style','marker',['ink','block','violet'],true)}
 <label className="row">Blend pacing<select value="" onChange={e=>{const d=styles.find((s:any)=>s.name===e.target.value);if(d)apply({rhythm:d.rhythm,entry:d.entry,interval:d.interval,pause:d.pause,transition:d.transition})}}><option value="">Choose style</option>{styles.map((s:any)=><option key={s.name}>{s.name}</option>)}</select></label>
 <h3>Refine this edit</h3>
 <div className="actions">{Object.keys(changes).map(t=><button key={t} onClick={()=>apply(changes[t])}>{t}</button>)}</div>
 {old&&<article>{Object.keys(style).filter(k=>old[k]!==style[k]).map(k=><p key={k}>{k}　{String(old[k])} → {String(style[k])}</p>)}<button onClick={()=>{setStyle(old);R(null)}}>Undo feedback</button></article>}
 <h3>Approved preferences</h3><input value={name} placeholder="Custom preset name" onChange={e=>N(e.target.value)}/>
 <button onClick={save}>Save revision</button><button onClick={()=>api('versions?name='+encodeURIComponent(name||style.name)).then(V).catch(fail)}>History</button>
 {versions.map((s:any)=><button key={s.version} onClick={()=>apply(s)}>Compare v{s.version}</button>)}</>
}
export function Inspector({plan}:any){
 if(!plan?.brief)return <p>Analyze the clips or run Auto Edit to view creative decisions.</p>
 return <>{Object.entries(plan.brief).map(([k,v]:any)=><div key={k}><h3>{k.replace(/[A-Z]/g,(m:string)=>' '+m)}</h3><p>{Array.isArray(v)?v.join(' · ')||'None':String(v)||'None'}</p></div>)}
 {plan.sequence?.shots.map((s:any,i:number)=><article key={i}>Shot {i+1} · {s.layout} · {s.transition}<p>Frames {s.first}–{s.first+s.frames-1} · Source {s.sourceIn.toFixed(2)}–{s.sourceOut.toFixed(2)} s</p></article>)}
 {plan.decisions?.map((d:any,i:number)=><p key={i}>{d.reason} {d.pairedBy}</p>)}</>
}
