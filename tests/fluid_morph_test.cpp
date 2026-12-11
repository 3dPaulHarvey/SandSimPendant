#include "../Gravity_Sand/FluidRenderer.h"

#include <assert.h>
#include <float.h>
#include <stdio.h>
#include <string.h>

using sand::render::Dot;
using sand::render::FluidRaster;
using sand::render::MorphFrame;
using sand::render::Options;
using sand::render::PixelRect;
using sand::render::Shape;
using sand::render::ShapeVertex;
using sand::render::kMorphVertexCount;

static FluidRaster raster, reference;
static uint8_t panel[240 * 240];

static int repaint() {
  int windows = 0;
  raster.planPixels(Options(1, 4, 3), [&](const PixelRect &rect) {
    assert(rect.w && rect.h && rect.x + rect.w <= 240 && rect.y + rect.h <= 240);
    assert(rect.h <= 16);
    ++windows;
    for (int y = rect.y; y < rect.y + rect.h; ++y)
      memcpy(panel + y * 240 + rect.x, raster.row(y) + rect.x, rect.w);
  });
  for (int y = 0; y < 240; ++y)
    assert(memcmp(panel + y * 240, raster.row(y), 240) == 0);
  raster.commit();
  return windows;
}

static Shape alternate(Shape shape) {
  return static_cast<Shape>((static_cast<int>(shape) + 1) % 4);
}

static MorphFrame transition(Shape from, Shape to, uint16_t progress) {
  MorphFrame morph;
  morph.active = true;
  morph.from = from; morph.to = to;
  morph.oddFrom = alternate(from); morph.oddTo = alternate(to);
  morph.progress = progress;
  return morph;
}

static float cross(const ShapeVertex &a, const ShapeVertex &b, const ShapeVertex &c) {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

static bool crosses(const ShapeVertex &a, const ShapeVertex &b,
                    const ShapeVertex &c, const ShapeVertex &d) {
  return cross(a, b, c) * cross(a, b, d) < -0.00000001f &&
         cross(c, d, a) * cross(c, d, b) < -0.00000001f;
}

static void geometryForEveryPair() {
  ShapeVertex outline[kMorphVertexCount];
  for (int a = 0; a < 4; ++a) {
    const Shape from = static_cast<Shape>(a);
    const auto polygon = sand::render::shapePolygon(from);
    const ShapeVertex *source = sand::render::morphOutline(from);
    for (int corner = 0; corner < polygon.count; ++corner) {
      bool retained = false;
      for (int point = 0; point < kMorphVertexCount; ++point)
        if (fabsf(source[point].x - polygon.vertices[corner].x) < 0.000001f &&
            fabsf(source[point].y - polygon.vertices[corner].y) < 0.000001f) retained = true;
      assert(retained);
    }
    for (int b = 0; b < 4; ++b) {
      if (a == b) continue;
      const Shape to = static_cast<Shape>(b);
      const ShapeVertex *destination = sand::render::morphOutline(to);
      for (int frame = 0; frame <= 20; ++frame) {
        const uint16_t progress = static_cast<uint16_t>(frame * 65535u / 20);
        sand::render::blendMorphOutline(from, to, progress, outline);
        float doubleArea = 0;
        for (int i = 0; i < kMorphVertexCount; ++i) {
          const ShapeVertex &point = outline[i], &next = outline[(i + 1) % kMorphVertexCount];
          assert(isfinite(point.x) && isfinite(point.y));
          assert(point.x * point.x + point.y * point.y <= 1.000001f);
          assert(fabsf(source[i].x * destination[i].y - source[i].y * destination[i].x) < 0.000001f);
          doubleArea += point.x * next.y - point.y * next.x;
          for (int j = i + 2; j < kMorphVertexCount; ++j) {
            if (i == 0 && j == kMorphVertexCount - 1) continue;
            assert(!crosses(point, next, outline[j], outline[(j + 1) % kMorphVertexCount]));
          }
        }
        assert(doubleArea > 1.5f);
      }
    }
  }
  puts("All 12 morph pairs retain corners, stay bounded, and remain simple polygons.");
}

static void exactEndpointsAndCache() {
  Dot dots[] = {{45.25f, 45.5f, 0}, {130.25f, 45.5f, 1, 400, -180},
                {45.5f, 140.25f, 2}, {130.5f, 140.25f, 3, -100, 250}};
  dots[3].impactX = 1; dots[3].impactY = 1;
  dots[3].impactScale = 0.7f; dots[3].impactWeight = 0.8f;
  for (int a = 0; a < 4; ++a) for (int b = 0; b < 4; ++b) {
    if (a == b) continue;
    const Shape from = static_cast<Shape>(a), to = static_cast<Shape>(b);
    dots[2].shape = dots[3].shape = alternate(from);
    const Dot original[4] = {dots[0], dots[1], dots[2], dots[3]};
    for (int endpoint = 0; endpoint < 2; ++endpoint) {
      const MorphFrame morph = transition(from, to, endpoint ? 65535 : 0);
      raster.draw(dots, 4, 20, from, 3, morph);
      repaint();
      Dot expected[] = {dots[0], dots[1], dots[2], dots[3]};
      if (endpoint) expected[2].shape = expected[3].shape = alternate(to);
      reference.draw(expected, 4, 20, endpoint ? to : from, 3);
      for (int y = 0; y < 240; ++y)
        assert(memcmp(raster.row(y), reference.row(y), 240) == 0);
      reference.commit();
      raster.draw(dots, 4, 20, from, 3, morph);
      assert(repaint() == 0);
    }
    const uint16_t progress[] = {0, 10000, 32768, 50000, 65535};
    for (uint16_t amount : progress) {
      const MorphFrame morph = transition(from, to, amount);
      raster.draw(dots, 4, 20, from, 3, morph);
      assert(repaint() > 0); // Shape progress alone invalidates stationary centers.
      raster.draw(dots, 4, 20, from, 3, morph);
      assert(repaint() == 0);
    }
    assert(memcmp(dots, original, sizeof(dots)) == 0);
    // Leave morph mode and retain exactly the completed specialized outlines.
    dots[2].shape = dots[3].shape = alternate(to);
    raster.draw(dots, 4, 20, to, 3);
    assert(repaint() == 0);
  }
  puts("Morph endpoints equal existing renderers exactly; progress repaints and idle cache resumes.");
}

static void completeMorphIdentity() {
  Dot dots[] = {{70, 110, 0}, {170, 110, 4}};
  dots[1].shape = Shape::Star;
  MorphFrame morph = transition(Shape::Circle, Shape::Square, 32768);
  morph.oddFrom = Shape::Star; morph.oddTo = Shape::Triangle;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); repaint();
  morph.to = Shape::Triangle;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph.oddTo = Shape::Square;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph.oddFrom = Shape::Square;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph.from = Shape::Square;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph = transition(Shape::Circle, Shape::Square, 32768);
  morph.oddFrom = Shape::Star; morph.oddTo = Shape::Triangle;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph.active = false;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  for (int field = 0; field < 4; ++field) {
    MorphFrame invalid = transition(Shape::Circle, Shape::Square, 32768);
    if (field == 0) invalid.from = Shape::Count;
    if (field == 1) invalid.to = static_cast<Shape>(255);
    if (field == 2) invalid.oddFrom = Shape::Count;
    if (field == 3) invalid.oddTo = static_cast<Shape>(255);
    raster.draw(dots, 2, 25, Shape::Circle, 1, invalid);
    assert(repaint() == 0); // Malformed morph falls back to normal silhouettes.
  }
  puts("Every morph identity field participates in cache invalidation; malformed frames fall back safely.");
}

