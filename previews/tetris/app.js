(function(){
  'use strict';
  const $=id=>document.getElementById(id),{Game,entryForRoll,COLS,ROWS}=TetrisEngine;
  const game=new Game({seed:7240}),ctx=$('screen').getContext('2d'),keys=new Set();
  let input={x:0,y:0,softDrop:false},paused=false,demo=false,last=0,seed=7240,rolls=0,keyboard=false;
  let plan=null,planPiece=-1,autoTimer=0;
  const active=()=>['playing','clearing','gameover'].includes(game.state);
  function clearInput(){keys.clear();input={x:0,y:0,softDrop:false};keyboard=false;}
  function start(watch=false){clearInput();demo=!!watch;paused=false;plan=null;planPiece=-1;autoTimer=0;game.start(++seed);sync();draw();}
  function takeControl(){if(!active())start();demo=false;plan=null;}
  function setPaused(value){paused=!!value&&active();clearInput();sync();draw();}
  function leave(){demo=false;paused=false;clearInput();game.leave();sync();draw();}
  function draw(){TetrisRenderer.draw(ctx,game,{paused:paused&&active(),demo});}
  function sync(){
    const labels={ready:'Ready',playing:'Playing',clearing:'Row cleared',gameover:'Stack full',complete:'Finished'};
    $('status').textContent=paused?'Paused':demo&&active()?'Autopilot · watch the stack':labels[game.state];
    $('cue').textContent=paused?'Paused. Resume whenever you are ready.':demo?'Autopilot is playing. Take over any time.':game.state==='ready'?'Tilt. Rotate. Clear.':game.state==='complete'?'The pendant returns to a new fluid scene.':game.state==='gameover'?'The bay is full. Heading back to fluid.':game.state==='clearing'?(game.lastClear===4?'Four lines. A clean sweep.':'Salvage cleared. Keep the orbit open.'):'The faint outline shows where you will land.';
    $('score').textContent=String(game.score).padStart(6,'0');$('lines').textContent=String(game.lines).padStart(2,'0');$('level').textContent=String(game.level).padStart(2,'0');
    $('play').textContent=active()?'New game':game.state==='complete'?'Play again':'Play Tetris';
    $('pause').disabled=!active();$('pause').textContent=paused?'Resume':'Pause';$('pause').setAttribute('aria-label',paused?'Resume game':'Pause game');
    $('escape').disabled=!active();$('demo').textContent=demo&&active()?'Take the controls':'Watch the autopilot';$('demo').setAttribute('aria-pressed',String(demo&&active()));
    $('randomize').textContent=active()?'Randomize · rotate':'Try one Randomize · 5%';
    $('knob').style.transform=`translate(${input.x*36}px,${input.y*36}px)`;
  }
  // Evaluate legal landings, then reach the selected one using the real game's
  // move/rotate/drop actions. The demonstration never edits board or score.
  function chooseLanding(){
    let best=null;
    for(let rotation=0;rotation<4;rotation++)for(let x=-3;x<COLS;x++){
      let piece={...game.piece,rotation,x};if(!game.valid(piece))continue;
      while(game.valid({...piece,y:piece.y+1}))piece.y++;
      const cells=game.cells(piece);if(cells.some(p=>p.y<0))continue;
      let board=game.board.map(row=>row.slice());for(const p of cells)board[p.y][p.x]=1;
      const complete=board.filter(row=>row.every(Boolean)).length;board=board.filter(row=>!row.every(Boolean));while(board.length<ROWS)board.unshift(Array(COLS).fill(0));
      const heights=[];let holes=0;
      for(let col=0;col<COLS;col++){let top=ROWS;for(let row=0;row<ROWS;row++)if(board[row][col]){top=row;break;}heights.push(ROWS-top);for(let row=top+1;row<ROWS;row++)if(!board[row][col])holes++;}
      let roughness=0;for(let i=1;i<COLS;i++)roughness+=Math.abs(heights[i]-heights[i-1]);
      const value=complete*.76-heights.reduce((a,b)=>a+b,0)*.51-holes*.92-roughness*.22-Math.max(...heights)*.12;
      if(!best||value>best.value)best={x,rotation,value,settle:0,tries:0};
    }return best;
  }
  function autopilot(dt){
    input={x:0,y:0,softDrop:false};if(game.state!=='playing')return;
    if(!plan||planPiece!==game.pieces){plan=chooseLanding();planPiece=game.pieces;autoTimer=.18;}
    if(!plan)return;autoTimer-=dt;if(autoTimer>0)return;
    autoTimer=.075;plan.tries++;
    if(plan.tries>18){game.hardDrop();plan=null;return;}
    if(game.piece.rotation!==plan.rotation){game.rotate();return;}
    if(game.piece.x!==plan.x){const direction=Math.sign(plan.x-game.piece.x);input.x=direction*.7;if(!game.move(direction))plan=null;return;}
    plan.settle++;if(plan.settle>=4){game.hardDrop();plan=null;}
  }
  function step(dt){
    if(demo){autopilot(dt);game.update(dt,{});}
    else{
      if(keyboard){input.x=(keys.has('ArrowRight')||keys.has('d')?1:0)-(keys.has('ArrowLeft')||keys.has('a')?1:0);input.softDrop=keys.has('ArrowDown')||keys.has('s');input.y=input.softDrop?-1:0;}
      game.update(dt,input);
    }
    if(game.state==='complete'){demo=false;paused=false;clearInput();}
  }
  function frame(now){const dt=last?Math.min(.05,(now-last)/1000):0;last=now;if(!paused&&!document.hidden&&active())step(dt);draw();sync();requestAnimationFrame(frame);}
  $('play').addEventListener('click',()=>start());$('pause').addEventListener('click',()=>setPaused(!paused));
  $('demo').addEventListener('click',()=>{if(demo&&active()){demo=false;clearInput();sync();}else start(true);});
  $('escape').addEventListener('click',leave);$('center').addEventListener('click',()=>{demo=false;clearInput();sync();});
  $('actual').addEventListener('click',()=>{$('device').classList.toggle('actual');$('actual').setAttribute('aria-pressed',String($('device').classList.contains('actual')));});
  function action(fn){takeControl();if(!paused)fn();sync();draw();}
  $('rotate').addEventListener('click',()=>action(()=>game.rotate()));$('drop').addEventListener('click',()=>action(()=>game.hardDrop()));
  for(const [id,x,soft]of [['left',-1,false],['right',1,false],['down',0,true]]){
    const button=$(id);let pointer=null;
    button.addEventListener('pointerdown',event=>{event.preventDefault();takeControl();clearInput();pointer=event.pointerId;button.setPointerCapture(pointer);input.x=x;input.softDrop=soft;input.y=soft?-1:0;button.focus();});
    for(const type of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(type,event=>{if(event.pointerId===pointer){pointer=null;clearInput();sync();}});
    button.addEventListener('click',event=>{if(event.detail===0)action(()=>{if(x)game.move(x);else game.update(.05,{softDrop:true});});});
  }
  for(const id of ['screen','pad']){
    const surface=$(id);let pointer=null;
    function aim(event){const rect=surface.getBoundingClientRect(),scale=Math.min(rect.width,rect.height)*.43;let x=(event.clientX-rect.left-rect.width/2)/scale,y=(event.clientY-rect.top-rect.height/2)/scale;const length=Math.hypot(x,y);if(length>1){x/=length;y/=length;}input={x,y,softDrop:false};sync();}
    surface.addEventListener('pointerdown',event=>{event.preventDefault();takeControl();clearInput();pointer=event.pointerId;surface.setPointerCapture(pointer);surface.focus();aim(event);});
    surface.addEventListener('pointermove',event=>{if(event.pointerId===pointer)aim(event);});
    for(const type of ['pointerup','pointercancel','lostpointercapture'])surface.addEventListener(type,event=>{if(event.pointerId===pointer){pointer=null;clearInput();sync();}});
  }
  function randomize(roll){
    if(active()){action(()=>game.rotate());$('roll-result').textContent='Rotate within Tetris. No new mode draw.';return false;}
    rolls++;const hit=entryForRoll(roll);if(hit)start();else{game.reset();demo=false;paused=false;clearInput();}
    $('roll-result').textContent=`Draw ${rolls}: ${hit?'Tetris signal acquired.':'another mode result. Next ordinary press still has a 5% Tetris chance.'}`;sync();draw();return hit;
  }
  $('randomize').addEventListener('click',()=>{if(active()){randomize();return;}const bits=new Uint32Array(1);crypto.getRandomValues(bits);randomize(bits[0]/4294967296);});
  window.addEventListener('keydown',event=>{
    if(event.ctrlKey||event.metaKey||event.altKey||event.target.closest('input,textarea,select'))return;
    const key=event.key.length===1?event.key.toLowerCase():event.key;
    if(event.target.closest('button,a,summary')&&(key===' '||key==='Enter'))return;
    if(['ArrowLeft','ArrowRight','ArrowDown','a','d','s'].includes(key)){event.preventDefault();takeControl();keyboard=true;keys.add(key);}
    else if(['ArrowUp','w',' '].includes(key)){event.preventDefault();if(!event.repeat)action(()=>key===' '?game.hardDrop():game.rotate());}
    else if(key==='p'&&!event.repeat){event.preventDefault();if(active())setPaused(!paused);}
    else if(key==='Escape'&&!event.repeat){event.preventDefault();leave();}
  });
  window.addEventListener('keyup',event=>{keys.delete(event.key.length===1?event.key.toLowerCase():event.key);if(!keys.size&&keyboard){input={x:0,y:0,softDrop:false};}});
  window.addEventListener('blur',()=>{clearInput();if(active())paused=true;sync();});
  document.addEventListener('visibilitychange',()=>{last=0;if(document.hidden){clearInput();if(active())paused=true;}sync();});
  window.TetrisLab={game,start,setPaused,draw,sync,randomize,leave,get paused(){return paused;},get demo(){return demo;},get input(){return {...input};},setTilt(x,y){demo=false;keyboard=false;input={x,y,softDrop:false};},step(seconds){for(let t=0;t<seconds;t+=1/120)step(Math.min(1/120,seconds-t));draw();sync();}};
  sync();draw();requestAnimationFrame(frame);
})();
