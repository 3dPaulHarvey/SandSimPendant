// Desktop-only bridge: the browser uses the firmware engine and raster unchanged.
#define BULLET_HELL_TESTING
#include "../../Gravity_Sand/BulletHellGame.h"
#include "../../Gravity_Sand/BulletHellRenderer.h"
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static sand::bullethell::Game game;
static sand::render::FluidRaster raster;
static unsigned char pixels[240 * 240 * 4];

int main() {
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  raster.setClipCircle(117.5f);
  game.start(7193, 1);
  game.setTiltFire(false);
  float x, y, dt;
  int fire, shield, restart, bossEncounter, bossForm, bomb;
  while (std::scanf("%f %f %f %d %d %d %d %d %d", &x, &y, &dt, &fire, &shield, &restart,
      &bossEncounter, &bossForm, &bomb) == 9) {
    if (restart) { game.start(7193, 1); game.setTiltFire(false); }
    if (bossEncounter > 0) { game.testClearWorld(); game.testStartEncounter(bossEncounter); }
    if (bossForm > 0) game.testSetBossStage(bossForm);
    game.setInvulnerable(shield != 0);
    game.setTilt(x, y);
    game.setFiring(fire != 0);
    if (bomb) game.bomb();
    game.step(dt);
    sand::bullethell::Frame frame = {};
    game.fillFrame(frame);
    sand::bullethell::drawBulletHell(raster, frame);
    for (int row = 0; row < 240; ++row) for (int col = 0; col < 240; ++col) {
      const uint16_t color = sand::asteroids::composite(raster.pixel(col, row));
      const int offset = (row * 240 + col) * 4;
      pixels[offset] = ((color >> 11) & 31) * 255 / 31;
      pixels[offset + 1] = ((color >> 5) & 63) * 255 / 63;
      pixels[offset + 2] = (color & 31) * 255 / 31;
      pixels[offset + 3] = 255;
    }
    std::printf("{\"x\":%.4f,\"y\":%.4f,\"time\":%.4f,\"score\":%lu,\"shots\":%u,"
                "\"firing\":%s,\"over\":%s,\"arc\":%.4f,\"boost\":%.3f,"
                "\"kills\":%lu,\"bossStage\":%u,\"bossStages\":%u,\"bossHp\":[%u,%u,%u],"
                "\"bosses\":%lu,\"enemyBullets\":%u,\"bossX\":%.3f,\"bossY\":%.3f,\"morph\":%.3f}\n",
                game.shipX(), game.shipY(), game.time(),
                static_cast<unsigned long>(game.score()), game.shotCount(),
                game.firing() ? "true" : "false", game.gameOver() ? "true" : "false",
                sand::bullethell::kMaxArcAngle, game.travelBoost(),
                static_cast<unsigned long>(game.stats().kills), game.bossStage(), game.bossStages(),
                game.boss().hp[0], game.boss().hp[1], game.boss().hp[2],
                static_cast<unsigned long>(game.stats().bosses), game.enemyBulletCount(),
                game.boss().x, game.boss().y, game.boss().morph);
    if (std::fwrite(pixels, 1, sizeof(pixels), stdout) != sizeof(pixels)) return 1;
    std::fflush(stdout);
    raster.commit();
  }
}
