#ifndef SIMCIRCLE_GAME_BUTTON_ACTIONS_H
#define SIMCIRCLE_GAME_BUTTON_ACTIONS_H

#include "ArcadeGames.h"

namespace sand { namespace arcade {

enum class SecondaryAction : uint8_t { Ignored, FirePulse, Rotate };
enum class PrimaryAction : uint8_t { Ignored, Boost, Bomb, HardDrop };
constexpr uint32_t kSecondaryFirePulseMs = 220;

// Explode is an edge-triggered action. A held primary never shoots or repeats
// a boost/bomb/drop, and input during sensor pause is not queued for recovery.
inline PrimaryAction triggerPrimaryAction(Arena &arena, bool inputQualified) {
  if (!inputQualified || !arena.active() || arena.gameOver())
    return PrimaryAction::Ignored;
  if (arena.mode() == Mode::Tetris)
    return arena.tetris().hardDrop() ? PrimaryAction::HardDrop : PrimaryAction::Ignored;
  if (arena.mode() == Mode::Asteroids)
    return arena.asteroids().boost() ? PrimaryAction::Boost : PrimaryAction::Ignored;
  return arena.bomb() ? PrimaryAction::Bomb : PrimaryAction::Ignored;
}

// Only Randomize (or its serial press pulse) supplies sustained shooter fire.
// Tetris uses press actions rather than held shooter inputs.
inline bool shooterFireHeld(Mode mode, bool secondaryHeld, bool firePulse) {
  return (mode == Mode::Asteroids || mode == Mode::BulletHell) &&
    (secondaryHeld || firePulse);
}

// Both the physical secondary edge and serial n use this dispatch. It never
// changes the selected mode: loss/top-out remains the application's exit path.
// The caller owns the existing pulse clock and supplies current input health.
inline SecondaryAction triggerSecondaryAction(Arena &arena, bool inputQualified,
                                               uint32_t nowMs, bool &firePulse,
                                               uint32_t &fireUntilMs) {
  if (!inputQualified || !arena.active() || arena.gameOver())
    return SecondaryAction::Ignored;
  if (arena.mode() == Mode::Tetris) {
    return arena.tetris().rotate() ? SecondaryAction::Rotate : SecondaryAction::Ignored;
  }
  firePulse = true;
  fireUntilMs = nowMs + kSecondaryFirePulseMs;
  return SecondaryAction::FirePulse;
}

} } // namespace sand::arcade
#endif
