#ifndef SIMCIRCLE_SCREENSAVER_H
#define SIMCIRCLE_SCREENSAVER_H

#include <math.h>
#include <stdint.h>
#include "FluidRenderer.h"
#include "ScreensaverOptics.h"
#include "ScreensaverGeometry.h"
#include "ScreensaverVisualizers.h"
#include "ScreensaverFish.h"

namespace sand {
namespace saver {

enum class Effect : uint8_t { Spiral, Stack, Tunnel, Constellation, Meteors,
                             Ocean, Breakers, Ripples, Ribbons, Breathing,
                             Kaleidoscope, Equalizer, Helix, Vortex,
                             Wheel, Sphere, Cube, Weave, Pyramid, Gyroscope, TorusKnot,
                             Jellyfish, MagneticStorm, LiquidMirror, Supernova,
                             KoiTriplet, MantaGlide, SeahorseWaltz, Lanternfish, Count };
inline bool validEffect(Effect value) { return static_cast<uint8_t>(value) < static_cast<uint8_t>(Effect::Count); }
inline bool isOptical(Effect value) { return value >= Effect::Wheel && value <= Effect::Pyramid; }
inline bool isGeometric(Effect value) { return value == Effect::Gyroscope || value == Effect::TorusKnot; }
inline bool isVisualizer(Effect value) { return value >= Effect::Jellyfish && value <= Effect::Supernova; }
inline bool isFish(Effect value) { return value >= Effect::KoiTriplet && value <= Effect::Lanternfish; }
inline const char *effectId(Effect value) {
  static const char *const ids[] = {"spiral", "stack", "tunnel", "constellation", "meteors",
    "ocean", "breakers", "ripples", "ribbons", "breathing",
    "kaleidoscope", "equalizer", "helix", "vortex", "illusion-wheel", "illusion-sphere",
    "illusion-cube", "illusion-weave", "illusion-pyramid", "geometry-gyroscope", "geometry-torus-knot",
    "visualizer-jellyfish", "visualizer-magnetic-storm", "visualizer-liquid-mirror", "visualizer-supernova",
    "fish-koi-triplet", "fish-manta-glide", "fish-seahorse-waltz", "fish-lanternfish"};
  static_assert(sizeof(ids) / sizeof(ids[0]) == static_cast<uint8_t>(Effect::Count), "Every effect needs an id");
  return ids[validEffect(value) ? static_cast<uint8_t>(value) : 0];
}
inline const char *effectName(Effect value) {
  static const char *const names[] = {"Spiral garden", "Soft architecture", "Through the looking glass",
    "Giant star", "Meteor shower", "Ocean rollers", "Traveling breakers", "Ripple tide",
    "Wave loom", "Breathing constellation", "Kaleidoscope bloom",
    "Cosmic equalizer", "DNA drive", "Grand spiral", "Sliding wheel", "Two-way sphere",
    "Reversible cube", "Isometric weave", "Spinning pyramid", "Gyroscope", "Torus knot",
    "Jellyfish rainbow", "Magnetic storm", "Liquid mirror", "Supernova bloom",
    "Koi triplet", "Manta glide", "Seahorse waltz", "Lanternfish"};
  static_assert(sizeof(names) / sizeof(names[0]) == static_cast<uint8_t>(Effect::Count), "Every effect needs a name");
  return names[validEffect(value) ? static_cast<uint8_t>(value) : 0];
}

// Analytic scenes own the complete current picture. Adoption on wake simply
// reads these dots, including new dots, partial fades, angles and mixed sizes.
// Coordinates are absolute display pixels; update is intended for 60Hz.
class Controller {
 public:
  static constexpr int kCapacity = config::kMaxParticleCount;
  static constexpr float kCenter = 119.5f;

  // Seed once from device entropy. Births and explicit scene draws consume
  // randomness; retained dots keep their colors between those events.
  void setRandomSeed(uint32_t seed) { randomState_ = seed ? seed : 1; }
  // Automatic rest entry calls this once. A random repeat is allowed, and
  // selecting a candidate does not change the running scene or its geometry.
  Effect randomEffect() { return static_cast<Effect>(randomValue() % static_cast<uint8_t>(Effect::Count)); }

