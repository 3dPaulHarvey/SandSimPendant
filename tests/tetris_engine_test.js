'use strict';

// Gameplay rules for the browser model, independent of canvas and device input.
const assert=require('node:assert/strict');
const {Game,COLS,ROWS,shapeCells,entryForRoll,LOCK_DELAY,CLEAR_DELAY,lateralRateForTilt,fallRateForTilt}=require('../previews/tetris/engine.js');
const CENTER_X=Math.floor((COLS-4)/2),MIDDLE_Y=Math.floor((ROWS-4)/2);
let checks=0;
function test(name,run){run();checks++;console.log('PASS '+name);}
function advance(game,seconds,input={}){for(let t=0;t<seconds-1e-9;t+=1/120)game.update(Math.min(1/120,seconds-t),input);}
function playing(seed=4103){return new Game({seed}).start();}
function empty(game){game.board=Array.from({length:ROWS},()=>Array(COLS).fill(0));}
function pose(game){return JSON.parse(JSON.stringify(game));}
function healthy(game){
  assert.equal(game.board.length,ROWS);assert(game.board.every(row=>row.length===COLS&&row.every(cell=>Number.isInteger(cell)&&cell>=0&&cell<=7)));
  for(const value of [game.time,game.score,game.lines,game.level])assert(Number.isFinite(value));
  assert.equal(game.next.length,4);assert(game.next.every(type=>Number.isInteger(type)&&type>=0&&type<7));
  assert(game.particles.length<=160,'Debris remains bounded across consecutive clears');
  if(game.state==='playing'){assert.equal(game.cells().length,4);assert(game.valid(game.piece));}
}

