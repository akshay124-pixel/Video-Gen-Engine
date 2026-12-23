import React,{useEffect,useState} from 'react'
import {Bot,Wand2,Undo2,Redo2,Trash2,Play,Plus,PlugZap,Cloud,HardDrive} from 'lucide-react'

const MODES=[['quick','Quick Edit','Cuts, captions, layouts and mastering only'],['flagship','AI Flagship','Creative direction, motion-graphic scenes, dynamic layouts'],['reference','Reference Edit','Flagship editing driven by the selected reference style']]
const fmt=(v:number)=>v.toFixed(2)+'s'

export function Director({opt,set,setStyle,style,plan,api,fail,submit,active,id,job,seek}:any){
 const [prov,P]=useState<any>({providers:[],kinds:[],defaults:{}}),[models,M]=useState<any[]>([]),[form,F]=useState<any>(null),[status,S]=useState('')
 const [registry,R]=useState<any>({}),[cmd,C]=useState(''),[preview,V]=useState<any>(null),[past,H]=useState<any[]>([]),[future,U]=useState<any[]>([])
 const [adding,A]=useState<any>(null),[editing,E]=useState<any>(null)
 const load=()=>api('providers').then(P).catch(fail)
 useEffect(()=>{load();api('mograph').then(R).catch(fail)},[])
 const current=prov.providers.find((p:any)=>p.name===opt.provider)
 const scenes=plan?.scenes||[],meta=plan?.scenePlan
 function snapshot(){H([...past.slice(-30),{opt:JSON.parse(JSON.stringify(opt))}]);U([])}
 function edit(e:any){snapshot();set('sceneEdits',[...(opt.sceneEdits||[]),e])}
 function restore(from:any[],to:any[],setFrom:any,setTo:any){const last=from[from.length-1];if(!last)return;setTo([...to,{opt:JSON.parse(JSON.stringify(opt))}]);setFrom(from.slice(0,-1));for(const k of Object.keys(last.opt))set(k,last.opt[k])}
 async function saveProvider(){try{const {local,hasKey,usage,...body}=form;await api('providers',body);F(null);S('Saved '+form.name+(form.apiKey?' · key stored in Windows Credential Manager':''));load()}catch(e){fail(e)}}
 async function test(name:string){S('Testing '+name+'…');try{const r=await api('providers/'+encodeURIComponent(name)+'/test',{});S(r.ok?`${name}: connected · ${r.models} models · ${r.latencyMs} ms${r.modelFound?'':' · selected model not found'}`:`${name}: ${r.error} – ${r.message}`)}catch(e){fail(e)}}
 async function discover(name:string){try{M(await api('providers/'+encodeURIComponent(name)+'/models'))}catch(e){fail(e)}}
 async function remove(name:string){await fetch('/api/providers/'+encodeURIComponent(name),{method:'DELETE',headers:{'x-studio':'local'}});if(opt.provider===name)set('provider','');load()}
 async function ask(){try{V(await api('command',{text:cmd,options:{...opt,style},job}))}catch(e){fail(e)}}
 function apply(){
  if(!preview)return;snapshot()
  let s={...style},o:any={},edits=[...(opt.sceneEdits||[])]
  for(const op of preview.operations){if(op.op==='style')s={...s,[op.key]:op.value};else if(op.op==='option')o[op.key]=op.value;else edits.push(op.edit)}
  setStyle(s);for(const k of Object.keys(o))set(k,o[k]);set('sceneEdits',edits);V(null);C('')
 }
 return <div className="director">
  <h3>Edit mode</h3>
  <div className="modes">{MODES.map(([k,l,d])=><button key={k} className={(opt.editMode||'flagship')===k?'picked':''} onClick={()=>set('editMode',k)} title={d}><b>{l}</b><small>{d}</small></button>)}</div>
  <RefStudio api={api} fail={fail} style={style} setStyle={setStyle} set={set}/>
  <h3><Bot size={14}/> Creative director model</h3>
  <label className="row"><span>Planner</span><select value={opt.provider||''} onChange={e=>set('provider',e.target.value)}>
   <option value="">Built-in (deterministic, no AI)</option>
   {prov.providers.map((p:any)=><option key={p.name} value={p.name}>{p.name} · {p.model||'no model'} · {p.local?'local':'cloud'}</option>)}</select></label>
  {current&&!current.local&&<small className="warn"><Cloud size={12}/> Cloud provider: the transcript and scene metadata are sent to {current.kind}. Usage may be billed by that provider{current.budgetUSD?` (limit $${current.budgetUSD})`:''}.</small>}
  {!opt.provider&&<small className="hint">Reduced-capability mode: scenes come from transcript patterns (numbers, commands, tools, roles). Add Ollama below for free local AI planning.</small>}
  <label className="row col"><span>Instructions for the AI editor</span><textarea rows={3} maxLength={1200} value={opt.instructions||''} placeholder="e.g. Keep the hook punchy, show the terminal command, end with a subscribe CTA" onChange={e=>set('instructions',e.target.value)}/></label>
  <details className="providers"><summary><PlugZap size={13}/> AI providers ({prov.providers.length})</summary>
   {prov.providers.map((p:any)=><div className="provider" key={p.name}><span>{p.local?<HardDrive size={12}/>:<Cloud size={12}/>} <b>{p.name}</b> {p.kind} · {p.model||'—'}{p.hasKey?' · key stored':''}{p.usage?.calls?` · ${p.usage.calls} calls`:''}</span>
    <button onClick={()=>test(p.name)}>Test</button><button onClick={()=>{discover(p.name);F({...p,apiKey:''})}}>Edit</button><button onClick={()=>remove(p.name)}><Trash2 size={12}/></button></div>)}
   <button onClick={()=>F({name:'Ollama',kind:'ollama',url:'',model:'',timeout:180,retries:2,budgetUSD:0,priceInPerM:0,priceOutPerM:0,apiKey:''})}><Plus size={12}/> Add provider</button>
   {form&&<div className="providerForm">
    <label className="row"><span>Name</span><input value={form.name} onChange={e=>F({...form,name:e.target.value})}/></label>
    <label className="row"><span>Type</span><select value={form.kind} onChange={e=>F({...form,kind:e.target.value})}>{prov.kinds.map((k:string)=><option key={k}>{k}</option>)}</select></label>
    <label className="row"><span>Endpoint</span><input value={form.url} placeholder={prov.defaults[form.kind]} onChange={e=>F({...form,url:e.target.value})}/></label>
    <label className="row"><span>Model</span><input list="models" value={form.model} onChange={e=>F({...form,model:e.target.value})}/><datalist id="models">{models.map((m:any)=><option key={m.id} value={m.id}>{m.vision?'vision':''}</option>)}</datalist></label>
    {form.kind!=='ollama'&&<label className="row"><span>API key</span><input type="password" autoComplete="off" value={form.apiKey} placeholder={form.hasKey?'stored – leave blank to keep':'stored in Windows Credential Manager'} onChange={e=>F({...form,apiKey:e.target.value})}/></label>}
    {form.kind!=='ollama'&&<label className="row"><span>Spend limit $</span><input type="number" min={0} value={form.budgetUSD} onChange={e=>F({...form,budgetUSD:+e.target.value})}/></label>}
    <div className="buttons"><button className="primary" onClick={saveProvider}>Save</button><button onClick={()=>F(null)}>Cancel</button></div>
   </div>}
   {status&&<small>{status}</small>}
  </details>

  <h3><Wand2 size={14}/> Scene plan {meta?.planner&&<small>· {meta.planner.kind==='ai'?`AI: ${meta.planner.provider} / ${meta.planner.model}`:meta.planner.kind}</small>}</h3>
  {!plan&&<small className="hint">Render or analyze to see the planned scenes.</small>}
  {meta?.planner?.story&&<p className="story">{meta.planner.story}</p>}
  <ol className="scenes">{scenes.map((s:any,i:number)=><li key={i}>
   <div className="sceneHead"><button title="Jump" onClick={()=>seek(s.start)}><Play size={11}/></button><b>{s.component}</b><span>{fmt(s.start)}–{fmt(s.end)}</span><em>{s.source}</em>
    <button title="Edit" onClick={()=>E({index:i,start:s.start,end:s.end,props:JSON.stringify(s.props,null,1)})}>Edit</button><button title="Remove" onClick={()=>edit({op:'remove',index:i,component:s.component,at:s.start})}><Trash2 size={11}/></button></div>
   <small>{s.purpose}{s.evidence?` · evidence: “${s.evidence}”`:''}</small>
   {plan?.renderLog?.[i]&&<small className="ok">rendered in {plan.renderLog[i].seconds}s</small>}
  </li>)}</ol>
  {editing&&<div className="providerForm">
   <label className="row"><span>Start</span><input type="number" step={.1} value={editing.start} onChange={e=>E({...editing,start:+e.target.value})}/></label>
   <label className="row"><span>End</span><input type="number" step={.1} value={editing.end} onChange={e=>E({...editing,end:+e.target.value})}/></label>
   <label className="row col"><span>Properties (validated on render)</span><textarea rows={5} value={editing.props} onChange={e=>E({...editing,props:e.target.value})}/></label>
   <div className="buttons"><button className="primary" onClick={()=>{try{const props=JSON.parse(editing.props);snapshot();set('sceneEdits',[...(opt.sceneEdits||[]),{op:'retime',index:editing.index,component:scenes[editing.index].component,at:scenes[editing.index].start,start:editing.start,end:editing.end},{op:'props',index:editing.index,component:scenes[editing.index].component,at:editing.start,props}]);E(null)}catch(e){fail('Properties must be valid JSON')}}}>Apply</button><button onClick={()=>E(null)}>Cancel</button></div></div>}
  {meta?.rejected?.length>0&&<details><summary>{meta.rejected.length} proposal(s) rejected</summary>{meta.rejected.map((r:any,i:number)=><small key={i} className="warn">{r.component} @ {(+r.start).toFixed(1)}s: {r.reason}</small>)}</details>}
  <button onClick={()=>A({component:Object.keys(registry)[0]||'headline',start:0,end:2,props:'{}'})}><Plus size={12}/> Add motion scene</button>
  {adding&&<div className="providerForm">
   <label className="row"><span>Component</span><select value={adding.component} onChange={e=>A({...adding,component:e.target.value})}>{Object.keys(registry).map(k=><option key={k}>{k}</option>)}</select></label>
   <small className="hint">Props: {Object.keys(registry[adding.component]?.props||{}).join(', ')}</small>
   <label className="row"><span>Start</span><input type="number" step={.1} value={adding.start} onChange={e=>A({...adding,start:+e.target.value})}/></label>
   <label className="row"><span>End</span><input type="number" step={.1} value={adding.end} onChange={e=>A({...adding,end:+e.target.value})}/></label>
   <label className="row col"><span>Properties JSON</span><textarea rows={4} value={adding.props} onChange={e=>A({...adding,props:e.target.value})}/></label>
   <div className="buttons"><button className="primary" onClick={()=>{try{edit({op:'add',component:adding.component,start:adding.start,end:adding.end,props:JSON.parse(adding.props)});A(null)}catch(e){fail('Properties must be valid JSON')}}}>Add</button><button onClick={()=>A(null)}>Cancel</button></div></div>}
  {(opt.sceneEdits||[]).length>0&&<small className="hint">{opt.sceneEdits.length} pending scene edit(s) · applied on next render <button onClick={()=>{snapshot();set('sceneEdits',[])}}>Clear</button></small>}

  <h3><Bot size={14}/> AI command center</h3>
  <textarea rows={2} value={cmd} placeholder="Make the facecam smaller · Add a subscribe CTA · Edit this like my Mole reference" onChange={e=>C(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey))ask()}}/>
  <div className="buttons"><button className="primary" disabled={!cmd.trim()} onClick={ask}>Preview changes</button>
   <button disabled={!past.length} onClick={()=>restore(past,future,H,U)} title="Undo"><Undo2 size={13}/></button>
   <button disabled={!future.length} onClick={()=>restore(future,past,U,H)} title="Redo"><Redo2 size={13}/></button></div>
  {preview&&<div className="preview"><small>{preview.summary} · {preview.planner}</small>
   <ul>{preview.operations.map((o:any,i:number)=><li key={i}>{o.op==='scene'?`scene ${o.edit.op} ${o.edit.component||'#'+o.edit.index}`:`${o.op} ${o.key} → ${JSON.stringify(o.value)}`} <small>{o.why}</small></li>)}</ul>
   {preview.unsupported.map((u:string,i:number)=><small key={i} className="warn">{u}</small>)}
   <div className="buttons"><button className="primary" disabled={!preview.operations.length} onClick={apply}>Apply {preview.operations.length}</button><button onClick={()=>V(null)}>Discard</button></div></div>}
  <button className="primary wide" disabled={!id||!!active} onClick={()=>submit('render')}>Render with these decisions</button>
 </div>
}