  bool begin(const render::Dot *source, int count, float fallbackVisualRadius,
             Effect effect, float downX, float downY) {
    if (!source || count < 1 || count > kCapacity || !validEffect(effect) ||
        !isfinite(fallbackVisualRadius) || fallbackVisualRadius <= 0) return false;
    for (int i = 0; i < count; ++i) {
      const render::Dot &p = source[i];
      const float radius = p.radius > 0 ? p.radius : fallbackVisualRadius;
      if (!isfinite(p.x) || !isfinite(p.y) || !isfinite(p.vx) || !isfinite(p.vy) ||
          !isfinite(radius) || radius < 2 || radius > render::FluidRaster::kMaxDotRadius ||
          !isfinite(p.angle) || !isfinite(p.opacity)) return false;
    }
    count_ = count;
    for (int i = 0; i < count; ++i) {
      dots_[i] = source[i];
      if (!(dots_[i].radius > 0)) dots_[i].radius = fallbackVisualRadius;
      if (!render::validShape(dots_[i].shape)) dots_[i].shape = render::Shape::Circle;
      dots_[i].opacity = clamp(dots_[i].opacity, 0, 1);
      dots_[i].impactWeight = 0;
      if (!render::validMorphWeights(dots_[i].shapeWeights)) {
        for (int j = 0; j < 4; ++j) dots_[i].shapeWeights[j] = 0;
      }
    }
    const float magnitude = sqrtf(downX * downX + downY * downY);
    downX_ = isfinite(magnitude) && magnitude > .001f ? downX / magnitude : 0;
    downY_ = isfinite(magnitude) && magnitude > .001f ? downY / magnitude : 1;
    active_ = true;
    totalTime_ = 0; overlayTime_ = 0;
    retarget(effect);
    return true;
  }

  void stop() { active_ = false; }
  bool active() const { return active_; }
  const render::Dot *dots() const { return dots_; }
  const render::Dot &dot(int index) const { return dots_[index]; }
  int count() const { return count_; }
  Effect effect() const { return effect_; }
  double elapsed() const { return time_; }
  double totalElapsed() const { return totalTime_; }
  float downX() const { return downX_; }
  float downY() const { return downY_; }
  void setEffect(Effect effect) { if (active_ && validEffect(effect) && effect != effect_) retarget(effect); }
  // A short, occasional pulse rather than permanent diagnostic work. Root may
  // gate this to zero after measuring LCD/raster cost on the actual board.
  uint8_t overlayAlpha() const {
    if (isOptical(effect_) || isGeometric(effect_) || isVisualizer(effect_) || isFish(effect_)) return 0;
    const float t = overlayTime_;
    if (t < 7 || t >= 13) return 0;
    const float envelope = t < 8.5f ? smooth((t - 7) / 1.5f) : t > 11.5f ? smooth((13 - t) / 1.5f) : 1;
    return static_cast<uint8_t>(envelope * 112 + .5f);
  }

  // The legacy second argument is ignored: a chosen effect now loops until
  // stop() or an explicit setEffect(), including callers that once opted in.
  void update(float seconds, bool /*legacyAutoCycle*/ = false) {
    if (!active_ || !isfinite(seconds) || seconds <= 0) return;
    const float dt = seconds > .05f ? .05f : seconds;
    time_ += dt; totalTime_ += dt;
    overlayTime_ += dt;
    if (overlayTime_ >= 24) overlayTime_ -= 24;
    advancePhases(dt);
    if (isOptical(effect_)) prepareOpticalFrame();
    else if (isGeometric(effect_)) prepareGeometryFrame();
    else if (isVisualizer(effect_)) visualizers::prepare(visualizerKind(), phases_, visualizer_);
    else if (isFish(effect_)) fish::prepare(fishKind(), phases_, fish_);
    population(dt);
    for (int i = 0; i < count_; ++i) {
      render::Dot &p = dots_[i]; State &s = states_[i];
      Target goal = target(i, dt);
      s.age = fminf(2, s.age + dt);
      const float amount = smooth(s.age / (s.added ? .35f : 1.1f));
      const float oldX = p.x, oldY = p.y;
      p.x = mix(s.x, goal.x + kCenter, amount);
      p.y = mix(s.y, goal.y + kCenter, amount);
      p.radius = mix(s.radius, goal.radius, amount);
      p.angle = s.angle + angleDelta(s.angle, goal.angle) * amount;
      p.opacity = s.removing ? fmaxf(0, p.opacity - dt * 2.5f) : mix(s.opacity, goal.opacity, amount);
      if (effect_ == Effect::Stack) {
        for (int shape = 0; shape < 4; ++shape)
          p.shapeWeights[shape] = mix(s.weights[shape], shape == 2 ? 1.0f : 0.0f, amount);
        if (amount >= 1) {
          p.shape = render::Shape::Square;
          for (int shape = 0; shape < 4; ++shape) p.shapeWeights[shape] = 0;
        }
      }
      contain(p);
      p.vx = clamp((p.x - oldX) / dt, -420, 420);
      p.vy = clamp((p.y - oldY) / dt, -420, 420);
    }
  }

