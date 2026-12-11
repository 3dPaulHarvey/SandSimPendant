// Native CPU/dirty-transfer proxy. ESP32 timing must still be measured on-board.
#include "../Gravity_Sand/FluidRenderer.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>

using namespace sand::render;
using Clock = std::chrono::steady_clock;
static FluidRaster raster;
static volatile uint32_t checksum;
struct Sample { double rasterUs, planComposeUs, pixels, windows, ringPixels; };

static Sample run(int count, Shape shape, int mode, bool still) {
  Dot dots[120];
  Sample total = {};
  for(int frame=0;frame<361;++frame) {
    const float time=still ? 0 : frame/60.0f;
    for(int i=0;i<count;++i) {
      const float angle=i*2.39996323f+time*.35f;
      const float distance=15+(i%9)*10;
      dots[i]=Dot(119.5f+cosf(angle)*distance,119.5f+sinf(angle)*distance,
                  static_cast<uint8_t>(i%5));
      dots[i].radius=4+(i*7%17);
      dots[i].shape=shape;
      dots[i].angle=angle;
    }
    const uint8_t alpha=mode==0 ? 0 : mode==1 ? 128 :
      static_cast<uint8_t>((frame%120 <60 ? frame%120 :120-frame%120)*2);
    const auto a=Clock::now();
    raster.draw(dots,count,12,Shape::Circle,1,MorphFrame(),alpha);
    const auto b=Clock::now();
    unsigned pixels=0, windows=0, rings=0;
    raster.planPixels(Options(0,4,0),[&](const PixelRect &rect) {
      pixels+=rect.w*rect.h; ++windows;
      for(int y=rect.y;y<rect.y+rect.h;++y)for(int x=rect.x;x<rect.x+rect.w;++x) {
        const uint8_t encoded=raster.pixel(x,y), base=FluidRaster::basePixel(encoded);
        const uint16_t rgb=base ? FluidRaster::shade(static_cast<uint16_t>(0x1234+((base-1)>>2)*0x183),((base-1)&3)+1):0x0841;
        checksum+=FluidRaster::blendOverlay(rgb,encoded,alpha);
        rings+=FluidRaster::overlayCoverage(encoded)>0;
      }
    });
    raster.commit();
    const auto c=Clock::now();
    if(frame) {
      total.rasterUs+=std::chrono::duration<double,std::micro>(b-a).count();
      total.planComposeUs+=std::chrono::duration<double,std::micro>(c-b).count();
      total.pixels+=pixels; total.windows+=windows; total.ringPixels+=rings;
    }
  }
  total.rasterUs/=360; total.planComposeUs/=360; total.pixels/=360; total.windows/=360; total.ringPixels/=360;
  return total;
}

int main() {
  raster.setClipCircle(117.5f);
  std::puts("count,shape,motion,overlay,raster_us,plan_compose_us,pixels,windows,ring_pixels");
  for(int count : {36,60}) for(Shape shape : {Shape::Circle,Shape::Star}) {
    std::vector<Sample> samples[3];
    for(int round=0;round<5;++round)for(int modeIndex=0;modeIndex<3;++modeIndex) {
      const int mode=round%2 ? 2-modeIndex : modeIndex;
      samples[mode].push_back(run(count,shape,mode,false));
    }
    for(int mode=0;mode<3;++mode) {
      auto &rows=samples[mode];
      std::sort(rows.begin(),rows.end(),[](const Sample&a,const Sample&b){return a.rasterUs+a.planComposeUs<b.rasterUs+b.planComposeUs;});
      const Sample &s=rows[2];
      std::printf("%d,%s,moving,%s,%.3f,%.3f,%.1f,%.2f,%.1f\n",count,shapeName(shape),mode==0?"off":mode==1?"hold":"fade",s.rasterUs,s.planComposeUs,s.pixels,s.windows,s.ringPixels);
    }
  }
  for(int mode=0;mode<3;++mode) {
    const Sample s=run(36,Shape::Circle,mode,true);
    std::printf("36,circle,still,%s,%.3f,%.3f,%.1f,%.2f,%.1f\n",mode==0?"off":mode==1?"hold":"fade",s.rasterUs,s.planComposeUs,s.pixels,s.windows,s.ringPixels);
  }
}
