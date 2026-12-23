import {SequenceEditor,DNA,Inspector} from './workspace'
import {Director} from './aistudio'
import {Clapperboard,Dna,ClipboardList} from 'lucide-react'
import React,{useEffect,useRef,useState} from 'react'
// @ts-ignore React DOM client is bundled by Vite
import {createRoot} from 'react-dom/client'
import {FolderOpen,SlidersHorizontal, Captions, Library, Layers, Cpu, Sparkles, Plus, Download, CircleCheck, Film, ArrowUpFromLine, X, Settings2} from 'lucide-react'
import {ImportArea,Timeline,seconds} from './components'
import './studio.css'
const url=(id:string,file:string)=>'/api/media/'+id+'/'+file
async function api(path:string,data?:any){
 const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'x-studio':'local','Content-Type':data instanceof File?'application/octet-stream':'application/json'},body:data instanceof File?data:JSON.stringify(data)})
 const v=await r.json()
 if(!r.ok)throw Error(typeof v.detail==='string'?v.detail:JSON.stringify(v.detail))
 return v
}
const pages=['Edit','Director','Sequence','DNA','Brief','Captions','Projects','Assets','Queue','System']
const icons=[SlidersHorizontal,Sparkles,Clapperboard,Dna,ClipboardList,Captions,FolderOpen,Library,Layers,Cpu]
function App(){
 const [data,D]=useState<any>({media:[],styles:[],hardware:{}}),[jobs,J]=useState<any[]>([]),[page,P]=useState('Edit'),[id,I]=useState(''),[job,K]=useState(''),[edited,E]=useState(false)
 const [plan,L]=useState<any>(),[words,W]=useState<any>(),[t,T]=useState(0),[err,A]=useState(''),[busy,B]=useState(false),[ref,R]=useState<any>(),[online,N]=useState(false)
 const [opt,O]=useState<any>({noFace:false,format:'Short',fps:30,mode:'Low',threads:2,language:'hinglish',framing:'auto',script:'roman',autoSfx:true,chapters:true,editMode:'flagship',provider:'',instructions:'',sceneEdits:[],intensity:65,package:true,cuts:true,denoise:false,gpu:false,music:'',sfx:''})
 const [asset,U]=useState({kind:'clip',tags:'',source:'',license:''})
 const [watching,Q]=useState(''),[notice,F]=useState(''),[ready,G]=useState('')
 const [custom,C]=useState('')
 const video=useRef<HTMLVideoElement>(null),picker=useRef<HTMLInputElement>(null)
 const projects=data.media.filter((m:any)=>m.kind==='project')
 const media=projects.find((m:any)=>m.id===id)
 const local=jobs.filter(j=>j.project===id),active=local.find(j=>['running','queued','cancelling'].includes(j.status))
 const done=local.filter(j=>j.status==='done'),proxy=done.find(j=>j.action==='proxy')
 const chosen=done.find(j=>j.id===job)||done.find(j=>['render','analyze'].includes(j.action))
 const result=chosen?.action==='render'?chosen:done.find(j=>j.action==='render')
 const style=opt.style||data.styles[0]
 function refresh(){return api('state').then(d=>{D(d);I(i=>i||d.media.find((m:any)=>m.kind==='project')?.id||'')}).catch(fail)}
 function fail(e:any){A(String(e.message||e))}
 useEffect(()=>{refresh();const stream=new EventSource('/api/events');stream.onmessage=e=>{J(JSON.parse(e.data));N(true)};stream.onerror=()=>N(false);return ()=>stream.close()},[])
 useEffect(()=>{let valid=true;L(null);if(!chosen)W(null)
 if(chosen)api('media/'+chosen.id+'/timeline.json').then(p=>{if(valid){L(p);E(chosen.action==='render');if(chosen.id===job)W(p.recipe?.words||null)}}).catch(fail)
 return ()=>{valid=false}},[chosen?.id,id])
 function select(i:string,j=''){Q('');F('');I(i);K(j);E(false);T(0);W(null);P('Edit');A('')}
 const clips=opt.clips||[]
 function restore(d:any){const {words,...settings}=d;O(settings);W(words||null);F('Settings loaded')}
 useEffect(()=>{let current=true;if(id){G('');api('draft/'+id).then(d=>{if(!current)return;if(d)restore(d);else{O((v:any)=>({...v,clips:[]}));W(null)}G(id)}).catch(fail)}return ()=>{current=false}},[id])
 function changeClips(v:any[]){W(null);set('clips',v);F('Unsaved sequence')}
 async function batch(files:File[],append=false){
 if(!files.length||busy)return
 B(true);A('')
 try{
 let project=append?id:'',added:any[]=[]
 for(const file of files){
 const kind=!project?'project':file.type.startsWith('audio/')?'voice':file.type.startsWith('image/')?'still':'take'
 const r=await api('import?'+new URLSearchParams({kind,name:file.name}),file)
 project=project||r.id;added.push({id:r.id})
 }
 const group=append?[...(clips.length?clips:[{id}]),...added]:added
 const demo=!append&&media?.name==='Editing DNA - synthetic walkthrough.mp4'
 const picked=demo&&style.brand==='DEV LAB'?{...style,brand:'',outro:''}:style
 const draft=await api('draft/'+project,{...opt,...(demo?{language:'auto',music:'',sfx:''}:{}),style:picked,clips:group,words:null})
 await refresh();select(project);restore(draft);P(group.length>1?'Sequence':'Edit');F(group.length+' clips imported')
 }catch(ex){fail(ex)}finally{B(false)}}
 async function saveDraft(){try{await api('draft/'+id,{...opt,style,words:words||null});F('Draft saved')}catch(ex){fail(ex)}}
 async function upload(file?:File,kind='project'){
 if(!file||busy)return
 B(true);A('')
 try{const r=await api('import?'+new URLSearchParams({...asset,name:file.name,kind}),file);await refresh()
 if(kind==='project')select(r.id)
 if(kind==='reference')P('Assets')
 }catch(e){fail(e)}finally{B(false)}}
 function set(k:string,v:any,isStyle=false){if(k==='style'&&style?.pause!==v.pause)W(null);O((o:any)=>({...o,...(isStyle?{style:{...style,[k]:v}}:{[k]:v})}))}
 function field(label:string,k:string,values?:any[],s=false,min?:number,max?:number){
 const value=(s?style:opt)[k]
 const change=(v:any)=>{set(k,v,s);if(['language','fps','cuts','pause'].includes(k))W(null)}
 return <label className="row"><span>{label}</span>{values?<select value={value} onChange={e=>change(typeof value==='number'?+e.target.value:e.target.value)}>{values.map(v=><option key={v}>{v}</option>)}</select>:
 typeof value==='boolean'?<input type="checkbox" checked={value} onChange={e=>change(e.target.checked)}/>:
 typeof value==='number'?<><input type="range" min={min} max={max} step={k==='zoom'?.005:k==='pause'?.05:1} value={value} onChange={e=>change(+e.target.value)}/><small>{value}</small></>:<input value={value} type={k==='accent'?'color':'text'} onChange={e=>change(e.target.value)}/>}</label>}
 async function submit(action:string){
 try{A('');const r=await api('jobs/'+id+'?action='+action,{...opt,style,words:words||null})
 if(action!=='proxy')K(r.id)
 if(action==='analyze'&&page!=='Brief')P('Captions')
 J(await api('jobs'))
 }catch(e){fail(e)}}
 function controls(j:any){return ['queued','running','failed','cancelled'].includes(j.status)&&<button onClick={()=>api('control/'+j.id+'/'+(['failed','cancelled'].includes(j.status)?'retry':'cancel'),{}).then(r=>{if(r.id!==j.id)K(r.id)}).catch(fail)}>{['failed','cancelled'].includes(j.status)?'Retry':'Cancel'}</button>}
 const original=data.media.find((m:any)=>m.id===(watching||id))
 const onShot=plan?.sequence?.shots.find((q:any)=>q.source===(watching||id)&&q.sourceIn<=t&&q.sourceOut>=t)
 const clockTime=onShot?onShot.first/plan.sequence.fps+(t-onShot.sourceIn)/onShot.speed:t
 const source=edited&&result?url(result.id,'video.mp4'):watching?url(watching,'source'):proxy?url(proxy.id,'proxy.mp4'):url(id,'source')
 const list=words||plan?.sourceWords||[]
 const open=()=>picker.current?.click()
 const fileButton=(name:string,kind:string)=><label className="button"><ArrowUpFromLine/>{name}<input hidden type="file" onChange={e=>{upload(e.target.files?.[0],kind);e.target.value=''}}/></label>
 const download=(file:string)=>result&&<a key={file} download href={url(result.id,file)}><Download/>{file}</a>
 const latest=active||local[0]
 return <div className="app" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();batch(Array.from(e.dataTransfer.files))}}>
 <header><div className="logo"><span><Sparkles/></span>AI Edit Studio</div><div className="path"> /　{media?.name||'New project'}</div><div className="grow"/><small className="status"><i style={{background:online?'#68deba':'#ffc771'}}/>{online?'Local studio':'Connecting'}</small>
 <button onClick={open}><Plus/>Import</button><input hidden ref={picker} type="file" multiple accept="video/*,audio/*,image/png,image/jpeg" onChange={e=>{batch(Array.from(e.target.files||[]));e.target.value=''}}/>
 <button className="primary" disabled={!id||ready!==id||!!active||busy||!online} onClick={()=>submit('render')}><Sparkles/>Auto Edit</button></header>
 <nav>{pages.map((p,i)=>{let Icon=icons[i];return <button key={p} className={page===p?'selected':''} onClick={()=>P(p)}><Icon/>{p}</button>})}</nav>
 <main><div className="toolbar"><div className="seg"><button className={!edited?'on':''} onClick={()=>{Q("");E(false)}}>Original</button><button className={edited?'on':''} disabled={!result} onClick={()=>E(true)}>Edited</button></div>
 <span>{edited&&result?plan?.size?.join(' × '):media?media.meta.width+' × '+media.meta.height:'Preview'}</span></div>
 <div className="canvas">{media?(!edited&&original?.meta.duration===0?<img src={source} className="still" alt={original.name}/>:<video ref={video} key={source} src={source} controls onTimeUpdate={e=>T(e.currentTarget.currentTime)} onError={()=>A('Playback unavailable. Create a proxy in Projects for browser playback.')}/>):<ImportArea open={open} busy={busy}/>}</div>
 {latest&&<div className={'progress '+latest.status}><span>{latest.action} · {latest.message}</span><div className="grow"/>{latest.status==='done'?<CircleCheck/>:<progress value={latest.progress} max={100}/>}{controls(latest)}</div>}
 {result&&<div className="downloads">{['video.mp4',...(plan?.render.package&&chosen===result?['package.zip']:[]),'captions.srt','captions.ass','timeline.json',...(plan?.version===2&&chosen===result?['quality_report.json','thumbnail.jpg','title.txt','description.txt','hashtags.txt','brief.json']:['quality.json'])].map(download)}</div>}
 <Timeline plan={plan} time={edited?t:Math.max(0,clockTime-(plan?.removed||[]).reduce((sum:number,r:any)=>sum+Math.max(0,Math.min(t,r.end)-r.start),0))} seek={v=>{if(video.current){let seek=v;if(!edited&&plan.sequence){const q=plan.sequence.shots.find((s:any)=>s.first+s.frames>v*plan.sequence.fps);if(q){Q(q.source);const at=q.sourceIn+(v-q.first/plan.sequence.fps)*q.speed;setTimeout(()=>{if(video.current)video.current.currentTime=at},200);return}}if(!edited)for(const cut of plan.removed)if(seek>=cut.start)seek+=cut.end-cut.start;video.current.currentTime=seek}}}/></main>
 <aside><h2><Settings2/>{page==='Edit'?'Edit settings':page}</h2>
 {notice&&<small className="notice">{notice}</small>}
 {page==='Sequence'&&id&&<label className="button">Load timeline<input type="file" hidden accept=".json" onChange={async e=>{try{const f=e.target.files?.[0];if(f){const v=JSON.parse(await f.text());if(v.version!==2||!v.recipe)throw Error('Use a version 2 timeline from this studio');restore(await api('draft/'+id,v.recipe))}}catch(ex){fail(ex)}}}/></label>}
 {page==='Sequence'&&(id?<SequenceEditor key={id} clips={clips.length?clips:[{id}]} media={data.media} change={changeClips} save={saveDraft} append={(f:File[])=>batch(f,true)} plan={plan} restore={restore} watch={(i:string,t:number)=>{Q(i);E(false);setTimeout(()=>{if(video.current)video.current.currentTime=t},200)}}/>:<button onClick={open}>Import a sequence</button>)}
 {page==='Director'&&style&&<Director opt={opt} set={set} style={style} setStyle={(v:any)=>set('style',v)} plan={plan} api={api} fail={fail} submit={submit} active={active} id={id} job={result?.id||''} seek={(v:number)=>{if(video.current&&result){E(true);setTimeout(()=>{if(video.current)video.current.currentTime=v},60)}}}/>}
 {page==='DNA'&&style&&<DNA style={style} setStyle={(s:any)=>set('style',s)} api={api} refresh={refresh} field={field} fail={fail} styles={data.styles}/>}
 {page==='Brief'&&<><button disabled={!id||!!active} onClick={()=>submit('analyze')}>Analyze clips</button><Inspector plan={plan}/></>}
 {page==='Edit'&&style&&<>
 <button onClick={()=>P('Sequence')}>{clips.length||(id?1:0)} clips · Arrange sequence</button>
 <h3>Editing DNA & presets</h3>
 <div className="styles">{data.styles.map((s:any,i:number)=><button className={style.name===s.name?'picked':''} key={s.name} onClick={()=>set('style',s)}><i style={{background:'linear-gradient(145deg,'+s.accent+'60,#15151b 88%)',fontFamily:s.font,color:s.accent}}>Aa</i>{s.name}{['AgentsRoom','StartNowHQ','Mole'].includes(s.name)&&<small className="beat">{s.rhythm.toFixed(1)}s</small>}{style.name===s.name&&<CircleCheck/>}</button>)}</div>
 <h3>Output</h3>{field('Format','format',['Short','Reel','Landscape','Preview'])}{field('Frame rate','fps',[24,25,30,50,60])}{field('Framing','framing',['auto','fit','fill'])}{field('Intensity','intensity',undefined,false,0,100)}
 {field('Trim silence','cuts')}{field('Publishing ZIP','package')}{field('No-face thumbnail','noFace')}
 <details><summary>Brand & motion</summary>{field('Watermark','brand',undefined,true)}{field('Outro','outro',undefined,true)}{field('Opening callout','hook',undefined,true)}{field('Accent','accent',undefined,true)}<label className="row">Canvas<input type="color" value={style.canvas} onChange={e=>set('canvas',e.target.value,true)}/></label>{field('Typeface','font',['Arial Black','Segoe UI Black','Segoe UI','Bahnschrift','Arial','Nirmala UI'],true)}{field('Animation','animation',['pop','fade','none'],true)}{field('Transition','transition',['soft','cut'],true)}{field('Backdrop','background',['blur','ink'],true)}{field('Zoom','zoom',undefined,true,0,.12)}{field('B-roll gap (s)','interval',undefined,true,4,120)}{field('Pause (s)','pause',undefined,true,.55,4)}</details>
 <details><summary>Audio mix</summary>{field('Reduce noise','denoise')}{field('Target LUFS','loudness',undefined,true,-22,-14)}
 {['music','sfx'].map(k=><label key={k} className="row">{k}<select value={opt[k]} onChange={e=>set(k,e.target.value)}><option value="">None</option>{data.media.filter((m:any)=>m.kind===k).map((m:any)=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>)}</details>
 <details><summary>Save & export style</summary><input placeholder="New style name" value={custom} onChange={e=>C(e.target.value)}/><button onClick={()=>api('styles',{...style,name:custom}).then(s=>{set('style',s);refresh()}).catch(fail)}>Save preset</button>
 <a href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(style,null,2))} download="style.json">Export JSON</a>
 <label className="button">Import JSON<input hidden type="file" accept=".json" onChange={async e=>{try{const file=e.target.files?.[0];if(file){const s=JSON.parse(await file.text());set('style',await api('styles',{...s,name:custom||s.name+' copy'}));refresh()}}catch(ex){fail(ex)}}}/></label></details></>}
 {page==='Projects'&&<><button onClick={open}><Plus/>New project</button>{projects.map((m:any)=><button className={'item '+(m.id===id?'picked':'')} key={m.id} onClick={()=>select(m.id)}><Film/>{m.name} · {seconds(m.meta.duration)}</button>)}{id&&media?.meta.video&&media?.meta.duration>0&&<button disabled={!!active} onClick={()=>submit('proxy')}>Create playback proxy</button>}</>}
 {page==='Captions'&&style&&<>{id&&<button onClick={saveDraft}>Save corrections</button>}{field('Speech','language',['hinglish','auto','en','hi','off'])}{field('Auto SFX','autoSfx')}{field('Chapter pills','chapters')}{field('Script','script',['original','roman','devanagari'])}{field('Highlight','caption',['active','clean','off'],true)}{field('Position %','position',undefined,true,20,76)}
 <button disabled={!id||!!active} onClick={()=>submit('analyze')}>Analyze before rendering</button><p>Review source words, then Auto Edit. Amber words have lower confidence. Changing speech language resets corrections.</p>
 {plan&&<p>{plan.mixedScript?'Mixed script':plan.language} · {plan.removed.length} pauses trimmed · {plan.keywords.join(' · ')}</p>}{plan&&list.length===0&&<p>No words detected.</p>}
 {list.map((w:any,i:number)=><label className="row" key={i}><button onClick={()=>{const fps=plan?.sequence?.fps;const q=plan?.sequence?.shots.find((s:any)=>s.first+s.frames>w.start*fps);if(q)Q(q.source);E(false);setTimeout(()=>{if(video.current)video.current.currentTime=q?q.sourceIn+(w.start-q.first/fps)*q.speed:w.start},150)}}>{w.start.toFixed(2)}s</button><input style={{color:w.confidence<.7?'#ffc471':''}} value={w.text} onChange={e=>W(list.map((a:any,j:number)=>i===j?{...a,text:e.target.value}:a))}/></label>)}</>}
 {page==='Assets'&&<>{data.sheets?.length>0&&<><h3>Reference sheets</h3><div className="actions">{data.sheets.map((n:string)=><a key={n} href={'/api/sheets/'+n} target="_blank" rel="noreferrer">{n}</a>)}</div></>}<h3>New reference</h3>{fileButton('Import reference','reference')}<p>Sample brightness and frame changes, then adjust settings in Edit.</p>
 {jobs.filter(j=>j.action==='reference'&&j.status==='done').map(j=><button key={j.id} onClick={()=>api('media/'+j.id+'/reference.json').then(r=>R({...r,mediaId:j.project})).catch(fail)}>{data.media.find((m:any)=>m.id===j.project)?.name}</button>)}
 {ref?.mediaId&&<button onClick={()=>api('reference/'+ref.mediaId,{}).then(()=>P('Queue')).catch(fail)}>Reanalyze</button>}{ref?.style&&<button onClick={()=>{set('style',ref.style);P('DNA')}}>Use measured pacing and color</button>}{ref&&<p>Mean luma {ref.meanLuma}/255 · {ref.largeChanges} large changes across {ref.samples.length} samples in {seconds(ref.duration)}</p>}
 <h3>Local library</h3><select value={asset.kind} onChange={e=>U({...asset,kind:e.target.value})}>{['clip','image','music','sfx'].map(k=><option key={k}>{k}</option>)}</select>
 {['tags','source','license'].map(k=><input className="item" key={k} placeholder={k} value={(asset as any)[k]} onChange={e=>U({...asset,[k]:e.target.value})}/>)}
 {fileButton('Add asset',asset.kind)}<p>Use specific comma-separated tags. Matching clips and images appear automatically. Select music and effects in Audio mix.</p>
 {data.media.filter((m:any)=>['clip','image','music','sfx'].includes(m.kind)).map((m:any)=><p key={m.id}>{m.name} · {m.kind}<br/>{m.tags.join(', ')} · {m.source} · {m.license}</p>)}</>}
 {page==='Queue'&&<>{!jobs.length&&<p>Renders and analyses will appear here.</p>}{jobs.map(j=><article key={j.id}><strong>{data.media.find((m:any)=>m.id===j.project)?.name}</strong><p>{new Date(j.created*1000).toLocaleString()} · {j.action} · {j.status}</p><p>{j.message}</p>{controls(j)}{j.status==='done'&&j.action!=='reference'&&<button onClick={()=>select(j.project,j.id)}>Open</button>}</article>)}</>}
 {page==='System'&&<><p>{data.hardware.cpu} logical CPUs · {data.hardware.ram} GB RAM<br/>{data.hardware.free} GB disk free<br/>{data.hardware.graphics}</p><label className="row">Mode<select value={opt.mode} onChange={e=>set('mode',e.target.value)}><option>Low</option><option>Balanced</option><option value="Quality">Flagship Quality</option></select></label>{field('Threads','threads',undefined,false,1,12)}{field('Try NVENC','gpu')}<p>Low mode caps FFmpeg and inference at two threads. NVENC falls back to CPU.</p><h3>Speech model</h3><p>{data.hardware.model}</p><button onClick={refresh}>Refresh</button></>}
 </aside>
 {err&&<div className="error" role="alert">{err}<button onClick={()=>A('')}><X/></button></div>}
 </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
