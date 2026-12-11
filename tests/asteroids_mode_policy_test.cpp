#include "../Gravity_Sand/AsteroidsModePolicy.h"
#include <assert.h>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <stdio.h>

using namespace sand::asteroids;

int main() {
  assert(randomizeAction(false,0)==RandomizeAction::EnterGame);
  assert(randomizeAction(false,kEntryThreshold-1)==RandomizeAction::EnterGame);
  assert(randomizeAction(false,kEntryThreshold)==RandomizeAction::Fluid);
  assert(randomizeAction(false,UINT32_MAX)==RandomizeAction::Fluid);
  // Consecutive calls can both enter; no hidden every-tenth-press state.
  assert(randomizeAction(false,0)==RandomizeAction::EnterGame);
  assert(randomizeAction(false,0)==RandomizeAction::EnterGame);
  printf("PASS Randomize uses an independent approximately 10%% chance with exact boundaries\n");

  const uint32_t rolls[]={0,kEntryThreshold-1,kEntryThreshold,UINT32_MAX};
  for(uint32_t roll:rolls) assert(randomizeAction(true,roll)==RandomizeAction::ExitGame);
  printf("PASS Randomize from Asteroids always exits without immediately re-entering\n");

  uint32_t state=0x174A6F23u;
  int entries=0,streak=0,longestGap=0;
  for(int i=0;i<1000000;++i) {
    state^=state<<13; state^=state>>17; state^=state<<5;
    if(randomizeAction(false,state)==RandomizeAction::EnterGame) { ++entries; streak=0; }
    else if(++streak>longestGap)longestGap=streak;
  }
  assert(entries>99000 && entries<101000);
  assert(longestGap>10);
  printf("PASS Seeded million-roll frequency: %d entries (%.3f%%), longest gap %d\n",
         entries,entries/10000.0,longestGap);

  for(float x: {0.0f,0.05f,-0.05f,0.10f,-0.10f,.18f,-.22f,.65f}) {
    const auto tilt=tiltFromGravity(x,0);
    assert(std::fabs(tilt.x-x/.65f)<.00001f && tilt.y==0);
  }
  const auto diagonal=tiltFromGravity(.39f,.52f);
  assert(std::fabs(diagonal.x-.6f)<.00001f && std::fabs(diagonal.y-.8f)<.00001f);
  const auto saturated=tiltFromGravity(-2.0f,0);
  assert(saturated.x==-1 && saturated.y==0);
  for(float invalid: {std::numeric_limits<float>::quiet_NaN(),
                      std::numeric_limits<float>::infinity(),
                      std::numeric_limits<float>::max()}) {
    const auto tilt=tiltFromGravity(invalid,invalid);
    assert(tilt.x==0 && tilt.y==0);
  }
  printf("PASS Gravity mapping preserves raw radial tilt for game-owned hysteresis and reaches full scale at 0.65g\n");
  printf("DONE 4 Asteroids mode-policy checks passed.\n");
}
