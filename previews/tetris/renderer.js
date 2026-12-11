(function(root) {
  'use strict';
  const {shapeCells,COLS,ROWS}=TetrisEngine;
  const CELL=20, X=(240-COLS*CELL)/2, Y=(240-ROWS*CELL)/2;
  const INK='#edf3dd', MINT='#afcbbb', BG='#050c10';

  function block(c,column,row,style='settled',alpha=1) {
    const x=X+column*CELL+1.5, y=Y+row*CELL+1.5, size=CELL-3;
    c.globalAlpha=alpha;
    c.lineWidth=style==='ghost'?1:1.6;
    c.strokeStyle=style==='active'?INK:style==='ghost'?'#486256':MINT;
    if(style!=='ghost') {
      c.fillStyle=style==='active'?'#344838':'#10231c';
      c.fillRect(x,y,size,size);
    }
    c.strokeRect(x,y,size,size);
    c.globalAlpha=1;
  }

  function draw(c,g,options={}) {
    const scale=c.canvas.width/240;
    c.save();
    c.setTransform(scale,0,0,scale,0,0);
    c.clearRect(0,0,240,240);
    c.fillStyle=BG;
    c.fillRect(0,0,240,240);
    c.beginPath();
    c.arc(120,120,119,0,Math.PI*2);
    c.clip();
    c.lineJoin='miter';

    // A few still points keep the space setting without competing with shapes.
    c.fillStyle='#526c60';
    for(const [x,y] of [[25,89],[209,76],[18,138],[218,149],[87,12],[153,228]])
      c.fillRect(x,y,1.2,1.2);

    const ready=g.state==='ready';
    if(ready) {
      const heights=[2,3,2,1,2,0,3,2];
      for(let x=0;x<COLS;x++)
        for(let h=0;h<heights[x];h++) block(c,x,ROWS-1-h);
      for(const p of shapeCells(2)) block(c,p.x+2,p.y+1,'active');
      for(const p of shapeCells(2)) block(c,p.x+2,p.y+6,'ghost');
    } else {
      for(let y=0;y<ROWS;y++) for(let x=0;x<COLS;x++) if(g.board[y][x]) {
        const clearing=g.clearRows.includes(y);
        block(c,x,y,clearing?'active':'settled',clearing?Math.max(.12,1-g.phaseTime/.24):1);
      }
      if(g.piece&&g.state==='playing') {
        for(const p of g.cells({...g.piece,y:g.ghostY()}))
          if(p.y>=0) block(c,p.x,p.y,'ghost');
        for(const p of g.cells())
          if(p.y>=0) block(c,p.x,p.y,'active');
      }
    }

    // Debris is in cell coordinates so it follows the enlarged board.
    for(const p of g.particles) {
      c.globalAlpha=Math.min(1,p.life/.65);
      c.strokeStyle=INK;
      c.lineWidth=1.3;
      c.beginPath();
      c.moveTo(X+p.x*CELL,Y+p.y*CELL);
      c.lineTo(X+p.x*CELL+Math.cos(p.angle)*5,Y+p.y*CELL+Math.sin(p.angle)*5);
      c.stroke();
    }
    c.globalAlpha=1;

    if(ready||options.paused||g.state==='gameover'||g.state==='complete') {
      const label=options.paused?'PAUSED':ready?'READY':g.state==='gameover'?'FULL':'FINISHED';
      c.font='500 16px Consolas, monospace';
      c.textAlign='center';
      c.textBaseline='middle';
      const width=c.measureText(label).width+24;
      c.fillStyle=BG;
      c.fillRect(120-width/2,104,width,32);
      c.fillStyle=INK;
      c.fillText(label,120,120);
    }
    c.restore();
  }
  root.TetrisRenderer={draw};
  if(typeof module!=='undefined')module.exports=root.TetrisRenderer;
})(globalThis);
