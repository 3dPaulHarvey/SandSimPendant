#define TETRIS_TESTING
#include "../Gravity_Sand/TetrisGame.h"
#include <assert.h>
#include <stdlib.h>
#include <initializer_list>
#include <stdio.h>
#include <string.h>
using namespace sand::tetris;
static Frame snapshot(const Game &game) { Frame f; game.fillFrame(f); return f; }
static void advance(Game &game,float duration) { for(int i=0;i<static_cast<int>(duration*120+.5f);++i)game.step(1.0f/120); }
static void shapeAndBag() {
  for(int kind=0;kind<7;++kind)for(int rotation=0;rotation<4;++rotation) {
    int count=0;for(int y=0;y<4;++y)for(int x=0;x<4;++x)count+=cell(kind,rotation,x,y);
    assert(count==4);
  }
  assert(!cell(255,0,0,0));
  for(int seed=1;seed<=100;++seed) {
    Game g;g.start(seed);const Frame f=snapshot(g);assert(f.x==(kColumns-4)/2);unsigned mask=(1u<<f.kind)|(1u<<f.next);
    for(int i=0;i<5;++i)mask|=1u<<g.testTakePiece();
    assert(mask==127);
    for(int bag=0;bag<8;++bag) { mask=0;for(int i=0;i<7;++i)mask|=1u<<g.testTakePiece();assert(mask==127); }
  }
  puts("PASS Every rotation has four cells and every seven-bag contains all seven pieces");
}
static void inputAndCollision() {
  Game g;g.start(8);g.testSetPiece(2,0,3,3);
  g.setFiring(true);g.step(1.0f/120);assert(snapshot(g).rotation==1);
  advance(g,.2f);assert(snapshot(g).rotation==1);
  g.setFiring(false);g.setFiring(true);g.step(1.0f/120);assert(snapshot(g).rotation==2);
  g.setTilt(-1,0);g.step(1.0f/120);assert(snapshot(g).x==2);
  advance(g,.1f);assert(snapshot(g).x==2);advance(g,.3f);assert(snapshot(g).x<=0);
  for(int i=0;i<30;++i)g.move(-1);
  assert(!g.move(-1));
  g.testSetPiece(0,1,-2,4);assert(g.rotate());assert(snapshot(g).x>=0);
  g.testSetPiece(1,0,3,1);g.setTilt(0,-1);advance(g,.3f);assert(snapshot(g).y>1&&g.score()>0);
  g.testSetPiece(1,0,3,kRows-2);g.setTilt(0,0);advance(g,.2f);assert(!g.testCell(4,kRows-1));
  advance(g,.2f);assert(g.testCell(4,kRows-1)==2);
  g.start(17);g.testSetPiece(0,0,3,kRows-2);
  for(int i=0;i<70;++i) { g.move(i%2 ? 1 : -1);g.step(1.0f/120); }
  int occupied=0;for(int y=0;y<kRows;++y)for(int x=0;x<kColumns;++x)occupied+=g.testCell(x,y)!=0;
  assert(occupied==4);
  puts("PASS Primary is edge-triggered; tilt repeats, wall kicks, soft-drop and delayed locking work");
}
// Recenter the same piece between observations so board width and falling do
// not hide the input's actual repeat cadence. This does not reset input state.
static int steadyMoves(float tilt, int ticks, float dt = 1.0f/120) {
  Game game; game.start(81); game.setTilt(tilt,0);
  int moves=0;
  for(int tick=0;tick<ticks;++tick) {
    game.testSetPiece(1,0,2,2);
    game.step(dt);
    const int dx=snapshot(game).x-2;
    assert(dx==0 || dx==(tilt<0 ? -1 : 1));
    moves+=dx!=0;
  }
  return moves;
}
static void linearTilt() {
  const float inputs[]={.20f,.3375f,.475f,.6125f,.75f};
  int counts[5]={};
  for(int i=0;i<5;++i) {
    const float rate=1.5f+i*1.125f;
    assert(fabsf(Game::lateralRateForTilt(inputs[i])-rate)<.00001f);
    assert(Game::lateralRateForTilt(-inputs[i])==Game::lateralRateForTilt(inputs[i]));
    counts[i]=steadyMoves(inputs[i],1200);
    assert(abs(counts[i]-(1+static_cast<int>(10*rate)))<=1);
    assert(steadyMoves(-inputs[i],1200)==counts[i]);
    // Consumption at 60, 120 and 240Hz must not change the selected speed.
    assert(abs(steadyMoves(inputs[i],600,1.0f/60)-counts[i])<=1);
    assert(abs(steadyMoves(inputs[i],2400,1.0f/240)-counts[i])<=1);
  }
  for(int i=1;i<5;++i) assert(counts[i]-counts[i-1]>=10 && counts[i]-counts[i-1]<=12);
  assert(steadyMoves(1,1200)==counts[4]);
  assert(steadyMoves(.19f,1200)==0); // Below engage never creeps from rest.
  assert(steadyMoves(-.19f,1200)==0);
  assert(Game::lateralRateForTilt(NAN)==0 && Game::lateralRateForTilt(INFINITY)==0);

  Game game; game.start(31); game.setTilt(.475f,0);
  int last=-1, intervals[8]={}, n=0;
  for(int tick=0;tick<400 && n<8;++tick) {
    game.testSetPiece(1,0,2,2);game.step(1.0f/120);
    if(snapshot(game).x!=2) {
      if(last>=0)intervals[n++]=tick-last;
      last=tick;
    }
  }
  assert(n==8);
  for(int interval:intervals)assert(interval>=31&&interval<=33);
  printf("PASS Linear lateral tilt: 10s move counts %d/%d/%d/%d/%d; no delayed hold acceleration, symmetric steering and consistent update rates\n",
    counts[0],counts[1],counts[2],counts[3],counts[4]);
}
static void neutralAndReversal() {
  Game game;game.start(41);game.testSetPiece(1,0,2,2);
  for(float x:{.199f,.162f,-.199f,-.161f,0.0f}) {
    game.setTilt(x,0);game.step(1.0f/120);assert(snapshot(game).x==2);
  }
  game.setTilt(.201f,0);game.step(1.0f/120);assert(snapshot(game).x==3);
  for(int i=0;i<24;++i) { game.setTilt(i%2?.199f:.201f,0);game.step(1.0f/120); }
  assert(snapshot(game).x==3); // Crossing engage alone cannot retrigger steps.
  game.setTilt(.18f,0);advance(game,.2f);assert(snapshot(game).x==3);
  game.setTilt(.16f,0);game.step(1.0f/120);assert(game.lateralRate()==0);
  game.setTilt(.18f,0);advance(game,.2f);assert(snapshot(game).x==3);
  game.setTilt(-.201f,0);game.step(1.0f/120);assert(snapshot(game).x==2);
  game.setTilt(.201f,0);game.step(1.0f/120);assert(snapshot(game).x==3);
  advance(game,.4f);assert(snapshot(game).x==3);
  game.setTilt(0,0);game.step(1.0f/120);
  game.setTilt(.201f,0);game.step(1.0f/120);assert(snapshot(game).x==4);
  advance(game,.1f);assert(snapshot(game).x==4); // Neutral erased stored fraction.
  game.setTilt(NAN,INFINITY);advance(game,.4f);assert(snapshot(game).x==4);
  game.start(41);assert(game.lateralRate()==0);advance(game,.3f);assert(snapshot(game).x==2);
  puts("PASS Neutral hysteresis prevents chatter; reversal steps immediately and neutral/invalid/restart clear stored lateral movement");
}
static void straightDescent() {
  // Drift that used to move sideways must keep the same column while falling,
  // both before steering and after returning from an intentional sideways move.
  for(int side:{-1,1}) for(bool steerFirst:{false,true}) {
    Game game;game.start(71);game.testSetPiece(1,0,2,0);
    if(steerFirst) { game.setTilt(side*.25f,0);game.step(1.0f/120); }
    const Frame before=snapshot(game);
    for(int tick=0;tick<120;++tick) {
      game.setTilt(side*(tick%2 ? .15f : .12f),-.65f);
      game.step(1.0f/120);
      assert(snapshot(game).x==before.x);
    }
    assert(snapshot(game).y>=before.y+3);
    assert(game.lateralRate()==0);
  }
  puts("PASS Small lateral drift keeps a boosted descent in the same column, including after steering");
}
static int fallingRows(float tilt, int ticks, float dt = 1.0f/120) {
  Game game;game.start(71);game.setTilt(0,tilt);int rows=0;
  for(int tick=0;tick<ticks;++tick) {
    game.testSetPiece(1,0,2,2,false);game.step(dt);
    const int dy=snapshot(game).y-2;assert(dy==0||dy==1);rows+=dy;
  }
  return rows;
}
static void proportionalFall() {
  Game game;game.start(71);
  const float inputs[]={-.07f,-.215f,-.36f,-.505f,-.65f};int counts[5]={};
  for(int i=0;i<5;++i) {
    const float rate=1.25f+i*.625f;
    assert(fabsf(game.fallRateForTilt(inputs[i])-rate)<.00001f);
    game.setTilt(0,inputs[i]);assert(game.fallRate()==game.fallRateForTilt(inputs[i]));
    counts[i]=fallingRows(inputs[i],1200);
    assert(abs(counts[i]-static_cast<int>(10*rate))<=1);
    assert(abs(fallingRows(inputs[i],600,1.0f/60)-counts[i])<=1);
    assert(abs(fallingRows(inputs[i],2400,1.0f/240)-counts[i])<=1);
    assert(fallingRows(-inputs[i],1200)==counts[0]);
  }
  for(float tilt:{0.0f,.01f,.07f,.35f,1.0f,-.069f,NAN,INFINITY,-INFINITY})
    assert(game.fallRateForTilt(tilt)==1.25f);
  assert(game.fallRateForTilt(-1)==3.75f);
  assert(fallingRows(-1,1200)==counts[4]);
  for(int level=1;level<=20;++level) {
    game.testSetLines(8*(level-1));const float base=game.fallRateForTilt(0);
    const float peak=game.fallRateForTilt(-1);
    assert(peak>=base&&peak<=fmaxf(base,8.0f)&&peak<=3*base);
    assert(peak<1/.045f); // Always distinctly slower than the previous soft drop.
    assert(fabsf(game.fallRateForTilt(-.36f)-(base+peak)*.5f)<.00001f);
    assert(game.fallRateForTilt(1)==base);
    if(base>=8)assert(peak==base);
  }
  game.start(71);game.testSetPiece(1,0,2,0);advance(game,.6f);assert(snapshot(game).y==0);
  game.setTilt(0,-1);advance(game,.1f);assert(snapshot(game).y==1);
  advance(game,.1f);assert(snapshot(game).y==1); // No stored-time burst after tilting.
  game.setTilt(0,1);advance(game,.3f);assert(snapshot(game).y==1);
  advance(game,.11f);assert(snapshot(game).y==2); // Opposite tilt resumes normal rate.
  game.start(71);assert(game.fallRate()==1.25f&&game.level()==1);
  printf("PASS One-way proportional fall: 10s row counts %d/%d/%d/%d/%d; bounded boost, stable update rates and no transition burst\n",
    counts[0],counts[1],counts[2],counts[3],counts[4]);
}
static void clearingAndTopOut() {
  Game g;g.start(99);g.testSetPiece(0,1,2,0);
  for(int y=kRows-4;y<kRows;++y)for(int x=0;x<kColumns;++x)if(x!=4)g.testSetCell(x,y,3);
  g.testSetCell(1,kRows-5,6);g.hardDrop();assert(snapshot(g).clearMask==(0xfu<<(kRows-4))&&g.lines()==0);
  advance(g,.25f);assert(g.lines()==4&&g.score()>=800&&g.testCell(1,kRows-1)==6);
  for(int y=0;y<kRows-1;++y)for(int x=0;x<kColumns;++x)assert(!g.testCell(x,y));
  assert(!g.gameOver());
  g.start(31);g.testSetPiece(1,0,3,-1);g.testSetCell(4,1,5);advance(g,.4f);
  assert(g.gameOver()&&g.lives()==0&&g.testCell(4,0)==0);
  const Frame before=snapshot(g);g.setFiring(true);g.setTilt(1,-1);g.hardDrop();advance(g,4);const Frame after=snapshot(g);
  assert(!memcmp(&before,&after,sizeof(Frame)));
  g.start(31);assert(!g.gameOver()&&g.score()==0&&g.lines()==0);
  puts("PASS Four-line clear flashes, compacts once and scores; top-out freezes safely and restart resets");
}
static void timingAndReplay() {
  Game a,b;a.start(55);b.start(55);
  for(int i=0;i<36000;++i) {
    if(a.gameOver()){a.start(i+1);b.start(i+1);}
    a.setTilt(sinf(i*.04f),-1);b.setTilt(sinf(i*.04f),-1);
    a.setFiring(i%53==0);b.setFiring(i%53==0);
    a.step(1.0f/120);b.step(1.0f/120);
    const Frame fa=snapshot(a),fb=snapshot(b);assert(!memcmp(&fa,&fb,sizeof(Frame)));
    for(int y=0;y<kRows;++y)for(int x=0;x<kColumns;++x)assert(fa.board[y][x]<=7);
  }
  const Frame before=snapshot(a);a.step(NAN);a.step(INFINITY);a.step(-1);const Frame after=snapshot(a);assert(!memcmp(&before,&after,sizeof(Frame)));
  a.start(91);a.step(100);assert(snapshot(a).time<.101f);
  puts("PASS Five minutes of seeded replay stays deterministic and bounded; invalid/long time steps are safe");
}
int main(){shapeAndBag();inputAndCollision();linearTilt();neutralAndReversal();straightDescent();proportionalFall();clearingAndTopOut();timingAndReplay();printf("Tetris model passed. Game=%zuB Frame=%zuB\n",sizeof(Game),sizeof(Frame));}