test('Randomize reserves exactly the 30%-35% range and rejects invalid draws',()=>{
  for(const roll of [.30,.32,.349999999])assert(entryForRoll(roll));
  for(const roll of [0,.1,.2,.299999999,.35,.7,1,-1,NaN,Infinity,undefined,null,'0.32'])assert.equal(entryForRoll(roll),false);
  assert.equal(Array.from({length:10000},(_,i)=>entryForRoll(i/10000)).filter(Boolean).length,500);
});
test('Ready is idle; starting creates a fresh reproducible board',()=>{
  const game=new Game({seed:17}),before=pose(game);advance(game,2,{x:1,hardDrop:true});assert.deepEqual(pose(game),before);
  game.start();assert.equal(game.state,'playing');assert.equal(game.score,0);assert.equal(game.lines,0);assert(game.board.flat().every(cell=>cell===0));
  assert.deepEqual(pose(game),pose(playing(17)));game.hardDrop();game.start();assert.deepEqual(pose(game),pose(playing(17)));healthy(game);
});
test('Every seven-piece bag contains all seven tetrominoes exactly once',()=>{
  const game=playing(),types=[];
  for(let i=0;i<70;i++){types.push(game.piece.type);empty(game);game.hardDrop();assert.equal(game.state,'playing');}
  for(let i=0;i<types.length;i+=7)assert.deepEqual(types.slice(i,i+7).sort(),[0,1,2,3,4,5,6]);
});
test('All shapes have four unique cells and four turns restore their footprint',()=>{
  for(let type=0;type<7;type++){
    for(let rotation=0;rotation<4;rotation++){const cells=shapeCells(type,rotation);assert.equal(cells.length,4);assert.equal(new Set(cells.map(p=>p.x+','+p.y)).size,4);}
    const game=playing();game.piece={type,rotation:0,x:CENTER_X,y:MIDDLE_Y};const before=game.cells();
    for(let i=0;i<4;i++)assert.equal(game.rotate(),type!==1);assert.deepEqual(game.cells(),before);
  }
});
test('Wall and settled-block collisions reject motion without changing the piece',()=>{
  const game=playing();game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};
  for(let i=0;i<COLS*2;i++)game.move(-1);assert.equal(Math.min(...game.cells().map(p=>p.x)),0);
  let before={...game.piece};assert.equal(game.move(-1),false);assert.deepEqual(game.piece,before);
  for(let i=0;i<COLS*2;i++)game.move(1);assert.equal(Math.max(...game.cells().map(p=>p.x)),COLS-1);
  before={...game.piece};assert.equal(game.move(1),false);assert.deepEqual(game.piece,before);
  game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};game.board[MIDDLE_Y][CENTER_X+3]=7;before={...game.piece};assert.equal(game.move(1),false);assert.deepEqual(game.piece,before);
});
test('Wall kicks allow a vertical I to rotate safely at the left wall',()=>{
  const game=playing();game.piece={type:0,rotation:1,x:-2,y:MIDDLE_Y};assert(game.valid(game.piece));
  assert(game.rotate());assert.equal(game.piece.rotation,2);assert(game.valid(game.piece));assert(game.cells().every(p=>p.x>=0&&p.x<COLS));
});
test('A rotation with every kick obstructed preserves the active piece',()=>{
  const game=playing();game.piece={type:2,rotation:0,x:CENTER_X,y:MIDDLE_Y};game.board.forEach(row=>row.fill(7));
  for(const p of game.cells())game.board[p.y][p.x]=0;
  const before={...game.piece};assert(game.valid(game.piece));assert.equal(game.rotate(),false);assert.deepEqual(game.piece,before);
});
test('Ghost finds the supported landing without changing state; hard drop locks there',()=>{
  const game=playing();game.piece={type:2,rotation:0,x:CENTER_X,y:0};game.board[ROWS-1][CENTER_X+1]=7;
  const before=pose(game),landing=game.ghostY();assert.deepEqual(pose(game),before);
  assert(game.valid({...game.piece,y:landing}));assert.equal(game.valid({...game.piece,y:landing+1}),false);
  const cells=game.cells({...game.piece,y:landing}),distance=landing-game.piece.y;
  assert.equal(game.hardDrop(),distance);assert.equal(game.score,distance*2);for(const p of cells)assert.equal(game.board[p.y][p.x],3);assert.equal(game.pieces,1);
});
test('A completed row clears after its effect and pulls the remaining blocks down',()=>{
  const game=playing();game.board[ROWS-1].fill(7);game.board[ROWS-1][CENTER_X+1]=game.board[ROWS-1][CENTER_X+2]=0;game.board[2][0]=6;
  game.piece={type:1,rotation:0,x:CENTER_X,y:ROWS-2};game.hardDrop();assert.equal(game.state,'clearing');assert.equal(game.lines,0);
  assert.deepEqual(game.clearRows,[ROWS-1]);advance(game,CLEAR_DELAY-.01);assert.equal(game.state,'clearing');advance(game,.03);
  assert.equal(game.state,'playing');assert.equal(game.lines,1);assert.equal(game.score,100);assert.equal(game.board[3][0],6);assert.equal(game.board[ROWS-1][CENTER_X+1],2);assert.equal(game.board[ROWS-1][CENTER_X+2],2);healthy(game);
});
test('A four-line clear awards 800, keeps board size, and raises level at eight lines',()=>{
  const game=playing();
  for(let round=0;round<2;round++){
    empty(game);for(let y=ROWS-4;y<ROWS;y++){game.board[y].fill(7);game.board[y][CENTER_X+1]=0;}
    game.piece={type:0,rotation:1,x:CENTER_X-1,y:ROWS-4};game.hardDrop();assert.equal(game.state,'clearing');assert.equal(game.clearRows.length,4);advance(game,CLEAR_DELAY+.02);
    assert(game.board.flat().every(cell=>cell===0));healthy(game);
  }
  assert.equal(game.lines,8);assert.equal(game.level,2);assert.equal(game.score,1600);
});
test('A grounded piece allows lock delay but cannot hover forever',()=>{
  const game=playing();game.piece={type:1,rotation:0,x:CENTER_X,y:ROWS-2};
  advance(game,LOCK_DELAY-.02);assert.equal(game.pieces,0);advance(game,.04);assert.equal(game.pieces,1);
});
test('Repeated rotation cannot reset the lock delay indefinitely',()=>{
  const game=playing();game.piece={type:2,rotation:0,x:CENTER_X,y:ROWS-2};
  for(let i=0;i<30&&game.pieces===0;i++){advance(game,.2);if(game.pieces===0)game.rotate();}
  assert.equal(game.pieces,1,'Grounded rotation must eventually consume the finite lock-reset allowance');
});
test('Tilt uses a deadzone, repeats lateral movement, and negative vertical tilt soft-drops',()=>{
  const game=playing();game.piece={type:2,rotation:0,x:CENTER_X,y:0};const x=game.piece.x;
  advance(game,.2,{x:.19,y:0});assert.equal(game.piece.x,x);
  game.update(1/120,{x:1,y:0});assert.equal(game.piece.x,x+1);advance(game,.3,{x:1,y:0});assert(game.piece.x>x+1);
  const normal=playing(17),soft=playing(17);advance(normal,.3);advance(soft,.3,{x:0,y:-1});assert(soft.piece.y>normal.piece.y);assert(soft.score>0);
});

