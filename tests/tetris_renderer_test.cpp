#include "../Gravity_Sand/TetrisRenderer.h"
#include "../Gravity_Sand/TetrisGame.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
using sand::render::FluidRaster;
static FluidRaster raster, reference;
static uint16_t panel[240*240];
static void verify() {
  raster.planPixels(sand::render::Options(0,4,0),[&](const sand::render::PixelRect &rect){
    assert(rect.x+rect.w<=240&&rect.y+rect.h<=240);
    for(int y=rect.y;y<rect.y+rect.h;++y)for(int x=rect.x;x<rect.x+rect.w;++x)
      panel[y*240+x]=sand::asteroids::composite(raster.pixel(x,y));
  });
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint8_t ink=raster.pixel(x,y);assert(ink<=32);
    assert(panel[y*240+x]==sand::asteroids::composite(ink));
    if((x-119.5f)*(x-119.5f)+(y-119.5f)*(y-119.5f)>117.5f*117.5f)assert(!ink);
  }
  raster.commit();
}
int main() {
  raster.setClipCircle(117.5f);reference.setClipCircle(117.5f);
  sand::tetris::Game game;game.start(88);
  using namespace sand::tetris;
  for(int row=0;row<kRows;++row)for(int col=0;col<kColumns;++col) {
    const float x=kBoardX+(col+.5f)*kCell-119.5f,y=kBoardY+(row+.5f)*kCell-119.5f;
    assert(x*x+y*y<117.5f*117.5f); // Every enlarged cell remains identifiable.
  }
  for(int i=0;i<100;++i) {
    sand::tetris::Frame f;game.fillFrame(f,i%19==0);
    for(int y=kRows/2;y<kRows;++y)for(int x=0;x<kColumns;++x)f.board[y][x]=(x+y+i)%4?1+(x+y)%7:0;
    f.clearMask=i%3==0?(1u<<(kRows-1)):0;f.clearSeconds=f.clearMask?.12f:0;
    f.gameOver=i%23==0;f.time=i*.3f;
    sand::asteroids::Frame old={};old.heading=0;old.lives=1;
    sand::asteroids::drawAsteroids(raster,old);verify();
    const sand::tetris::Frame before=f;sand::tetris::drawTetris(raster,f);assert(!memcmp(&before,&f,sizeof(f)));
    sand::tetris::drawTetris(reference,f);
    for(int y=0;y<240;++y)assert(!memcmp(raster.row(y),reference.row(y),240));
    verify();
    sand::tetris::drawTetris(raster,f,true);
    assert(!memcmp(&before,&f,sizeof(f)));
    for(int y=0;y<240;++y)for(int x=0;x<240;++x)
      assert(raster.pixel(y,239-x)==reference.pixel(x,y));
    verify();game.setTilt(sinf(i*.1f),-1);game.step(.1f);
  }
  sand::tetris::Frame f={};f.kind=f.next=f.rotation=255;f.x=f.y=f.ghostY=127;f.time=NAN;
  sand::tetris::drawTetris(raster,f);verify();
  sand::tetris::drawTetris(raster,f,true);verify();
  static_assert(sizeof(FluidRaster)==136148,"No extra framebuffer");
  puts("PASS Tetris vector renderer: exact CCW rotation, circular clipping, dirty frame reconstruction, immutable snapshots, invalid geometry and 100 arcade transitions");
}
