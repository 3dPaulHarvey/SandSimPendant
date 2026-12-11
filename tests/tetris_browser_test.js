'use strict';

// Runs only in an isolated headless browser; no pendant or user tabs involved.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process'),{pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),out=path.join(root,'build/tetris-preview');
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
async function key(code,down=true){const key=code==='Space'?' ':code.startsWith('Key')?code.slice(3).toLowerCase():code;await cdp('Input.dispatchKeyEvent',{type:down?'keyDown':'keyUp',code,key,windowsVirtualKeyCode:{ArrowLeft:37,ArrowUp:38,ArrowRight:39,ArrowDown:40,Space:32,Escape:27,KeyP:80}[code]});}
async function main(){
  fs.mkdirSync(profile,{recursive:true});const activeFile=path.join(profile,'DevToolsActivePort');if(fs.existsSync(activeFile))fs.unlinkSync(activeFile);
  browser=spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
  for(let i=0;i<150&&!fs.existsSync(activeFile);i++)await sleep(100);assert(fs.existsSync(activeFile),'Chrome started');
  const port=fs.readFileSync(activeFile,'utf8').split(/\r?\n/)[0],targets=await(await fetch('http://127.0.0.1:'+port+'/json')).json();
  ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  ws.onmessage=event=>{const m=JSON.parse(event.data);if(m.id){const r=pending.get(m.id);if(!r)return;pending.delete(m.id);m.error?r.reject(Error(JSON.stringify(m.error))):r.resolve(m.result);}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);else if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')errors.push(m.params);};
  await cdp('Runtime.enable');await cdp('Page.enable');await metric(1440,1100);
  await cdp('Page.navigate',{url:pathToFileURL(path.join(root,'previews/tetris.html')).href});await until('!!window.TetrisLab');
  await check('Ready preview stays still',"TetrisLab.game.state==='ready'&&TetrisLab.game.time===0");await sleep(100);await check('Ready does not advance time','TetrisLab.game.time===0');
  await check('Desktop fits its viewport','document.documentElement.scrollWidth<=innerWidth');
  await check('Safecracker is linked from Tetris',"!!document.querySelector('a[href=\"safecracker.html\"]')");
  await shot('tetris-ready');
  await click('play');await check('Play starts a real game',"TetrisLab.game.state==='playing'&&TetrisLab.game.piece!==null");
  await evaluate('TetrisLab.setPaused(true)');
  await check('Renderer does not mutate the game',"(()=>{const before=JSON.stringify(TetrisLab.game);TetrisLab.draw();return before===JSON.stringify(TetrisLab.game);})()");
  let x=await evaluate('TetrisLab.game.piece.x');
  await evaluate("document.getElementById('play').focus();TetrisLab.setPaused(false)");await key('ArrowRight');await sleep(70);await key('ArrowRight',false);
  await check('Arrow controls work after clicking a button',`TetrisLab.game.piece.x>${x}`);
  await evaluate('TetrisLab.setPaused(true)');const before=await evaluate('JSON.stringify(TetrisLab.game)');await sleep(120);await check('Pause freezes the model',`JSON.stringify(TetrisLab.game)===${JSON.stringify(before)}`);
  await evaluate("document.getElementById('screen').focus();TetrisLab.setPaused(false)");
  if(await evaluate('TetrisLab.game.piece.type===1')){await key('Space');await key('Space',false);await sleep(40);}
  const rotation=await evaluate('TetrisLab.game.piece.rotation');await key('ArrowUp');await key('ArrowUp',false);await sleep(40);
  await check('Up arrow rotates the active piece',`TetrisLab.game.piece.rotation!==${rotation}`);
  const occupied=await evaluate('TetrisLab.game.board.flat().filter(Boolean).length');await key('Space');await key('Space',false);await sleep(40);
  await check('Space hard-drops and locks a piece',`TetrisLab.game.board.flat().filter(Boolean).length>${occupied}`);
  await evaluate("window.dispatchEvent(new Event('blur'))");await check('Losing focus pauses and clears held tilt','TetrisLab.paused&&TetrisLab.input.x===0&&TetrisLab.input.y===0');
  await click('pause');await check('Resume retains the game',"!TetrisLab.paused&&TetrisLab.game.state==='playing'");
  await evaluate("document.getElementById('screen').scrollIntoView({block:'center'})");
  const pos=await evaluate("(()=>{const r=document.getElementById('screen').getBoundingClientRect();return {x:r.x+r.width*.75,y:r.y+r.height*.5};})()");
  x=await evaluate('TetrisLab.game.piece.x');
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',...pos,button:'left',buttons:1,clickCount:1});await sleep(100);
  await check('Pointer tilt moves the piece',`TetrisLab.input.x>.5&&TetrisLab.game.piece.x>${x}`);
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',...pos,button:'left',buttons:0,clickCount:1});await check('Pointer release levels input','TetrisLab.input.x===0&&TetrisLab.input.y===0');
  await evaluate('TetrisLab.setPaused(true)');await shot('tetris-desktop');
  await evaluate('TetrisLab.start(true);TetrisLab.setPaused(true);TetrisLab.step(24)');
  await check('Demonstration places pieces in the real model','TetrisLab.game.score>0&&TetrisLab.game.pieces>=5&&TetrisLab.game.time>0&&TetrisLab.game.time<=24.1');await shot('tetris-demo');
  await evaluate('TetrisLab.setPaused(false)');await key('ArrowLeft');await key('ArrowLeft',false);await check('Manual controls take over the demo','!TetrisLab.demo');
  await click('escape');await check('Leaving finishes the encounter',"TetrisLab.game.state==='complete'");
  await evaluate('TetrisLab.randomize(.5)');await check('A normal draw stays out of Tetris',"TetrisLab.game.state==='ready'");
  await evaluate('TetrisLab.randomize(.32)');await check('The 5% special-case range starts Tetris',"TetrisLab.game.state==='playing'");
  await check('Randomize during play rotates without leaving or consuming another mode draw',"(()=>{let calls=0;TetrisLab.game.piece={type:2,rotation:0,x:2,y:1};const original=crypto.getRandomValues;try{crypto.getRandomValues=function(...args){calls++;return original.apply(this,args);};document.getElementById('randomize').click();return calls===0&&TetrisLab.game.state==='playing'&&TetrisLab.game.piece.rotation===1&&TetrisLab.game.pieces===0;}finally{crypto.getRandomValues=original;}})()");
  await click('actual');await check('Actual-size screen measures 240 pixels',"Math.abs(document.getElementById('screen').getBoundingClientRect().width-240)<.1");
  await evaluate('TetrisLab.start();TetrisLab.setPaused(true);window.scrollTo(0,0)');
  await metric(390,844,true);await check('Mobile fits its viewport','document.documentElement.scrollWidth<=innerWidth');await shot('tetris-mobile');
  await metric(320,740,true);await check('Small mobile fits its viewport','document.documentElement.scrollWidth<=innerWidth');await check('Small mobile preserves the native display size',"Math.abs(document.getElementById('screen').getBoundingClientRect().width-240)<.1");
  await metric(1440,1100);await evaluate('TetrisLab.start()');
  await evaluate('TetrisLab.game.piece={type:2,rotation:0,x:2,y:1}');
  const locked=await evaluate('TetrisLab.game.pieces');await click('rotate');
  await check('Randomize action button rotates without dropping',`TetrisLab.game.piece.rotation===1&&TetrisLab.game.pieces===${locked}&&TetrisLab.game.piece.y===1`);
  await check('Explode instantly locks the rotated piece at its ghost landing and spawns one successor',"(()=>{const g=TetrisLab.game,piece=g.piece,landing=g.cells({...piece,y:g.ghostY()}),distance=g.ghostY()-piece.y,pieces=g.pieces,score=g.score;document.getElementById('drop').click();return g.pieces===pieces+1&&g.piece!==piece&&g.state==='playing'&&landing.every(({x,y})=>g.board[y][x]===piece.type+1)&&g.score===score+distance*2&&TetrisLab.input.y===0&&!TetrisLab.input.softDrop;})()");
  await check('Explode is labelled as hard drop',"/hard drop/i.test(document.getElementById('drop').getAttribute('aria-label'))");
  await evaluate('TetrisLab.setPaused(true)');
  const pausedPieces=await evaluate('TetrisLab.game.pieces');await click('drop');
  await check('Paused Explode does not lock another piece',`TetrisLab.game.pieces===${pausedPieces}&&TetrisLab.paused`);
  await evaluate('TetrisLab.setPaused(false)');
  await evaluate("document.getElementById('play').focus()");await key('Space');await key('Space',false);
  await check('Space on a focused button keeps native activation',"TetrisLab.game.pieces===0&&TetrisLab.game.state==='playing'");
  await evaluate("document.getElementById('down').scrollIntoView({block:'center'})");
  const downPos=await evaluate("(()=>{const r=document.getElementById('down').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()"),initialY=await evaluate('TetrisLab.game.piece.y');
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',...downPos,button:'left',buttons:1,clickCount:1});await sleep(320);
  await check('Preview soft-drop control advances the piece with negative vertical input',`TetrisLab.game.piece.y>${initialY}&&TetrisLab.input.softDrop&&TetrisLab.input.y===-1`);
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',...downPos,button:'left',buttons:0,clickCount:1});await check('Releasing the touch button clears held input','!TetrisLab.input.softDrop&&TetrisLab.input.y===0');
  await evaluate("document.getElementById('screen').focus()");await key('ArrowDown');await sleep(40);
  await check('Down key selects negative vertical boost','TetrisLab.input.softDrop&&TetrisLab.input.y===-1');await key('ArrowDown',false);
  await evaluate("document.getElementById('pad').scrollIntoView({block:'center'})");
  const upperPad=await evaluate("(()=>{const r=document.getElementById('pad').getBoundingClientRect();return {x:r.x+r.width*.5,y:r.y+r.height*.2};})()");
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',...upperPad,button:'left',buttons:1,clickCount:1});
  await check('Dragging upward selects the new boost direction','TetrisLab.input.y<-.65&&!TetrisLab.input.softDrop');
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',...upperPad,button:'left',buttons:0,clickCount:1});
  assert.equal(errors.length,0,'No browser errors');checks.push('No browser errors');fs.writeFileSync(path.join(out,'test-results.json'),JSON.stringify({passed:checks.length,checks,errors},null,2));console.log(`PASS ${checks.length} Tetris browser checks`);
}
main().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{if(ws?.readyState===1){try{await cdp('Browser.close');}catch{}ws.close();}if(browser&&!browser.killed)browser.kill();});
