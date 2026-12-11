'use strict';

// Uses an isolated headless Chrome profile; never connects to the pendant or user tabs.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process'),{pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),out=path.join(root,'build/surprises-preview');
const profile=path.join(out,'chrome-test-profile'),pending=new Map(),errors=[],checks=[];
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let browser,ws,sequence=0;
function cdp(method,params={}){const id=++sequence;return new Promise((resolve,reject)=>{const timeout=setTimeout(()=>{pending.delete(id);reject(Error('CDP timeout: '+method));},15000);pending.set(id,{resolve(result){clearTimeout(timeout);resolve(result);},reject(error){clearTimeout(timeout);reject(error);}});ws.send(JSON.stringify({id,method,params}));});}
async function evaluate(expression){const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value;}
async function until(expression){for(let i=0;i<160;i++){if(await evaluate(expression))return;await sleep(60);}throw Error('Timed out: '+expression);}
async function check(name,expression){assert(await evaluate(expression),name);checks.push(name);console.log('PASS '+name);}
async function click(id){await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);}
async function metric(width,height,mobile=false){await cdp('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile});await sleep(80);}
async function shot(name){const r=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(r.data,'base64'));}
async function key(code,down=true){const key=code==='Space'?' ':code;await cdp('Input.dispatchKeyEvent',{type:down?'keyDown':'keyUp',code,key,windowsVirtualKeyCode:{ArrowRight:39,Space:32,Shift:16}[code]});}
async function main(){
  fs.mkdirSync(profile,{recursive:true});const activeFile=path.join(profile,'DevToolsActivePort');if(fs.existsSync(activeFile))fs.unlinkSync(activeFile);
  browser=spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
  for(let i=0;i<150&&!fs.existsSync(activeFile);i++)await sleep(100);assert(fs.existsSync(activeFile),'Chrome started');
  const port=fs.readFileSync(activeFile,'utf8').split(/\r?\n/)[0],targets=await(await fetch('http://127.0.0.1:'+port+'/json')).json();
  ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  ws.onmessage=event=>{const m=JSON.parse(event.data);if(m.id){const r=pending.get(m.id);if(!r)return;pending.delete(m.id);m.error?r.reject(Error(JSON.stringify(m.error))):r.resolve(m.result);}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);else if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')errors.push(m.params);};
  await cdp('Runtime.enable');await cdp('Page.enable');await metric(1440,1100);
  await cdp('Page.navigate',{url:pathToFileURL(path.join(root,'previews/surprises/index.html')).href});await until('!!window.SurpriseLab');
  await evaluate("localStorage.clear();location.reload()");await until('!!window.SurpriseLab');await evaluate('SurpriseLab.pause()');
  await check('All 27 concepts registered and visible',"SurpriseCatalog.length===27&&Object.keys(SurpriseScenes).length===27&&document.querySelectorAll('.idea-card:not([hidden])').length===27");
  await check('Local preview loads without missing scripts',"document.getElementById('selected-title').textContent==='Tiny janitor'");
  await evaluate("SurpriseLab.step(3.8)");await shot('surprises-desktop');
  await check('Desktop has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');
  await check('All scenes simulate both variants with finite state and pure drawing',`(()=>{const canvas=document.createElement('canvas');canvas.width=canvas.height=240;const ctx=canvas.getContext('2d');function finite(value){if(typeof value==='number'&&!Number.isFinite(value))throw Error('Nonfinite state');if(value&&typeof value==='object')Object.values(value).forEach(finite);}for(const item of SurpriseCatalog)for(const variant of ['normal','rare']){const p=new SurpriseEngine.Player(item.id,{seed:710,variant,visit:4});for(let i=0;i<Math.ceil((item.duration+2)*30);i++){p.step(1/30,{x:Math.sin(i*.035),y:Math.cos(i*.051),primary:i%93<7,secondary:i%177<3});if(i===45||i===180)p.action('primary');if(i===120)p.action('secondary');if(i%17===0){finite(p.state);const before=JSON.stringify(p.state);p.draw(ctx);if(JSON.stringify(p.state)!==before)throw Error('Draw changed '+item.id);}}finite(p.state);}return true;})()`);
  await check('Tetris gallery uses the shared game and supports leave and retry',`(()=>{const p=new SurpriseEngine.Player('tetris',{seed:710});if(!(p.state.game instanceof TetrisEngine.Game)||p.state.game.state!=='playing')return false;const x=p.state.game.piece.x;p.step(.03,{x:1,y:0});if(p.state.game.piece.x<=x)return false;p.action('secondary');if(p.state.game.state!=='complete')return false;p.action('primary');return p.state.game.state==='playing'&&p.state.t===0;})()`);
  const sheet=await evaluate(`(()=>{const c=document.createElement('canvas');c.width=6*240;c.height=5*272;const ctx=c.getContext('2d');ctx.fillStyle='#101b24';ctx.fillRect(0,0,c.width,c.height);SurpriseCatalog.forEach((item,i)=>{const p=new SurpriseEngine.Player(item.id,{seed:433,visit:item.id==='resident'?4:1});const t=item.id==='universe'?7:item.id==='spill'?6:item.id==='boss'?4:Math.min(3.8,item.duration*.43);for(let k=0;k<t*30;k++)p.step(1/30,{x:.2*Math.sin(k/30),y:.2});const tile=document.createElement('canvas');tile.width=tile.height=240;p.draw(tile.getContext('2d'));const x=i%6*240,y=Math.floor(i/6)*272;ctx.drawImage(tile,x,y);ctx.font='600 14px Segoe UI';ctx.fillStyle='#eff4ef';ctx.textAlign='center';ctx.fillText(item.title,x+120,y+255);});return c.toDataURL();})()`);
  fs.writeFileSync(path.join(out,'all-27-contact-sheet.png'),Buffer.from(sheet.split(',')[1],'base64'));
  await evaluate("document.querySelector('[data-filter=games]').click()");await check('Category filtering shows nine mini games',"document.querySelectorAll('.idea-card:not([hidden])').length===9");
  await evaluate("document.querySelector('[data-filter=all]').click();var s=document.getElementById('search');s.value='janitor';s.dispatchEvent(new Event('input')); ");await check('Search narrows gallery',"document.querySelectorAll('.idea-card:not([hidden])').length===1");
  await evaluate("var s=document.getElementById('search');s.value='';s.dispatchEvent(new Event('input'));SurpriseLab.choose('janitor',{pause:true})");await click('keep-current');
  await evaluate("const n=document.getElementById('idea-notes');n.value='Keep the tiny broom! <b>literal</b>';n.dispatchEvent(new Event('input'));SurpriseLab.choose('golf',{pause:true})");await click('keep-current');
  await evaluate("document.querySelectorAll('.rank-item')[1].querySelector('button').click()");
  await check('Shortlist ranks and safely displays notes',"SurpriseLab.saved.shortlist.join(',')==='golf,janitor'&&document.getElementById('ranked-list').textContent.includes('<b>literal</b>')&&document.querySelectorAll('.rank-content b').length===0");
  await cdp('Page.reload');await until('!!window.SurpriseLab');await evaluate('SurpriseLab.pause()');await check('Choices and notes survive reload',"SurpriseLab.saved.shortlist.join(',')==='golf,janitor'&&SurpriseLab.saved.notes.janitor.includes('tiny broom')");
  const exported=path.join(out,'simcircle-surprise-shortlist.json');if(fs.existsSync(exported))fs.unlinkSync(exported);
  await cdp('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:out});await click('export');
  for(let i=0;i<100&&!fs.existsSync(exported);i++)await sleep(30);assert(fs.existsSync(exported),'Export downloaded');assert.deepEqual(JSON.parse(fs.readFileSync(exported,'utf8')).shortlist,['golf','janitor']);checks.push('JSON export preserves rank and notes');
  const incoming=path.join(out,'import-fixture.json');fs.writeFileSync(incoming,JSON.stringify({format:'simcircle-surprise-shortlist',version:1,shortlist:['resident','unknown','resident'],notes:{resident:'Tea please'}}));
  const doc=await cdp('DOM.getDocument'),node=await cdp('DOM.querySelector',{nodeId:doc.root.nodeId,selector:'#import'});await cdp('DOM.setFileInputFiles',{nodeId:node.nodeId,files:[incoming]});await until("SurpriseLab.saved.shortlist.includes('resident')");
  await check('Import merges valid choices without duplicates',"SurpriseLab.saved.shortlist.join(',')==='golf,janitor,resident'&&SurpriseLab.saved.notes.resident==='Tea please'");
  await evaluate("SurpriseLab.choose('coffee',{pause:true});document.getElementById('keep-current').focus()");await key('Space');await key('Space',false);
  await check('Space activates focused UI buttons without hijacking gameplay',"SurpriseLab.saved.shortlist.includes('coffee')&&!SurpriseLab.player.input.primary");await click('keep-current');
  await evaluate("document.getElementById('loop').checked=false;SurpriseLab.step(12.1);SurpriseLab.pause(false)");await sleep(80);
  await check('Non-looping preview pauses at its end',"document.getElementById('play-pause').textContent==='Play'");await click('primary');await sleep(80);
  await check('In-game retry resumes after automatic completion',"SurpriseLab.player.state.t<.5&&document.getElementById('play-pause').textContent==='Pause'");await evaluate("document.getElementById('loop').checked=true");
  await evaluate("SurpriseLab.choose('eyeball');document.getElementById('screen').focus()");await click('level');await key('ArrowRight');await sleep(100);await check('Arrow keys apply manual tilt',"SurpriseLab.player.input.x===1&&!document.getElementById('auto-tilt').checked");await key('ArrowRight',false);await sleep(80);await check('Released tilt returns to level','SurpriseLab.player.input.x===0');
  const screen=await evaluate("(()=>{const r=document.getElementById('screen').getBoundingClientRect();return {x:r.x+r.width*.75,y:r.y+r.height*.5};})()");
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',...screen,button:'left',buttons:1,clickCount:1});await sleep(80);await check('Dragging screen tilts scene','SurpriseLab.player.input.x>.5');await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',...screen,button:'left',buttons:0,clickCount:1});await sleep(80);await check('Pointer release clears tilt','SurpriseLab.player.input.x===0');
  await key('Space');await sleep(40);await check('Primary action supports held keyboard input','SurpriseLab.player.input.primary');await key('Space',false);await sleep(40);await check('Primary key release clears held state','!SurpriseLab.player.input.primary');
  await click('play-pause');const t=await evaluate('SurpriseLab.player.state.t');await sleep(100);await check('Pause freezes time',`SurpriseLab.player.state.t===${t}`);await click('replay');await check('Replay restarts scene','SurpriseLab.player.state.t<.3');
  await click('rare');await check('Rare switch creates rare variant',"SurpriseLab.player.env.variant==='rare'");await click('actual-size');await check('Actual size uses a 240px display',"Math.abs(document.getElementById('screen').getBoundingClientRect().width-240)<1");
  await metric(390,844,true);await evaluate("SurpriseLab.choose('resident',{pause:true});SurpriseLab.step(4);window.scrollTo(0,0)");await check('Mobile has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');await shot('surprises-mobile');
  await metric(320,740,true);await check('Small mobile has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');await shot('surprises-small-mobile');
  await metric(1440,1100);await evaluate("document.getElementById('shortlist-title').scrollIntoView({block:'start'});SurpriseLab.pause()");await shot('surprises-shortlist');
  assert.equal(errors.length,0,'No browser errors');checks.push('No browser console or runtime errors');fs.writeFileSync(path.join(out,'test-results.json'),JSON.stringify({passed:checks.length,checks,errors},null,2));console.log('PASS '+checks.length+' browser checks');
}
main().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{if(ws?.readyState===1){try{await cdp('Browser.close');}catch{}ws.close();}if(browser&&!browser.killed)browser.kill();});