function RefStudio({api,fail,style,setStyle,set}:any){
 const [refs,R]=useState<any[]>([]),[open,O]=useState(''),[note,N]=useState('')
 useEffect(()=>{api('references').then(R).catch(fail)},[])
 const sel=refs.find(r=>r.key===open)
 async function apply(r:any){try{const s=await api('references/apply',{key:r.key,style});setStyle(s);set('editMode','reference');N('Applied measured characteristics from '+r.name+' (accent only when confidence ≥ 0.5)')}catch(e){fail(e)}}
 return <details className="providers refstudio"><summary>Reference Studio ({refs.length})</summary>
  <small className="hint">Import more references in Assets (kind: reference); analysis runs automatically.</small>
  {refs.map(r=><div key={r.key} className="provider"><span><b>{r.name}</b>{r.pending?' · analysis pending':r.analysis?` · ${r.analysis.measured.shotCount} shots · ${r.analysis.measured.meanShotSeconds}s avg · ${r.analysis.measured.loudness.integratedLUFS} LUFS`:''}</span>
   {r.analysis&&<><button onClick={()=>O(open===r.key?'':r.key)}>{open===r.key?'Hide':'Inspect'}</button><button onClick={()=>apply(r)}>Apply</button></>}</div>)}
  {sel&&<div className="refdetail">
   <div className="swatches">{sel.analysis.measured.palette.map((p:any)=><span key={p.hex} title={p.hex+' · '+Math.round(p.share*100)+'%'} style={{background:p.hex,flex:p.share}}/>)}</div>
   <small>Measured: {sel.analysis.measured.duration}s · {sel.analysis.measured.size.join('×')} · {sel.analysis.measured.fps} fps · cuts at {sel.analysis.measured.cuts.map((c:any)=>c.time.toFixed(1)).join(', ')}s · true peak {sel.analysis.measured.loudness.truePeakDBFS} dBFS</small>
   {sel.analysis.inferred.map((x:any)=><small key={x.key} className="hint">Inferred {x.key}: <b style={x.key==='accent'?{color:x.value}:{}}>{String(x.value)}</b> · confidence {x.confidence.toFixed(2)} · {x.basis}</small>)}
   {sel.sheet&&<img src={sel.sheet} alt="scene breakdown" style={{width:'100%',borderRadius:6}}/>}
  </div>}
  {note&&<small className="ok">{note}</small>}
 </details>
}
