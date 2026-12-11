#ifndef GRAVITY_SAND_FLUID_MORPH_CONTROL_H
#define GRAVITY_SAND_FLUID_MORPH_CONTROL_H

#include <stdint.h>
#include "FluidMorph.h"

namespace sand {
namespace render {

// Loop-core timing only. The immutable frame value travels with the particle
// snapshot; the LCD core never reads this controller or live simulation state.
class MorphControl {
 public:
  static constexpr uint32_t kDurationMs = 600;

  bool start(Shape from, Shape oddFrom, Shape to, uint32_t nowMs) {
    if (!validShape(from) || !validShape(oddFrom) || !validShape(to) ||
        oddFrom == from) return false;
    if (frame_.active) {
      if (from != frame_.from || oddFrom != frame_.oddFrom || to == frame_.to) return false;
      const uint32_t elapsed = static_cast<uint32_t>(nowMs - startedMs_);
      frame_.progress = elapsed >= kDurationMs ? 65535 :
          static_cast<uint16_t>(elapsed * 65535u / kDurationMs);
      // Capture the current outline as eight weights, not per-particle points.
      // A new press starts from this exact geometry even if the old target
      // has not been reached. Identity tags stay fixed until final completion.
      float main[4], odd[4];
      captureMorphWeights(frame_, main, odd);
      for (int i = 0; i < 4; ++i) {
        frame_.fromWeights[i] = main[i];
        frame_.oddFromWeights[i] = odd[i];
      }
      frame_.blendedSource = true;
    } else {
      if (from == to) return false;
      frame_ = MorphFrame();
    }
    const unsigned count = static_cast<unsigned>(Shape::Count);
    const unsigned delta = (static_cast<unsigned>(to) + count -
                            static_cast<unsigned>(from)) % count;
    frame_.from = from;
    frame_.to = to;
    frame_.oddFrom = oddFrom;
    frame_.oddTo = static_cast<Shape>((static_cast<unsigned>(oddFrom) + delta) % count);
    frame_.progress = 0;
    frame_.active = true;
    startedMs_ = nowMs;
    return true;
  }

  // True once at completion; the caller commits both target shape identities.
  bool update(uint32_t nowMs) {
    if (!frame_.active) return false;
    const uint32_t elapsed = static_cast<uint32_t>(nowMs - startedMs_);
    if (elapsed >= kDurationMs) {
      frame_.progress = 65535;
      frame_.active = false;
      return true;
    }
    // elapsed <600, so this multiplication fits uint32_t. Easing happens in
    // the shared outline builder once per rendered frame, not per particle.
    frame_.progress = static_cast<uint16_t>(elapsed * 65535u / kDurationMs);
    return false;
  }

  void cancel() { frame_ = MorphFrame(); }
  bool active() const { return frame_.active; }
  const MorphFrame &frame() const { return frame_; }

 private:
  MorphFrame frame_;
  uint32_t startedMs_ = 0;
};

} // namespace render
} // namespace sand
#endif