test('Lateral tilt has symmetric linear speed and no hold acceleration at different update rates',()=>{
  function countMoves(x,ticks,dt){
    const game=playing(91);let moves=0;
    for(let tick=0;tick<ticks;tick++){
      game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};game.update(dt,{x});
      const dx=game.piece.x-CENTER_X;assert(dx===0||dx===Math.sign(x));moves+=dx!==0;
    }return moves;
  }
  const inputs=[.20,.3375,.475,.6125,.75],counts=[];
  inputs.forEach((x,i)=>{
    const rate=1.5+i*1.125;assert(Math.abs(lateralRateForTilt(x)-rate)<1e-10);
    assert.equal(lateralRateForTilt(-x),lateralRateForTilt(x));
    const moves=countMoves(x,1200,1/120);counts.push(moves);
    assert(Math.abs(moves-(1+Math.floor(10*rate)))<=1);
    assert.equal(countMoves(-x,1200,1/120),moves);
    assert(Math.abs(countMoves(x,600,1/60)-moves)<=1);
    assert(Math.abs(countMoves(x,2400,1/240)-moves)<=1);
  });
  for(let i=1;i<counts.length;i++)assert(counts[i]-counts[i-1]>=10&&counts[i]-counts[i-1]<=12);
  assert.equal(countMoves(1,1200,1/120),counts[4]);
  assert.equal(countMoves(.19,1200,1/120),0);assert.equal(countMoves(-.19,1200,1/120),0);
  for(const invalid of [NaN,Infinity,-Infinity])assert.equal(lateralRateForTilt(invalid),0);
  const game=playing();let last=-1;const intervals=[];
  for(let tick=0;tick<400&&intervals.length<8;tick++){
    game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};game.update(1/120,{x:.475});
    if(game.piece.x!==CENTER_X){if(last>=0)intervals.push(tick-last);last=tick;}
  }
  assert.equal(intervals.length,8);assert(intervals.every(ticks=>ticks>=31&&ticks<=33));
});

test('Neutral hysteresis prevents chatter and reversal responds without stored repeat bursts',()=>{
  const game=playing();game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};
  for(const x of [.199,.162,-.199,-.161,0]){game.update(1/120,{x});assert.equal(game.piece.x,CENTER_X);}
  game.update(1/120,{x:.201});assert.equal(game.piece.x,CENTER_X+1);
  for(let i=0;i<24;i++)game.update(1/120,{x:i%2?.199:.201});assert.equal(game.piece.x,CENTER_X+1);
  advance(game,.2,{x:.18});assert.equal(game.piece.x,CENTER_X+1);
  game.update(1/120,{x:.16});advance(game,.2,{x:.18});assert.equal(game.piece.x,CENTER_X+1);
  game.update(1/120,{x:-.201});assert.equal(game.piece.x,CENTER_X);
  game.update(1/120,{x:.201});assert.equal(game.piece.x,CENTER_X+1);
  advance(game,.4,{x:.201});assert.equal(game.piece.x,CENTER_X+1);
  game.update(1/120,{x:0});game.update(1/120,{x:.201});assert.equal(game.piece.x,CENTER_X+2);
  advance(game,.1,{x:.201});assert.equal(game.piece.x,CENTER_X+2);
  advance(game,.4,{x:NaN});assert.equal(game.piece.x,CENTER_X+2);
  game.start();advance(game,.3);assert.equal(game.piece.x,CENTER_X);
});
test('Small lateral drift keeps boosted descent in one column, including after steering',()=>{
  for(const side of [-1,1])for(const steerFirst of [false,true]){
    const game=playing(71);game.piece={type:1,rotation:0,x:CENTER_X,y:0};
    if(steerFirst)game.update(1/120,{x:side*.25});
    const before={...game.piece};
    for(let tick=0;tick<120;tick++){
      game.update(1/120,{x:side*(tick%2?.15:.12),y:-.65});
      assert.equal(game.piece.x,before.x);
    }
    assert(game.piece.y>=before.y+3);assert.equal(game._direction,0);
  }
});

