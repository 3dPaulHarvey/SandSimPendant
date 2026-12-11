#include "../Gravity_Sand/RickrollOrientation.h"
#include "../Gravity_Sand/RickrollAsset.h"
#include <assert.h>
#include <stdio.h>

using sand::rickroll::Orientation;
static bool near(float a, float b, float tolerance = .0001f) {
  return fabsf(Orientation::difference(a, b)) < tolerance;
}

static void orientationChecks() {
  const float pi = Orientation::kPi;
  Orientation flat;
  assert(near(flat.angle(), -pi*.5f));
  for (uint32_t now = 1000; now < 1000000; now += 17000)
    assert(!flat.update(now, .02f, -.01f, true, now));
  assert(near(flat.angle(), -pi*.5f));
  const float xy[4][2] = {{0,1},{1,0},{0,-1},{-1,0}};
  const float expected[4] = {0,-pi*.5f,-pi,pi*.5f};
  for (int i = 0; i < 4; ++i) {
    Orientation angle;
    angle.update(1000, xy[i][0], xy[i][1], true, 1000);
    assert(near(angle.angle(), expected[i]));
    assert(fabsf(-sinf(angle.angle())-xy[i][0]) < .0001f);
    assert(fabsf(cosf(angle.angle())-xy[i][1]) < .0001f);
  }

  Orientation turn;
  uint32_t now = 1000;
  const float first = 179*pi/180, last = -179*pi/180;
  turn.update(now, -sinf(first), cosf(first), true, now);
  assert(near(turn.angle(), first));
  now += 17000;
  turn.update(now, -sinf(last), cosf(last), true, now);
  const float movement = Orientation::difference(turn.angle(), first);
  assert(movement > 0 && movement < 2*pi/180); // Short arc crosses the wrap.
  for (int i = 0; i < 100; ++i) {
    now += 17000;
    turn.update(now, -sinf(last), cosf(last), true, now);
  }
  assert(near(turn.angle(), last));
  const float held = turn.angle();
  now += 17000;
  assert(!turn.update(now, 0, 0, true, now));
  assert(turn.angle() == held);
  now += 17000;
  assert(!turn.update(now, 0, 1, false, now));
  assert(!turn.update(now, 0, 1, true, now-50001));
  assert(!turn.update(now, NAN, 1, true, now));
  assert(!turn.update(now, 1, INFINITY, true, now));
  assert(!turn.update(now, 1e30f, 1, true, now));
  assert(turn.angle() == held);
  now += 1000000;
  turn.update(now, 0, 1, true, now);
  assert(fabsf(Orientation::difference(turn.angle(), held)) < .4f);
  const float resumed = turn.angle();
  assert(!turn.update(now, 0, 1, true, now));
  assert(turn.angle() == resumed);

  Orientation wrap;
  now = UINT32_MAX-12000;
  wrap.update(now, 0, 1, true, now);
  now += 17000;
  assert(wrap.update(now, 1, 0, true, now));
  assert(wrap.angle() < 0 && wrap.angle() > -pi*.5f);
  puts("PASS Rickroll follows gravity through 360 degrees, holds flat/stale inputs, smooths shortest wrap, and survives timer wrap");
}

static void writePreview(const char *directory, const char *name, float angle) {
  char path[1024];
  snprintf(path, sizeof(path), "%s/%s.ppm", directory, name);
  FILE *file = fopen(path,"wb"); assert(file);
  fprintf(file,"P6\n240 240\n255\n");
  uint16_t strip[3840];
  assert(sand::rickroll::drawRotatedFrame(sand::rickroll::asset::kClip, 7, strip, 3840, angle,
    [&](int, int, int width, int height, const uint16_t *pixels) {
      for (int i = 0; i < width*height; ++i) {
        const uint16_t c = pixels[i];
        const uint8_t rgb[3] = {static_cast<uint8_t>(((c>>11)&31)*255/31),
          static_cast<uint8_t>(((c>>5)&63)*255/63),static_cast<uint8_t>((c&31)*255/31)};
        assert(fwrite(rgb, 1, 3, file) == 3);
      }
    }));
  fclose(file);
}

int main(int argc, char **argv) {
  orientationChecks();
  if (argc > 1) {
    writePreview(argv[1], "rickroll-left", -Orientation::kPi*.5f);
    writePreview(argv[1], "rickroll-tilted", 35*Orientation::kPi/180);
  }
}
