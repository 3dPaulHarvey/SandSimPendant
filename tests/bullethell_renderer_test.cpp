#include "../Gravity_Sand/BulletHellRenderer.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

using sand::render::FluidRaster;
using sand::render::Dot;
using sand::render::Shape;
using sand::render::Options;
using sand::render::PixelRect;
using sand::bullethell::Frame;
static FluidRaster raster, reference;
static uint16_t panel[240*240];
static bool priorFluid = false;

static uint16_t composite(uint8_t ink, bool fluid) {
  return ink ? sand::asteroids::composite(ink) : (fluid ? 0x1926 : 0);
}

static void checkImage(bool fluid = false) {
  // The firmware invalidates the whole panel when its background changes.
  if (fluid != priorFluid) raster.invalidate(0, 0, 240, 240);
  priorFluid = fluid;
  int transmitted = 0;
  raster.planPixels(Options(0,4,0), [&](const PixelRect &rect) {
    assert(rect.w && rect.h && rect.w <= 240 && rect.h <= 16);
    assert(rect.x + rect.w <= 240 && rect.y + rect.h <= 240);
    transmitted += rect.w*rect.h;
    for (int y=rect.y;y<rect.y+rect.h;++y) for(int x=rect.x;x<rect.x+rect.w;++x)
      panel[y*240+x] = composite(raster.pixel(x,y),fluid);
  });
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint8_t ink = raster.pixel(x,y);
    assert(ink <= 32);
    assert(panel[y*240+x] == composite(ink,fluid));
    const float dx=x-119.5f, dy=y-119.5f;
    if(dx*dx+dy*dy>117.5f*117.5f) assert(ink==0);
  }
  assert(transmitted<=240*240);
  raster.commit();
}

static void same(const FluidRaster &a,const FluidRaster &b) {
  for(int y=0;y<240;++y)assert(!memcmp(a.row(y),b.row(y),240));
}

static void counterclockwise(const FluidRaster &rotated,const FluidRaster &upright) {
  // Source top maps to physical left; the player and its upward shots now
  // occupy the right-hand side and fire left. Text rotates with the artwork.
  for(int y=0;y<240;++y)for(int x=0;x<240;++x)
    assert(rotated.pixel(y,239-x)==upright.pixel(x,y));
}

static void outputPpm(const char *filename) {
  FILE *file=fopen(filename,"wb");assert(file);
  fprintf(file,"P6\n240 240\n255\n");
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint16_t c=sand::asteroids::composite(raster.pixel(x,y));
    const uint8_t rgb[3]={static_cast<uint8_t>(((c>>11)&31)*255/31),
      static_cast<uint8_t>(((c>>5)&63)*255/63),static_cast<uint8_t>((c&31)*255/31)};
    fwrite(rgb,1,3,file);
  }
  fclose(file);
}

static Frame scene() {
  Frame frame={};
  frame.lives=3;frame.wave=7;frame.score=2780;
  frame.shipX=18;frame.shipY=76;frame.shipAngle=-1.50f;
  frame.forwardTilt=.75f;frame.firing=true;frame.shieldSeconds=0;
  frame.scrollY=31;frame.time=2.3f;
  frame.enemyCount=5;
  frame.enemies[0]={-47,-55,.10f,0,10,0,0};
  frame.enemies[1]={43,-59,-.13f,1,12,0,0};
  frame.enemies[2]={0,-27,.06f,2,14,0,0};
  frame.enemies[3]={-78,-2,.02f,1,11,0,0};
  frame.enemies[4]={73,2,-.08f,0,9,0,0};
  for(int fan=0;fan<2;++fan)for(int ring=0;ring<2;++ring)for(int i=0;i<5;++i) {
    const float center=fan?49.0f:-47.0f,angle=.48f+(i*.55f);
    const float length=25+ring*21.0f;
    frame.bullets[frame.enemyBulletCount++]={center+cosf(angle)*length,-46+sinf(angle)*length};
  }
  for(int i=0;i<7;++i)frame.bullets[frame.enemyBulletCount++]={-69+i*22.0f,36+sinf(i*.7f)*8};
  frame.shotCount=4;
  for(int i=0;i<4;++i)frame.shots[i]={18.0f,58-i*22.0f};
  frame.particleCount=6;
  for(int i=0;i<6;++i)frame.particles[i]={static_cast<int16_t>(-265+i*13),
    static_cast<int16_t>(135+i*4),static_cast<int8_t>(24-i*6),-12,180,0};
  return frame;
}

