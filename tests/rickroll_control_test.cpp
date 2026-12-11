#include "../Gravity_Sand/RickrollControl.h"
#include "../Gravity_Sand/ArcadeGames.h"
#include <assert.h>
#include <stdio.h>

using sand::rickroll::Controller;

static void chanceChecks() {
  using namespace sand::rickroll;
  static_assert(kChanceLowerInclusive == sand::arcade::kBulletHellThreshold,
                "Rickroll must start immediately after the two game ranges");
  static_assert(kChanceUpperExclusive == sand::arcade::kTetrisLowerInclusive, "Tetris follows Rickroll without overlap");
  assert(!Controller::shouldEnter(0));
  assert(!Controller::shouldEnter(kChanceLowerInclusive - 1));
  assert(Controller::shouldEnter(kChanceLowerInclusive));
  assert(Controller::shouldEnter(kChanceUpperExclusive - 1));
  assert(!Controller::shouldEnter(kChanceUpperExclusive));
  assert(!Controller::shouldEnter(UINT32_MAX));

  uint32_t random = 0x174A6F23u;
  uint32_t clips = 0, fluid = 0, asteroids = 0, bulletHell = 0, tetris = 0;
  for (uint32_t i = 0; i < 1000000u; ++i) {
    random ^= random << 13;
    random ^= random >> 17;
    random ^= random << 5;
    const auto game = sand::arcade::randomizeMode(sand::arcade::Mode::Fluid, random);
    if (Controller::shouldEnter(random)) {
      assert(game == sand::arcade::Mode::Fluid);
      ++clips;
    } else if (game == sand::arcade::Mode::Asteroids) ++asteroids;
    else if (game == sand::arcade::Mode::BulletHell) ++bulletHell;
    else if (game == sand::arcade::Mode::Tetris) ++tetris;
    else ++fluid;
  }
  assert(clips > 99000 && clips < 101000);
  assert(asteroids > 99000 && asteroids < 101000);
  assert(bulletHell > 99000 && bulletHell < 101000);
  assert(tetris > 49000 && tetris < 51000);
  assert(fluid > 648000 && fluid < 652000);
  printf("PASS Million shared draws: Rickroll %.3f%%, Asteroids %.3f%%, Bullet Hell %.3f%%, Tetris %.3f%%, fluid %.3f%%\n",
         clips / 10000.0, asteroids / 10000.0, bulletHell / 10000.0, tetris / 10000.0, fluid / 10000.0);
}

static void lifetimeChecks() {
  Controller player;
  assert(!player.active());
  assert(player.elapsedMs(98765) == 0);
  assert(!player.update(98765));
  assert(!player.stop());
  assert(player.start(100));
  assert(player.active());
  assert(player.elapsedMs(100) == 0);
  assert(player.elapsedMs(1099) == 999);
  assert(!player.update(3099));
  assert(player.elapsedMs(3099) == 2999);
  assert(player.elapsedMs(3100) == 3000);
  assert(player.elapsedMs(50000) == 3000);
  assert(player.update(3100));
  assert(!player.active());
  assert(player.elapsedMs(3100) == 0);
  assert(!player.update(3100));
  assert(!player.update(99999));

  assert(player.start(4000));
  assert(!player.start(5500));
  assert(player.elapsedMs(5500) == 1500);
  assert(!player.update(6999));
  assert(player.update(7000));
  assert(!player.active());

  assert(player.start(8000));
  assert(player.stop());
  assert(!player.stop());
  assert(!player.update(12000));
  assert(!player.active());
  assert(player.start(13000));
  assert(player.elapsedMs(13000) == 0);
  assert(player.update(18000));
  assert(!player.update(18001));
  puts("PASS Three-second expiry, delayed polling, skip, re-entry and blocked retrigger");
}

static void wrapChecks() {
  Controller player;
  const uint32_t start = UINT32_MAX - 1499u;
  assert(player.start(start));
  assert(player.elapsedMs(UINT32_MAX) == 1499);
  assert(player.elapsedMs(0) == 1500);
  assert(!player.update(1499));
  assert(player.elapsedMs(1499) == 2999);
  assert(player.update(1500));
  assert(!player.active());
  assert(!player.update(1501));
  puts("PASS millis wrap during active playback preserves exact deadline");
}

int main() {
  chanceChecks();
  lifetimeChecks();
  wrapChecks();
  return 0;
}