test('Held rotate and hard-drop inputs act once until released',()=>{
  const game=playing();game.piece={type:2,rotation:0,x:CENTER_X,y:0};advance(game,.1,{rotate:true});assert.equal(game.piece.rotation,1);
  advance(game,.1,{rotate:true});assert.equal(game.piece.rotation,1);game.update(1/120,{});game.update(1/120,{rotate:true});assert.equal(game.piece.rotation,2);
  advance(game,.1,{hardDrop:true});assert.equal(game.pieces,1);advance(game,.1,{hardDrop:true});assert.equal(game.pieces,1);
  game.update(1/120,{});game.update(1/120,{hardDrop:true});assert.equal(game.pieces,2);
});
test('Negative vertical tilt proportionally boosts falling; opposite tilt and invalid values keep natural speed',()=>{
  function countRows(y,ticks,dt=1/120,softDrop=false){
    const game=playing(71);let rows=0;
    for(let tick=0;tick<ticks;tick++){
      game.piece={type:1,rotation:0,x:CENTER_X,y:MIDDLE_Y};game.update(dt,{y,softDrop});
      const dy=game.piece.y-MIDDLE_Y;assert(dy===0||dy===1);rows+=dy;
    }return rows;
  }
  const counts=[];
  [-.07,-.215,-.36,-.505,-.65].forEach((y,i)=>{
    const rate=1.25+i*.625;assert(Math.abs(fallRateForTilt(y)-rate)<1e-10);
    const rows=countRows(y,1200);counts.push(rows);assert(Math.abs(rows-Math.floor(10*rate))<=1);
    assert(Math.abs(countRows(y,600,1/60)-rows)<=1);assert(Math.abs(countRows(y,2400,1/240)-rows)<=1);
    assert.equal(countRows(-y,1200),counts[0]);
  });
  for(const y of [0,.01,.07,.35,1,-.069,NaN,Infinity,-Infinity])assert.equal(fallRateForTilt(y),1.25);
  assert.equal(fallRateForTilt(-1),3.75);assert.equal(countRows(-1,1200),counts[4]);
  assert.equal(countRows(0,1200,1/120,true),counts[4],'Explicit soft drop uses the same bounded full boost');
  for(let level=1;level<=20;level++){
    const base=fallRateForTilt(0,level),peak=fallRateForTilt(-1,level);
    assert(peak>=base&&peak<=Math.max(base,8)&&peak<=3*base&&peak<1/.045);
    assert(Math.abs(fallRateForTilt(-.36,level)-(base+peak)/2)<1e-10);
    assert.equal(fallRateForTilt(1,level),base);if(base>=8)assert.equal(peak,base);
  }
});
test('Changing fall tilt preserves fractional row progress without a sudden burst',()=>{
  const game=playing(71);game.piece={type:1,rotation:0,x:CENTER_X,y:0};
  advance(game,.6);assert.equal(game.piece.y,0);advance(game,.1,{y:-1});assert.equal(game.piece.y,1);
  advance(game,.1,{y:-1});assert.equal(game.piece.y,1);
  advance(game,.3,{y:1});assert.equal(game.piece.y,1);advance(game,.11,{y:1});assert.equal(game.piece.y,2);
  game.start();assert.equal(game._gravity,0);assert.equal(game.level,1);
});
test('Blocked spawn tops out, finishes safely, and never starts another run',()=>{
  const game=playing();for(let x=CENTER_X;x<CENTER_X+4;x++)game.board[0][x]=7;game.piece={type:1,rotation:0,x:CENTER_X,y:ROWS-2};game.hardDrop();assert.equal(game.state,'gameover');
  for(let i=0;i<15;i++)game.update(.1,{x:1,hardDrop:true});assert.equal(game.state,'complete');const before=pose(game);advance(game,2,{rotate:true,hardDrop:true});assert.deepEqual(pose(game),before);
});
test('Explicit leave stops gameplay even while a line clear is pending',()=>{
  for(const clearing of [false,true]){
    const game=playing();if(clearing){game.board[ROWS-1].fill(1);game.piece={type:1,rotation:0,x:CENTER_X,y:ROWS-3};game.hardDrop();assert.equal(game.state,'clearing');}
    game.leave();assert.equal(game.state,'complete');const before=pose(game);advance(game,1,{x:1});assert.deepEqual(pose(game),before);
  }
});
test('Invalid input remains finite and a stalled callback advances at most 100ms',()=>{
  const game=playing(),before=pose(game);for(const dt of [NaN,Infinity,-Infinity,-1,0])game.update(dt,{x:NaN,y:Infinity});assert.deepEqual(pose(game),before);
  game.update(100,{x:NaN,y:Infinity});assert(Math.abs(game.time-.1)<1e-8);healthy(game);
});
test('Long seeded replay is deterministic with bounded board, queue, and debris',()=>{
  const a=playing(888),b=playing(888);
  for(let frame=0;frame<12000;frame++){
    if(a.state==='complete'){a.start(888+frame);b.start(888+frame);}
    const input={x:Math.sin(frame*.023),y:frame%180<120?-1:0,rotate:frame%79===0,hardDrop:frame%101===0};a.update(1/120,input);b.update(1/120,input);
    if(frame%100===0){healthy(a);assert.deepEqual(pose(a),pose(b));}
  }
  assert.deepEqual(pose(a),pose(b));
});
console.log(`${checks} Tetris model checks passed.`);
