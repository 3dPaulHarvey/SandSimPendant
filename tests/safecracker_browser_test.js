'use strict';

// Uses an isolated headless Chrome profile; never connects to the pendant or user tabs.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process'),{pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),out=path.join(root,'build/safecracker-preview');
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

  await cdp('Page.navigate',{url:pathToFileURL(path.join(root,'previews/safecracker.html')).href});await until('!!window.SafecrackerLab');
  await check('Preview starts still and ready',"SafecrackerLab.game.state==='ready'&&SafecrackerLab.game.time===0");await sleep(100);await check('Ready remains still','SafecrackerLab.game.time===0');
  await check('Six additional ideas are clearly concepts',"document.querySelectorAll('.idea').length===6&&document.body.innerText.includes('Concepts for the next round')");
  await check('Desktop has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');
  await click('play');await check('Play bypasses rare odds for testing',"SafecrackerLab.game.state==='approach'");await evaluate('SafecrackerLab.setPaused(true);SafecrackerLab.step(2)');
  await check('Approach enters a real three-tumbler puzzle',"SafecrackerLab.game.state==='cracking'&&SafecrackerLab.game.targets.length===3");
  await evaluate("document.getElementById('play').focus();SafecrackerLab.setPaused(false)");await key('ArrowRight');await sleep(60);await key('ArrowRight',false);
  await check('Arrow controls work immediately after clicking a UI button','Math.hypot(SafecrackerLab.input.x,SafecrackerLab.input.y)>.6');await evaluate('SafecrackerLab.setPaused(true)');
  await shot('safecracker-desktop');
  await check('Vector renderer leaves model unchanged',"(()=>{const before=JSON.stringify(SafecrackerLab.game);SafecrackerLab.draw();return before===JSON.stringify(SafecrackerLab.game);})()");
  await evaluate("document.getElementById('screen').scrollIntoView({block:'center'});SafecrackerLab.setPaused(false)");
  const pos=await evaluate("(()=>{const r=document.getElementById('screen').getBoundingClientRect();return {x:r.x+r.width*.75,y:r.y+r.height*.5};})()");
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',...pos,button:'left',buttons:1,clickCount:1});await sleep(80);await check('Pointer steering applies real tilt','SafecrackerLab.input.x>.5&&SafecrackerLab.game.tilt.x>.5');
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',...pos,button:'left',buttons:0,clickCount:1});await check('Pointer release returns to level','SafecrackerLab.input.x===0&&SafecrackerLab.input.y===0');
  const heading=await evaluate('SafecrackerLab.game.pointer');await key('ArrowRight');await sleep(200);await key('ArrowRight',false);await check('Keyboard rotates the virtual tilt',`SafecrackerLab.game.pointer!==${heading}&&Math.hypot(SafecrackerLab.input.x,SafecrackerLab.input.y)>.6`);
  await sleep(60);await check('Released keys hold bearing for precise locking','Math.hypot(SafecrackerLab.input.x,SafecrackerLab.input.y)>.6');await key('Space');await key('Space',false);await sleep(40);await check('Space returns keyboard tilt to level','Math.hypot(SafecrackerLab.input.x,SafecrackerLab.input.y)===0');
  await evaluate("window.dispatchEvent(new Event('blur'))");await check('Focus loss pauses and clears input','SafecrackerLab.paused&&Math.hypot(SafecrackerLab.input.x,SafecrackerLab.input.y)===0');
  await click('pause');await check('Resume continues the current encounter','!SafecrackerLab.paused');
  await evaluate("document.getElementById('play').focus()");await key('Space');await key('Space',false);await check('Space on UI buttons keeps native activation',"SafecrackerLab.game.state==='approach'&&SafecrackerLab.game.elapsed===0");
  const winCount=await evaluate('SafecrackerLab.handoffCount');
  await evaluate('SafecrackerLab.start(true);SafecrackerLab.setPaused(true);SafecrackerLab.step(5.6)');await check('Watch a solve opens all three locks using real tilt',"SafecrackerLab.game.state==='opened'&&SafecrackerLab.game.stage===3&&SafecrackerLab.game.bonus===1000");await shot('safecracker-opened');
  await evaluate('SafecrackerLab.step(3-SafecrackerLab.game.phaseTime-.01)');await check('Win keeps the full reveal before choosing the next scene',`SafecrackerLab.game.state==='opened'&&!SafecrackerLab.nextPlayer&&SafecrackerLab.handoffCount===${winCount}`);
  await evaluate('SafecrackerLab.step(.02)');await check('Win automatically starts one different registered scene',`SafecrackerLab.game.state==='complete'&&!SafecrackerLab.demo&&SafecrackerLab.handoffCount===${winCount+1}&&SafecrackerLab.nextPlayer instanceof SurpriseEngine.Player&&SafecrackerLab.nextScene.id!=='safe'&&SafecrackerLab.nextPlayer.id===SafecrackerLab.nextScene.id&&!!SurpriseScenes[SafecrackerLab.nextScene.id]`);
  await evaluate('window.__safeNext=SafecrackerLab.nextPlayer;window.__safeCompleted=JSON.stringify(SafecrackerLab.game);SafecrackerLab.step(.4)');
  await check('Later frames keep the chosen scene and completed Safecracker model',`SafecrackerLab.nextPlayer===window.__safeNext&&SafecrackerLab.handoffCount===${winCount+1}&&JSON.stringify(SafecrackerLab.game)===window.__safeCompleted`);
  await check('The next scene exposes its action controls and hides the safe HUD',"getComputedStyle(document.getElementById('next-controls')).display!=='none'&&getComputedStyle(document.getElementById('safe-telemetry')).display==='none'&&!!document.getElementById('next-primary')&&!!document.getElementById('next-secondary')");
  await evaluate('window.scrollTo(0,0)');await shot('safecracker-next-scene');await metric(390,844,true);await check('The next-scene mobile layout fits','document.documentElement.scrollWidth<=innerWidth');await shot('safecracker-next-scene-mobile');await metric(1440,1100);
  await evaluate("window.__safeActions=[];window.__safeAction=SafecrackerLab.nextPlayer.action.bind(SafecrackerLab.nextPlayer);SafecrackerLab.nextPlayer.action=function(which){window.__safeActions.push(which);return window.__safeAction(which);};SafecrackerLab.setPaused(false);document.getElementById('screen').focus()");
  await key('ArrowRight');await sleep(60);await check('The next scene receives direct keyboard tilt','SafecrackerLab.nextPlayer.input.x>.6');await key('ArrowRight',false);await sleep(40);await check('Released successor tilt returns to level','SafecrackerLab.input.x===0&&SafecrackerLab.nextPlayer.input.x===0');
  await key('Space');await sleep(40);await check('Space activates and holds the next scene primary action',"window.__safeActions.includes('primary')&&SafecrackerLab.nextPlayer.input.primary");await key('Space',false);await sleep(30);
  await key('Shift');await sleep(40);await check('Shift activates and holds the next scene secondary action',"window.__safeActions.includes('secondary')&&SafecrackerLab.nextPlayer.input.secondary");await key('Shift',false);await sleep(30);
  await check('Releasing next-scene action keys clears held state','!SafecrackerLab.nextPlayer.input.primary&&!SafecrackerLab.nextPlayer.input.secondary');
  await click('next-primary');await click('next-secondary');await check('Next-scene action buttons dispatch the same controls',"window.__safeActions.filter(x=>x==='primary').length===2&&window.__safeActions.filter(x=>x==='secondary').length===2");
  await evaluate('SafecrackerLab.setPaused(true)');const nextPausedTime=await evaluate('SafecrackerLab.nextPlayer.state.t');await sleep(100);await check('Pause freezes the automatic next scene',`SafecrackerLab.nextPlayer.state.t===${nextPausedTime}`);
  await evaluate("SafecrackerLab.setPaused(false);document.getElementById('screen').focus()");await key('ArrowRight');await key('Space');await sleep(40);await evaluate("window.dispatchEvent(new Event('blur'))");await check('Focus loss pauses the next scene and clears tilt','SafecrackerLab.paused&&SafecrackerLab.input.x===0&&SafecrackerLab.input.y===0');
  await click('pause');await sleep(40);await check('Resuming after focus loss has no stuck next-scene controls','!SafecrackerLab.paused&&SafecrackerLab.nextPlayer.input.x===0&&!SafecrackerLab.nextPlayer.input.primary&&!SafecrackerLab.nextPlayer.input.secondary');await key('ArrowRight',false);await key('Space',false);
  await evaluate('SafecrackerLab.start();SafecrackerLab.setPaused(true)');await check('Play Safecracker disposes the next scene and resets the puzzle',"!SafecrackerLab.nextPlayer&&!SafecrackerLab.nextScene&&SafecrackerLab.game.state==='approach'&&document.getElementById('next-controls').hidden");
  const timeoutCount=await evaluate('SafecrackerLab.handoffCount');await evaluate('SafecrackerLab.step(21.69)');await check('An idle attempt stays in the puzzle until the deadline',"SafecrackerLab.game.state==='cracking'&&!SafecrackerLab.nextPlayer");
  await evaluate('SafecrackerLab.step(.02);SafecrackerLab.step(1.5-SafecrackerLab.game.phaseTime-.01)');await check('Timeout keeps its exit fade before changing scenes',`SafecrackerLab.game.state==='escaped'&&!SafecrackerLab.nextPlayer&&SafecrackerLab.handoffCount===${timeoutCount}`);
  await evaluate('SafecrackerLab.step(.02)');await check('Timeout automatically starts a different scene without awarding a solve',`SafecrackerLab.game.state==='complete'&&SafecrackerLab.game.stage===0&&SafecrackerLab.game.bonus===0&&SafecrackerLab.nextPlayer instanceof SurpriseEngine.Player&&SafecrackerLab.nextScene.id!=='safe'&&SafecrackerLab.handoffCount===${timeoutCount+1}`);
  const fractionalCount=await evaluate('SafecrackerLab.handoffCount');
  await evaluate("(()=>{SafecrackerLab.start();const screen=document.getElementById('screen');screen.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',code:'ArrowRight',bubbles:true}));for(let i=0;i<1500&&SafecrackerLab.game.state!=='complete';i++)SafecrackerLab.game.update(1/60,{x:0,y:0});window.__fractionalElapsed=SafecrackerLab.game.elapsed;SafecrackerLab.step(1/120);screen.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',code:'ArrowRight',repeat:true,bubbles:true}));window.__repeatCleared=SafecrackerLab.input.x===0&&SafecrackerLab.input.y===0;SafecrackerLab.setPaused(true);})()");
  await check('A timeout fractionally below 20 seconds still hands off once',`window.__fractionalElapsed<20&&window.__fractionalElapsed+1e-9>=20&&SafecrackerLab.nextPlayer instanceof SurpriseEngine.Player&&SafecrackerLab.handoffCount===${fractionalCount+1}`);
  await check('Held-key repeat cannot carry old controls through the handoff','window.__repeatCleared');
  const manualCount=await evaluate('SafecrackerLab.handoffCount');await evaluate('SafecrackerLab.start();SafecrackerLab.setPaused(true);SafecrackerLab.step(2)');await click('escape');await evaluate('SafecrackerLab.setPaused(true);SafecrackerLab.step(2)');
  await check('Manual escape finishes without automatically choosing another scene',`SafecrackerLab.game.state==='complete'&&!SafecrackerLab.nextPlayer&&SafecrackerLab.handoffCount===${manualCount}`);
  await evaluate('SafecrackerLab.randomize(.5)');await check('Ordinary Randomize miss keeps encounter inactive',"SafecrackerLab.game.state==='ready'&&document.getElementById('roll-result').textContent.includes('Draw 1')");
  await evaluate('SafecrackerLab.randomize(.001)');await check('Rare Randomize hit starts encounter',"SafecrackerLab.game.state==='approach'&&document.getElementById('roll-result').textContent.includes('Draw 2')");
  await evaluate('SafecrackerLab.randomize(0)');await check('Randomize during encounter exits without another draw',"SafecrackerLab.game.state==='escaped'&&document.getElementById('roll-result').textContent.includes('No new draw')");
  await click('actual');await check('Native display view is exactly 240 CSS pixels',"Math.abs(document.getElementById('screen').getBoundingClientRect().width-240)<.1");
  await evaluate('SafecrackerLab.start();SafecrackerLab.setPaused(true);SafecrackerLab.step(2);window.scrollTo(0,0)');await metric(390,844,true);await check('Mobile layout fits','document.documentElement.scrollWidth<=innerWidth');await shot('safecracker-mobile');
  await metric(320,740,true);await check('Small mobile layout fits','document.documentElement.scrollWidth<=innerWidth');await check('Small mobile native view stays 240 CSS pixels',"Math.abs(document.getElementById('screen').getBoundingClientRect().width-240)<.1");
  await metric(1440,1100);await evaluate("document.querySelector('.ideas').scrollIntoView({block:'start'})");await shot('safecracker-concepts');
  await cdp('Page.navigate',{url:pathToFileURL(path.join(root,'previews/surprises/index.html')).href+'#safe'});await until('!!window.SurpriseLab');await evaluate('SurpriseLab.pause();SurpriseLab.step(2)');
  await check('Original gallery uses the new shared Safecracker model',"SurpriseLab.player.state.game instanceof SafecrackerEngine.Game&&SurpriseLab.player.state.game.state==='cracking'");
  await check('Gallery allows the full last-second win reveal',"SurpriseCatalog.find(x=>x.id==='safe').duration>=24.7");
  await check('Gallery links to focused Asteroids-style edition',"!!document.querySelector('a[href=\"../safecracker.html\"]')");
  for(const loop of [false,true]){
    await evaluate(`document.getElementById('loop').checked=${loop};SurpriseLab.choose('safe',{pause:true});SurpriseLab.setTilt(0,0)`);
    const galleryCount=await evaluate('SurpriseLab.safeHandoffs');
    if(loop){
      await evaluate("(()=>{for(let i=0;i<2000&&SurpriseLab.player.state.game.state!=='opened';i++){const g=SurpriseLab.player.state.game,a=g.targets[g.stage];SurpriseLab.setTilt(Math.cos(a)*.7,Math.sin(a)*.7);SurpriseLab.step(1/120);}})()");
      await check('Gallery solve reaches its reveal before handoff',"SurpriseLab.player.id==='safe'&&SurpriseLab.player.state.game.state==='opened'");
      await evaluate('SurpriseLab.step(3.1)');
    }else await evaluate('SurpriseLab.step(23.3)');
    if(await evaluate("SurpriseLab.player.id==='safe'"))console.error('Gallery completion state',await evaluate('({handoffs:SurpriseLab.safeHandoffs,time:SurpriseLab.player.state.t,state:SurpriseLab.player.state.game.state,elapsed:SurpriseLab.player.state.game.elapsed,stage:SurpriseLab.player.state.game.stage})'));
    await check(`Gallery naturally changes scene with Loop ${loop?'on':'off'}`,`SurpriseLab.player.id!=='safe'&&SurpriseLab.safeHandoffs===${galleryCount+1}&&!!SurpriseScenes[SurpriseLab.player.id]`);
    await evaluate('window.__galleryNext=SurpriseLab.player;SurpriseLab.step(.4)');await check(`Gallery handoff runs once with Loop ${loop?'on':'off'}`,`SurpriseLab.player===window.__galleryNext&&SurpriseLab.safeHandoffs===${galleryCount+1}`);
  }
  const galleryManualCount=await evaluate('SurpriseLab.safeHandoffs');await evaluate("SurpriseLab.choose('safe',{pause:true});SurpriseLab.step(2);SurpriseLab.player.action('secondary');SurpriseLab.step(2)");
  await check('Gallery manual leave does not trigger the natural-completion handoff',`SurpriseLab.player.id==='safe'&&SurpriseLab.player.state.game.state==='complete'&&SurpriseLab.safeHandoffs===${galleryManualCount}`);
  assert.equal(errors.length,0,'No browser errors');checks.push('No browser errors');fs.writeFileSync(path.join(out,'test-results.json'),JSON.stringify({passed:checks.length,checks,errors},null,2));console.log('PASS '+checks.length+' browser checks');
}
main().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{if(ws?.readyState===1){try{await cdp('Browser.close');}catch{}ws.close();}if(browser&&!browser.killed)browser.kill();});
