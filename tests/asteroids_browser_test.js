'use strict';

// Isolated headless browser checks. This never controls an existing user tab.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'build/asteroids-preview');
const profile = path.join(out, 'chrome-browser-test-profile');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const pending = new Map(), errors = [], checks = [], screenshots = [];
let browser, ws, sequence = 0, browserStderr = '';

function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 15000);
    pending.set(id, { resolve(result) { clearTimeout(timeout); resolve(result); },
      reject(error) { clearTimeout(timeout); reject(error); } });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const result = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
}
async function until(expression, timeout = 10000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) { if (await evaluate(expression)) return; await sleep(60); }
  throw new Error('Timed out: ' + expression);
}
async function check(name, expression) {
  assert(await evaluate(expression), name);
  checks.push(name); console.log('PASS ' + name);
}
async function click(id) { await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`); }
async function rect(id) {
  return evaluate(`(()=>{const r=document.getElementById(${JSON.stringify(id)}).getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height}})()`);
}
async function key(code, down = true, repeat = false) {
  const aliases = { KeyW: 'w', KeyA: 'a', KeyS: 's', KeyD: 'd', KeyP: 'p', KeyB: 'b', Space: ' ', Escape: 'Escape', Enter: 'Enter' };
  const keyCode = { ArrowRight: 39, ArrowUp: 38, ArrowLeft: 37, ArrowDown: 40, Space: 32, KeyP: 80,
    KeyW: 87, KeyA: 65, KeyS: 83, KeyD: 68, KeyB: 66, Escape: 27, Enter: 13 }[code];
  await cdp('Input.dispatchKeyEvent', { type: down ? 'keyDown' : 'keyUp', code, key: aliases[code] || code,
    windowsVirtualKeyCode: keyCode, nativeVirtualKeyCode: keyCode, autoRepeat: repeat });
}
async function pointer(type, x, y) {
  await cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left',
    buttons: type === 'mouseReleased' ? 0 : 1, clickCount: type === 'mouseMoved' ? 0 : 1 });
}
async function metric(width, height, mobile = false) {
  await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
  await sleep(160);
}
async function shot(name, clip) {
  const result = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
    ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
  fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(result.data, 'base64'));
  screenshots.push(name + '.png');
}
async function canvasShot(name) {
  const data = await evaluate('document.getElementById("game-screen").toDataURL("image/png")');
  fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(data.split(',')[1], 'base64'));
  screenshots.push(name + '.png');
}
async function noOverflow(name) {
  await check(name, 'document.documentElement.scrollWidth <= innerWidth');
}

async function main() {
  fs.mkdirSync(profile, { recursive: true });
  const activeFile = path.join(profile, 'DevToolsActivePort');
  if (fs.existsSync(activeFile)) fs.unlinkSync(activeFile);
  browser = spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'
  ], { windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] });
  browser.stderr.on('data', data => { browserStderr += data.toString(); });
  browser.on('error', error => errors.push({ launch: error.message }));
  for (let i = 0; i < 150 && !fs.existsSync(activeFile); ++i) await sleep(100);
  assert(fs.existsSync(activeFile), 'isolated Chrome debugging endpoint available');
  const port = fs.readFileSync(activeFile, 'utf8').split(/\r?\n/)[0];
  const targets = await (await fetch('http://127.0.0.1:' + port + '/json')).json();
  const target = targets.find(item => item.type === 'page');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const request = pending.get(message.id);
      if (!request) return;
      pending.delete(message.id);
      message.error ? request.reject(new Error(JSON.stringify(message.error))) : request.resolve(message.result);
    } else if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
    else if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') errors.push(message.params);
    else if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') errors.push(message.params.entry);
  };
  await cdp('Runtime.enable'); await cdp('Page.enable'); await cdp('Log.enable');
  await metric(1280, 1050);
  await cdp('Page.navigate', { url: pathToFileURL(path.join(root, 'previews/asteroids.html')).href });
  await until('!!window.asteroidsLab');
  await evaluate('document.fonts.ready.then(()=>true)');
  await check('Preview starts ready with three ships and no autoplay', 'asteroidsLab.game.state === "ready" && asteroidsLab.game.lives === 3 && !asteroidsLab.demo');
  const readyTime = await evaluate('asteroidsLab.game.time');
  await sleep(200);
  await check('Ready screen remains still', `asteroidsLab.game.time === ${readyTime}`);
  await check('Preview clearly describes simulated tilt and shoot-open gates', 'document.body.innerText.includes("doesn’t connect to its IMU") && document.body.innerText.includes("Diamond gates open when shot")');
  await noOverflow('Desktop layout has no horizontal overflow');
  await shot('asteroids-desktop-ready');
  await metric(390, 844, true);
  await noOverflow('Ready mobile layout has no horizontal overflow');
  await shot('asteroids-mobile-ready');
  console.log('READY screenshots: asteroids-desktop-ready.png and asteroids-mobile-ready.png');
  await metric(1280, 1050);

  await click('practice');
  await check('Practice shield enables invulnerability', 'document.getElementById("practice").checked && asteroidsLab.game.invulnerable');
  await click('launch');
  await check('Launch enters play and enables pause', 'asteroidsLab.game.state === "playing" && !document.getElementById("pause").disabled');
  await check('Manual fire is the default, matching the pendant', '!asteroidsLab.game.autoFire && !document.getElementById("autofire").checked');
  await evaluate('document.getElementById("game-screen").focus()');
  await key('ArrowRight');
  await sleep(350);
  await check('Real arrow input steers a centered ship through the world', 'asteroidsLab.game.tilt.x > .99 && asteroidsLab.game.camera.x > 5 && asteroidsLab.game.ship.x === 0 && asteroidsLab.game.ship.y === 0');
  await check('Full keyboard tilt respects the slower 48px/s cap and its speed meter', 'SimCircleAsteroids.MAX_SPEED === 48 && asteroidsLab.game.speed <= 48 && parseFloat(document.getElementById("speed-fill").style.width) <= 100');
  await key('ArrowRight', false);
  await check('Key release returns tilt to level', 'asteroidsLab.game.tilt.strength === 0');
  await sleep(750);
  await check('Released input eases flight to a stop', 'asteroidsLab.game.speed < .1');
  await key('KeyW'); await key('KeyA');
  await check('WASD diagonal input combines and normalizes directions', 'asteroidsLab.game.tilt.x < -.7 && asteroidsLab.game.tilt.y < -.7 && Math.hypot(asteroidsLab.game.tilt.x,asteroidsLab.game.tilt.y) <= 1.00001');
  await key('KeyW', false); await key('KeyA', false);

  const beforeSpace = await evaluate('asteroidsLab.game.stats.shots');
  await key('Space'); await sleep(250);
  await check('Holding Space fires manually at rest', `asteroidsLab.game.stats.shots > ${beforeSpace} && document.getElementById('fire').classList.contains('firing')`);
  await key('Space', false);
  const releasedShots = await evaluate('asteroidsLab.game.stats.shots');
  await sleep(250);
  await check('Space release stops manual fire', `asteroidsLab.game.stats.shots === ${releasedShots} && !document.getElementById('fire').classList.contains('firing')`);
  await click('autofire');
  await key('ArrowUp'); await sleep(250);
  await check('Auto-fire shoots while tilting', `asteroidsLab.game.autoFire && asteroidsLab.game.stats.shots > ${releasedShots}`);
  await key('ArrowUp', false);

  let r = await rect('game-screen');
  const centerX = r.x + r.width * .5, centerY = r.y + r.height * .5;
  const tiltRadius = Math.min(r.width, r.height) * .38;
  await pointer('mousePressed', centerX + tiltRadius * .30, centerY);
  await check('Pointer movement inside the wider center zone stays neutral', 'asteroidsLab.game.tilt.strength === 0');
  await pointer('mouseMoved', centerX + tiltRadius * .36, centerY);
  await check('A deliberate pointer lean engages flight', 'asteroidsLab.game.tilt.strength > 0');
  await pointer('mouseMoved', centerX + tiltRadius * .30, centerY);
  await check('Returning slightly toward center retains the engaged flight', 'asteroidsLab.game.tilt.strength > 0');
  await pointer('mouseMoved', centerX + tiltRadius * .26, centerY);
  await check('Returning inside the release boundary stops thrust', 'asteroidsLab.game.tilt.strength === 0');
  await pointer('mouseMoved', centerX + tiltRadius * .30, centerY);
  await check('Pointer jitter within the boundary band cannot restart flight', 'asteroidsLab.game.tilt.strength === 0');
  await pointer('mouseReleased', centerX + tiltRadius * .30, centerY);
  await pointer('mousePressed', r.x + r.width * .75, r.y + r.height * .5);
  await check('Real canvas pointer input applies tilt', 'asteroidsLab.game.tilt.x > .6');
  await pointer('mouseMoved', r.x + r.width * .22, r.y + r.height * .3);
  await check('Dragging changes heading input while ship stays centered', 'asteroidsLab.game.tilt.x < -.6 && asteroidsLab.game.tilt.y < -.4 && asteroidsLab.game.ship.x===0 && asteroidsLab.game.ship.y===0');
  await pointer('mouseReleased', r.x + r.width * .22, r.y + r.height * .3);
  await check('Pointer release returns to level', 'asteroidsLab.game.tilt.strength === 0');
  r = await rect('tilt-pad');
  await evaluate('document.getElementById("tilt-pad").addEventListener("pointerdown",e=>{window.qaPointerId=e.pointerId},{once:true})');
  await pointer('mousePressed', r.x + r.width * .8, r.y + r.height * .5);
  await check('Tilt pad controls the same flight', 'asteroidsLab.game.tilt.x > .8');
  await evaluate('document.getElementById("tilt-pad").dispatchEvent(new PointerEvent("pointercancel",{pointerId:qaPointerId,bubbles:true}))');
  await check('Pointer cancellation clears tilt', 'asteroidsLab.game.tilt.strength===0');
  await pointer('mouseReleased', r.x + r.width * .8, r.y + r.height * .5);

  await click('autofire');
  const beforeFire = await evaluate('asteroidsLab.game.stats.shots');
  r = await rect('fire');
  await pointer('mousePressed', r.x + r.width / 2, r.y + r.height / 2);
  await sleep(220);
  await check('Fire button shoots while held', `asteroidsLab.game.stats.shots > ${beforeFire}`);
  await pointer('mouseReleased', r.x + r.width / 2, r.y + r.height / 2);
  await check('Fire button release clears held state', '!document.getElementById("fire").classList.contains("firing")');

  await click('pause');
  const pausedTime = await evaluate('asteroidsLab.game.time');
  await sleep(200);
  await check('Pause freezes the simulation and shows its overlay', `asteroidsLab.paused && asteroidsLab.game.time===${pausedTime} && !document.getElementById('screen-message').hidden && document.getElementById('screen-message').textContent.includes('PAUSED')`);
  await click('pause'); await sleep(120);
  await check('Resume continues the same flight', `!asteroidsLab.paused && asteroidsLab.game.time>${pausedTime}`);
  await evaluate('document.getElementById("game-screen").focus()');
  await key('KeyP'); await key('KeyP', false);
  await check('P keyboard shortcut pauses', 'asteroidsLab.paused');
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39, autoRepeat: true });
  await check('A held arrow repeating does not unexpectedly resume a paused game', 'asteroidsLab.paused && asteroidsLab.game.tilt.strength===0');
  await key('ArrowRight', false);
  await key('KeyP'); await key('KeyP', false);
  await check('P keyboard shortcut resumes', '!asteroidsLab.paused');
  await key('ArrowRight'); await key('Space');
  await evaluate('window.dispatchEvent(new Event("blur"))');
  await check('Window blur pauses and clears steering and firing', 'asteroidsLab.paused && asteroidsLab.game.tilt.strength===0 && !document.getElementById("fire").classList.contains("firing")');
  await key('ArrowRight', false); await key('Space', false);
  await click('launch');
  await check('Resume-flight button resumes after blur', '!asteroidsLab.paused && asteroidsLab.game.state==="playing"');

  await click('demo'); await sleep(300);
  await check('Demo starts an automatic shielded flight', 'asteroidsLab.demo && asteroidsLab.game.invulnerable && asteroidsLab.game.distance>1 && document.getElementById("demo").getAttribute("aria-pressed")==="true"');
  await evaluate('window.demoDistance=asteroidsLab.game.distance');
  await click('launch');
  await check('Main Take-controls button preserves the ongoing demo flight', '!asteroidsLab.demo && asteroidsLab.game.distance>=demoDistance');
  await click('demo'); await sleep(200);
  await evaluate('window.demoDistance=asteroidsLab.game.distance;document.getElementById("game-screen").focus()');
  await key('ArrowLeft');
  await check('Keyboard input takes over demo without resetting its world', '!asteroidsLab.demo && asteroidsLab.game.distance>=demoDistance && asteroidsLab.game.tilt.x<-.99');
  await key('ArrowLeft', false);
  await click('demo'); await sleep(200);
  await evaluate('window.demoDistance=asteroidsLab.game.distance');
  r = await rect('game-screen');
  await pointer('mousePressed', r.x + r.width * .7, r.y + r.height * .5);
  await check('Pointer input takes over demo without resetting its world', '!asteroidsLab.demo && asteroidsLab.game.distance>=demoDistance');
  await pointer('mouseReleased', r.x + r.width * .7, r.y + r.height * .5);
  await click('practice');
  await check('Practice shield can be disabled during flight', '!asteroidsLab.game.invulnerable && !document.getElementById("practice").checked');
  await click('restart');
  await check('New-flight button resets score, distance and lives', 'asteroidsLab.game.score===0 && asteroidsLab.game.distance===0 && asteroidsLab.game.lives===3 && asteroidsLab.game.state==="playing"');

  await evaluate('(()=>{const g=asteroidsLab.game;g.lives=1;g.invulnerable=false;g.ship.invulnerable=0;g.autoFire=false;g.asteroids=[Object.assign({},g.asteroids[0],{x:g.camera.x,y:g.camera.y,vx:0,vy:0})];asteroidsLab.step(1/120)})()');
  await check('Last collision produces game-over UI', 'asteroidsLab.game.state==="gameover" && document.getElementById("launch-label").textContent==="Fly again" && !document.getElementById("screen-message").hidden && document.getElementById("pause").disabled');
  await shot('asteroids-gameover');
  await evaluate('window.finalScore=asteroidsLab.game.score;document.getElementById("game-screen").focus()');
  await key('ArrowRight', true, true);
  await check('A held arrow repeating after game over preserves the finished run', 'asteroidsLab.game.state==="gameover" && asteroidsLab.game.score===finalScore && asteroidsLab.game.lives===0');
  await key('ArrowRight', false);
  await key('Space', true, true);
  await check('A held Space repeating after game over preserves the finished run', 'asteroidsLab.game.state==="gameover" && asteroidsLab.game.score===finalScore && asteroidsLab.game.lives===0');
  await key('Space', false);
  await evaluate('document.getElementById("fire").focus()');
  await key('Enter', true, true);
  await check('Fire-button Enter repeat after game over preserves the finished run', 'asteroidsLab.game.state==="gameover" && asteroidsLab.game.score===finalScore && asteroidsLab.game.lives===0');
  await key('Enter', false);
  await evaluate('document.getElementById("game-screen").focus()');
  await key('Space');
  await check('A fresh key press can deliberately start a new flight after game over', 'asteroidsLab.game.state==="playing" && asteroidsLab.game.lives===3 && asteroidsLab.game.score===0');
  await key('Space', false);
  await evaluate('(()=>{const g=asteroidsLab.game;g.lives=1;g.invulnerable=false;g.ship.invulnerable=0;g.autoFire=false;g.asteroids=[Object.assign({},g.asteroids[0],{x:g.camera.x,y:g.camera.y,vx:0,vy:0})];asteroidsLab.step(1/120)})()');
  await click('launch');
  await check('Fly-again control starts a fresh playable game', 'asteroidsLab.game.state==="playing" && asteroidsLab.game.lives===3 && asteroidsLab.game.score===0');

  await click('practice');
  if (!await evaluate('document.getElementById("autofire").checked')) await click('autofire');
  await evaluate('asteroidsLab.setPaused(true);asteroidsLab.game.setTilt(.78,-.45);asteroidsLab.step(3.2);asteroidsLab.setPaused(false);asteroidsLab.draw()');
  await shot('asteroids-desktop-1280x1050', { x: 0, y: 0, width: 1280, height: 1050 });
  await evaluate('asteroidsLab.setPaused(true)');
  await click('actual-size'); await sleep(260);
  await check('Actual-size view uses 240px backing and CSS dimensions', '(()=>{const c=document.getElementById("game-screen"),r=c.getBoundingClientRect();return c.width===240&&c.height===240&&r.width===240&&r.height===240&&document.getElementById("actual-size").getAttribute("aria-pressed")==="true"})()');
  await canvasShot('asteroids-240');
  await shot('asteroids-desktop-actual-size');
  await click('actual-size'); await sleep(260);
  await check('Enlarging restores the 720px drawing buffer', 'document.getElementById("game-screen").width===720');
  await metric(390, 844, true);
  await evaluate('scrollTo(0,0)');
  await noOverflow('Mobile 390px layout has no horizontal overflow');
  await shot('asteroids-mobile-390x844', { x: 0, y: 0, width: 390, height: 844 });
  const mobileMetrics = await cdp('Page.getLayoutMetrics');
  await shot('asteroids-mobile-full', { x: 0, y: 0, width: 390, height: mobileMetrics.cssContentSize.height });
  await click('actual-size'); await sleep(260);
  await noOverflow('Actual-size view also fits the mobile layout');
  await cdp('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 1 });
  r = await rect('game-screen');
  await cdp('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: r.x+r.width*.75, y: r.y+r.height*.5 }] });
  await check('Mobile touch starts steering through the same tilt controls', '!asteroidsLab.paused && asteroidsLab.game.tilt.x>.6');
  await cdp('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await check('Mobile touch release returns to level', 'asteroidsLab.game.tilt.strength===0');
  await metric(1280, 1150);
  if (await evaluate('document.getElementById("actual-size").getAttribute("aria-pressed")==="true"')) await click('actual-size');
  if (await evaluate('document.getElementById("autofire").checked')) await click('autofire');
  await evaluate('document.getElementById("sector").value="0";document.getElementById("sector").dispatchEvent(new Event("change"))');
  await check('Derelict selector places the ship at a playable entrance', 'asteroidsLab.game.structures.length===1 && asteroidsLab.game.structures[0].kind===0 && asteroidsLab.game.camera.x===0 && asteroidsLab.game.camera.y===0 && !asteroidsLab.paused');
  await evaluate('asteroidsLab.game.asteroids=[];document.getElementById("game-screen").focus()');
  await key('Space'); await sleep(260); await key('Space', false);
  await check('Actual Space fire opens a selected outpost gate', '(asteroidsLab.game.structures[0].broken&1)!==0');
  await evaluate('asteroidsLab.setPaused(true)');
  await check('The circular screen renders no persistent text HUD', '(()=>{const c=document.getElementById("game-screen").getContext("2d");const saved=c.fillText;let count=0;c.fillText=()=>count++;try{asteroidsLab.draw();}finally{c.fillText=saved;}return count===0;})()');
  await evaluate('asteroidsLab.showStructure(0);asteroidsLab.game.asteroids=asteroidsLab.game.asteroids.slice(0,2);asteroidsLab.game.asteroids.forEach((rock,i)=>{rock.x=40+i*10;rock.y=30;});window.rocksBeforeBoost=asteroidsLab.game.asteroids.map(r=>r.id);window.gateBeforeBoost=asteroidsLab.game.structures[0].broken');
  await click('boost');
  await check('Boost button starts a timed burst and preserves rocks and the derelict gate', 'asteroidsLab.game.boostSeconds>1.8 && rocksBeforeBoost.every(id=>asteroidsLab.game.asteroids.some(r=>r.id===id)) && asteroidsLab.game.structures[0].broken===gateBeforeBoost');
  await evaluate('asteroidsLab.setPaused(true);window.pausedBoostSeconds=asteroidsLab.game.boostSeconds');
  await sleep(120);
  await check('Pause preserves remaining boost duration', 'asteroidsLab.game.boostSeconds===pausedBoostSeconds');
  await evaluate('document.getElementById("game-screen").focus()');
  await key('KeyB'); await key('KeyB', false);
  await check('Boost keyboard shortcut refreshes its timer and leaves the hull intact', 'asteroidsLab.game.boostSeconds>1.8 && asteroidsLab.game.boostSeconds<=2 && asteroidsLab.game.structures.length===1 && asteroidsLab.game.structures[0].broken===0');
  for (const [kind, name] of [[0,'outpost'],[1,'labyrinth'],[2,'barrier'],[3,'satellite']]) {
    await evaluate(`asteroidsLab.showStructure(${kind});asteroidsLab.setPaused(true);asteroidsLab.game.asteroids=[];asteroidsLab.game.ship.invulnerable=0;asteroidsLab.game.invulnerable=false;${kind === 1 ? 'asteroidsLab.game.camera.y=asteroidsLab.game.structures[0].y;' : ''}asteroidsLab.draw()`);
    await check(name + ' preset uses native geometry', `asteroidsLab.game.structures[0].kind===${kind} && asteroidsLab.game.structureSegments(asteroidsLab.game.structures[0]).length===SimCircleStructures.presets[${kind}].segments.length`);
    await canvasShot('derelict-' + name + '-720');
    await click('actual-size'); await sleep(220);
    await canvasShot('derelict-' + name + '-240');
    await click('actual-size'); await sleep(220);
  }
  await evaluate('asteroidsLab.showStructure(1);asteroidsLab.game.camera.y=asteroidsLab.game.structures[0].y;asteroidsLab.game.ship.invulnerable=0;asteroidsLab.game.asteroids=[];asteroidsLab.game.invulnerable=true;asteroidsLab.draw()');
  await shot('derelict-desktop-preview', { x: 0, y: 0, width: 1280, height: 1150 });
  await check('Four design gallery cards share the native 240px resolution', 'document.querySelectorAll(".derelict-card canvas").length===4 && Array.from(document.querySelectorAll(".derelict-card canvas")).every(c=>c.width===240&&c.height===240)');
  const galleryBounds = await evaluate('(()=>{const r=document.querySelector(".derelict-gallery").getBoundingClientRect();return{x:r.x+scrollX-12,y:r.y+scrollY-8,width:r.width+24,height:r.height+16};})()');
  await shot('derelict-industrial-gallery', galleryBounds);
  for (const [kind, name] of [[0,'outpost'],[1,'labyrinth'],[2,'barrier'],[3,'satellite']]) {
    const data = await evaluate(`document.querySelector('[data-structure-kind="${kind}"] canvas').toDataURL('image/png')`);
    const filename = 'derelict-design-' + name + '-240.png';
    fs.writeFileSync(path.join(out, filename), Buffer.from(data.split(',')[1], 'base64')); screenshots.push(filename);
  }
  await evaluate(`document.querySelector('[data-structure-kind="3"]').click()`);
  await check('Selecting a gallery design starts its playable scene', 'asteroidsLab.game.state==="playing" && asteroidsLab.game.structures[0].kind===3 && document.getElementById("sector").value==="3"');
  await evaluate('asteroidsLab.showStructure(1);asteroidsLab.setPaused(true);asteroidsLab.game.asteroids=[];asteroidsLab.game.ship.invulnerable=0;asteroidsLab.game.invulnerable=false;asteroidsLab.game.camera.x=-70;asteroidsLab.game.camera.y=asteroidsLab.game.structures[0].y-72;asteroidsLab.draw()');
  await click('actual-size'); await sleep(220); await canvasShot('derelict-station-dish-closeup-240');
  await evaluate('asteroidsLab.showStructure(0);asteroidsLab.setPaused(true);asteroidsLab.game.asteroids=[];asteroidsLab.game.ship.invulnerable=0;asteroidsLab.game.invulnerable=false;asteroidsLab.game.structures[0].quarter=1;asteroidsLab.game.camera.x=0;asteroidsLab.game.camera.y=asteroidsLab.game.structures[0].y;asteroidsLab.draw()');
  await canvasShot('derelict-outpost-rotated-240');
  await click('actual-size'); await sleep(220);
  await metric(390, 1000, true); await noOverflow('Derelict selector fits mobile layout');
  await shot('derelict-mobile-preview', { x: 0, y: 0, width: 390, height: 1000 });
  await metric(320, 740, true);
  await noOverflow('Narrow 320px layout has no horizontal overflow');
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await cdp('Page.reload');
  await until('!!window.asteroidsLab && asteroidsLab.reducedMotion');
  await check('Reduced-motion preference opens to a still ready screen', 'asteroidsLab.game.state==="ready" && asteroidsLab.game.time===0 && !asteroidsLab.demo');
  assert.equal(errors.length, 0, 'No browser exceptions or console errors');
  console.log(`DONE ${checks.length} browser checks, ${screenshots.length} screenshots, zero errors.`);
}

main().catch(async error => {
  console.error(error.stack); process.exitCode = 1;
  if (ws?.readyState === WebSocket.OPEN) { try { await shot('asteroids-browser-failure'); } catch {} }
}).finally(async () => {
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(path.join(out, 'browser-tests-report.json'), JSON.stringify({ checks, screenshots, errors }, null, 2));
  fs.writeFileSync(path.join(out, 'chrome-browser-test-stderr.log'), browserStderr);
  if (ws?.readyState === WebSocket.OPEN) { try { await cdp('Browser.close'); } catch {} ws.close(); }
  if (browser && browser.exitCode === null) browser.kill();
});
