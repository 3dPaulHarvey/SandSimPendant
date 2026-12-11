'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const assert = require('node:assert/strict');

const out = path.resolve(__dirname, '../build/weave-motion');
const profile = path.join(out, 'chrome-qa-profile-' + process.pid);
const url = 'http://127.0.0.1:8765/previews/screensavers.html#illusion-weave';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const pending = new Map(), checks = [], captures = [], errors = [];
let browser, ws, sequence = 0, launchLog = '', motionRms = null;

function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 15000);
    pending.set(id, {
      resolve: result => { clearTimeout(timer); resolve(result); },
      reject: error => { clearTimeout(timer); reject(error); }
    });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
}

async function until(expression, timeout = 10000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    if (await evaluate(expression)) return;
    await sleep(100);
  }
  throw new Error('Timed out waiting for ' + expression);
}

async function check(name, expression) {
  assert(await evaluate(expression), name);
  checks.push(name);
  console.log('PASS ' + name);
}

async function click(id) {
  await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);
}

async function paint() {
  await evaluate('previewLab.draw(); new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))');
}

async function advance(seconds) {
  await evaluate(`for(let frame=0;frame<${Math.round(seconds * 60)};frame++)previewLab.engine.step(1/60)`);
  await paint();
}

async function shot(name, clip) {
  const result = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, ...(clip ? { clip } : {}) });
  const filename = name + '.png';
  fs.writeFileSync(path.join(out, filename), Buffer.from(result.data, 'base64'));
  captures.push(filename);
}

async function main() {
  fs.mkdirSync(profile, { recursive: true });
  browser = spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'
  ], { windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] });
  browser.stderr.on('data', chunk => { launchLog = (launchLog + chunk.toString()).slice(-8000); });
  browser.on('error', error => errors.push({ launch: error.message }));
  const active = path.join(profile, 'DevToolsActivePort');
  for (let attempt = 0; attempt < 150 && !fs.existsSync(active) && browser.exitCode === null; attempt++) await sleep(100);
  assert(fs.existsSync(active), 'Chrome debugging endpoint unavailable: ' + JSON.stringify(errors) + ' ' + launchLog);
  const port = fs.readFileSync(active, 'utf8').split(/\r?\n/)[0];
  const targets = await (await fetch('http://127.0.0.1:' + port + '/json')).json();
  const target = targets.find(item => item.type === 'page');
  assert(target, 'Chrome page target exists');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const entry = pending.get(message.id);
      if (!entry) return;
      pending.delete(message.id);
      if (message.error) entry.reject(new Error(JSON.stringify(message.error)));
      else entry.resolve(message.result);
    } else if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
    else if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') errors.push(message.params);
    else if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') errors.push(message.params.entry);
  };
  await cdp('Runtime.enable');
  await cdp('Page.enable');
  await cdp('Log.enable');
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1280, height: 1100, deviceScaleFactor: 1, mobile: false });
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await cdp('Page.navigate', { url });
  await until('!!window.previewLab && previewLab.engine.effect === "illusion-weave"');
  await evaluate('document.fonts.ready.then(() => true)');
  await check('Direct weave route opens the approved scene paused for reduced motion',
    'previewLab.mode==="screensavers" && previewLab.engine.state==="saver" && location.hash==="#illusion-weave" && document.getElementById("pause").textContent==="Resume" && ScreensaverLab.DEVICE_EFFECTS.some(effect=>effect.id==="illusion-weave")');
  await check('Desktop preview has no horizontal overflow', 'document.documentElement.scrollWidth<=innerWidth');
  await advance(24);
  await check('Mature weave has all 98 dots and no unrelated guides',
    'previewLab.engine.particles.length===98 && document.getElementById("illusion-controls").hidden');
  await click('actual-size');
  await sleep(350);
  await check('Actual-size canvas and its displayed width are 240 pixels',
    'document.getElementById("screen").width===240 && Math.abs(document.getElementById("screen").getBoundingClientRect().width-240)<.1');

  const states = {};
  for (const time of [24, 26, 28, 30, 32]) {
    if (time > 24) await advance(2);
    await check('Weave stays within the circular screen at ' + time + ' seconds',
      'previewLab.engine.particles.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)&&Math.hypot(p.x,p.y)+p.radius<=118)');
    states[time] = await evaluate('previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,radius:p.radius,color:p.color,shape:p.shape,weights:p.shapeWeights}))');
    const box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
    await shot('weave-' + time, box);
  }
  const identity = rows => rows.map(({ id, radius, color, shape, weights }) => ({ id, radius, color, shape, weights }));
  for (const time of [26, 28, 30, 32]) assert.deepEqual(identity(states[time]), identity(states[24]), 'Weave retains identities, sizes, shapes and palette at ' + time + 's');
  checks.push('All moving frames retain dot identities, sizes, shapes and palette');
  motionRms = Math.sqrt(states[24].reduce((sum, p, i) => sum + (p.x - states[28][i].x) ** 2 + (p.y - states[28][i].y) ** 2, 0) / states[24].length);
  assert(motionRms >= 5, 'Weave must move visibly within four seconds; RMS=' + motionRms);
  checks.push('Four-second motion exceeds five pixels RMS');
  console.log('PASS Visible four-second movement: ' + motionRms.toFixed(2) + 'px RMS');

  await click('actual-size');
  await sleep(350);
  await paint();
  await shot('weave-desktop');
  await cdp('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await sleep(200);
  await evaluate('scrollTo(0,0)');
  await check('Mobile preview fits without horizontal overflow', 'innerWidth===390 && document.documentElement.scrollWidth<=innerWidth');
  const layout = await cdp('Page.getLayoutMetrics');
  await shot('weave-mobile', { x: 0, y: 0, width: 390, height: layout.cssContentSize.height, scale: 1 });
  await click('pause');
  const resumedAt = await evaluate('previewLab.engine.time');
  await sleep(250);
  await check('Resume advances real animation', `previewLab.engine.time>${resumedAt}`);
  await click('pause');
  const pausedAt = await evaluate('previewLab.engine.time');
  await sleep(120);
  await check('Pause freezes the scene', `previewLab.engine.time===${pausedAt}`);
  await evaluate('window.weaveBeforeWake=JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,opacity:p.opacity,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
  await click('use-current');
  await check('Wake returns exact current geometry and appearance to fluid',
    'previewLab.mode==="fluid" && previewLab.engine.state==="play" && weaveBeforeWake===JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,opacity:p.opacity,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
  assert.equal(errors.length, 0, 'No browser runtime or console errors');
  console.log(`Weave browser QA passed: ${checks.length} checks, ${captures.length} screenshots, zero errors.`);
}

main().catch(error => {
  errors.push({ test: error.message });
  console.error(error.stack);
  process.exitCode = 1;
}).finally(async () => {
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(path.join(out, 'browser-report.json'), JSON.stringify({ url, checks, captures, motionRms, errors }, null, 2) + '\n');
  if (ws?.readyState === WebSocket.OPEN) {
    try { await cdp('Browser.close'); } catch {}
    ws.close();
  }
  if (browser && browser.exitCode === null) browser.kill();
});