 private:
  struct State {
    float x, y, radius, angle, opacity, weights[4], age;
    float stackV, fallSpeed;
    uint16_t slot;
    int8_t column, level;
    bool added, removing, settled;
  };
  struct Target { float x, y, radius, angle, opacity; };
  struct OpticalFrame { float cosYaw, sinYaw, cosPitch, sinPitch, scale, dx, dy, roll; } optical_ = {};
  struct Projection { float xx, xy, xz, yx, yy, yz, zx, zy, zz; } geometry_[3] = {};
  visualizers::Frame visualizer_ = {};
  fish::Frame fish_ = {};
  render::Dot dots_[kCapacity];
  State states_[kCapacity];
  int count_ = 0;
  uint32_t randomState_ = 1;
  uint16_t nextSlot_ = 0;
  bool active_ = false;
  Effect effect_ = Effect::Spiral;
  double time_ = 0, totalTime_ = 0;
  float phases_[7] = {}, overlayTime_ = 0, populationClock_ = 0, downX_ = 0, downY_ = 1;
  static constexpr float kTau = 6.28318530718f, kGolden = 2.39996322973f;
  static float clamp(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
  static float mix(float a, float b, float t) { return a + (b - a) * t; }
  static float smooth(float t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  static float fraction(float x) { return x - floorf(x); }
  static float angleDelta(float a, float b) {
    const float d = b - a;
    return d - floorf((d + kTau * .5f) / kTau) * kTau;
  }
  void advancePhases(float dt) {
    // Shared, bounded clocks keep frame resolution stable after hours or days.
    // All trig remains float; no per-dot double arithmetic or range reduction.
    // Fractional orientations get their own clock (Ocean/Ribbons/Helix), so
    // wrapping a positional phase never causes an orientation discontinuity.
    static const float rates[][7] = {
      {.042f, .52f, 0, 0, 0}, {0, 0, 0, 0, 0},
      {.105f, .2f, .19f, .23f, .18f}, {.12f, .65f, 1.7f, 0, 0},
      {.14f, .2f, 0, 0, 0}, {-1.1f, -.22f, 0, 0, 0},
      {.09f, -.8f, 0, 0, 0}, {.1f, .1f, .2f, .17f, 0},
      {.46f, .23f, 0, 0, 0}, {.12f, .82f, 0, 0, 0},
      {.75f, .16f, .9f, .4f, 0}, {1.8f, .9f, 0, 0, 0},
      {-1.4f, .25f, -.42f, 0, 0}, {.055f, -.65f, 0, 0, 0},
      {.45f, 0, 0, 0, 0}, {.35f, 0, 0, 0, 0}, {.14f, 0, 0, 0, 0},
      {.52f, .70f, .53f, .35f, 0}, {.28f, 0, 0, 0, 0},
      {.10f, .045f, .04f, 0, 0}, {.14f, .09f, .045f, 0, 0},
      {.85f, .90f, .31f, .19f, 0}, {.43f, .26f, 1.10f, .14f, .22f},
      {.65f, .42f, .17f, 0, 0}, {1.20f, .90f, .08f, .27f, 0},
      {.14f, 1.25f, 0, 0, 0, 0, 0}, {.85f, 1, .22f, .20f, .31f, 0, 0},
      {.52f, .85f, 1.9f, .31f, .27f, .43f, 0}, {1.7f, 1.5f, .68f, .70f, .36f, .29f, .37f}
    };
    static_assert(sizeof(rates) / sizeof(rates[0]) == static_cast<uint8_t>(Effect::Count), "Every effect needs phase rates");
    const bool fractional = effect_ == Effect::Spiral || effect_ == Effect::Tunnel ||
        effect_ == Effect::Meteors || effect_ == Effect::Breakers || effect_ == Effect::Ripples || effect_ == Effect::Vortex;
    const float *rate = rates[static_cast<uint8_t>(effect_)];
    for (int j = 0; j < 7; ++j) {
      const float period = j == 0 && fractional ? 1.0f : kTau;
      phases_[j] += dt * rate[j];
      if (phases_[j] >= period) phases_[j] -= period;
      else if (phases_[j] < 0) phases_[j] += period;
    }
  }
  void prepareOpticalFrame() {
    // Optical meshes share one projection per frame. Their per-dot work is
    // table reads and multiplies, with no trig, allocation or depth sorting.
    if (effect_ == Effect::Weave) {
      // Traveling bends make the joined rails flow like a flexible weave.
      // Spatial wave coefficients are in flash; all moving trig is per frame.
      optical_.scale = .94f + .025f * sinf(phases_[0]);
      optical_.roll = .12f * sinf(phases_[3]);
      optical_.cosYaw = cosf(optical_.roll); optical_.sinYaw = sinf(optical_.roll);
      optical_.cosPitch = sinf(phases_[1]); optical_.sinPitch = cosf(phases_[1]);
      optical_.dx = sinf(phases_[2]); optical_.dy = cosf(phases_[2]);
      return;
    }
    float yaw = phases_[0];
    if (effect_ == Effect::Cube) {
      yaw += .58f; // Continuous full turn in about 45 seconds, matching preview.
      optical_.cosPitch = .935896824f; optical_.sinPitch = .352274233f; // Fixed .36-radian pitch.
    } else if (effect_ == Effect::Pyramid) {
      yaw += .5f;
      optical_.cosPitch = .949235418f; optical_.sinPitch = .314566561f; // Fixed .32-radian pitch.
    }
    optical_.cosYaw = cosf(yaw); optical_.sinYaw = sinf(yaw);
  }
  Target opticalTarget(uint16_t slot) const {
    if (effect_ == Effect::Wheel) {
      const optics::Direction &p = optics::kWheel[slot % optics::kWheelCount];
      const float travel = 98 * (optical_.cosYaw * p.x + optical_.sinYaw * p.y);
      return {travel * p.x, travel * p.y, 5.0f, 0, 1};
    }
    if (effect_ == Effect::Sphere) {
      const optics::Point3 &p = optics::kSphere[slot % optics::kSphereCount];
      return {p.x * optical_.cosYaw - p.z * optical_.sinYaw, p.y, 5.8f, 0, 1};
    }
    if (effect_ == Effect::Weave) {
      const optics::WeavePoint &p = optics::kWeave[slot % optics::kWeaveCount];
      const float x = p.x * optical_.scale + 6 * (optical_.cosPitch * p.cosY + optical_.sinPitch * p.sinY);
      const float y = p.y * optical_.scale + 4 * (optical_.dx * p.cosX + optical_.dy * p.sinX);
      return {x * optical_.cosYaw - y * optical_.sinYaw,
              x * optical_.sinYaw + y * optical_.cosYaw, p.radius, p.angle + optical_.roll, 1};
    }
    const bool pyramid = effect_ == Effect::Pyramid;
    const optics::Point3 &p = pyramid ? optics::kPyramid[slot % optics::kPyramidCount] : optics::kCube[slot % optics::kCubeCount];
    const float x = p.x * optical_.cosYaw + p.z * optical_.sinYaw;
    const float z = -p.x * optical_.sinYaw + p.z * optical_.cosYaw;
    return {x, p.y * optical_.cosPitch - z * optical_.sinPitch, pyramid ? 6.6f : 6.0f, 0, 1};
  }
  static Projection projection(float yaw, float pitch, float roll) {
    const float cy = cosf(yaw), sy = sinf(yaw), cp = cosf(pitch), sp = sinf(pitch);
    const float cr = cosf(roll), sr = sinf(roll);
    return {cy * cr - sy * sp * sr, -cp * sr, sy * cr + cy * sp * sr,
            cy * sr + sy * sp * cr, cp * cr, sy * sr - cy * sp * cr,
            -sy * cp, sp, cy * cp};
  }
  void prepareGeometryFrame() {
    // Per-frame trig only: each point is projected with multiplies and adds.
    // Integer phase multiples wrap continuously and keep all clocks bounded.
    if (effect_ == Effect::Gyroscope) {
      const float orbitCos = cosf(phases_[0]), orbitSin = sinf(phases_[0]);
      for (int ring = 0; ring < 3; ++ring) {
        Projection m = projection(ring * .7f + phases_[1] * (ring + 2),
          .35f + ring * .7f + phases_[2] * (ring == 1 ? -3 : 2), ring * .28f);
        const float radius = (87 - ring * 17) * 1.2f;
        geometry_[ring] = {(m.xx * orbitCos + m.xy * orbitSin) * radius,
          (-m.xx * orbitSin + m.xy * orbitCos) * radius, 0,
          (m.yx * orbitCos + m.yy * orbitSin) * radius,
          (-m.yx * orbitSin + m.yy * orbitCos) * radius, 0, 0, 0, 0};
      }
    } else {
      geometry_[0] = projection(.35f + phases_[0], .70f + .16f * sinf(phases_[1]), phases_[2]);
    }
  }
  Target geometricTarget(uint16_t slot) const {
    if (effect_ == Effect::Gyroscope) {
      const Projection &m = geometry_[(slot % geometry::kGyroscopeCount) / 32];
      const geometry::Direction &p = geometry::kRing[slot % 32];
      return {m.xx * p.x + m.xy * p.y, m.yx * p.x + m.yy * p.y, 5.1f, 0, 1};
    }
    const Projection &m = geometry_[0];
    const geometry::Point3 &p = geometry::kTorus[slot % geometry::kTorusCount];
    const float depth = m.zx * p.x + m.zy * p.y + m.zz * p.z;
    return {m.xx * p.x + m.xy * p.y + m.xz * p.z, m.yx * p.x + m.yy * p.y + m.yz * p.z,
            5.0f + .8f * depth / 96, 0, 1};
  }
  visualizers::Kind visualizerKind() const {
    return static_cast<visualizers::Kind>(static_cast<uint8_t>(effect_) - static_cast<uint8_t>(Effect::Jellyfish));
  }
  fish::Kind fishKind() const {
    return static_cast<fish::Kind>(static_cast<uint8_t>(effect_) - static_cast<uint8_t>(Effect::KoiTriplet));
  }
  static void contain(render::Dot &p) {
    const float x = p.x - kCenter, y = p.y - kCenter;
    const float limit = config::kCircleRadius - p.radius * .5f - .03f;
    const float r2 = x * x + y * y;
    if (r2 > limit * limit) {
      const float amount = limit / sqrtf(r2);
      p.x = kCenter + x * amount; p.y = kCenter + y * amount;
    }
  }
  Target axes(float u, float v, float radius, float angle, float opacity = 1) const {
    return {downY_ * u + downX_ * v, -downX_ * u + downY_ * v, radius, angle, opacity};
  }
  int targetCount() const {
    static const uint8_t counts[] = {44, 63, 60, 40, 40, 48, 45, 48, 45, 36,
      48, 54, 48, 48, optics::kWheelCount, optics::kSphereCount, optics::kCubeCount,
      optics::kWeaveCount, optics::kPyramidCount, geometry::kGyroscopeCount, geometry::kTorusCount,
      visualizers::kCounts[0], visualizers::kCounts[1], visualizers::kCounts[2], visualizers::kCounts[3],
      fish::kCounts[0], fish::kCounts[1], fish::kCounts[2], fish::kCounts[3]};
    static_assert(sizeof(counts) / sizeof(counts[0]) == static_cast<uint8_t>(Effect::Count), "Every effect needs a population");
    return counts[static_cast<uint8_t>(effect_)];
  }
  uint32_t randomValue() {
    randomState_ ^= randomState_ << 13;
    randomState_ ^= randomState_ >> 17;
    randomState_ ^= randomState_ << 5;
    return randomState_;
  }
  uint8_t newColor() { return static_cast<uint8_t>(randomValue() % 5); }
  void capture(int i, bool added = false) {
    const render::Dot &p = dots_[i]; State &s = states_[i];
    s.x = p.x; s.y = p.y; s.radius = p.radius; s.angle = p.angle; s.opacity = p.opacity;
    for (int j = 0; j < 4; ++j)
      s.weights[j] = render::validMorphWeights(p.shapeWeights) ? p.shapeWeights[j] :
          (j == static_cast<int>(p.shape) ? 1.0f : 0.0f);
    s.age = 0; s.added = added; s.removing = false;
  }
  void retarget(Effect effect) {
    effect_ = effect; time_ = 0; populationClock_ = 0;
    for (float &phase : phases_) phase = 0;
    int levels[9] = {};
    const int order[9] = {4,3,5,2,6,1,7,0,8};
    for (int i = 0; i < count_; ++i) {
      capture(i); states_[i].slot = static_cast<uint16_t>(i);
      states_[i].column = static_cast<int8_t>(order[i % 9]);
      states_[i].level = static_cast<int8_t>(levels[states_[i].column]++);
      states_[i].settled = true; states_[i].fallSpeed = 0; states_[i].stackV = 0;
    }
    nextSlot_ = static_cast<uint16_t>(count_);
  }
  void add(float dt) {
    if (count_ >= kCapacity) return;
    const int index = count_++;
    dots_[index] = dots_[index ? (nextSlot_ % index) : 0];
    render::Dot &p = dots_[index]; State &s = states_[index];
    p.x = p.y = kCenter; p.vx = p.vy = 0; p.radius = 2; p.opacity = 0;
    p.color = newColor();
    p.impactWeight = 0;
    s.slot = nextSlot_++; s.column = 4; s.level = 0; s.stackV = 0; s.fallSpeed = 12; s.settled = false;
    if (effect_ == Effect::Stack) {
      int levels[9] = {};
      for (int i = 0; i < index; ++i) if (!states_[i].removing) levels[states_[i].column]++;
      const int order[9] = {4,3,5,2,6,1,7,0,8};
      for (int column : order) if (levels[column] < levels[s.column]) s.column = static_cast<int8_t>(column);
      s.level = static_cast<int8_t>(levels[s.column]);
      const float u = (s.column - 4) * 18.0f;
      s.stackV = -sqrtf(103 * 103 - u * u);
      const Target pos = axes(u, s.stackV, 11.1f, atan2f(downY_, downX_) - kTau * .25f);
      p.x = kCenter + pos.x; p.y = kCenter + pos.y; p.radius = pos.radius; p.angle = pos.angle;
      p.shape = render::Shape::Square;
      for (int j = 0; j < 4; ++j) p.shapeWeights[j] = 0;
    }
    capture(index, true);
    states_[index].age = -dt; // Birth occurs in this update, so its first fade sample is zero.
  }
  void population(float dt) {
    if (time_ < 1.2f) return;
    populationClock_ += dt;
    const float interval = effect_ == Effect::Stack ? .65f : .22f;
    if (populationClock_ >= interval) {
      populationClock_ -= interval;
      int active = 0;
      for (int i = 0; i < count_; ++i) if (!states_[i].removing) ++active;
      if (active < targetCount()) add(dt);
      else if (active > targetCount()) {
        for (int i = count_ - 1; i >= 0; --i) if (!states_[i].removing) { states_[i].removing = true; break; }
      } else if (effect_ == Effect::Stack) {
        for (int i = 0; i < count_; ++i) if (!states_[i].removing && states_[i].level == 0 && states_[i].settled) {
          states_[i].removing = true; break;
        }
      }
    }
    for (int i = count_ - 1; i >= 0; --i) if (states_[i].removing && dots_[i].opacity < .015f) {
      if (effect_ == Effect::Stack) for (int j = 0; j < count_; ++j) {
        if (states_[j].column == states_[i].column && states_[j].level > states_[i].level) {
          --states_[j].level; states_[j].settled = false;
          states_[j].stackV = (dots_[j].x - kCenter) * downX_ + (dots_[j].y - kCenter) * downY_;
          states_[j].fallSpeed = 0;
        }
      }
      for (int j = i; j + 1 < count_; ++j) { dots_[j] = dots_[j + 1]; states_[j] = states_[j + 1]; }
      --count_;
    }
  }

  Target target(int index, float dt) {
    const State &s = states_[index];
    if (isOptical(effect_)) return opticalTarget(s.slot);
    if (isGeometric(effect_)) return geometricTarget(s.slot);
    if (isVisualizer(effect_)) {
      const visualizers::Target p = visualizers::target(visualizerKind(), s.slot, visualizer_);
      return {p.x, p.y, p.radius, p.angle, p.opacity};
    }
    if (isFish(effect_)) {
      const fish::Target p = fish::target(fishKind(), s.slot, fish_);
      return {p.x, p.y, p.radius, p.angle, p.opacity};
    }
    const float i = s.slot;
    if (effect_ == Effect::Stack) {
      State &fall = states_[index];
      const float u = (fall.column - 4) * 18.0f;
      const float floor = sqrtf(104 * 104 - u * u) - 7 - fall.level * 18;
      if (!fall.settled) {
        fall.fallSpeed += 190 * dt; fall.stackV += fall.fallSpeed * dt;
        if (fall.stackV >= floor) { fall.stackV = floor; fall.fallSpeed = 0; fall.settled = true; }
      }
      return axes(u, fall.settled ? floor : fall.stackV, 11.1f, atan2f(downY_, downX_) - kTau * .25f);
    }
    if (effect_ == Effect::Spiral) {
      const float phase = fraction(i / 44 + phases_[0]), a = phase * kTau * 1.6f + phases_[1] + (s.slot % 3) * kTau / 3;
      const float r = 8 + 97 * phase;
      return {cosf(a) * r, sinf(a) * r, 5.4f + 5.5f * phase, a, smooth(phase / .09f) * smooth((1 - phase) / .09f)};
    }
    if (effect_ == Effect::Tunnel) {
      const float phase = fraction(i / 60 + phases_[0]), scale = 1 / (1.08f - phase), a = i * kGolden + phases_[1];
      return {cosf(a) * 8.5f * scale + 8 * sinf(phases_[2]), sinf(a) * 8.5f * scale + 7 * cosf(phases_[3]),
        clamp(2.4f * scale, 3.4f, 22), a + phases_[4], smooth(phase / .08f) * smooth((1 - phase) / .07f)};
    }
    if (effect_ == Effect::Constellation) {
      const int point = s.slot % 40, edge = point / 4;
      const float u = (point % 4) * .25f, a = edge * kTau / 10 - kTau * .25f + phases_[0], b = a + kTau / 10;
      const float r0 = edge % 2 ? 40 : 94, r1 = edge % 2 ? 94 : 40, breathe = .96f + .04f * sinf(phases_[1]);
      return {mix(r0 * cosf(a), r1 * cosf(b), u) * breathe, mix(r0 * sinf(a), r1 * sinf(b), u) * breathe,
        3.0f * (3.5f + 1.3f * sinf(phases_[2] + i * kGolden)), a + kTau * .25f, 1};
    }
    if (effect_ == Effect::Meteors) {
      const int lane = (s.slot / 8) % 5, tail = s.slot % 8;
      const float phase = fraction(phases_[0] + lane * .19f);
      return {-110 + phase * 220 - tail * 5.0f, -80 + lane * 32 + phase * 45 - tail * 1.0f,
        2.5f * fmaxf(2, 8 - tail * .75f), .20f + phases_[1],
        smooth(phase / .12f) * smooth((1 - phase) / .12f) * (1 - tail * .10f)};
    }
    if (effect_ == Effect::Ocean) {
      const int row = (s.slot / 12) % 4, col = s.slot % 12;
      const float x = -100 + col * (200.0f / 11), fixed = x * .035f + row * .5f, phase = fixed + phases_[0];
      return axes(x + 5 * cosf(phase), -15 + row * 26 + 16 * sinf(phase), 6 + row * .7f + .8f * sinf(phase), fixed * .2f + phases_[1]);
    }
    if (effect_ == Effect::Breakers) {
      const int row = (s.slot / 15) % 3, col = s.slot % 15;
      const float phase = fraction(phases_[0] + col / 15.0f + row * .21f);
      const float wave = phase * kTau * 1.5f + phases_[1] + row * .6f;
      const float crest = smooth((phase - .55f) / .18f), crash = smooth((phase - .78f) / .18f);
      const float curl = crest * (1 - crash), waveHeight = sinf(wave);
      return {-116 + 232 * phase + 8 * waveHeight * curl,
        (row - 1) * 42 + (12 + 16 * curl) * waveHeight + 24 * crash,
        7.5f + 1.2f * waveHeight + 1.6f * curl, .25f * cosf(wave),
        smooth(phase / .08f) * smooth((1 - phase) / .12f) * (1 - .45f * crash)};
    }
    if (effect_ == Effect::Ripples) {
      const int ring = (s.slot / 16) % 3, point = s.slot % 16;
      const float phase = fraction(phases_[0] + ring / 3.0f), r = 10 + 94 * phase;
      const float a = point * kTau / 16 + ring * .11f + phases_[1];
      return {r * cosf(a) + 8 * sinf(phases_[2]), r * sinf(a) + 8 * cosf(phases_[3]),
        5.5f + 4 * phase, a, smooth(phase / .08f) * smooth((1 - phase) / .08f)};
    }
    if (effect_ == Effect::Ribbons) {
      const int strand = s.slot % 3;
      const float fixed = (s.slot / 3) * kTau / 15, a = fixed + phases_[0];
      return {89 * sinf(a + strand * .20f), 55 * sinf(2 * a + strand * .42f) + (strand - 1) * 9,
        2 * (5.3f + 1.3f * cosf(a)), fixed * .5f + phases_[1], 1};
    }
    if (effect_ == Effect::Kaleidoscope) {
      const int arm = s.slot % 6, bead = (s.slot / 6) % 8;
      const float u = bead / 7.0f, phase = phases_[0] + u * kTau;
      const float a = arm * kTau / 6 + phases_[1] + (arm % 2 ? 1 : -1) * (.22f + .22f * sinf(phase));
      const float r = 24 + 68 * u + 8 * sinf(phases_[2] - u * 3);
      return {r * cosf(a), r * sinf(a), 7.5f + 3 * u + 1.2f * sinf(phase + arm * kTau / 6), a + phases_[3], 1};
    }
    if (effect_ == Effect::Equalizer) {
      const int column = s.slot % 9, level = (s.slot / 9) % 6;
      const float phase = phases_[0] + column * .72f, pulse = .5f + .5f * sinf(phase);
      const float height = 18 + 65 * (.65f * pulse + .35f * (.5f + .5f * sinf(phases_[1] - column * .49f)));
      return axes((column - 4) * 19.0f, 69 - fabsf(column - 4.0f) * 5 - level * height * .31f,
        7.5f + level * .5f + 1.2f * pulse, .08f * sinf(phase));
    }
    if (effect_ == Effect::Helix) {
      const int strand = s.slot % 2, point = (s.slot / 2) % 24;
      const float fixed = point * .48f + strand * kTau * .5f, twist = fixed + phases_[0];
      const float u = 41 * sinf(twist), v = -96 + 192 * point / 23.0f, turn = .22f * sinf(phases_[1]);
      const float c = cosf(turn), sn = sinf(turn);
      return {u * c - v * sn, u * sn + v * c, 7 + 4 * (.5f + .5f * cosf(twist)), fixed * .3f + phases_[2] + turn, 1};
    }
    if (effect_ == Effect::Vortex) {
      const int point = s.slot % 48;
      const float phase = fraction(point / 48.0f + phases_[0]);
      const float a = phase * kTau * 2.2f + phases_[1], r = 8 + 94 * phase;
      return {r * cosf(a), r * sinf(a), 7 + 5 * (1 - phase), a,
        smooth(phase / .06f) * smooth((1 - phase) / .08f)};
    }
    const int ring = (s.slot / 12) % 3;
    const float a = (s.slot % 12) * kTau / 12 + (ring % 2 ? -phases_[0] : phases_[0]) + ring * .16f;
    const float r = (27 + ring * 31) * (.86f + .13f * sinf(phases_[1] - ring * .65f));
    return {r * cosf(a), r * sinf(a), 8.2f + sinf(phases_[1] - ring * .65f), a + kTau * .25f, 1};
  }
};
} // namespace saver
} // namespace sand
#endif
