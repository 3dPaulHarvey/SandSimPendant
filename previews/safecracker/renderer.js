(function(root){
  'use strict';
  const TAU=Math.PI*2,ink='#f1f4dd',rock='#c4d7cd',green='#a4c5b4',dim='#627e70',spark='#d8eaa6';
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  function line(c,x1,y1,x2,y2,color=rock,width=.8){c.beginPath();c.moveTo(x1,y1);c.lineTo(x2,y2);c.strokeStyle=color;c.lineWidth=width;c.stroke();}
  function arc(c,r,a,b,color=green,width=.8){c.beginPath();c.arc(120,120,r,a,b);c.strokeStyle=color;c.lineWidth=width;c.stroke();}
  function text(c,value,x,y,size=7,color=green){c.font=size+'px Consolas, monospace';c.textAlign='center';c.textBaseline='middle';c.fillStyle=color;c.fillText(value,x,y);}
  function path(c,points,color=rock,width=.8,close=true){c.beginPath();points.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));if(close)c.closePath();c.strokeStyle=color;c.lineWidth=width;c.stroke();}
  function polygon(c,x,y,r,n,angle=0,color=rock){path(c,Array.from({length:n},(_,i)=>[x+Math.cos(angle+i*TAU/n)*r,y+Math.sin(angle+i*TAU/n)*r]),color);}
  function ship(c,x,y,angle,scale=1,color=ink){c.save();c.translate(x,y);c.rotate(angle);c.scale(scale,scale);path(c,[[10,0],[-6.5,-6.5],[-3.4,0],[-6.5,6.5]],color,1.1);c.restore();}
  function draw(c,g){
    const scale=c.canvas.width/240;c.save();c.setTransform(scale,0,0,scale,0,0);c.clearRect(0,0,240,240);c.fillStyle='#050c10';c.fillRect(0,0,240,240);c.beginPath();c.arc(120,120,118,0,TAU);c.clip();c.lineJoin='round';c.lineCap='round';
    const moving=!['ready','complete'].includes(g.state),time=moving?g.time:0;
    for(let i=0;i<36;i++){const x=((i*73+19-time*1.7)%240+240)%240,y=((i*i*37+43-time*.6)%240+240)%240;c.globalAlpha=.18+(i%4)*.07;c.fillStyle=green;c.fillRect(x,y,.7,.7);}c.globalAlpha=1;
    text(c,String(g.bonus||0).padStart(6,'0'),120,23,7,'#afc8ac');
    if(g.state==='ready'||g.state==='complete'){
      const done=g.state==='complete';
      for(let i=0;i<4;i++){const a=i*1.61+.4,x=120+Math.cos(a)*85,y=120+Math.sin(a)*85;c.save();c.translate(x,y);c.rotate(a);path(c,[[13,0],[7,10],[-4,13],[-12,5],[-10,-6],[-1,-11],[10,-7]],dim);c.restore();}
      ship(c,120,112,-Math.PI/2,1.25);text(c,done?'END OF SIGNAL':'UNKNOWN SIGNAL',120,151,9,ink);text(c,done?'RETURN TO FLUID':'DERELICT VAULT',120,168,6.5,green);
    }else if(g.state==='opened'){
      const q=clamp(g.phaseTime/2,0,1);
      for(let i=0;i<8;i++){const a=i*TAU/8,r=82+q*56;c.save();c.globalAlpha=1-q*.85;c.translate(120+Math.cos(a)*r,120+Math.sin(a)*r);c.rotate(a+q*.4);path(c,[[0,-28],[0,28],[7,25],[7,-25]],green);c.restore();}
      for(let i=0;i<20;i++){const a=i*2.399,r=20+q*(30+i%5*10);line(c,120+Math.cos(a)*r,120+Math.sin(a)*r,120+Math.cos(a)*(r+3),120+Math.sin(a)*(r+3),spark,.6);}
      polygon(c,120,102,9,4,0,ink);text(c,'VAULT OPEN',120,137,11,ink);text(c,'SALVAGE +1000',120,155,7,spark);
    }else if(g.state==='escaped'){
      c.globalAlpha=Math.max(.05,1-g.phaseTime/1.5);polygon(c,120,120,83+g.phaseTime*12,8,Math.PI/8,dim);c.globalAlpha=1;ship(c,120,110,-Math.PI/2,1.1);text(c,g.elapsed+1e-9>=20?'SIGNAL LOST':'DISENGAGED',120,150,9,ink);
    }else{
      const entrance=g.state==='approach'?clamp(g.phaseTime/1.7,0,1):1;
      c.save();c.translate(120,120);c.scale(.4+entrance*.6,.4+entrance*.6);c.translate(-120,-120);c.globalAlpha=.2+.8*entrance;
      polygon(c,120,120,87,8,Math.PI/8,rock);polygon(c,120,120,81,8,Math.PI/8,dim);
      for(let i=0;i<48;i++){const a=i*TAU/48,r=i%4?73:68;line(c,120+Math.cos(a)*r,120+Math.sin(a)*r,120+Math.cos(a)*76,120+Math.sin(a)*76,i%4?dim:green,i%4?.5:.8);}
      for(let i=0;i<3;i++){const a=g.targets[i],r=83;if(i>g.stage)continue;const color=i<g.stage?dim:spark;arc(c,r,a-.13,a+.13,color,i===g.stage?1.7:.7);for(const d of [-.13,.13])line(c,120+Math.cos(a+d)*79,120+Math.sin(a+d)*79,120+Math.cos(a+d)*87,120+Math.sin(a+d)*87,color);}
      const a=g.pointer;line(c,120+Math.cos(a)*12,120+Math.sin(a)*12,120+Math.cos(a)*61,120+Math.sin(a)*61,ink,1.1);
      const tip=[120+Math.cos(a)*65,120+Math.sin(a)*65];path(c,[tip,[120+Math.cos(a-.07)*58,120+Math.sin(a-.07)*58],[120+Math.cos(a+.07)*58,120+Math.sin(a+.07)*58]],ink,.8);
      polygon(c,120,120,6,6,a,green);if(g.hold>0)arc(c,20,-Math.PI/2,-Math.PI/2+TAU*clamp(g.hold/.7,0,1),spark,1.2);
      text(c,g.flash>0?'LOCK':'TILT / HOLD',120,158,6.5,g.flash>0?ink:dim);c.restore();
      if(g.state==='approach')text(c,'SIGNAL ACQUIRED',120,34,7,ink);
      else text(c,String(Math.max(0,Math.ceil(20-g.elapsed))).padStart(2,'0')+'s',120,34,7,green);
    }
    for(let i=0;i<3;i++){const x=110+i*10,y=218;path(c,[[x,y-3],[x+3,y+2],[x-3,y+2]],i<g.stage?spark:dim,i<g.stage?1:.6);}
    c.restore();c.save();c.setTransform(scale,0,0,scale,0,0);arc(c,119,0,TAU,'#46605255',.5);c.restore();
  }
  root.SafecrackerRenderer={draw};if(typeof module!=='undefined')module.exports=root.SafecrackerRenderer;
})(globalThis);
