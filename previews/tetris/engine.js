(function (root, factory) {
  const api = factory(); root.TetrisEngine = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const COLS=8, ROWS=10, LOCK_DELAY=.35, CLEAR_DELAY=.24;
  const LATERAL_ENGAGE=.20, LATERAL_RELEASE=.16, LATERAL_FULL=.75;
  const LATERAL_MIN_RATE=1.5, LATERAL_MAX_RATE=6;
  const FALL_DEADZONE=.07, FALL_FULL=.65, FALL_MAX_BOOST=3, FALL_BOOST_MAX_RATE=8;
  const SHAPES=[0x00f0,0x0066,0x0072,0x0036,0x0063,0x0071,0x0074];
  const NAMES=['I','O','T','S','Z','J','L'];
  const KICKS=[[0,0],[-1,0],[1,0],[-2,0],[2,0],[0,-1],[-1,-1],[1,-1],[0,-2]];
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  // Lateral x is raw gravity-equivalent input, matching native Tetris. The
  // model owns its wide neutral band; speed has no held-input acceleration.
  // Moving the full-speed point with engage preserves the rate change per g.
  function lateralRateForTilt(value){
    if(!Number.isFinite(value)||Math.abs(value)<LATERAL_RELEASE)return 0;
    const strength=clamp((Math.abs(value)-LATERAL_ENGAGE)/(LATERAL_FULL-LATERAL_ENGAGE),0,1);
    return LATERAL_MIN_RATE+(LATERAL_MAX_RATE-LATERAL_MIN_RATE)*strength;
  }
  function fallRateForTilt(value,level=1){
    const baseline=1/Math.max(.10,.8-.055*(level-1));
    if(!Number.isFinite(value))return baseline;
    const strength=clamp((-value-FALL_DEADZONE)/(FALL_FULL-FALL_DEADZONE),0,1);
    const peak=Math.max(baseline,Math.min(FALL_BOOST_MAX_RATE,baseline*FALL_MAX_BOOST));
    return baseline+(peak-baseline)*strength;
  }
  function entryForRoll(roll){return Number.isFinite(roll)&&roll>=.30&&roll<.35;}
  function shapeCells(type,rotation=0){
    const result=[],mask=SHAPES[type],size=type===0?4:3;
    for(let y=0;y<4;y++)for(let x=0;x<4;x++)if(mask&(1<<(y*4+x))){
      let a=x,b=y;for(let i=0;i<(type===1?0:rotation);i++){const q=a;a=size-1-b;b=q;}result.push({x:a,y:b});
    }return result;
  }
  class Game {
    constructor(options={}){this.seed=(options.seed===undefined?0x7E7240:options.seed)>>>0;this.reset();}
    random(){let x=this._randomState+=0x6D2B79F5;x=Math.imul(x^(x>>>15),x|1);x^=x+Math.imul(x^(x>>>7),x|61);this._randomState>>>=0;return ((x^(x>>>14))>>>0)/4294967296;}
    reset(){
      this._randomState=this.seed;this.board=Array.from({length:ROWS},()=>Array(COLS).fill(0));
      this.state='ready';this.piece=null;this.next=[];this.score=0;this.lines=0;this.level=1;this.time=0;
      this.phaseTime=0;this.clearRows=[];this.particles=[];this.lastClear=0;this.pieces=0;
      this._bag=[];this._gravity=0;this._lock=0;this._resets=0;this._direction=0;this._repeat=0;this._rotateHeld=false;this._dropHeld=false;
      this._fillQueue();return this;
    }
    start(seed){if(seed!==undefined)this.seed=seed>>>0;this.reset();this.state='playing';this._spawn();return this;}
    _take(){if(!this._bag.length){this._bag=[0,1,2,3,4,5,6];for(let i=6;i>0;i--){const j=Math.floor(this.random()*(i+1));[this._bag[i],this._bag[j]]=[this._bag[j],this._bag[i]];}}return this._bag.shift();}
    _fillQueue(){while(this.next.length<4)this.next.push(this._take());}
    _spawn(){this.piece={type:this.next.shift(),rotation:0,x:Math.floor((COLS-4)/2),y:-1};this._fillQueue();this._gravity=0;this._lock=0;this._resets=0;this._direction=0;this._repeat=0;if(!this.valid(this.piece))this._end();}
    cells(piece=this.piece){return piece?shapeCells(piece.type,piece.rotation).map(p=>({x:p.x+piece.x,y:p.y+piece.y})):[];}
    valid(piece){return this.cells(piece).every(({x,y})=>x>=0&&x<COLS&&y>=-2&&y<ROWS&&(y<0||!this.board[y][x]));}
    ghostY(){if(!this.piece)return 0;let y=this.piece.y;while(this.valid({...this.piece,y:y+1}))y++;return y;}
    _resetLock(){if(this._resets<8){this._lock=0;this._resets++;}}
    move(direction){
      if(this.state!=='playing'||!Number.isFinite(direction)||!direction)return false;
      const grounded=!this.valid({...this.piece,y:this.piece.y+1}),candidate={...this.piece,x:this.piece.x+Math.sign(direction)};
      if(!this.valid(candidate))return false;this.piece=candidate;if(grounded)this._resetLock();return true;
    }
    rotate(){
      if(this.state!=='playing'||this.piece.type===1)return false;
      const grounded=!this.valid({...this.piece,y:this.piece.y+1});
      for(const [x,y]of KICKS){const candidate={...this.piece,rotation:(this.piece.rotation+1)%4,x:this.piece.x+x,y:this.piece.y+y};if(this.valid(candidate)){this.piece=candidate;if(grounded)this._resetLock();return true;}}return false;
    }
    hardDrop(){if(this.state!=='playing')return 0;const y=this.ghostY(),distance=y-this.piece.y;this.score+=distance*2;this.piece.y=y;this._lockPiece();return distance;}
    _end(){this.state='gameover';this.phaseTime=0;}
    leave(){this.state='complete';this.phaseTime=0;this.piece=null;this._rotateHeld=false;this._dropHeld=false;return this;}
    _lockPiece(){
      const cells=this.cells();if(cells.some(p=>p.y<0)){this._end();return;}
      for(const {x,y}of cells)this.board[y][x]=this.piece.type+1;
      this.pieces++;this.piece=null;this.clearRows=[];
      for(let y=0;y<ROWS;y++)if(this.board[y].every(Boolean))this.clearRows.push(y);
      if(this.clearRows.length){
        this.state='clearing';this.phaseTime=0;this.lastClear=this.clearRows.length;
        for(const y of this.clearRows)for(let x=0;x<COLS;x++)for(let i=0;i<2;i++){
          const a=(x*2+i)*2.399+y;this.particles.push({x:x+.5,y:y+.5,vx:Math.cos(a)*1.8,vy:Math.sin(a)*1.8,life:.65,angle:a});
        }
      }else this._spawn();
    }
    _finishClear(){
      const count=this.clearRows.length;this.score+=[0,100,300,500,800][count]*this.level;this.lines+=count;this.level=Math.min(20,1+Math.floor(this.lines/8));
      this.board=this.board.filter((row,y)=>!this.clearRows.includes(y));while(this.board.length<ROWS)this.board.unshift(Array(COLS).fill(0));
      this.clearRows=[];this.state='playing';this._spawn();
    }
    update(dt,input={}){
      if(!Number.isFinite(dt)||dt<=0||this.state==='ready'||this.state==='complete')return this;
      let remaining=Math.min(dt,.1);const rotate=!!input.rotate,drop=!!input.hardDrop;
      if(rotate&&!this._rotateHeld)this.rotate();if(drop&&!this._dropHeld)this.hardDrop();this._rotateHeld=rotate;this._dropHeld=drop;
      const x=Number.isFinite(input.x)?clamp(input.x,-1,1):0,y=Number.isFinite(input.y)?clamp(input.y,-1,1):0;
      const fallTilt=input.softDrop?-FALL_FULL:y;
      while(remaining>1e-9){const step=Math.min(remaining,1/120);remaining-=step;this.time+=step;this.phaseTime+=step;
        for(const p of this.particles){p.x+=p.vx*step;p.y+=p.vy*step;p.life-=step;}this.particles=this.particles.filter(p=>p.life>0);
        if(this.state==='gameover'){if(this.phaseTime>=1.2){this.leave();break;}continue;}
        if(this.state==='clearing'){if(this.phaseTime>=CLEAR_DELAY)this._finishClear();continue;}
        let direction=this._direction;
        if(x>=LATERAL_ENGAGE)direction=1;
        else if(x<=-LATERAL_ENGAGE)direction=-1;
        else if((direction>0&&x<=LATERAL_RELEASE)||(direction<0&&x>=-LATERAL_RELEASE))direction=0;
        if(direction!==this._direction){this._direction=direction;this._repeat=0;if(direction)this.move(direction);}
        else if(direction){this._repeat+=step*lateralRateForTilt(x);if(this._repeat>=1){this._repeat-=1;this.move(direction);}}
        // Fractional rows preserve progress without a burst when tilt changes.
        const rate=fallRateForTilt(fallTilt,this.level),soft=rate>fallRateForTilt(0,this.level);this._gravity+=step*rate;
        if(this._gravity>=1){this._gravity-=1;const candidate={...this.piece,y:this.piece.y+1};if(this.valid(candidate)){this.piece=candidate;this._lock=0;if(soft)this.score++;}else this._gravity=0;}
        if(!this.valid({...this.piece,y:this.piece.y+1})){this._lock+=step;if(this._lock>=LOCK_DELAY)this._lockPiece();}else this._lock=0;
      }return this;
    }
  }
  return {Game,COLS,ROWS,SHAPES,NAMES,shapeCells,entryForRoll,LOCK_DELAY,CLEAR_DELAY,
    LATERAL_ENGAGE,LATERAL_RELEASE,LATERAL_FULL,LATERAL_MIN_RATE,LATERAL_MAX_RATE,lateralRateForTilt,
    FALL_DEADZONE,FALL_FULL,FALL_MAX_BOOST,FALL_BOOST_MAX_RATE,fallRateForTilt};
});
