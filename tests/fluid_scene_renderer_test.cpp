#include "../Gravity_Sand/FluidRenderer.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

using namespace sand::render;
static FluidRaster raster, reference;
static uint16_t panel[240 * 240];

static uint16_t color(uint8_t code, uint8_t alpha) {
  const uint8_t base = FluidRaster::basePixel(code);
  const uint16_t palette[8] = {0xF800,0x07E0,0x001F,0xFFE0,0x07FF,0xF81F,0xC618,0xFFFF};
  const uint16_t rgb = base ? FluidRaster::shade(palette[(base - 1) >> 2], ((base - 1) & 3) + 1) : 0;
  return FluidRaster::blendOverlay(rgb, code, alpha);
}

static int repaint(uint8_t alpha) {
  int pixels = 0;
  raster.planPixels(Options(0, 4, 0), [&](const PixelRect &rect) {
    pixels += rect.w * rect.h;
    for (int y = rect.y; y < rect.y + rect.h; ++y)
      for (int x = rect.x; x < rect.x + rect.w; ++x)
        panel[y * 240 + x] = color(raster.pixel(x, y), alpha);
  });
  for (int y = 0; y < 240; ++y)
    for (int x = 0; x < 240; ++x) assert(panel[y * 240 + x] == color(raster.pixel(x, y), alpha));
  raster.commit();
  return pixels;
}

static int ink(const FluidRaster &picture, int left, int right) {
  int result = 0;
  for (int y = 0; y < 240; ++y) for (int x = left; x < right; ++x) {
    const uint8_t pixel = FluidRaster::basePixel(picture.pixel(x,y));
    result += pixel ? ((pixel-1)&3)+1 : 0;
  }
  return result;
}

int main() {
  Dot dots[3] = {Dot(60,70,0), Dot(180,70,1), Dot(120,160,2)};
  dots[0].radius = 4; dots[1].radius = 12; dots[2].radius = 18;
  raster.draw(dots,2,7,Shape::Circle,1);
  assert(ink(raster,120,240) > ink(raster,0,120) * 2);
  assert(raster.pixel(60+6,70)==0 && raster.pixel(180+10,70)!=0);
  repaint(0);

  // Individual radii exactly match the former single-radius primitive.
  reference.draw(dots,1,4,Shape::Circle,1);
  Dot legacy = dots[0]; legacy.radius = 0;
  raster.draw(&legacy,1,4,Shape::Circle,1);
  for(int y=0;y<240;++y) assert(!memcmp(raster.row(y),reference.row(y),240));
  repaint(0);

  Dot square(100,100); square.radius=14; square.shape=Shape::Square;
  raster.draw(&square,1,5,Shape::Circle,1); assert(!raster.pixel(112,100)); repaint(0);
  square.angle=3.141592654f*.25f;
  raster.draw(&square,1,5,Shape::Circle,1); assert(raster.pixel(112,100)); repaint(0);
  square.opacity=.5f;
  raster.draw(&square,1,5,Shape::Circle,1); assert(raster.pixel(100,100)==2); repaint(0);
  square.opacity=0;
  raster.draw(&square,1,5,Shape::Circle,1); assert(!ink(raster,0,240)); repaint(0);

  // Per-dot mixtures reproduce the existing, well-tested morph geometry.
  Dot mixed(120.25f,120.5f,3); mixed.radius=17; mixed.angle=.37f;
  MorphFrame morph; morph.active=true; morph.from=Shape::Circle; morph.to=Shape::Square;
  morph.oddFrom=Shape::Star; morph.oddTo=Shape::Triangle; morph.progress=23117;
  float oddWeights[4]; captureMorphWeights(morph,mixed.shapeWeights,oddWeights);
  reference.draw(&mixed,1,17,Shape::Circle,1);
  memset(mixed.shapeWeights,0,sizeof(mixed.shapeWeights));
  raster.draw(&mixed,1,17,Shape::Circle,1,morph);
  for(int y=0;y<240;++y) assert(!memcmp(raster.row(y),reference.row(y),240));
  repaint(0);

  // The overlay preserves every base pixel, with only thin circular spans.
  raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),0); repaint(0);
  reference.draw(dots,3,7,Shape::Circle,1);
  raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),96);
  int rings=0;
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint8_t encoded=raster.pixel(x,y);
    assert(FluidRaster::basePixel(encoded)==reference.pixel(x,y));
    rings += FluidRaster::overlayCoverage(encoded)>0;
    assert(FluidRaster::overlayCoverage(encoded)<=4);
  }
  assert(rings>70 && rings<250);
  const int ringPixels = repaint(96);
  raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),97);
  assert(repaint(97)>0); // Byte mask stayed the same, but RGB fade must repaint.
  raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),97);
  assert(repaint(97)==0);
  raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),0); repaint(0);
  assert(ringPixels < 1500);
  assert(FluidRaster::blendOverlay(0,132,255)==0xFFFF);
  assert(FluidRaster::blendOverlay(0x1234,0,255)==0x1234);

  // Move/resize/rotate/fade/replace snapshots, including discarded pending ones.
  raster.setClipCircle(117.5f); reference.setClipCircle(117.5f);
  for(int frame=0;frame<180;++frame) {
    const uint8_t alpha=frame%61 ? static_cast<uint8_t>((frame*17)%256) : 0;
    for(int i=0;i<3;++i) {
      dots[i].x=10+(frame*13+i*57)%220;
      dots[i].y=10+(frame*19+i*71)%220;
      dots[i].radius=2+(frame+i*7)%21;
      dots[i].shape=static_cast<Shape>((frame+i)%4);
      dots[i].angle=frame*.03f+i;
      dots[i].opacity=(frame%9)/8.0f;
    }
    const int count=frame%4;
    if(frame%5==0)raster.draw(dots,3,7,Shape::Circle,1,MorphFrame(),255);
    raster.draw(dots,count,7,Shape::Circle,1,MorphFrame(),alpha);
    FluidRaster *fresh=new FluidRaster; fresh->setClipCircle(117.5f);
    fresh->draw(dots,count,7,Shape::Circle,1,MorphFrame(),alpha);
    for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
      assert(raster.pixel(x,y)==fresh->pixel(x,y));
      const float dx=x-119.5f,dy=y-119.5f;
      if(dx*dx+dy*dy>117.5f*117.5f)assert(!raster.pixel(x,y));
    }
    delete fresh;
    repaint(alpha);
  }
  puts("Scene renderer: individual size/angle/opacity/morph, thin ring encoding, RGB fade invalidation and trail-free clipping passed.");
}