int main(int argc,char **argv) {
  static_assert(sizeof(Frame)<=sizeof(sand::asteroids::Frame),"Game snapshots must share their arena");
  static_assert(sizeof(FluidRaster)==136148,"No extra framebuffer allocation for the new game");
  raster.setClipCircle(117.5f);reference.setClipCircle(117.5f);
  Frame frame=scene();
  sand::bullethell::drawBulletHell(raster,frame);checkImage();
  if(argc>1)outputPpm(argv[1]);
  Frame shielded=frame;
  shielded.shieldSeconds=.6f;
  sand::bullethell::drawBulletHell(raster,shielded);checkImage();
  if(argc>2)outputPpm(argv[2]);
  sand::bullethell::drawBulletHell(reference,shielded);
  sand::bullethell::drawBulletHell(raster,shielded,true);counterclockwise(raster,reference);checkImage();
  sand::bullethell::drawBulletHell(raster,frame);
  sand::bullethell::drawBulletHell(reference,frame);same(raster,reference);checkImage();
  int levels[5]={};
  for(int y=0;y<240;++y)for(int x=0;x<240;++x) {
    const uint8_t ink=raster.pixel(x,y);
    if(ink)++levels[((ink-1)&3)+1];
  }
  for(int i=1;i<=4;++i)assert(levels[i]>0);

  // Every evolution is independently visible at native panel size, and all
  // target/morph states survive dirty-frame replacement and mounted rotation.
  for (int stage = 1; stage <= sand::bullethell::kMaxBossStages; ++stage) {
    Frame bossFrame = scene();
    bossFrame.enemyCount = 0; bossFrame.particleCount = 0;
    bossFrame.boss.x = 0; bossFrame.boss.y = -57; bossFrame.boss.age = 3.7f;
    bossFrame.boss.stage = stage; bossFrame.boss.stages = 5;
    for (int target = 0; target < sand::bullethell::bossTargetCount(stage); ++target)
      bossFrame.boss.hp[target] = sand::bullethell::bossTargetHealth(stage);
    sand::bullethell::drawBulletHell(raster, bossFrame);checkImage();
    sand::bullethell::drawBulletHell(reference, bossFrame);same(raster,reference);
    if (argc > 3) {
      char filename[512];snprintf(filename,sizeof(filename),"%s-%d.ppm",argv[3],stage);
      outputPpm(filename);
    }
    sand::bullethell::drawBulletHell(raster, bossFrame,true);counterclockwise(raster,reference);checkImage();
    for (int tick = 0; tick < 60; ++tick) {
      bossFrame.boss.x = sinf(tick*.1f)*12;
      bossFrame.boss.y = -153 + fminf(96,tick*3.0f);
      bossFrame.boss.age = tick*.12f;
      bossFrame.boss.morph = tick%3 ? .4f : 0;
      bossFrame.boss.hitFlash = tick%4 ? 0 : 255;
      bossFrame.boss.hp[tick%3] = tick%2 ? 0 : sand::bullethell::bossTargetHealth(stage);
      sand::bullethell::drawBulletHell(raster, bossFrame);checkImage();
      sand::bullethell::drawBulletHell(reference, bossFrame);same(raster,reference);
      sand::bullethell::drawBulletHell(raster, bossFrame,true);counterclockwise(raster,reference);checkImage();
      sand::bullethell::drawBulletHell(raster, frame);checkImage();
    }
  }

  sand::asteroids::Frame asteroids={};asteroids.heading=-1.57f;asteroids.lives=3;
  asteroids.rockCount=1;asteroids.rocks[0]={-35,-25,.2f,3,25,{220,180,230,210,240,220,190,230,220,200}};
  Dot dot(89,81,2);dot.radius=15;
  for(int f=0;f<120;++f) {
    frame.time=f*.17f;frame.scrollY=f*7.3f;
    frame.shipX=sinf(f*.15f)*63;frame.shipY=72+cosf(f*.15f)*26;
    frame.shipAngle=-1.57f+sinf(f*.17f)*.12f;
    frame.enemies[0].y=-100+(f*3)%200;
    frame.enemies[1].angle=f*.06f;
    frame.enemies[2].hitFlash=f%4==0?255:0;
    frame.enemyCount=f%6;frame.enemyBulletCount=f%28;frame.shotCount=f%5;
    frame.particleCount=f%7;frame.shieldSeconds=f%10<4?1:0;
    frame.gameOver=f%17==0;frame.sensorPaused=f%19==0;
    sand::asteroids::drawAsteroids(raster,asteroids);checkImage();
    sand::bullethell::drawBulletHell(raster,frame);
    sand::bullethell::drawBulletHell(reference,frame);same(raster,reference);checkImage();
    // Replacement of an unpublished snapshot must also clear its geometry.
    sand::bullethell::drawBulletHell(raster,scene());
    sand::bullethell::drawBulletHell(raster,frame);same(raster,reference);checkImage();
    sand::bullethell::drawBulletHell(raster,frame,true);
    counterclockwise(raster,reference);checkImage();
    sand::bullethell::drawBulletHell(raster,scene(),true);
    sand::bullethell::drawBulletHell(raster,frame,true);
    counterclockwise(raster,reference);checkImage();
    raster.draw(&dot,1,15,Shape::Star,1);
    reference.draw(&dot,1,15,Shape::Star,1);same(raster,reference);checkImage(true);
  }

  // Counts are clamped before indexing, and invalid silhouettes stay harmless.
  frame=scene();frame.enemyCount=frame.enemyBulletCount=frame.shotCount=frame.particleCount=255;
  frame.enemies[0].x=NAN;frame.enemies[1].angle=INFINITY;
  frame.enemies[2].kind=255;frame.enemies[3].radius=255;
  frame.bullets[0].x=NAN;frame.shots[0].y=INFINITY;
  frame.scrollY=INFINITY;frame.shipX=NAN;
  frame.boss.stage=255;frame.boss.x=NAN;
  sand::bullethell::drawBulletHell(raster,frame);checkImage();
  sand::bullethell::drawBulletHell(raster,frame,true);checkImage();
  frame.boss.stage=3;frame.boss.stages=5;frame.boss.x=0;frame.boss.y=INFINITY;
  sand::bullethell::drawBulletHell(raster,frame);checkImage();
  frame.boss.y=-57;frame.boss.age=NAN;
  sand::bullethell::drawBulletHell(raster,frame);checkImage();
  printf("Bullet Hell renderer: five boss evolutions, target/morph cleanup, exact CCW rotation, AA, circular clipping, bounded counts, invalid geometry, dirty panel reconstruction, overwritten frames and 120 Asteroids/game/fluid transitions passed. Raster=%zu Frame=%zu bytes.\n",sizeof(FluidRaster),sizeof(Frame));
}
