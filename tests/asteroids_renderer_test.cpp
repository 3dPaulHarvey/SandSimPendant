#include "../Gravity_Sand/AsteroidsRenderer.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

using sand::render::FluidRaster;
using sand::render::Dot;
using sand::render::Shape;
using sand::render::Options;
using sand::render::PixelRect;
using sand::asteroids::Frame;
static FluidRaster raster, reference;
static uint16_t panel[240 * 240];

static void checkImage() {
  int transmitted = 0;
  raster.planPixels(Options(0,4,0), [&](const PixelRect &rect) {
    assert(rect.w && rect.h && rect.w <= 240 && rect.h <= 16);
    assert(rect.x + rect.w <= 240 && rect.y + rect.h <= 240);
    transmitted += rect.w * rect.h;
    for (int y = rect.y; y < rect.y + rect.h; ++y)
      for (int x = rect.x; x < rect.x + rect.w; ++x)
        panel[y * 240 + x] = sand::asteroids::composite(raster.pixel(x,y));
  });
  for (int y=0;y<240;++y) for(int x=0;x<240;++x) {
    const uint8_t ink = raster.pixel(x,y);
    assert(ink <= 32);
    assert(panel[y * 240 + x] == sand::asteroids::composite(ink));
    const float dx=x-119.5f, dy=y-119.5f;
    if(dx*dx+dy*dy>117.5f*117.5f) assert(ink == 0);
  }
  assert(transmitted <= 240*240);
  raster.commit();
}

static void same(const FluidRaster &a, const FluidRaster &b) {
  for (int y=0;y<240;++y) assert(!memcmp(a.row(y), b.row(y), 240));
}

static void outputPpm(const char *filename) {
  FILE *file = fopen(filename,"wb"); assert(file);
  fprintf(file,"P6\n240 240\n255\n");
  for(int y=0;y<240;++y) for(int x=0;x<240;++x) {
    const uint16_t c=sand::asteroids::composite(raster.pixel(x,y));
    const uint8_t rgb[3]={static_cast<uint8_t>(((c>>11)&31)*255/31),
      static_cast<uint8_t>(((c>>5)&63)*255/63),static_cast<uint8_t>((c&31)*255/31)};
    fwrite(rgb,1,3,file);
  }
  fclose(file);
}

