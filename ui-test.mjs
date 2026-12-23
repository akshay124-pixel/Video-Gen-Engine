import {createServer} from 'vite'
import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import assert from 'node:assert/strict'
const v=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',configFile:false})
try{
 const {ImportArea,Timeline}=await v.ssrLoadModule('/components.tsx')
 const render=(component,props)=>renderToStaticMarkup(React.createElement(component,props))
 assert.match(render(ImportArea,{busy:true}),/disabled/)
 assert.match(render(ImportArea,{busy:false}),/Choose video/)
 const html=render(Timeline,{time:1,plan:{duration:4,retained:[{start:0,end:4}],words:[{start:0,end:1,text:'<API>'}],captions:[[0]]}})
 assert.match(html,/left:25%/)
 assert.match(html,/&lt;API&gt;/)
 assert.match(render(Timeline,{time:0}),/0:00/)
 const {Inspector,SequenceEditor,DNA}=await v.ssrLoadModule('/workspace.tsx')
 assert.match(render(Inspector,{plan:{brief:{opening:'Build an agent'}}}),/Build an agent/)
 assert.match(render(SequenceEditor,{clips:[{id:'1'}],media:[{id:'1',name:'camera.mp4',meta:{duration:3}}]}),/camera.mp4/)
 assert.match(render(DNA,{style:{rhythm:3.5,captionSize:80,faceSize:20,entry:120},field:()=>null,styles:[]}),/Smaller captions/)
 assert.match(render(Timeline,{time:0,plan:{duration:4,sequence:{fps:30,shots:[{frames:120,layout:'circle'}]},captions:[],words:[],graphics:[{kind:'diagram',labels:['API'],start:1,end:2}]}}),/diagram/)
 console.log('Passed 9 component assertions')
} finally{await v.close()}