static void clippingDeformationAndErase() {
  Dot dots[] = {{0, 0, 0, 600, 600}, {239, 239, 1, -600, 600},
                {-15, 120, 2, 600, 0}, {224, 120, 3, 0, 600},
                {120, 224, 4, 450, -450}, {NAN, 0, 5}, {FLT_MAX, 0, 6}};
  dots[4].impactX = 1; dots[4].impactY = 1;
  dots[4].impactScale = 0.65f; dots[4].impactWeight = 1;
  const uint16_t progress[] = {1, 32768, 65534};
  for (int clip = 0; clip < 2; ++clip) {
    raster.setClipCircle(clip ? 117.5f : 0);
    for (int a = 0; a < 4; ++a) for (int b = 0; b < 4; ++b) {
      if (a == b) continue;
      const Shape from = static_cast<Shape>(a), to = static_cast<Shape>(b);
      dots[4].shape = alternate(from);
      for (uint16_t amount : progress) {
        const MorphFrame morph = transition(from, to, amount);
        raster.draw(dots, 7, FluidRaster::kMaxDotRadius, from, 3, morph);
        repaint();
        if (clip)
          for (int y = 0; y < 240; ++y) for (int x = 0; x < 240; ++x) {
            const float dx = x - 119.5f, dy = y - 119.5f;
            if (dx * dx + dy * dy > 117.5f * 117.5f) assert(!raster.pixel(x, y));
          }
      }
    }
    raster.draw(nullptr, 0, 10);
    assert(repaint() > 0);
    for (int y = 0; y < 240; ++y) for (int x = 0; x < 240; ++x) assert(!raster.pixel(x, y));
  }
  puts("Maximum-size stretched/impacted morphs clip safely and erase without stale pixels.");
}

