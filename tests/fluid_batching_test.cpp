#include "../Gravity_Sand/FluidRenderer.h"
#include "../Gravity_Sand/FluidBackground.h"
#include "../Gravity_Sand/FluidMorphControl.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

using namespace sand::render;

static FluidRaster raster;
static FluidBackground background;
static uint16_t configuredPanel[240 * 240], legacyPanel[240 * 240];
static unsigned frameNumber = 0, configuredWindows = 0, legacyWindows = 0;

static const Options configured(sand::config::kRenderMergeGapCells,
    sand::config::kRenderBandRows, sand::config::kRenderMergeOverdrawCells);
static const Options legacy(1, 4, 3);

static bool visible(int x, int y) {
  for (int yy = y; yy < y + 4; ++yy)
    for (int xx = x; xx < x + 4; ++xx) {
      const uint8_t color = raster.pixel(xx, yy);
      if (!color || (color & 3)) return true;
    }
  return false;
}

static unsigned transfer(const Options &options, uint16_t *panel) {
  unsigned windows = 0;
  raster.planPixels(options, [&](const PixelRect &rect) {
    assert(rect.w && rect.h && rect.x + rect.w <= 240 && rect.y + rect.h <= 240);
    assert(rect.h <= FluidRaster::kTileSize * options.maxBandRows);
    assert(rect.w * rect.h <= 240 * FluidRaster::kTileSize * options.maxBandRows);
    ++windows;
    for (int y = rect.y; y < rect.y + rect.h; ++y)
      for (int x = rect.x; x < rect.x + rect.w; ++x)
        panel[y * 240 + x] = background.composite(raster.pixel(x, y), x, y);
  });
  return windows;
}

static void repaint() {
  background.prepare(static_cast<uint8_t>((frameNumber / 37) % sand::palette::kCount),
      0xBA7C1234u + frameNumber / 53, frameNumber * 17, 64, visible,
      [](int x, int y, int width, int height) { raster.invalidate(x, y, width, height); });
  if (frameNumber % 19 == 0) raster.invalidateColors();
  if (frameNumber % 29 == 0) raster.invalidate(-2, 237, 12, 8);
  configuredWindows += transfer(configured, configuredPanel);
  legacyWindows += transfer(legacy, legacyPanel);
  assert(memcmp(configuredPanel, legacyPanel, sizeof(configuredPanel)) == 0);
  for (int y = 0; y < 240; ++y)
    for (int x = 0; x < 240; ++x)
      assert(configuredPanel[y * 240 + x] == background.composite(raster.pixel(x, y), x, y));
  raster.commit();
  ++frameNumber;
}

static void render(Shape shape, const MorphFrame &morph, unsigned movement) {
  const Shape odd = morph.active ? morph.oddFrom :
      static_cast<Shape>((static_cast<unsigned>(shape) + 1) % 4);
  Dot dots[] = {
    {77.25f + movement * 0.03125f, 101.5f, 0, 240, -70},
    {95.5f, 110.25f, 1, -310, 90},
    {-5.25f, 120.5f, 2, 420, 0},
    {225.5f, 160.25f, 3, 0, 500},
    {120.25f, 235.5f, 4, -150, -300}
  };
  dots[1].shape = odd;
  dots[3].impactX = 1; dots[3].impactY = -0.5f;
  dots[3].impactScale = 0.65f; dots[3].impactWeight = 0.75f;
  raster.draw(dots, 5, 17.5f, shape, 3, morph);
  repaint();
  if (movement % 11 == 0) {
    raster.draw(dots, 5, 17.5f, shape, 3, morph); // cache hit with fresh background changes
    repaint();
  }
}

int main() {
  for (int clipped = 0; clipped < 2; ++clipped) {
    raster.setClipCircle(clipped ? 117.5f : 0);
    for (int from = 0; from < 4; ++from) for (int to = 0; to < 4; ++to) {
      if (from == to) continue;
      MorphFrame morph;
      morph.active = true;
      morph.from = static_cast<Shape>(from); morph.to = static_cast<Shape>(to);
      morph.oddFrom = static_cast<Shape>((from + 1) % 4);
      morph.oddTo = static_cast<Shape>((to + 1) % 4);
      for (int tick = 0; tick <= 16; ++tick) {
        morph.progress = static_cast<uint16_t>(tick * 65535u / 16);
        render(morph.from, morph, tick);
      }
      raster.draw(nullptr, 0, 17.5f); // erase previous footprints between populations
      repaint();
    }
  }

  MorphControl morph;
  assert(morph.start(Shape::Circle, Shape::Triangle, Shape::Star, 1000));
  for (unsigned elapsed = 0; elapsed <= 500; elapsed += 20) {
    if (elapsed == 120) assert(morph.start(Shape::Circle, Shape::Triangle, Shape::Square, 1120));
    if (elapsed == 240) assert(morph.start(Shape::Circle, Shape::Triangle, Shape::Triangle, 1240));
    if (elapsed == 360) assert(morph.start(Shape::Circle, Shape::Triangle, Shape::Circle, 1360));
    morph.update(1000 + elapsed);
    render(Shape::Circle, morph.frame(), elapsed);
  }
  assert(morph.update(1960));
  render(morph.frame().to, morph.frame(), 960);
  raster.draw(nullptr, 0, 17.5f); repaint();
  raster.draw(nullptr, 0, 17.5f); repaint();
  printf("Configured batching (%d,%d,%d): %u frames match legacy RGB565 replay; windows %u vs %u.\n",
      configured.mergeGapCells, configured.maxBandRows, configured.mergeOverdrawCells,
      frameNumber, configuredWindows, legacyWindows);
}
