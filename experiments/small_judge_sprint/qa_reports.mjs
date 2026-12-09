// Local headless rendering only. Isolated temporary Chrome profile; no external URLs.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawn} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
const H=path.dirname(fileURLToPath(import.meta.url));
const R=path.resolve(H,'../../reports/small-judge-sprint');
const out=path.join(H,'qa');fs.mkdirSync(out,{recursive:true});
const previews='/tmp/jury-report-previews';fs.mkdirSync(previews,{recursive:true});
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'jury-report-qa-profile-'));
const chrome=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1','--remote-allow-origins=*','--allow-file-access-from-files','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe']});
let err='';chrome.stderr.on('data',b=>{if(err.length<3000)err+=b.toString()});
const delay=ms=>new Promise(r=>setTimeout(r,ms));let ws;let id=0;const waiting=new Map();
async function send(method,params={},sessionId){const key=++id;return await new Promise((resolve,reject)=>{const timer=setTimeout(()=>{waiting.delete(key);reject(new Error('CDP timeout '+method))},15000);waiting.set(key,{resolve,reject,timer});ws.send(JSON.stringify({id:key,method,params,...(sessionId?{sessionId}:{})}))})}
async function evaluate(expression,sessionId){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true},sessionId);if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));return r.result.value}
try{
 let lines;
 for(let i=0;i<150;i++){try{lines=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').trim().split('\n');break}catch{await delay(100)}}
 if(!lines)throw new Error('Chrome did not expose local debugger: '+err);
 ws=new WebSocket('ws://127.0.0.1:'+lines[0]+lines[1]);
 ws.onmessage=event=>{const r=JSON.parse(event.data);if(r.id&&waiting.has(r.id)){const p=waiting.get(r.id);clearTimeout(p.timer);waiting.delete(r.id);if(r.error)p.reject(new Error(JSON.stringify(r.error)));else p.resolve(r.result||{})}};
 await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
 const pages=fs.readdirSync(R).filter(s=>s.endsWith('.html')).sort();const results=[];
 const selected=new Set(['index.html','00-research-map.html','31-failure-curriculum.html','32-coevolution-lessons.html','33-diversity-identifiability.html','34-crowd-reliability.html','35-student-corrections.html','36-position-offset.html','19-reserved-evaluation.html','24-matched-process-control.html','26-finqa-transfer.html','29-next-study.html','30-reproducibility.html']);
 for(const viewport of [{label:'desktop',width:1440,height:1000,mobile:false},{label:'mobile',width:390,height:844,mobile:true}]){
  const target=await send('Target.createTarget',{url:'about:blank'});const attached=await send('Target.attachToTarget',{targetId:target.targetId,flatten:true});const sid=attached.sessionId;await send('Page.enable',{},sid);await send('Runtime.enable',{},sid);await send('Emulation.setDeviceMetricsOverride',{width:viewport.width,height:viewport.height,deviceScaleFactor:1,mobile:viewport.mobile},sid);
  for(const page of pages){
   await send('Page.navigate',{url:pathToFileURL(path.join(R,page)).href},sid);
   for(let j=0;j<80;j++){if(await evaluate('document.readyState',sid)==='complete')break;await delay(50)}
   await evaluate('document.fonts.ready.then(()=>Promise.all([...document.images].map(i=>i.complete?Promise.resolve():new Promise(r=>{i.onload=r;i.onerror=r}))))',sid);
   const data=await evaluate(`({title:document.title,width:innerWidth,scrollWidth:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight,images:[...document.images].map(i=>({src:i.getAttribute('src'),ok:i.complete&&i.naturalWidth>0})),overflow:[...document.querySelectorAll('main>*')].filter(e=>e.getBoundingClientRect().right>innerWidth+2).map(e=>({tag:e.tagName,text:e.textContent.slice(0,100),right:e.getBoundingClientRect().right}))})`,sid);results.push({page,viewport:viewport.label,...data});
   if(selected.has(page)){const png=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false},sid);fs.writeFileSync(path.join(previews,page.replace('.html','')+'-'+viewport.label+'.png'),Buffer.from(png.data,'base64'))}
   if(page==='26-finqa-transfer.html'){await evaluate(`document.querySelector('img[src*="finqa_transfer"]').scrollIntoView({block:'start'})`,sid);await delay(100);const png=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false},sid);fs.writeFileSync(path.join(previews,'finqa-chart-'+viewport.label+'.png'),Buffer.from(png.data,'base64'))}
   const chartTargets={'24-matched-process-control.html':'procedure_component_consistency','31-failure-curriculum.html':'finance_skill_diagnostics','34-crowd-reliability.html':'crowd_confidence','35-student-corrections.html':'correction_corpus','36-position-offset.html':'position_offset'};
   if(chartTargets[page]){await evaluate(`document.querySelector('img[src*="${chartTargets[page]}"]').scrollIntoView({block:'start'})`,sid);await delay(100);const png=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false},sid);fs.writeFileSync(path.join(previews,page.replace('.html','')+'-chart-'+viewport.label+'.png'),Buffer.from(png.data,'base64'))}
   if(page==='29-next-study.html'){await evaluate(`[...document.querySelectorAll('h2')].find(e=>e.textContent.includes('How large')).scrollIntoView({block:'start'})`,sid);await delay(100);const png=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false},sid);fs.writeFileSync(path.join(previews,'next-study-precision-'+viewport.label+'.png'),Buffer.from(png.data,'base64'))}
  }
  await send('Target.closeTarget',{targetId:target.targetId});
 }
 const failures=results.filter(r=>r.scrollWidth>r.width+2||r.images.some(i=>!i.ok));fs.writeFileSync(path.join(out,'render_metrics.json'),JSON.stringify({created_utc:new Date().toISOString(),pages:pages.length,viewports:2,results,failures,previews},null,2));console.log(JSON.stringify({pages:pages.length,renders:results.length,failures:failures.map(r=>({page:r.page,viewport:r.viewport,width:r.width,scrollWidth:r.scrollWidth,overflow:r.overflow})),previews},null,2));
}finally{if(ws)ws.close();chrome.kill('SIGTERM');await delay(300);fs.rmSync(profile,{recursive:true,force:true})}
