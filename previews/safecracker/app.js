(function(){
  'use strict';
  const $=id=>document.getElementById(id), {Game,entryForRoll,ROUND_SECONDS}=SafecrackerEngine;
  const game=new Game({seed:24051}),ctx=$('screen').getContext('2d'),pressed=new Set();
  const buttons={primary:false,secondary:false},pointerResets=[];
  let paused=false,demo=false,last=0,seed=24051,rolls=0,keyboard=false,bearing=-Math.PI/2,input={x:0,y:0};
  let nextPlayer=null,nextScene=null,handoffCount=0;
  const isActive=()=>!!nextPlayer||!['ready','complete'].includes(game.state);
  function clearInput(){pressed.clear();keyboard=false;input={x:0,y:0};buttons.primary=buttons.secondary=false;for(const reset of pointerResets)reset();}
  function start(watch=false){nextPlayer=nextScene=null;clearInput();demo=watch;paused=false;game.start(++seed);sync();draw();}
  function setPaused(value){paused=!!value&&isActive();clearInput();sync();}
  function leave(){
    demo=false;clearInput();paused=false;
    if(nextPlayer){nextPlayer=nextScene=null;game.reset();}
    else if(['approach','cracking'].includes(game.state))game.escape();
    else game.reset();
    sync();draw();
  }
  function randomFraction(){const value=new Uint32Array(1);crypto.getRandomValues(value);return value[0]/4294967296;}
  function randomizeNext(roll=randomFraction()){
    if(!Number.isFinite(roll)||roll<0||roll>=1)return null;
    const choices=SurpriseCatalog.filter(item=>item.id!=='safe'&&item.id!==nextScene?.id&&SurpriseScenes[item.id]);
    if(!choices.length)return null;
    nextScene=choices[Math.floor(roll*choices.length)];
    nextPlayer=new SurpriseEngine.Player(nextScene.id,{seed:++seed});
    demo=false;paused=false;clearInput();sync();draw();return nextScene.id;
  }
  function draw(){if(nextPlayer)nextPlayer.draw(ctx);else SafecrackerRenderer.draw(ctx,game);}
  function sync(){
    const labels={ready:'Awaiting a signal',approach:'Signal acquired',cracking:'Vault interface active',opened:'Vault open',escaped:'Leaving the encounter',complete:'Encounter complete'};
    $('scene-title').textContent=nextScene?nextScene.title:'Safecracker';
    $('intro-copy').textContent=nextScene?nextScene.description:'A derelict vault. Three tumblers. One short chance.';
    $('mode-heading').textContent=nextScene?'A new surprise.':'Quiet hands. Clean getaway.';
    $('instructions').textContent=nextScene?nextScene.controls:'Tilt the needle toward the bright notch. Hold it there to set a tumbler. Crack all three before the signal disappears.';
    $('safe-telemetry').hidden=!!nextPlayer;
    $('safe-chance').hidden=!!nextPlayer;
    $('next-controls').hidden=!nextPlayer;
    $('safe-aim').hidden=!!nextPlayer;
    $('next-aim').hidden=!nextPlayer;
    $('status').textContent=paused?'Paused':nextScene?nextScene.title:demo&&isActive()?'Demo - watch a solve':labels[game.state];
    $('cue').textContent=paused?'Paused. Resume whenever you are ready.':nextPlayer?nextPlayer.cue()||nextScene.controls:game.state==='cracking'?demo?'Drag to take over at any point.':game.aligned?'Hold steady...':'Aim at the bright notch.':game.state==='opened'?'Vault open. A new surprise follows the reveal.':game.state==='complete'?'Encounter ended. Play again whenever you like.':game.state==='approach'?'A vault emerges from the field.':game.state==='escaped'?(game.elapsed+1e-9>=ROUND_SECONDS?'Time is up. A new surprise is next.':'The signal fades back into space.'):'Play directly, or watch the solve.';
    $('locks').textContent=game.stage+' / 3';$('timer').textContent=Math.max(0,ROUND_SECONDS-game.elapsed).toFixed(1)+'s';
    $('alignment').textContent=game.state==='cracking'?(game.aligned?Math.round(game.hold/.7*100)+'%':'SEEK'):game.state==='opened'?'OPEN':'--';
    $('play').textContent=nextPlayer?'Play Safecracker':isActive()?'New attempt':game.state==='complete'?'Discover again':'Play Safecracker';
    $('pause').disabled=!isActive();$('pause').textContent=paused?'Resume':'Pause';$('pause').setAttribute('aria-label',paused?'Resume encounter':'Pause encounter');
    $('demo').textContent=demo&&isActive()?'Take the controls':'Watch a solve';$('demo').setAttribute('aria-pressed',String(demo&&isActive()));
    $('escape').disabled=!isActive();$('randomize').textContent=nextPlayer?'Randomize - new surprise':isActive()?'Randomize - leave encounter':'Try one Randomize - 1%';
    $('knob').style.transform=`translate(${input.x*43}px,${input.y*43}px)`;
    for(const which of ['primary','secondary'])$('next-'+which).setAttribute('aria-pressed',String(buttons[which]));
    $('screen').setAttribute('aria-label',nextScene?nextScene.title+'. '+nextScene.controls+' Arrow keys tilt, Space is A, Shift is B.':'Safecracker. Drag to tilt toward each bright notch. Left/right rotate; up/down fine-adjust. Release keys to hold, Space to level.');
    $('pad').setAttribute('aria-label',nextScene?'Tilt pad. Drag to move. Arrow keys also tilt.':'Tilt pad. Drag to aim the pointer.');
  }
  function step(dt){
    if(nextPlayer){
      if(keyboard){input.x=(pressed.has('ArrowRight')||pressed.has('d')?1:0)-(pressed.has('ArrowLeft')||pressed.has('a')?1:0);input.y=(pressed.has('ArrowDown')||pressed.has('s')?1:0)-(pressed.has('ArrowUp')||pressed.has('w')?1:0);}
      let remaining=Math.min(dt,.1);
      while(remaining>1e-9){const tick=Math.min(remaining,1/30);nextPlayer.step(tick,{...input,...buttons});remaining-=tick;}
      // Continue this selected scene; only a deliberate Randomize draws another.
      if(nextPlayer.state.t>=nextScene.duration){nextPlayer=new SurpriseEngine.Player(nextScene.id,{seed:++seed});clearInput();}
      return;
    }
    if(demo&&game.state==='cracking'){const a=game.targets[game.stage];input={x:Math.cos(a)*.7,y:Math.sin(a)*.7};}
    else if(keyboard){const turn=(pressed.has('ArrowRight')||pressed.has('d')?1:0)-(pressed.has('ArrowLeft')||pressed.has('a')?1:0),fine=(pressed.has('ArrowDown')||pressed.has('s')?1:0)-(pressed.has('ArrowUp')||pressed.has('w')?1:0);bearing+=(turn*1.5+fine*.4)*dt;input={x:Math.cos(bearing)*.7,y:Math.sin(bearing)*.7};}
    game.update(dt,input);
    if(game.state==='complete'){
      demo=false;clearInput();
      if(game.stage===3||game.elapsed+1e-9>=ROUND_SECONDS){const wasPaused=paused;if(randomizeNext()!==null)handoffCount++;paused=wasPaused;}
    }
  }
  function frame(now){const dt=last?Math.min((now-last)/1000,.05):0;last=now;if(!paused&&!document.hidden&&isActive())step(dt);draw();sync();requestAnimationFrame(frame);}
  $('play').addEventListener('click',()=>start());
  $('demo').addEventListener('click',()=>{if(demo&&isActive()){demo=false;clearInput();}else start(true);sync();});
  $('pause').addEventListener('click',()=>setPaused(!paused));
  $('level').addEventListener('click',()=>{demo=false;clearInput();sync();});
  $('escape').addEventListener('click',leave);
  $('actual').addEventListener('click',()=>{$('device').classList.toggle('actual');$('actual').setAttribute('aria-pressed',String($('device').classList.contains('actual')));});
  function randomize(roll){
    if(nextPlayer)return randomizeNext(roll);
    if(isActive()){leave();$('roll-result').textContent='Left the encounter. No new draw on exit.';return false;}
    const hit=entryForRoll(roll);++rolls;
    if(hit)start();else{game.reset();demo=false;paused=false;clearInput();}
    $('roll-result').textContent=`Draw ${rolls}: ${hit?'rare signal found.':'ordinary fluid result. Each next press is still 1%.'}`;sync();draw();return hit;
  }
  $('randomize').addEventListener('click',()=>randomize(isActive()&&!nextPlayer?undefined:randomFraction()));
  $('next-randomize').addEventListener('click',()=>randomizeNext());
  function buttonDown(which){if(!nextPlayer||paused||buttons[which])return;buttons[which]=true;nextPlayer.action(which);sync();draw();}
  function buttonUp(which){buttons[which]=false;sync();}
  for(const which of ['primary','secondary']){
    const button=$('next-'+which);
    button.addEventListener('pointerdown',event=>{event.preventDefault();button.setPointerCapture(event.pointerId);buttonDown(which);});
    for(const type of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(type,()=>buttonUp(which));
    button.addEventListener('click',event=>{if(event.detail===0){buttonDown(which);buttonUp(which);}});
  }
  for(const id of ['screen','pad']){
    const surface=$(id);let pointer=null;
    pointerResets.push(()=>{const previous=pointer;pointer=null;if(previous!==null&&surface.hasPointerCapture(previous))surface.releasePointerCapture(previous);});
    function aim(event){const r=surface.getBoundingClientRect(),scale=Math.min(r.width,r.height)*.43;let x=(event.clientX-r.left-r.width/2)/scale,y=(event.clientY-r.top-r.height/2)/scale;const length=Math.hypot(x,y);if(length>1){x/=length;y/=length;}input={x,y};sync();}
    surface.addEventListener('pointerdown',event=>{event.preventDefault();if(!isActive())start();demo=false;paused=false;clearInput();pointer=event.pointerId;surface.setPointerCapture(pointer);surface.focus();aim(event);});
    surface.addEventListener('pointermove',event=>{if(event.pointerId===pointer)aim(event);});
    for(const type of ['pointerup','pointercancel','lostpointercapture'])surface.addEventListener(type,event=>{if(event.pointerId!==pointer)return;pointer=null;clearInput();sync();});
  }
  window.addEventListener('keydown',event=>{
    if(event.target.closest('input,textarea,select')||event.ctrlKey||event.metaKey||event.altKey)return;
    const key=event.key.length===1?event.key.toLowerCase():event.key;
    if(event.target.closest('button,a,summary')&&(key===' '||key==='Enter'))return;
    if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','w','a','s','d'].includes(key)){
      event.preventDefault();if(event.repeat&&!pressed.has(key))return;if(!isActive())start();demo=false;paused=false;if(!keyboard&&!nextPlayer)bearing=game.pointer;keyboard=true;pressed.add(key);
    }else if(key==='p'&&!event.repeat){event.preventDefault();if(isActive())setPaused(!paused);}
    else if(key==='Escape'){event.preventDefault();leave();}
    else if(nextPlayer&&(key===' '||key==='Shift')){event.preventDefault();if(!event.repeat)buttonDown(key===' '?'primary':'secondary');}
    else if(key===' '){event.preventDefault();demo=false;clearInput();}
  });
  window.addEventListener('keyup',event=>{
    pressed.delete(event.key.length===1?event.key.toLowerCase():event.key);
    if(nextPlayer){if(event.key===' ')buttonUp('primary');if(event.key==='Shift')buttonUp('secondary');if(keyboard&&!pressed.size)input={x:0,y:0};}
  });
  window.addEventListener('blur',()=>{clearInput();if(isActive())paused=true;sync();});
  document.addEventListener('visibilitychange',()=>{last=0;if(document.hidden){clearInput();if(isActive())paused=true;}sync();});
  const ideas=[
    ['dock','Silent Dock','Match a rotating station entrance, approach slowly, then level out to dock.','12–15 seconds · Clamps close. Windows light up.'],
    ['gravity','Gravity Assist','Skim a dark planet and trim your curved path toward a narrow exit gate.','10–12 seconds · A clean slingshot into warp.'],
    ['salvage','Salvage Run','Tow a wireframe capsule into a recovery zone. Gentle turns keep the tether intact.','15–20 seconds · The payload clicks into place.'],
    ['shutter','Shutter Run','Slip through four moving apertures. Tilt to line up; level out to wait for the gap.','8–10 seconds · One last gate, then open space.'],
    ['signal','Lost Signal','Sweep a scanner across the field. Faster pulses mean you are close; hold to acquire.','8–12 seconds · Static resolves into a tiny ship.'],
    ['echo','Echo Intercept','A ghost ship repeats your movement from three seconds ago. Turn back and intercept it.','12–15 seconds · CONTACT: SELF.']
  ];
  for(const [id,title,description,payoff]of ideas){const article=document.createElement('article');article.className='idea';article.innerHTML=`<canvas width="160" height="130" aria-hidden="true"></canvas><h3>${title}</h3><p>${description}</p><p class="payoff">${payoff}</p>`;$('idea-grid').append(article);const c=article.querySelector('canvas').getContext('2d');c.scale(2,2);c.strokeStyle='#a4c5b4';c.lineWidth=.8;const line=(x,y,a,b)=>{c.beginPath();c.moveTo(x,y);c.lineTo(a,b);c.stroke();},circle=(x,y,r)=>{c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.stroke();},ship=(x,y)=>{c.beginPath();c.moveTo(x,y-7);c.lineTo(x-5,y+5);c.lineTo(x,y+2);c.lineTo(x+5,y+5);c.closePath();c.stroke();};
    if(id==='dock'){c.strokeRect(14,5,50,28);c.clearRect(30,25,18,12);line(29,25,29,36);line(49,25,49,36);ship(39,53);}
    if(id==='gravity'){circle(34,32,16);c.beginPath();c.ellipse(34,32,29,20,-.6,.2,4.8);c.stroke();ship(67,10);}
    if(id==='salvage'){ship(50,12);line(46,20,34,38);c.strokeRect(22,39,16,14);line(7,60,23,60);line(57,60,73,60);}
    if(id==='shutter'){for(let i=0;i<3;i++){const x=[33,17,43][i],y=8+i*17;line(4,y,x,y);line(x+21,y,76,y);}ship(52,57);}
    if(id==='signal'){circle(37,33,24);circle(37,33,12);line(37,33,56,16);c.setLineDash([2,4]);line(6,33,68,33);c.setLineDash([]);ship(48,21);}
    if(id==='echo'){ship(17,44);c.globalAlpha=.4;ship(57,19);c.setLineDash([2,3]);c.beginPath();c.moveTo(17,44);c.bezierCurveTo(14,0,72,4,57,19);c.stroke();c.globalAlpha=1;}
  }
  window.SafecrackerLab={game,start,draw,sync,randomize,randomizeNext,setPaused,get nextPlayer(){return nextPlayer;},get nextScene(){return nextScene;},get handoffCount(){return handoffCount;},get paused(){return paused;},get demo(){return demo;},get input(){return {...input,...buttons};},setTilt(x,y){demo=false;keyboard=false;input={x,y};},step(seconds){for(let t=0;t<seconds;t+=1/120)step(Math.min(1/120,seconds-t));draw();sync();}};
  sync();draw();requestAnimationFrame(frame);
})();
