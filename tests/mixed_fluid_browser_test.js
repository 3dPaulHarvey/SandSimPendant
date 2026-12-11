'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const out = path.resolve(__dirname, '../build/screensaver-preview');
const root = path.resolve(out, '../..');
const profile = path.join(out, 'chrome-fluid-qa-profile');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let browser, ws, seq = 0;
const pending = new Map();
const errors = [], consoleMessages = [], checks = [], captures = [];
function cdp(method, params = {}) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 15000);
    pending.set(id, { resolve: result => { clearTimeout(timer); resolve(result); }, reject: error => { clearTimeout(timer); reject(error); } });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text + ': ' + result.exceptionDetails.exception?.description);
  return result.result.value;
}
async function until(expression, timeout = 10000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) { if (await evaluate(expression)) return; await sleep(100); }
  throw new Error('Timed out waiting for ' + expression);
}
async function click(id) { await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`); }
async function shot(name, clip) {
  const result = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, ...(clip ? { clip } : {}) });
  fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(result.data, 'base64'));
  captures.push(name + '.png');
}
async function metric(width, height, mobile = false) {
  await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
  await sleep(150);
}
async function check(name, expression) {
  assert(await evaluate(expression), name);
  checks.push(name); console.log('PASS ' + name);
}
async function select(id, value, event = 'change') {
  await evaluate(`(()=>{const el=document.getElementById(${JSON.stringify(id)});el.value=${JSON.stringify(value)};el.dispatchEvent(new Event(${JSON.stringify(event)},{bubbles:true}));})()`);
}
async function advance(seconds) {
  await evaluate(`for(let i=0;i<${Math.round(seconds * 120)};i++)previewLab.engine.step(1/120);previewLab.draw()`);
}
async function captureIllusionStudies() {
  await metric(1280, 1100);
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await cdp('Page.navigate', { url: 'about:blank' });
  await cdp('Page.navigate', { url: pathToFileURL(path.join(root, 'previews/screensavers.html')).href + '#illusions' });
  await until('!!window.previewLab && previewLab.engine.effect==="illusion-wheel"');
  await check('Direct illusions link opens the first browser study immediately', 'previewLab.mode==="screensavers" && previewLab.engine.state==="saver" && previewLab.engine.effect==="illusion-wheel" && location.hash==="#illusions"');
  await check('Direct illusions link respects reduced-motion pause', 'document.getElementById("pause").textContent==="Resume"');
  await check('Illusions filter shows exactly five marked optical studies', 'document.querySelectorAll(".effect-card:not([hidden])").length===5 && [...document.querySelectorAll(".effect-card:not([hidden])")].every(card=>card.dataset.group==="illusions" && card.querySelector(".card-preview-badge").textContent==="Optical study")');
  await check('Current illusion identifies the local preview of all twenty-nine firmware scene designs', '!document.getElementById("preview-status").hidden && document.getElementById("preview-status").textContent.includes("29-scene firmware design") && document.getElementById("preview-status").textContent.includes("Local preview") && ScreensaverLab.DEVICE_EFFECTS.length===29 && ScreensaverLab.DEVICE_EFFECTS.every(effect=>!effect.previewOnly)');
  await evaluate('window.beforeFilter=JSON.stringify(previewLab.engine.snapshot())');
  await click('filter-all');
  await check('All scenes restores the full twenty-nine-card catalog without changing the scene', 'document.querySelectorAll(".effect-card:not([hidden])").length===29 && beforeFilter===JSON.stringify(previewLab.engine.snapshot())');
  await click('filter-illusions');
  const studies = await evaluate('ScreensaverLab.EFFECTS.filter(effect=>effect.group==="illusions").map(effect=>({id:effect.id,count:effect.count,reveal:effect.reveal}))');
  assert.equal(studies.length, 5);
  await check('Removed studies no longer appear in the gallery', '!["illusion-size","illusion-moire","illusion-triangle"].some(id=>ScreensaverLab.EFFECTS.some(effect=>effect.id===id)||document.querySelector(`[data-effect="${id}"]`))');
  for (const study of studies) {
    await evaluate(`document.querySelector('[data-effect="${study.id}"]').click()`);
    await advance(24); await sleep(250);
    await check(study.id + ' reaches its complete visual population', `previewLab.engine.particles.length===${study.count} && previewLab.engine.effect===${JSON.stringify(study.id)} && previewLab.engine.state==="saver"`);
    let box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
    await shot(study.id + '-large', box);
    await click('actual-size'); await sleep(350);
    await check(study.id + ' renders in a true 240px canvas', 'document.getElementById("screen").width===240 && Math.abs(document.getElementById("screen").getBoundingClientRect().width-240)<.1');
    box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
    await shot(study.id + '-240', box);
    await click('actual-size'); await sleep(350);
    if (study.reveal) {
      await evaluate('window.beforeReveal=JSON.stringify(previewLab.engine.snapshot())');
      await click('reveal-trick');
      await check(study.id + ' reveal shows guides without changing physics', 'document.getElementById("reveal-trick").getAttribute("aria-pressed")==="true" && !document.getElementById("trick-explanation").hidden && beforeReveal===JSON.stringify(previewLab.engine.snapshot())');
      box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
      await shot(study.id + '-revealed', box);
      await click('reveal-trick');
    } else {
      await check(study.id + ' does not show an unrelated reveal guide', 'document.getElementById("illusion-controls").hidden');
    }
    await evaluate('window.beforeIllusionWake=JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
    await click('use-current');
    await check(study.id + ' returns its exact current dots to fluid', 'previewLab.mode==="fluid" && beforeIllusionWake===JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
  }
  for (const id of ['illusion-weave', 'illusion-pyramid']) {
    await cdp('Page.navigate', { url: 'about:blank' });
    await cdp('Page.navigate', { url: pathToFileURL(path.join(root, 'previews/screensavers.html')).href + '#' + id });
    await until(`!!window.previewLab && previewLab.engine.effect===${JSON.stringify(id)}`);
    await check(id + ' direct link opens the requested study immediately', `previewLab.mode==="screensavers" && previewLab.engine.state==="saver" && previewLab.galleryFilter==="illusions" && location.hash===${JSON.stringify('#' + id)} && document.querySelectorAll(".effect-card:not([hidden])").length===5`);
    await check(id + ' direct link respects reduced-motion pause', 'document.getElementById("pause").textContent==="Resume"');
  }
  await click('use-current');
  await click('mode-illusions');
  await check('Optical illusions navigation opens its first study from fluid play', 'previewLab.mode==="screensavers" && previewLab.engine.effect==="illusion-wheel" && previewLab.galleryFilter==="illusions"');
  await advance(12); await sleep(250);
  await shot('optical-illusions-desktop');
  await metric(390, 844, true); await evaluate('scrollTo(0,0)');
  await check('Optical illusions controls fit the mobile viewport', 'document.documentElement.scrollWidth<=innerWidth && innerWidth===390');
  const layout = await cdp('Page.getLayoutMetrics');
  await shot('optical-illusions-mobile', { x:0,y:0,width:390,height:layout.cssContentSize.height,scale:1 });
  await cdp('Emulation.setEmulatedMedia', { features: [] });
}
async function captureSelectedStudies() {
  await metric(1280, 1100);
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const groups = [
    { group:'geometry', first:'geometry-gyroscope', count:2, previewOnly:false, capture:'geometry-selected' },
    { group:'visualizers', first:'visualizer-jellyfish', count:4, previewOnly:false, capture:'visualizers-selected' },
    { group:'fish', first:'fish-koi-triplet', count:4, previewOnly:false, capture:'fish-selected' }
  ];
  for (const review of groups) {
    await cdp('Page.navigate', { url:'about:blank' });
    await cdp('Page.navigate', { url:pathToFileURL(path.join(root,'previews/screensavers.html')).href + '#' + review.group });
    await until(`!!window.previewLab && previewLab.engine.effect===${JSON.stringify(review.first)}`);
    await check(review.group + ' direct link opens the first scene with reduced-motion pause', `previewLab.mode==="screensavers" && previewLab.engine.state==="saver" && previewLab.galleryFilter===${JSON.stringify(review.group)} && location.hash===${JSON.stringify('#'+review.group)} && document.getElementById("pause").textContent==="Resume"`);
    await check(review.group + ' filter shows the correct approved or experimental status', `document.querySelectorAll(".effect-card:not([hidden])").length===${review.count} && [...document.querySelectorAll(".effect-card:not([hidden])")].every(card=>card.dataset.group===${JSON.stringify(review.group)} && card.dataset.previewOnly===${JSON.stringify(String(review.previewOnly))} && ${review.previewOnly ? 'card.querySelector(".card-preview-badge").textContent==="Preview only" && card.getAttribute("aria-label").includes("awaiting selection")' : '!card.querySelector(".card-preview-badge") && !card.getAttribute("aria-label").includes("awaiting selection")'})`);
    if (review.previewOnly) {
      await check('Experiments clearly remain off the ESP32', '!document.getElementById("preview-status").hidden && document.getElementById("preview-status").dataset.kind==="candidate" && document.getElementById("preview-status").textContent.includes("Preview only · awaiting selection") && document.getElementById("preview-status").textContent.includes("not on the ESP32")');
    } else if (review.group === 'geometry') {
      await check('Approved geometry is included and described as twenty percent larger', 'document.getElementById("preview-status").dataset.kind==="device" && document.getElementById("preview-status").textContent.includes("Selected for the device") && document.getElementById("preview-status").textContent.includes("20% larger") && ["geometry-gyroscope","geometry-torus-knot"].every(id=>ScreensaverLab.DEVICE_EFFECTS.some(effect=>effect.id===id))');
      await check('Dismissed geometric candidates are absent from the catalog and cards', '!["geometry-octahedron","geometry-tetrahedra","geometry-dodecahedron"].some(id=>ScreensaverLab.EFFECTS.some(effect=>effect.id===id)||document.querySelector(`[data-effect="${id}"]`))');
    } else if (review.group === 'visualizers') {
      await check('Four selected visualizers are included in the device rotation', 'document.getElementById("preview-status").dataset.kind==="device" && document.getElementById("preview-status").textContent.includes("Selected for the device") && ["visualizer-jellyfish","visualizer-magnetic-storm","visualizer-liquid-mirror","visualizer-supernova"].every(id=>ScreensaverLab.DEVICE_EFFECTS.some(effect=>effect.id===id&&!effect.previewOnly)) && document.getElementById("effect-name").textContent==="Jellyfish rainbow"');
      await check('Dismissed Signal glitch is absent from the catalog and cards', '!ScreensaverLab.EFFECTS.some(effect=>effect.id==="visualizer-signal-glitch")&&!document.querySelector("[data-effect=visualizer-signal-glitch]")');
    } else {
      await check('Four selected fish are included in the device rotation', 'document.getElementById("preview-status").dataset.kind==="device" && document.getElementById("preview-status").textContent.includes("Selected for the device") && ["fish-koi-triplet","fish-manta-glide","fish-seahorse-waltz","fish-lanternfish"].every(id=>ScreensaverLab.DEVICE_EFFECTS.some(effect=>effect.id===id&&!effect.previewOnly))');
      await check('Koi triplet uses 120 dots and its updated title', 'ScreensaverLab.EFFECTS.find(effect=>effect.id==="fish-koi-triplet").count===120 && document.getElementById("effect-name").textContent==="Koi triplet"');
      await check('Dismissed Silver shoal and superseded Koi duet are absent', '!["fish-silver-shoal","fish-koi-duet"].some(id=>ScreensaverLab.EFFECTS.some(effect=>effect.id===id)||document.querySelector(`[data-effect="${id}"]`))');
      await check('Fish collection is presented as selected screensavers', 'document.querySelector("#mode-fish span").textContent==="4 on device" && document.getElementById("intro-eyebrow").textContent.includes("SELECTED FISH") && !document.querySelector(".local-badge").textContent.includes("candidates")');
    }
    await evaluate('window.beforeStudyFilter=JSON.stringify(previewLab.engine.snapshot())');
    await click('filter-all');
    await check(review.group + ' all filter preserves the scene and lists twenty-nine device scenes', 'document.querySelectorAll(".effect-card:not([hidden])").length===29 && document.querySelectorAll(".effect-card[data-preview-only=false]").length===29 && beforeStudyFilter===JSON.stringify(previewLab.engine.snapshot())');
    await click('filter-' + review.group);
    const studies = await evaluate(`ScreensaverLab.EFFECTS.filter(effect=>effect.group===${JSON.stringify(review.group)}).map(effect=>({id:effect.id,count:effect.count}))`);
    assert.equal(studies.length, review.count);
    const expected = {
      geometry: ['geometry-gyroscope','geometry-torus-knot'],
      visualizers: ['visualizer-jellyfish','visualizer-magnetic-storm','visualizer-liquid-mirror','visualizer-supernova'],
      fish: ['fish-koi-triplet','fish-manta-glide','fish-seahorse-waltz','fish-lanternfish']
    };
    assert.deepEqual(studies.map(effect=>effect.id), expected[review.group]);
    for (const study of studies) {
      await cdp('Page.navigate', { url:'about:blank' });
      await cdp('Page.navigate', { url:pathToFileURL(path.join(root,'previews/screensavers.html')).href + '#' + study.id });
      await until(`!!window.previewLab && previewLab.engine.effect===${JSON.stringify(study.id)}`);
      await check(study.id + ' direct route opens its group and respects reduced motion', `previewLab.mode==="screensavers" && previewLab.engine.state==="saver" && previewLab.galleryFilter===${JSON.stringify(review.group)} && location.hash===${JSON.stringify('#'+study.id)} && document.querySelectorAll(".effect-card:not([hidden])").length===${review.count} && document.getElementById("pause").textContent==="Resume"`);
      await advance(review.group === 'fish' ? 30 : 24); await sleep(250);
      await check(study.id + ' reaches its complete bounded population', `previewLab.engine.particles.length===${study.count} && previewLab.engine.particles.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)&&Math.hypot(p.x,p.y)+p.radius<118)`);
      let box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
      await shot(study.id + '-large', box);
      await click('actual-size'); await sleep(350);
      await check(study.id + ' renders at actual 240px without unrelated guides', 'document.getElementById("screen").width===240 && Math.abs(document.getElementById("screen").getBoundingClientRect().width-240)<.1 && document.getElementById("illusion-controls").hidden');
      box = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()');
      await shot(study.id + '-240', box);
      await click('actual-size'); await sleep(350);
      await check(study.id + ' returns to the enlarged canvas', 'document.getElementById("screen").width===720 && document.getElementById("screen").getBoundingClientRect().width>240');
      await evaluate('window.beforeStudyWake=JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
      await click('use-current');
      await check(study.id + ' hands the exact current dots back to fluid', 'previewLab.mode==="fluid" && beforeStudyWake===JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle,color:p.color,shape:p.shape,weights:p.shapeWeights})))');
    }
    await click('mode-' + review.group);
    await check(review.group + ' navigation opens the first scene from fluid play', `previewLab.mode==="screensavers" && previewLab.engine.effect===${JSON.stringify(review.first)} && previewLab.galleryFilter===${JSON.stringify(review.group)} && location.hash===${JSON.stringify('#'+review.group)}`);
    await advance(review.group === 'fish' ? 30 : 24);
    await evaluate(`for(let i=0;i<${review.group === 'fish' ? 300 : 240};i++)previewLab.advanceThumbnails(.1);previewLab.draw()`);
    await sleep(250);
    await check(review.group + ' desktop gallery shows its cards together without overflow', 'document.documentElement.scrollWidth<=innerWidth && new Set([...document.querySelectorAll(".effect-card:not([hidden])")].map(card=>Math.round(card.getBoundingClientRect().top))).size===1');
    let layout = await cdp('Page.getLayoutMetrics');
    await shot(review.capture + '-desktop', { x:0,y:0,width:1280,height:layout.cssContentSize.height,scale:1 });
    await metric(390,844,true); await evaluate('scrollTo(0,0)');
    await check(review.group + ' mobile gallery fits and keeps every card accessible', `document.documentElement.scrollWidth<=innerWidth && innerWidth===390 && document.querySelectorAll(".effect-card:not([hidden])").length===${review.count} && [...document.querySelectorAll(".effect-card:not([hidden])")].every(card=>card.getBoundingClientRect().width>120&&card.getAttribute("aria-label").length>30)`);
    layout = await cdp('Page.getLayoutMetrics');
    await shot(review.capture + '-mobile', { x:0,y:0,width:390,height:layout.cssContentSize.height,scale:1 });
    await metric(1280,1100);
  }
  await cdp('Emulation.setEmulatedMedia', { features:[] });
}
async function captureFluidFrames() {
  const frames = path.join(out, 'fluid-frames'); fs.mkdirSync(frames, { recursive: true });
  await metric(640, 680);
  await evaluate(`(()=>{
    const style=document.createElement('style');style.textContent=
      '.studio{padding:0!important;max-width:none!important}.topbar,.intro,.mode-tabs,.control-panel,.collection,footer{display:none!important}.workspace{display:block!important}.stage-panel{width:640px!important;height:680px!important;margin:0!important;position:static!important;border-radius:0!important}.pendant-area{height:465px!important;min-height:465px!important;flex:none!important}.pendant{width:420px!important}.stage-top{height:55px!important}.stage-bottom{height:25px!important;padding:0 20px!important}.inspection{margin:8px 20px!important;min-height:86px!important}.state-label{font-size:0!important}.state-label:after{content:attr(data-export-label);font-size:12px!important;letter-spacing:.03em}.dimension,#actual-size,#stage-caption,#next-dot{display:none!important}';document.head.append(style);
    previewLab.loadPreset('mixed');previewLab.engine.setGravity(.3,.65);
  })()`);
  const modes = ['off','sizes','neighbors','pressure'];
  const titles = ['Mixed sizes · one fluid','Every dot has its own physical radius','Neighbors grow with the pair of sizes','Compression response · pressure + near-pressure'];
  const clip = { x:0,y:0,width:640,height:680,scale:1 };
  for (let frame = 0; frame < 100; ++frame) {
    const phase = Math.floor(frame / 25);
    if (frame % 25 === 0) await select('overlay', modes[phase]);
    if (frame === 25 || frame === 50 || frame === 75) await click('stir');
    const direction = frame * .09;
    await evaluate(`previewLab.engine.setGravity(${Math.sin(direction)*.65},${Math.cos(direction)*.65});for(let i=0;i<12;i++)previewLab.engine.step(1/120);previewLab.draw();document.getElementById('state-label').dataset.exportLabel=${JSON.stringify(titles[phase])}`);
    const result=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip});
    fs.writeFileSync(path.join(frames,String(frame).padStart(3,'0')+'.png'),Buffer.from(result.data,'base64'));
    if ([20,45,70,95].includes(frame)) fs.writeFileSync(path.join(out,'fluid-'+modes[phase]+'.png'),Buffer.from(result.data,'base64'));
  }
  assert.equal(errors.length,0,'No errors while capturing fluid overlays');
  fs.writeFileSync(path.join(out,'fluid-gallery-capture.json'),JSON.stringify({frames:100,width:640,height:680,errors},null,2));
  console.log('Captured100 mixed-fluid frames and four overlay stills, zero errors.');
}
async function main() {
  fs.mkdirSync(profile, { recursive: true });
  const active = path.join(profile, 'DevToolsActivePort');
  if (fs.existsSync(active)) fs.unlinkSync(active);
  browser = spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'
  ], { windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] });
  let launchLog = '';
  browser.stderr.on('data', chunk => { launchLog = (launchLog + chunk.toString()).slice(-8000); });
  browser.on('error', error => errors.push({ launch: error.message }));
  for (let i = 0; i < 150 && !fs.existsSync(active); i++) await sleep(100);
  assert(fs.existsSync(active), 'Chrome debugging endpoint available; exit=' + browser.exitCode +
    ' launch=' + JSON.stringify(errors) + ' stderr=' + launchLog);
  const port = fs.readFileSync(active, 'utf8').split(/\r?\n/)[0];
  const targets = await (await fetch('http://127.0.0.1:' + port + '/json')).json();
  const target = targets.find(item => item.type === 'page');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const entry = pending.get(message.id); if (!entry) return;
      pending.delete(message.id);
      message.error ? entry.reject(new Error(JSON.stringify(message.error))) : entry.resolve(message.result);
    } else if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
    else if (message.method === 'Runtime.consoleAPICalled') {
      consoleMessages.push(message.params);
      if (message.params.type === 'error') errors.push({ console: message.params });
    } else if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') errors.push(message.params.entry);
  };
  await cdp('Runtime.enable'); await cdp('Page.enable'); await cdp('Log.enable');
  await metric(1280, 1100);
  await cdp('Page.navigate', { url: pathToFileURL(path.join(root, 'previews/screensavers.html')).href });
  await until('!!window.previewLab && !!previewLab.engine.fluidSolver');
  await evaluate('document.fonts.ready.then(()=>true)');
  if (await evaluate('document.getElementById("pause").textContent === "Pause"')) await click('pause');
  if (process.argv.includes('--gif')) { await captureFluidFrames(); return; }
  await check('Default fluid lab loads the pressure solver and 36 mixed dots', 'previewLab.mode==="fluid" && previewLab.engine.physicsModel==="fluid" && previewLab.engine.particles.length===36 && new Set(previewLab.engine.particles.map(p=>p.radius)).size>3');
  await advance(4);
  await check('Fluid lab stays awake after more than three seconds', 'previewLab.engine.state==="play" && previewLab.engine.restProgress===0');
  await select('fluid-preset', 'mixed');
  const mixedArea = await evaluate('previewLab.engine.particles.reduce((s,p)=>s+p.radius*p.radius,0)');
  await select('fluid-preset', 'uniform');
  await check('Uniform control preserves count and total circular area', `previewLab.engine.particles.length===36 && new Set(previewLab.engine.particles.map(p=>p.radius)).size===1 && Math.abs(previewLab.engine.particles.reduce((s,p)=>s+p.radius*p.radius,0)-${mixedArea})<1e-7`);
  await select('fluid-preset', 'gaps');
  await check('Small-through-large preset has a larger bed and small incoming dots', 'previewLab.engine.particles.length===42 && previewLab.engine.particles.slice(0,12).every(p=>p.radius===18) && previewLab.engine.particles.slice(12).every(p=>p.radius<7)');
  await select('pressure', '0', 'input');
  await check('Pressure slider changes actual solver pressure', 'previewLab.engine.fluidSolver.pressureScale===0');
  await select('pressure', '1.4', 'input');
  await check('Pressure slider can strengthen the fluid pressure', 'previewLab.engine.fluidSolver.pressureScale===1.4');
  await select('pressure', '1', 'input');
  for (const overlay of ['sizes', 'neighbors', 'pressure']) {
    await select('overlay', overlay);
    await check(overlay + ' overlay reveals the inspection explanation', '!document.getElementById("inspection").hidden && document.getElementById("inspection-text").textContent.length>30');
  }
  await select('overlay', 'neighbors');
  const selectedBefore = await evaluate('document.getElementById("inspection-title").textContent');
  await click('next-dot');
  await check('Next dot changes the inspected particle', `document.getElementById('inspection-title').textContent!==${JSON.stringify(selectedBefore)}`);
  await select('physics-model', 'contacts');
  await check('Contact comparison disables pressure and unsupported overlays', 'previewLab.engine.physicsModel==="contacts" && document.getElementById("pressure").disabled && document.getElementById("overlay").value==="sizes"');
  await select('physics-model', 'fluid');
  await check('Returning to fluid restores the pressure controls', 'previewLab.engine.physicsModel==="fluid" && !document.getElementById("pressure").disabled');
  await evaluate(`document.querySelector(${JSON.stringify('[data-gravity="0,0"]')}).click()`);
  await check('Zero tilt removes in-plane gravity', 'previewLab.engine.gravity.x===0 && previewLab.engine.gravity.y===0');
  await evaluate('window.beforeStir=previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius}));window.velBefore=JSON.stringify(previewLab.engine.particles.map(p=>[p.vx,p.vy]))');
  await click('stir');
  await check('Stir changes velocities without resetting dots or geometry', 'velBefore!==JSON.stringify(previewLab.engine.particles.map(p=>[p.vx,p.vy])) && JSON.stringify(beforeStir)===JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius})))');
  await select('fluid-preset', 'mixed');
  await select('size-policy', 'average');
  await advance(.15);
  await evaluate('window.partialRadii=previewLab.engine.particles.map(p=>p.radius)');
  await select('size-policy', 'mixed');
  await advance(.5);
  await check('Mixed selection stops an in-progress size blend', 'JSON.stringify(partialRadii)===JSON.stringify(previewLab.engine.particles.map(p=>p.radius))');
  await select('size-policy', 'average'); await advance(.6);
  await check('Common-size policy really reaches uniform radii', 'Math.max(...previewLab.engine.particles.map(p=>p.radius))-Math.min(...previewLab.engine.particles.map(p=>p.radius))<1e-8');
  await click('mode-screensavers');
  await check('Screensaver mode arms the three-second rest check', 'previewLab.mode==="screensavers" && previewLab.engine.state==="resting"');
  await advance(2.8);
  await check('Screensaver rest does not trigger early', 'previewLab.engine.state==="resting"');
  await advance(.3);
  await check('Screensaver mode still starts after three stable seconds', 'previewLab.engine.state==="saver"');
  const effects = await evaluate('ScreensaverLab.EFFECTS.map(effect=>effect.id)');
  assert.equal(effects.length, 29);
  await check('Catalog contains twenty-nine approved device scenes without review experiments', 'document.querySelectorAll(".effect-card").length===29 && document.querySelector("#mode-screensavers span").textContent.includes("29") && ScreensaverLab.DEVICE_EFFECTS.length===29 && ScreensaverLab.EFFECTS.filter(effect=>effect.previewOnly).length===0 && !document.querySelector(".effect-card[data-preview-only=true]")');
  for (const effect of effects) {
    await evaluate(`document.querySelector('[data-effect="${effect}"]').click()`);
    await check(effect + ' card still starts its scene', `previewLab.engine.effect===${JSON.stringify(effect)} && previewLab.engine.state==="saver"`);
  }
  await evaluate('previewLab.chooseEffect("vortex")'); await advance(8);
  await sleep(250);
  await shot('grand-spiral-preview');
  await evaluate('previewLab.chooseEffect("constellation")'); await advance(8);
  await sleep(250);
  await shot('giant-star-preview');
  await evaluate('previewLab.chooseEffect("breakers")'); await advance(8);
  await sleep(250);
  await shot('traveling-breakers-preview');
  await evaluate('previewLab.chooseEffect("tunnel")'); await advance(3);
  await evaluate('window.beforeWake=JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle})))');
  await click('use-current');
  await check('Use current dots adopts the exact screensaver geometry', 'previewLab.mode==="fluid" && previewLab.engine.state==="play" && beforeWake===JSON.stringify(previewLab.engine.particles.map(p=>({id:p.id,x:p.x,y:p.y,r:p.radius,a:p.angle})))');
  await select('fluid-preset', 'mixed'); await select('overlay', 'off');
  const rect = await evaluate('(()=>{const r=document.getElementById("screen").getBoundingClientRect();return{x:r.x,y:r.y,w:r.width,h:r.height}})()');
  await cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: rect.x+rect.w*.6, y:rect.y+rect.h*.3, button:'left',clickCount:1 });
  await cdp('Input.dispatchMouseEvent', { type:'mouseMoved',x:rect.x+rect.w*.8,y:rect.y+rect.h*.3,button:'left',buttons:1 });
  await cdp('Input.dispatchMouseEvent', { type:'mouseReleased',x:rect.x+rect.w*.8,y:rect.y+rect.h*.3,button:'left',clickCount:1 });
  await check('Fluid drag and release tilts without arming a saver', 'previewLab.engine.state==="play" && previewLab.engine.gravity.x>.5 && previewLab.engine.gravity.y<0');
  await evaluate('document.getElementById("screen").focus()');
  await cdp('Input.dispatchKeyEvent', { type:'keyDown',key:'ArrowDown',code:'ArrowDown',windowsVirtualKeyCode:40 });
  await cdp('Input.dispatchKeyEvent', { type:'keyUp',key:'ArrowDown',code:'ArrowDown',windowsVirtualKeyCode:40 });
  await check('Keyboard tilt changes gravity', 'previewLab.engine.gravity.y>.9');
  await select('fluid-preset', 'mixed'); await advance(.25);
  await evaluate('document.getElementById("screen").blur()'); await sleep(120);
  await check('Desktop layout has no horizontal overflow', 'document.documentElement.scrollWidth<=innerWidth');
  await shot('fluid-desktop-1280x1100');
  let layout = await cdp('Page.getLayoutMetrics');
  await shot('fluid-desktop-full', { x:0,y:0,width:1280,height:layout.cssContentSize.height,scale:1 });
  await select('overlay', 'neighbors'); await shot('fluid-neighbors-desktop');
  await metric(390, 844, true); await evaluate('scrollTo(0,0)');
  await check('Mobile layout has no horizontal overflow', 'document.documentElement.scrollWidth<=innerWidth && innerWidth===390');
  await shot('fluid-mobile-390x844'); layout = await cdp('Page.getLayoutMetrics');
  await shot('fluid-mobile-full',{x:0,y:0,width:390,height:layout.cssContentSize.height,scale:1});
  await click('pause'); const t = await evaluate('previewLab.engine.time'); await sleep(200);
  await check('Resume animates the real mixed fluid', `previewLab.engine.time>${t}`);
  await click('pause'); const frozen = await evaluate('previewLab.engine.time'); await sleep(150);
  await check('Pause freezes the simulation', `previewLab.engine.time===${frozen}`);
  await captureIllusionStudies();
  await captureSelectedStudies();
  const report={checks,screenshots:captures,errors,consoleMessages,browser:await cdp('Browser.getVersion')};
  fs.writeFileSync(path.join(out,'mixed-fluid-browser-report.json'),JSON.stringify(report,null,2));
  assert.equal(errors.length,0,'No browser runtime or console errors');
  console.log(`Mixed-fluid browser QA passed: ${checks.length} checks, ${captures.length} screenshots, zero errors.`);
}
main().catch(error=>{console.error(error.stack);process.exitCode=1}).finally(async()=>{
  if(ws?.readyState===WebSocket.OPEN){try{await cdp('Browser.close')}catch{}ws.close()}
  if(browser&&browser.exitCode===null)browser.kill();
});
