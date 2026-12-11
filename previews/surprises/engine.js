(function(root){
  'use strict';
  const C = {bg:'#081722',ink:'#eff4ef',muted:'#79919f',mint:'#a3e8bf',gold:'#ffd084',coral:'#ff9286',blue:'#8acdf1',purple:'#baa6ee',pink:'#f3acd3'};
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)), lerp=(a,b,t)=>a+(b-a)*t;
  function rng(seed){let n=seed>>>0;return()=>{n+=0x6D2B79F5;let t=n;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296;};}
  function circle(ctx,x,y,r,fill,stroke){ctx.beginPath();ctx.arc(x,y,Math.max(0,r),0,Math.PI*2);if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1.5;ctx.stroke();}}
  function line(ctx,x1,y1,x2,y2,color=C.ink,width=2){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.lineCap='round';ctx.stroke();}
  function text(ctx,str,x,y,size=10,color=C.ink,align='center'){ctx.save();ctx.font=`600 ${size}px "Segoe UI", sans-serif`;ctx.fillStyle=color;ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillText(String(str),x,y);ctx.restore();}
  function star(ctx,x,y,r,fill=C.gold,rotation=0){ctx.beginPath();for(let i=0;i<10;i++){const a=rotation-Math.PI/2+i*Math.PI/5,rr=i%2?r*.43:r;const px=x+Math.cos(a)*rr,py=y+Math.sin(a)*rr;i?ctx.lineTo(px,py):ctx.moveTo(px,py);}ctx.closePath();ctx.fillStyle=fill;ctx.fill();}
  function person(ctx,x,y,scale=1,color=C.ink,pose=0){ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);circle(ctx,0,-15,4.3,color);line(ctx,0,-10,0,2,color,2.5);line(ctx,0,-6,-8,Math.sin(pose)*5-2,color,2);line(ctx,0,-6,8,-Math.sin(pose)*5-2,color,2);line(ctx,0,2,-5+Math.sin(pose)*3,11,color,2);line(ctx,0,2,5-Math.sin(pose)*3,11,color,2);ctx.restore();}
  function dot(ctx,p){const r=p.r??p.radius??5;ctx.save();ctx.fillStyle=p.color||C.mint;if(p.shape==='star')star(ctx,p.x,p.y,r,p.color);else if(p.shape==='square')ctx.fillRect(p.x-r,p.y-r,r*2,r*2);else if(p.shape==='triangle'){ctx.beginPath();ctx.moveTo(p.x,p.y-r);ctx.lineTo(p.x+r,p.y+r);ctx.lineTo(p.x-r,p.y+r);ctx.closePath();ctx.fill();}else circle(ctx,p.x,p.y,r,p.color||C.mint);ctx.restore();}
  function environment(seed=123,variant='normal',visit=1){const rand=rng(seed);return {C,clamp,lerp,rand,variant,visit,circle,line,text,star,person,dot,
    makeDots(count=26){return Array.from({length:count},(_,i)=>{const a=rand()*Math.PI*2,r=Math.sqrt(rand())*85;return{x:120+Math.cos(a)*r,y:120+Math.sin(a)*r,vx:(rand()-.5)*10,vy:(rand()-.5)*10,r:3+rand()*4,color:[C.mint,C.blue,C.gold,C.coral,C.purple][i%5],shape:i===0?'star':'circle'};});},
    updateDots(dots,dt,input,options={}){const gravity=options.gravity??80,bounce=options.bounce??.7,damping=Math.pow(options.damping??.985,dt*60);for(const p of dots){p.vx=(p.vx+(input.x||0)*gravity*dt)*damping;p.vy=(p.vy+(input.y||0)*gravity*dt)*damping;p.x+=p.vx*dt;p.y+=p.vy*dt;const dx=p.x-120,dy=p.y-120,d=Math.hypot(dx,dy),r=112-(p.r||4);if(d>r){const nx=dx/d,ny=dy/d;p.x=120+nx*r;p.y=120+ny*r;const v=p.vx*nx+p.vy*ny;if(v>0){p.vx-=(1+bounce)*v*nx;p.vy-=(1+bounce)*v*ny;}}}},
    drawDots(ctx,dots,eyes=false){for(const p of dots){dot(ctx,p);if(eyes){circle(ctx,p.x-2,p.y-1,1.5,C.ink);circle(ctx,p.x+2,p.y-1,1.5,C.ink);circle(ctx,p.x-2,p.y-1,.7,C.bg);circle(ctx,p.x+2,p.y-1,.7,C.bg);}}}
  };}
  class Player{
    constructor(id,options={}){this.load(id,options);}
    load(id,options={}){this.id=id;this.scene=root.SurpriseScenes[id];if(!this.scene)throw Error('Missing prototype: '+id);this.env=environment(options.seed??123,options.variant||'normal',options.visit||1);this.state=this.scene.create(this.env);this.state.t=0;this.input={x:0,y:0,primary:false,secondary:false};}
    step(dt,input=this.input){const step=clamp(dt,0,1/30);this.input={x:clamp(input.x||0,-1,1),y:clamp(input.y||0,-1,1),primary:!!input.primary,secondary:!!input.secondary};this.state.t+=step;this.scene.update?.(this.state,step,this.input,this.env);}
    action(which){this.scene.action?.(this.state,which,this.env);}
    draw(ctx){const scale=ctx.canvas.width/240;ctx.save();ctx.setTransform(scale,0,0,scale,0,0);ctx.clearRect(0,0,240,240);ctx.fillStyle=C.bg;ctx.fillRect(0,0,240,240);ctx.beginPath();ctx.arc(120,120,117,0,Math.PI*2);ctx.clip();ctx.lineJoin='round';ctx.lineCap='round';this.scene.draw(ctx,this.state,this.env);ctx.restore();ctx.save();ctx.setTransform(scale,0,0,scale,0,0);circle(ctx,120,120,117,null,'#29404c');ctx.restore();}
    cue(){return this.scene.cue?.(this.state)||'';}
  }
  root.SurpriseEngine={C,clamp,lerp,environment,Player};
  if(typeof module!=='undefined')module.exports=root.SurpriseEngine;
})(globalThis);
