// Isolated host experiment: neighbor discovery and size-aware contact math.
// This is NOT a heterogeneous version of the production fluid solver.
#include "../../Gravity_Sand/SandSimulation.h"
#include <algorithm>
#include <assert.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

struct Body { float x,y,r; };
struct Frame { Body bodies[120]; int count; };
struct Result { unsigned candidates=0,pairs=0; float weight=0,penetration=0; };
static volatile float consume=0;
static float maxRadius(const Frame &f) {
  float radius=0;
  for(int i=0;i<f.count;++i) radius=std::max(radius,f.bodies[i].r);
  return radius;
}

template<bool Mixed> static Result kernel(const Frame &f, bool *hits=nullptr) {
  const float support=Mixed ? 6*maxRadius(f):36;
  const float inverse=1/support;
  const int bins=int(240/support)+1;
  int head[17*17], next[120];
  std::fill(head,head+bins*bins,-1);
  for(int i=0;i<f.count;++i) {
    const int bin=int(f.bodies[i].y*inverse)*bins+int(f.bodies[i].x*inverse);
    next[i]=head[bin];head[bin]=i;
  }
  Result result;
  for(int i=0;i<f.count;++i) {
    const Body &a=f.bodies[i];
    const int bx=int(a.x*inverse),by=int(a.y*inverse);
    for(int y=std::max(0,by-1);y<=std::min(bins-1,by+1);++y)
      for(int x=std::max(0,bx-1);x<=std::min(bins-1,bx+1);++x)
        for(int j=head[y*bins+x];j>=0;j=next[j]) {
          if(j<=i)continue;
          ++result.candidates;
          const Body &b=f.bodies[j];
          const float dx=b.x-a.x,dy=b.y-a.y,d2=dx*dx+dy*dy;
          const float reach=Mixed ? 3*(a.r+b.r):36;
          if(d2>=reach*reach)continue;
          ++result.pairs;
          if(hits)hits[i*120+j]=true;
          const float distance=std::sqrt(d2),q=1-distance/reach;
          result.weight+=q*q+q*q*q;
          const float minDistance=Mixed ? .9f*(a.r+b.r):10.8f;
          if(distance<minDistance)result.penetration+=minDistance-distance;
        }
  }
  return result;
}

static Frame makeFrame(int count, bool settled, int tick, float spread) {
  Frame f;f.count=count;
  float sumSquared=0;
  for(int i=0;i<count;++i) {
    const float u=((i*37)%101)/100.0f;
    f.bodies[i].r=6*(1+spread*(2*u-1));
    sumSquared+=f.bodies[i].r*f.bodies[i].r;
  }
  const float normalize=6/std::sqrt(sumSquared/count);
  for(int i=0;i<count;++i) {
    Body &b=f.bodies[i];b.r*=normalize;
    if(settled) {
      b.x=45+(i%12)*13.1f+tick*.013f;
      b.y=158+(i/12)*6.7f;
      const float dx=b.x-119.5f,dy=b.y-119.5f,len=std::sqrt(dx*dx+dy*dy);
      const float bound=117-b.r;
      if(len>bound){b.x=119.5f+dx*bound/len;b.y=119.5f+dy*bound/len;}
    } else {
      const float angle=i*2.39996323f+tick*.009f;
      const float distance=101*std::sqrt((i+.5f)/count);
      b.x=119.5f+std::cos(angle)*distance;
      b.y=119.5f+std::sin(angle)*distance;
    }
  }
  return f;
}

template<bool Mixed> static void verify(const Frame &f) {
  bool hits[120*120]={};
  const Result result=kernel<Mixed>(f,hits);
  unsigned pairs=0;
  for(int i=0;i<f.count;++i)for(int j=i+1;j<f.count;++j){
    const float dx=f.bodies[j].x-f.bodies[i].x,dy=f.bodies[j].y-f.bodies[i].y;
    const float reach=Mixed?3*(f.bodies[i].r+f.bodies[j].r):36;
    const bool expected=dx*dx+dy*dy<reach*reach;
    assert(hits[i*120+j]==expected);
    pairs+=expected;
  }
  assert(result.pairs==pairs);
}

template<bool Mixed> static double timeKernel(const std::vector<Frame> &frames) {
  const int repeat=350;
  float checksum=0;
  const auto began=std::chrono::steady_clock::now();
  for(int n=0;n<repeat;++n)for(const Frame &f:frames){
    const Result r=kernel<Mixed>(f);
    checksum+=r.weight+r.penetration+r.pairs*.001f;
  }
  const auto ended=std::chrono::steady_clock::now();
  consume=checksum;
  return std::chrono::duration<double,std::micro>(ended-began).count()/(repeat*frames.size());
}

static double fullUniform(int count) {
  static sand::Simulation simulation;
  assert(simulation.configurePacked(2.4f,count,0x12345u));
  for(int n=0;n<300;++n)simulation.step(.25f,.8f,1.0f/240);
  const auto began=std::chrono::steady_clock::now();
  for(int n=0;n<1600;++n)simulation.step(.25f,.8f,1.0f/240);
  const auto ended=std::chrono::steady_clock::now();
  consume=simulation.particle(count-1).x;
  return std::chrono::duration<double,std::micro>(ended-began).count()/1600;
}

int main() {
  puts("count,layout,radius_spread,uniform_kernel_us,mixed_kernel_us,kernel_change_pct,uniform_candidates,mixed_candidates,uniform_neighbors,mixed_neighbors");
  for(int count:{24,60,120})for(bool settled:{false,true})for(float spread:{0.25f,0.5f}){
    std::vector<Frame> uniform,mixed;
    for(int tick=0;tick<16;++tick){
      uniform.push_back(makeFrame(count,settled,tick,0));
      mixed.push_back(makeFrame(count,settled,tick,spread));
      verify<false>(uniform.back());verify<true>(mixed.back());
    }
    std::vector<double> a,b;
    for(int pass=0;pass<5;++pass){
      if(pass&1){b.push_back(timeKernel<true>(mixed));a.push_back(timeKernel<false>(uniform));}
      else {a.push_back(timeKernel<false>(uniform));b.push_back(timeKernel<true>(mixed));}
    }
    std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
    unsigned ac=0,bc=0,ap=0,bp=0;
    for(int tick=0;tick<16;++tick){const auto x=kernel<false>(uniform[tick]),y=kernel<true>(mixed[tick]);ac+=x.candidates;bc+=y.candidates;ap+=x.pairs;bp+=y.pairs;}
    printf("%d,%s,%.2f,%.3f,%.3f,%+.1f,%.1f,%.1f,%.1f,%.1f\n",count,settled?"settled":"scattered",spread,a[2],b[2],(b[2]/a[2]-1)*100,ac/16.0,bc/16.0,ap/16.0,bp/16.0);
  }
  for(int count:{24,60,120})printf("UNIFORM_SOLVER count=%d us/step=%.3f\n",count,fullUniform(count));
  puts("Verified all binned candidate sets against brute force. Host CPU only; mixed test is neighbor/contact math, NOT a complete fluid simulation or device FPS.");
}
