#ifndef GRAVITY_SAND_FLUID_MORPH_H
#define GRAVITY_SAND_FLUID_MORPH_H

#include <stdint.h>
#include "FluidShapes.h"

namespace sand {
namespace render {

// Value-only snapshot: safe to copy through the renderer's cross-core mailbox.
// Shape identities in Dot/RenderFrame remain the source shapes until completion.
struct MorphFrame {
  bool active = false;
  Shape from = Shape::Circle, to = Shape::Circle;
  Shape oddFrom = Shape::Star, oddTo = Shape::Star;
  uint16_t progress = 0; // 0 = exact source, 65535 = exact destination.
  // A retarget stores a compact mixture of the four fixed outlines instead
  // of a full vertex array. Shape identities above still identify the dots.
  bool blendedSource = false;
  float fromWeights[4] = {};
  float oddFromWeights[4] = {};
};

constexpr int kMorphVertexCount = 24;

inline bool validMorphWeights(const float (&weights)[4]) {
  float sum = 0;
  for (int i = 0; i < 4; ++i) {
    // These comparisons also reject NaN and infinity without extra math work.
    if (!(weights[i] >= 0 && weights[i] <= 1.0001f)) return false;
    sum += weights[i];
  }
  return sum >= 0.9999f && sum <= 1.0001f;
}

inline bool validMorph(const MorphFrame &morph) {
  return morph.active && validShape(morph.from) && validShape(morph.to) &&
         validShape(morph.oddFrom) && validShape(morph.oddTo) &&
         (!morph.blendedSource || (validMorphWeights(morph.fromWeights) &&
                                  validMorphWeights(morph.oddFromWeights)));
}

inline bool sameMorph(const MorphFrame &a, const MorphFrame &b) {
  if (a.active != b.active || a.from != b.from || a.to != b.to ||
      a.oddFrom != b.oddFrom || a.oddTo != b.oddTo || a.progress != b.progress ||
      a.blendedSource != b.blendedSource) return false;
  if (a.blendedSource)
    for (int i = 0; i < 4; ++i)
      if (a.fromWeights[i] != b.fromWeights[i] ||
          a.oddFromWeights[i] != b.oddFromWeights[i]) return false;
  return true;
}

inline float morphEase(uint16_t progress) {
  const float linear = progress * (1.0f / 65535.0f);
  return linear * linear * (3.0f - 2.0f * linear);
}

inline Shape exactMorphWeightShape(const float (&weights)[4]) {
  int selected = -1;
  for (int i = 0; i < 4; ++i) {
    if (weights[i] == 1.0f && selected < 0) selected = i;
    else if (weights[i] != 0.0f) return Shape::Count;
  }
  return selected < 0 ? Shape::Count : static_cast<Shape>(selected);
}

// The same mixture calculation is used for display and for capturing a new
// starting point. A press during a transition therefore cannot snap backward.
inline void captureMorphWeights(const MorphFrame &morph,
                                float (&main)[4], float (&odd)[4]) {
  const float amount = morphEase(morph.progress), rest = 1.0f - amount;
  for (int i = 0; i < 4; ++i) {
    const float source = morph.blendedSource ? morph.fromWeights[i] :
        (i == static_cast<int>(morph.from) ? 1.0f : 0.0f);
    const float oddSource = morph.blendedSource ? morph.oddFromWeights[i] :
        (i == static_cast<int>(morph.oddFrom) ? 1.0f : 0.0f);
    main[i] = source * rest + (i == static_cast<int>(morph.to) ? amount : 0.0f);
    odd[i] = oddSource * rest + (i == static_cast<int>(morph.oddTo) ? amount : 0.0f);
  }
}

// Fixed corresponding rays retain every polygon corner. Intermediate circles
// use a 24-point approximation; endpoints use the exact existing circle path.
// Tables live in read-only storage, with no trig, allocation or outline search.
inline const ShapeVertex *morphOutline(Shape shape) {
  static const ShapeVertex outlines[4][kMorphVertexCount] = {
    { // circle
      {0.000000000f, -1.000000000f}, {0.309016994f, -0.951056516f}, {0.587785252f, -0.809016994f},
      {0.707106781f, -0.707106781f}, {0.852640164f, -0.522498565f}, {0.951056516f, -0.309016994f},
      {1.000000000f, -0.000000000f}, {0.951056516f, 0.309016994f}, {0.866025404f, 0.500000000f},
      {0.707106781f, 0.707106781f}, {0.587785252f, 0.809016994f}, {0.309016994f, 0.951056516f},
      {0.000000000f, 1.000000000f}, {-0.309016994f, 0.951056516f}, {-0.587785252f, 0.809016994f},
      {-0.707106781f, 0.707106781f}, {-0.866025404f, 0.500000000f}, {-0.951056516f, 0.309016994f},
      {-1.000000000f, 0.000000000f}, {-0.951056516f, -0.309016994f}, {-0.852640164f, -0.522498565f},
      {-0.707106781f, -0.707106781f}, {-0.587785252f, -0.809016994f}, {-0.309016994f, -0.951056516f}
    },
    { // triangle
      {0.000000000f, -1.000000000f}, {0.207911691f, -0.639886388f}, {0.321705531f, -0.442789676f},
      {0.366025404f, -0.366025404f}, {0.426466222f, -0.261338837f}, {0.486151842f, -0.157960309f},
      {0.577350269f, -0.000000000f}, {0.710665831f, 0.230909326f}, {0.866025404f, 0.500000000f},
      {0.500000000f, 0.500000000f}, {0.363271264f, 0.500000000f}, {0.162459848f, 0.500000000f},
      {0.000000000f, 0.500000000f}, {-0.162459848f, 0.500000000f}, {-0.363271264f, 0.500000000f},
      {-0.500000000f, 0.500000000f}, {-0.866025404f, 0.500000000f}, {-0.710665831f, 0.230909326f},
      {-0.577350269f, 0.000000000f}, {-0.486151842f, -0.157960309f}, {-0.426466222f, -0.261338837f},
      {-0.366025404f, -0.366025404f}, {-0.321705531f, -0.442789676f}, {-0.207911691f, -0.639886388f}
    },
    { // square
      {0.000000000f, -0.707106781f}, {0.229752920f, -0.707106781f}, {0.513743148f, -0.707106781f},
      {0.707106781f, -0.707106781f}, {0.707106781f, -0.433315593f}, {0.707106781f, -0.229752920f},
      {0.707106781f, -0.000000000f}, {0.707106781f, 0.229752920f}, {0.707106781f, 0.408248290f},
      {0.707106781f, 0.707106781f}, {0.513743148f, 0.707106781f}, {0.229752920f, 0.707106781f},
      {0.000000000f, 0.707106781f}, {-0.229752920f, 0.707106781f}, {-0.513743148f, 0.707106781f},
      {-0.707106781f, 0.707106781f}, {-0.707106781f, 0.408248290f}, {-0.707106781f, 0.229752920f},
      {-0.707106781f, 0.000000000f}, {-0.707106781f, -0.229752920f}, {-0.707106781f, -0.433315593f},
      {-0.707106781f, -0.707106781f}, {-0.513743148f, -0.707106781f}, {-0.229752920f, -0.707106781f}
    },
    { // star
      {0.000000000f, -1.000000000f}, {0.195928417f, -0.603005665f}, {0.293892626f, -0.404508497f},
      {0.390474351f, -0.390474351f}, {0.589906494f, -0.361495164f}, {0.951056515f, -0.309016994f},
      {0.634037677f, -0.000000000f}, {0.475528258f, 0.154508497f}, {0.498379134f, 0.287739327f},
      {0.541985821f, 0.541985821f}, {0.587785252f, 0.809016994f}, {0.195928417f, 0.603005665f},
      {0.000000000f, 0.500000000f}, {-0.195928417f, 0.603005665f}, {-0.587785252f, 0.809016994f},
      {-0.541985821f, 0.541985821f}, {-0.498379134f, 0.287739327f}, {-0.475528258f, 0.154508497f},
      {-0.634037677f, 0.000000000f}, {-0.951056515f, -0.309016994f}, {-0.589906494f, -0.361495164f},
      {-0.390474351f, -0.390474351f}, {-0.293892626f, -0.404508497f}, {-0.195928417f, -0.603005665f}
    },
  };
  return outlines[validShape(shape) ? static_cast<uint8_t>(shape) : 0];
}

inline void weightedMorphOutline(const float (&weights)[4],
                                 ShapeVertex (&destination)[kMorphVertexCount]) {
  const ShapeVertex *a = morphOutline(Shape::Circle), *b = morphOutline(Shape::Triangle);
  const ShapeVertex *c = morphOutline(Shape::Square), *d = morphOutline(Shape::Star);
  for (int i = 0; i < kMorphVertexCount; ++i) {
    destination[i].x = weights[0] * a[i].x + weights[1] * b[i].x +
                       weights[2] * c[i].x + weights[3] * d[i].x;
    destination[i].y = weights[0] * a[i].y + weights[1] * b[i].y +
                       weights[2] * c[i].y + weights[3] * d[i].y;
  }
}

inline void blendMorphOutline(Shape from, Shape to, uint16_t progress,
                              ShapeVertex (&destination)[kMorphVertexCount]) {
  float weights[4] = {};
  const float amount = morphEase(progress);
  weights[validShape(from) ? static_cast<int>(from) : 0] += 1.0f - amount;
  weights[validShape(to) ? static_cast<int>(to) : 0] += amount;
  weightedMorphOutline(weights, destination);
}

} // namespace render
} // namespace sand
#endif
