#ifndef SIMCIRCLE_ASTEROIDS_MODE_POLICY_H
#define SIMCIRCLE_ASTEROIDS_MODE_POLICY_H

#include <math.h>
#include <stdint.h>
#include "AsteroidsFrame.h"

namespace sand { namespace asteroids {

enum class RandomizeAction : uint8_t { Fluid, EnterGame, ExitGame };
// One independent Bernoulli draw, not an every-tenth-press counter.
constexpr uint32_t kEntryThreshold = 429496730u;
inline RandomizeAction randomizeAction(bool active, uint32_t randomBits) {
  if (active) return RandomizeAction::ExitGame;
  return randomBits < kEntryThreshold ? RandomizeAction::EnterGame : RandomizeAction::Fluid;
}

struct TiltInput { float x, y; };
// Preserve radial tilt below full scale. The game owns the wide center zone
// and its hysteresis; applying a second deadzone here would distort the ramp.
inline TiltInput tiltFromGravity(float x, float y) {
  if (!isfinite(x) || !isfinite(y)) return {0, 0};
  const float magnitude = sqrtf(x * x + y * y);
  if (!isfinite(magnitude)) return {0, 0};
  const float scale = 1.0f / fmaxf(kTiltFullScaleG, magnitude);
  return {x * scale, y * scale};
}

} } // namespace sand::asteroids
#endif