int main(int argc,char **argv) {
  raster.setClipCircle(117.5f); reference.setClipCircle(117.5f);
  raster.beginVectorFrame();
  raster.vectorLine(-500,-500,500,500,3,1,1.15f);
  raster.vectorLine(22,200,215,42,4,.7f,.95f);
  raster.vectorLine(7,70,232,70,1,1,1.2f);
  raster.vectorPoint(119.5f,119.5f,5,1,2.1f);
  int levels[5]={};
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint8_t v=raster.pixel(x,y);
    if(v)++levels[((v-1)&3)+1];
  }
  assert(levels[1]>0 && levels[2]>0 && levels[3]>0 && levels[4]>0);
  checkImage();

  // Rounded endpoint coverage and subpixel translation must change the ink.
  raster.beginVectorFrame(); raster.vectorLine(45,60,185,140,0);
  reference.beginVectorFrame(); reference.vectorLine(185,140,45,60,0);
  same(raster,reference); checkImage();
  raster.beginVectorFrame(); raster.vectorLine(45.4f,60.4f,185.4f,140.4f,0);
  bool changed=false;
  for(int y=0;y<240;++y)changed|=memcmp(raster.row(y),reference.row(y),240)!=0;
  assert(changed); checkImage();
  raster.beginVectorFrame();
  raster.vectorLine(NAN,5,6,7,0); raster.vectorLine(1e20f,5,6,7,0);
  raster.vectorLine(5,6,7,8,9); raster.vectorLine(5,6,7,8,0,NAN);
  for(int y=0;y<240;++y)for(int x=0;x<240;++x)assert(!raster.pixel(x,y));
  checkImage();

  // Every begin uses its target buffer's own occupancy, including overwritten
  // unpublished vector frames, and fluid snapshot caching cannot skip a return.
  Dot dot(90,80,1); dot.radius=13;
  for(int f=0;f<40;++f) {
    raster.draw(&dot,1,13,Shape::Circle,1); checkImage();
    raster.beginVectorFrame(); raster.vectorLine(8,5+f*5,225,225-f*5,3);
    raster.beginVectorFrame(); raster.vectorLine(8,230-f*5,225,10+f*5,2);
    FluidRaster *fresh=new FluidRaster;fresh->setClipCircle(117.5f);
    fresh->beginVectorFrame();fresh->vectorLine(8,230-f*5,225,10+f*5,2);
    same(raster,*fresh);delete fresh;checkImage();
    raster.draw(&dot,1,13,Shape::Circle,1);
    reference.draw(&dot,1,13,Shape::Circle,1);
    same(raster,reference);checkImage();
  }

  Frame frame={}; frame.lives=3;frame.score=1830;frame.heading=-1.12f;
  frame.thrust=.72f;frame.shieldSeconds=1;frame.rockCount=8;
  const float positions[8][2]={{-50,-62},{42,-79},{86,-27},{61,53},{-70,45},{-95,-8},{-15,83},{16,-42}};
  for(int i=0;i<8;++i) {
    auto &rock=frame.rocks[i];rock.x=positions[i][0];rock.y=positions[i][1];
    rock.radius=i%3?22:14;rock.tier=i%3?3:2;rock.angle=i*.35f;
    for(int j=0;j<10;++j)rock.vertices[j]=static_cast<uint8_t>(180+(i*19+j*23)%76);
  }
  frame.bulletCount=2;frame.bullets[0]={14,-29};frame.bullets[1]={29,-61};
  frame.particleCount=6;
  for(int i=0;i<6;++i)frame.particles[i]={static_cast<int16_t>(100+i*8),static_cast<int16_t>(-250+i*4),24,-12,190,0};
  sand::asteroids::drawAsteroids(raster,frame);checkImage();
  if(argc>1)outputPpm(argv[1]);

  // Score and life changes cannot redraw any part of the exploration view.
  Frame quiet = {}; quiet.heading = -1.570796327f;
  sand::asteroids::drawAsteroids(raster,quiet);checkImage();
  quiet.score = 999999; quiet.lives = 3;
  sand::asteroids::drawAsteroids(reference,quiet);same(raster,reference);

  // Actual native preset artwork, open gates, every quarter-turn, and huge
  // offscreen hulls all obey the circular clip and dirty-frame reconstruction.
  quiet.structureCount = 1;
  for (uint8_t kind = 0; kind < 4; ++kind) {
    quiet.structures[0] = {kind == sand::asteroids::Bulkhead ? -152.0f : 0.0f,
                          kind == sand::asteroids::Station ? -105.0f : -65.0f, 0, kind, 0};
    sand::asteroids::drawAsteroids(raster,quiet);checkImage();
    if (argc > 1) {
      char path[512]; snprintf(path,sizeof(path),"%s.structure-%u.ppm",argv[1],kind); outputPpm(path);
    }
    for (int turn = 0; turn < 4; ++turn) for (int state = 0; state < 2; ++state) {
      quiet.structures[0].quarter = static_cast<uint8_t>(turn);
      quiet.structures[0].broken = state ? 0xffff : 0;
      quiet.time += .31f;
      sand::asteroids::drawAsteroids(raster,quiet);checkImage();
    }
  }
  quiet.structures[0] = {0,-80,0,sand::asteroids::Relay,0};
  sand::asteroids::drawAsteroids(reference,quiet);
  assert(reference.pixel(119,85) != 0);
  quiet.structures[0].broken = 1;
  sand::asteroids::drawAsteroids(raster,quiet);checkImage();
  assert(raster.pixel(119,85) == 0 && raster.pixel(101,85) != 0);
  quiet.structures[0] = {NAN,0,0,sand::asteroids::Relay,0};
  sand::asteroids::drawAsteroids(raster,quiet);checkImage();
  for(int f=0;f<100;++f) {
    frame.time=f*.17f;frame.heading+=.02f;frame.starOffsetX=f*1.71f;frame.starOffsetY=f*.41f;
    for(int i=0;i<8;++i){frame.rocks[i].x-=.1f;frame.rocks[i].angle+=.07f;}
    frame.rockCount=f%9; frame.gameOver=f%10==0;frame.sensorPaused=f%11==0;
    sand::asteroids::drawAsteroids(raster,frame);checkImage();
  }
  printf("Asteroids renderer: AA, clipping, dirty reconstruction, discarded snapshots, fluid cache return, four derelict layouts/all rotations/open gates, absent HUD and 100 game frames passed. Raster=%zu Frame=%zu bytes.\n",sizeof(FluidRaster),sizeof(Frame));
}
