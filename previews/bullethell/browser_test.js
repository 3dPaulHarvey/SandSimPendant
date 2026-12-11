'use strict';

// Isolated browser check against serve.py, which uses the actual C++ engine.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const root = path.resolve(__dirname, '../..');
const out = path.join(root, 'build/bullethell-bosses');
const profile = path.join(out, 'chrome-test-profile');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const pending = new Map(), errors = [], checks = [];
let browser, ws, sequence = 0;
function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {pending.delete(id);reject(new Error(method+' timeout'));},15000);
    pending.set(id,{resolve(value){clearTimeout(timer);resolve(value);},reject(error){clearTimeout(timer);reject(error);}});
    ws.send(JSON.stringify({id,method,params}));
  });
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
  if(result.exceptionDetails)throw new Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);
  return result.result.value;
}
async function until(expression, timeout=10000) {
  const end = Date.now()+timeout;
  while(Date.now()<end){if(await evaluate(expression))return;await sleep(80);}
  throw new Error('Timeout: '+expression);
}
async function check(label, expression) {
  assert(await evaluate(expression),label);checks.push(label);console.log('PASS '+label);
}
async function click(id){await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);}
async function key(code, down=true) {
  const keyCode = code==='Space'?32:code==='ArrowRight'?39:37;
  await cdp('Input.dispatchKeyEvent',{type:down?'keyDown':'keyUp',code,key:code==='Space'?' ':code,
    windowsVirtualKeyCode:keyCode,nativeVirtualKeyCode:keyCode});
}
async function screenshot(name) {
  const result = await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});
  fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(result.data,'base64'));
}
async function main() {
  fs.mkdirSync(profile,{recursive:true});
  const activeFile = path.join(profile,'DevToolsActivePort');
  if(fs.existsSync(activeFile))fs.unlinkSync(activeFile);
  browser=spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',[
    '--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
    '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'
  ],{windowsHide:true,stdio:'ignore'});
  for(let i=0;i<100&&!fs.existsSync(activeFile);i++)await sleep(100);
  assert(fs.existsSync(activeFile));
  const port=fs.readFileSync(activeFile,'utf8').split(/\r?\n/)[0];
  const targets=await(await fetch('http://127.0.0.1:'+port+'/json')).json();
  ws=new WebSocket(targets.find(item=>item.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  ws.onmessage=event=>{
    const message=JSON.parse(event.data);
    if(message.id){const request=pending.get(message.id);if(!request)return;pending.delete(message.id);
      message.error?request.reject(new Error(JSON.stringify(message.error))):request.resolve(message.result);
    }else if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails);
    else if(message.method==='Runtime.consoleAPICalled'&&message.params.type==='error')errors.push(message.params);
    else if(message.method==='Log.entryAdded'&&message.params.entry.level==='error')errors.push(message.params.entry);
  };
  await cdp('Runtime.enable');await cdp('Page.enable');await cdp('Log.enable');
  await cdp('Emulation.setDeviceMetricsOverride',{width:1280,height:1200,deviceScaleFactor:1,mobile:false});
  await cdp('Page.navigate',{url:'http://127.0.0.1:8768'});
  await until('!!window.bulletHellPreview?.state');
  await check('Preview starts paused with manual fire and no boss','!bulletHellPreview.running&&!bulletHellPreview.state.firing&&!bulletHellPreview.state.bossStage');
  await check('Five boss encounter choices and accurate boost/bomb instructions','document.querySelectorAll("[data-boss]").length===5&&document.body.innerText.includes("FORWARD + BOOST")&&document.body.innerText.includes("leave bosses and bullets in play")');
  await check('Desktop has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');
  await evaluate(`document.querySelector('[data-boss="5"]').click()`);
  await until('bulletHellPreview.state.bossStage===1&&bulletHellPreview.state.bossStages===5&&bulletHellPreview.state.morph===0&&bulletHellPreview.state.bossY===-57');
  await check('Five-stage encounter starts at 25 kills and its first form','bulletHellPreview.state.kills===25&&bulletHellPreview.state.bossHp[0]===5');
  for(let stage=1;stage<=5;stage++){
    if(stage>1){await click('form');await until('bulletHellPreview.state.bossStage==='+stage);}
    await sleep(500);
    const data=await evaluate('document.getElementById("screen").toDataURL("image/png")');
    fs.writeFileSync(path.join(out,'browser-form-'+stage+'.png'),Buffer.from(data.split(',')[1],'base64'));
    await check('Form '+stage+' is identified and active',`document.getElementById('status').textContent.includes('Boss form ${stage} / 5')&&bulletHellPreview.state.bossHp.some(hp=>hp>0)`);
  }
  await screenshot('browser-desktop');
  const hp=await evaluate('bulletHellPreview.state.bossHp.join(",")');
  await click('bomb');await sleep(180);
  await check('Bomb button leaves boss reactors intact',`bulletHellPreview.state.bossHp.join(',')===${JSON.stringify(hp)}`);
  await evaluate('document.getElementById("screen").focus()');
  await key('ArrowRight');await sleep(220);
  await check('Actual arrow input retains direct broad-arc control','bulletHellPreview.state.x>65&&!bulletHellPreview.state.firing');
  await key('ArrowRight',false);await sleep(220);
  await key('Space');await sleep(300);
  await check('Space fires manually','bulletHellPreview.state.firing&&bulletHellPreview.state.shots>0');
  await key('Space',false);await sleep(180);
  await check('Releasing Space stops firing','!bulletHellPreview.state.firing');
  await evaluate('document.getElementById("depth").value=-100;document.getElementById("depth").dispatchEvent(new Event("input"));');
  await sleep(220);
  await check('Forward tilt boosts to1.8 without auto-fire','bulletHellPreview.state.boost===1.8&&!bulletHellPreview.state.firing');
  await click('level');await click('play');
  await cdp('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await sleep(200);
  await check('Mobile layout has no horizontal overflow','document.documentElement.scrollWidth<=innerWidth');
  await screenshot('browser-mobile');
  await click('actual');
  await check('Native panel view remains240px','document.getElementById("screen").getBoundingClientRect().width===240');
  await click('restart');await sleep(150);
  await check('Restart clears the encounter and kill progression','bulletHellPreview.state.kills===0&&bulletHellPreview.state.bossStage===0');
  assert.deepEqual(errors,[],'Browser has no script, console or network errors');
  checks.push('No browser errors');
  fs.writeFileSync(path.join(out,'browser-summary.json'),JSON.stringify({checks,errors},null,2));
  console.log('DONE '+checks.length+' browser checks passed.');
}
main().catch(error=>{console.error(error.stack);process.exitCode=1;}).finally(async()=>{
  if(ws){try{await cdp('Browser.close');}catch(_){}ws.close();}
  if(browser)browser.kill();
  for(const request of pending.values())request.reject(new Error('Browser closed'));
  pending.clear();
});