static MorphFrame retarget(const MorphFrame &previous, Shape target) {
  MorphFrame next = previous;
  sand::render::captureMorphWeights(previous, next.fromWeights, next.oddFromWeights);
  next.blendedSource = true;
  next.to = target;
  const int offset = (static_cast<int>(previous.oddFrom) - static_cast<int>(previous.from) + 4) % 4;
  next.oddTo = static_cast<Shape>((static_cast<int>(target) + offset) % 4);
  next.progress = 0;
  return next;
}

static void repeatedRetargetsStayContinuous() {
  raster.setClipCircle(117.5f);
  Dot dots[] = {{65.25f, 90.75f, 0, 250, 100}, {160.5f, 125.25f, 4, -150, 300}};
  dots[1].shape = Shape::Triangle;
  dots[1].impactX = 1; dots[1].impactY = 0;
  dots[1].impactScale = 0.7f; dots[1].impactWeight = 0.5f;
  MorphFrame morph = transition(Shape::Circle, Shape::Star, 0);
  ShapeVertex beforeMain[kMorphVertexCount], beforeOdd[kMorphVertexCount];
  ShapeVertex afterMain[kMorphVertexCount], afterOdd[kMorphVertexCount];
  const uint16_t amounts[] = {0, 1, 1000, 17000, 32768, 42000, 65534};
  for (int press = 0; press < 140; ++press) {
    morph.progress = amounts[press % 7];
    assert(sand::render::validMorph(morph));
    float main[4], odd[4];
    sand::render::captureMorphWeights(morph, main, odd);
    sand::render::weightedMorphOutline(main, beforeMain);
    sand::render::weightedMorphOutline(odd, beforeOdd);
    raster.draw(dots, 2, 25, Shape::Circle, 3, morph); repaint();
    const Shape target = static_cast<Shape>((static_cast<int>(morph.to) + 1 + press % 3) % 4);
    morph = retarget(morph, target);
    assert(sand::render::validMorph(morph));
    sand::render::captureMorphWeights(morph, main, odd);
    sand::render::weightedMorphOutline(main, afterMain);
    sand::render::weightedMorphOutline(odd, afterOdd);
    assert(memcmp(beforeMain, afterMain, sizeof(beforeMain)) == 0);
    assert(memcmp(beforeOdd, afterOdd, sizeof(beforeOdd)) == 0);
    for (int i = 0; i < kMorphVertexCount; ++i) {
      assert(isfinite(afterMain[i].x) && isfinite(afterMain[i].y));
      assert(afterMain[i].x * afterMain[i].x + afterMain[i].y * afterMain[i].y <= 1.00001f);
      assert(afterOdd[i].x * afterOdd[i].x + afterOdd[i].y * afterOdd[i].y <= 1.00001f);
    }
    raster.draw(dots, 2, 25, Shape::Circle, 3, morph);
    assert(repaint() == 0); // Retarget itself cannot visibly jump, even at progress0.
  }
  morph.progress = 65535;
  raster.draw(dots, 2, 25, Shape::Circle, 3, morph); repaint();
  dots[1].shape = morph.oddTo;
  raster.draw(dots, 2, 25, morph.to, 3);
  assert(repaint() == 0);
  puts("140 rapid retargets preserve exact geometry/pixels, bounded mixtures and exact completion.");
}

static void blendedSourcesInvalidateCacheAndRejectInvalidData() {
  Dot dots[] = {{65, 100, 0}, {170, 100, 4}};
  dots[1].shape = Shape::Triangle;
  MorphFrame morph = retarget(transition(Shape::Circle, Shape::Star, 25000), Shape::Square);
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); repaint();
  morph.fromWeights[0] = 0; morph.fromWeights[3] = 1;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  morph.oddFromWeights[1] = 0; morph.oddFromWeights[0] = 0;
  morph.oddFromWeights[2] = 1;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() == 0);
  morph.blendedSource = false;
  raster.draw(dots, 2, 25, Shape::Circle, 1, morph); assert(repaint() > 0);
  for (int bad = 0; bad < 6; ++bad) {
    MorphFrame invalid = morph;
    invalid.blendedSource = true;
    if (bad == 0) invalid.fromWeights[0] = NAN;
    if (bad == 1) invalid.fromWeights[0] = INFINITY;
    if (bad == 2) invalid.fromWeights[0] = -0.1f;
    if (bad == 3) invalid.fromWeights[0] = 2;
    if (bad == 4) invalid.oddFromWeights[2] = 0;
    if (bad == 5) invalid.oddFromWeights[2] = NAN;
    assert(!sand::render::validMorph(invalid));
    raster.draw(dots, 2, 25, Shape::Circle, 1, invalid);
    assert(repaint() == 0);
  }
  puts("Captured source mixtures participate in caching and invalid mixtures fall back safely.");
}

int main() {
  geometryForEveryPair();
  exactEndpointsAndCache();
  completeMorphIdentity();
  clippingDeformationAndErase();
  repeatedRetargetsStayContinuous();
  blendedSourcesInvalidateCacheAndRejectInvalidData();
}
