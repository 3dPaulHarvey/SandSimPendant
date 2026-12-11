#include "../Gravity_Sand/FluidRenderer.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

using sand::render::Dot;
using sand::render::FluidRaster;
using sand::render::MorphFrame;
using sand::render::Options;
using sand::render::PixelRect;
using sand::render::Shape;

static FluidRaster raster;
static uint8_t panel[240 * 240];

// A newly constructed raster has no stale picture in either buffer. Comparing
// it with the long-lived renderer detects trails caused by partial clearing,
// including draws that replace an uncommitted snapshot and clipping changes.
static void compareFresh(const Dot *dots, int count, float radius, Shape shape,
                         float clipRadius, const MorphFrame &morph) {
  FluidRaster *fresh = new FluidRaster;
  fresh->setClipCircle(clipRadius);
  fresh->draw(dots, count, radius, shape, 3, morph);
  raster.draw(dots, count, radius, shape, 3, morph);
  for (int y = 0; y < 240; ++y)
    assert(memcmp(raster.row(y), fresh->row(y), 240) == 0);
  delete fresh;
}

static void repaint() {
  raster.planPixels(Options(1, 4, 3), [&](const PixelRect &rect) {
    for (int y = rect.y; y < rect.y + rect.h; ++y)
      memcpy(panel + y * 240 + rect.x, raster.row(y) + rect.x, rect.w);
  });
  for (int y = 0; y < 240; ++y)
    assert(memcmp(panel + y * 240, raster.row(y), 240) == 0);
  raster.commit();
}

int main() {
  Dot dots[8];
  float clipRadius = 117.5f;
  raster.setClipCircle(clipRadius);
  for (int frame = 0; frame < 160; ++frame) {
    if (frame % 23 == 0) {
      clipRadius = clipRadius > 0 ? 0 : 117.5f;
      raster.setClipCircle(clipRadius);
    }
    const Shape shape = static_cast<Shape>(frame % 4);
    const float radius = 3.5f + (frame % 7) * 5.0f;
    for (int i = 0; i < 8; ++i) {
      // Alternate distant upper/lower pictures so the reused buffer differs
      // substantially from the most recently committed picture.
      dots[i] = Dot(13.25f + i * 30, frame % 2 ? 208.5f : 24.25f,
                    static_cast<uint8_t>(i), (i - 4) * 70.0f, (frame % 3) * 60.0f);
      dots[i].y += (i % 3) * 5.0f;
      dots[i].impactX = dots[i].impactY = 1;
      dots[i].impactScale = 0.75f;
      dots[i].impactWeight = frame % 5 ? 0 : 0.8f;
    }
    MorphFrame morph;
    morph.active = frame % 3 == 0;
    morph.from = shape;
    morph.to = static_cast<Shape>((frame + 1) % 4);
    morph.oddFrom = Shape::Star;
    morph.oddTo = Shape::Circle;
    morph.progress = static_cast<uint16_t>((frame * 997u) % 65536u);
    const int count = frame % 9;
    compareFresh(dots, count, radius, shape, clipRadius, morph);
    // Exact cached snapshots must preserve the same picture and its masks.
    compareFresh(dots, count, radius, shape, clipRadius, morph);
    if (frame % 4 == 0) {
      for (int i = 0; i < 8; ++i) dots[i].y = 90.75f + i * 3;
      compareFresh(dots, 8, radius, shape, clipRadius, morph);
    }
    if (frame % 13 == 0)
      compareFresh(nullptr, 0, radius, shape, clipRadius, morph);
    if (frame % 17 == 0)
      compareFresh(dots, 8, -1, shape, clipRadius, morph);
    repaint();
  }
  puts("Reused raster buffers match fresh pictures through movement, removal, clipping, and morphs.");
}
