#ifndef SIMCIRCLE_TETRIS_RENDERER_H
#define SIMCIRCLE_TETRIS_RENDERER_H
#include "TetrisFrame.h"
#include "AsteroidsRenderer.h"

namespace sand { namespace tetris {
namespace detail {
inline void block(render::FluidRaster &r, float x, float y, uint8_t color, float opacity, float width=1.6f) {
  // Large, plain squares. The round screen gently crops the outermost corners.
  const float a=1.7f,b=kCell-1.7f;
  r.vectorLine(x+a,y+a,x+b,y+a,color,opacity,width);
  r.vectorLine(x+b,y+a,x+b,y+b,color,opacity,width);
  r.vectorLine(x+b,y+b,x+a,y+b,color,opacity,width);
  r.vectorLine(x+a,y+b,x+a,y+a,color,opacity,width);
}
inline void piece(render::FluidRaster &r, uint8_t kind, uint8_t rotation, int x, int y, uint8_t color, float opacity, float width) {
  for(int dy=0;dy<4;++dy)for(int dx=0;dx<4;++dx)if(cell(kind,rotation,dx,dy)) {
    const int col=x+dx,row=y+dy;
    if(col>=0 && col<kColumns && row>=0 && row<kRows)
      block(r,kBoardX+col*kCell,kBoardY+row*kCell,color,opacity,width);
  }
}
inline void label(render::FluidRaster &r,const char *text) {
  int length=0;while(text[length])++length;
  const int start=(240-(length*12-3))/2;
  for(int i=0;i<length;++i) {
    const uint16_t glyph=asteroids::detail::glyph(text[i]);
    for(int row=0;row<5;++row)for(int col=0;col<3;++col)
      if((glyph>>(row*3))&(4>>col))
        r.vectorLine(start+i*12+col*3,113+row*3,start+i*12+col*3+1.2f,113+row*3,3,1,2.1f);
  }
}
}
inline void drawTetris(render::FluidRaster &r,const Frame &f,bool rotateCounterclockwise=false) {
  r.beginVectorFrame(rotateCounterclockwise);
  const float time=isfinite(f.time)?fmodf(f.time,240):0;
  for(int i=0;i<12;++i) {
    const float x=asteroids::detail::kStars[i*3][0],y=fmodf(asteroids::detail::kStars[i*3][1]+time*.6f,240);
    r.vectorPoint(x,y,7,.3f,.9f);
  }
  for(int row=0;row<kRows;++row)for(int col=0;col<kColumns;++col)if(f.board[row][col]) {
    const bool clearing=(f.clearMask&(1u<<row))!=0;
    detail::block(r,kBoardX+col*kCell,kBoardY+row*kCell,clearing?4:1,clearing?1:.8f);
  }
  if(!f.gameOver&&f.clearSeconds<=0) {
    detail::piece(r,f.kind,f.rotation,f.x,f.ghostY,6,.23f,1.1f);
    detail::piece(r,f.kind,f.rotation,f.x,f.y,3,1,1.7f);
  }
  if(f.gameOver)detail::label(r,"GAME OVER");
  else if(f.sensorPaused)detail::label(r,"PAUSED");
}
} }
#endif
