#ifndef SIMCIRCLE_TETRIS_GAME_H
#define SIMCIRCLE_TETRIS_GAME_H
#include <math.h>
#include <string.h>
#include "TetrisFrame.h"

namespace sand { namespace tetris {
class Game {
 public:
  // Lateral input is the mounted accelerometer axis in g, without the
  // shooter's deadzone/gain mapping. A wide neutral band keeps pieces on their
  // drop trajectory; hysteresis prevents chatter at the engage boundary.
  // Shift the full-speed point too, preserving the rate change per g.
  static constexpr float kLateralEngageG = .20f;
  static constexpr float kLateralReleaseG = .16f;
  static constexpr float kLateralFullSpeedG = .75f;
  static constexpr float kLateralMinRate = 1.5f;
  static constexpr float kLateralMaxRate = 6.0f;
  static constexpr float kFallDeadzoneG = .07f;
  static constexpr float kFallFullSpeedG = .65f;
  static constexpr float kFallMaxBoost = 3.0f;
  static constexpr float kFallBoostMaxRate = 8.0f;
  static float lateralRateForTilt(float value) {
    if (!isfinite(value)) return 0;
    const float magnitude = fabsf(value);
    if (magnitude < kLateralReleaseG) return 0;
    const float strength = fmaxf(0, fminf(1,
      (magnitude-kLateralEngageG)/(kLateralFullSpeedG-kLateralEngageG)));
    return kLateralMinRate + (kLateralMaxRate-kLateralMinRate)*strength;
  }
  void start(uint32_t seed) {
    memset(board_, 0, sizeof(board_));
    random_ = seed ? seed : 0x74537219u;
    score_ = 0; lines_ = clearMask_ = 0; time_ = clearSeconds_ = 0;
    tiltX_ = tiltY_ = 0; held_ = rotatePending_ = over_ = false;
    bagIndex_ = kPieceCount;
    next_ = takePiece(); spawn();
  }
  uint32_t score() const { return score_; }
  uint16_t lines() const { return lines_; }
  uint8_t level() const { return static_cast<uint8_t>(lines_/8 < 19 ? 1+lines_/8 : 20); }
  uint8_t lives() const { return over_ ? 0 : 1; }
  bool gameOver() const { return over_; }
  float lateralRate() const { return direction_ * lateralRateForTilt(tiltX_); }
  float fallRateForTilt(float value) const {
    const float baseline = 1.0f/fmaxf(.10f,.8f-.055f*(level()-1));
    if (!isfinite(value)) return baseline;
    // Only negative mounted vertical gravity speeds up falling. The boost is
    // linear across its whole range, even at levels affected by the cap.
    const float strength = fmaxf(0, fminf(1,
      (-value-kFallDeadzoneG)/(kFallFullSpeedG-kFallDeadzoneG)));
    const float peak = fmaxf(baseline, fminf(kFallBoostMaxRate, baseline*kFallMaxBoost));
    return baseline + (peak-baseline)*strength;
  }
  float fallRate() const { return fallRateForTilt(tiltY_); }
  void setTilt(float x, float y) {
    tiltX_ = isfinite(x) ? fmaxf(-1, fminf(1, x)) : 0;
    tiltY_ = isfinite(y) ? fmaxf(-1, fminf(1, y)) : 0;
  }
  // Match the arcade interface, but a press rotates only once, even when held.
  void setFiring(bool held) { if (held && !held_) rotatePending_ = true; held_ = held; }
  void step(float dt) {
    if (over_ || !isfinite(dt) || dt <= 0) return;
    float remaining = fminf(dt, .1f);
    for (int i = 0; i < 13 && remaining > .000001f && !over_; ++i) {
      const float tick = fminf(remaining, 1.0f/120);
      update(tick); remaining -= tick;
    }
  }
  bool move(int direction) {
    if (over_ || clearSeconds_ > 0 || direction == 0) return false;
    const int target = x_ + (direction < 0 ? -1 : 1);
    if (!fits(kind_, rotation_, target, y_)) return false;
    x_ = target; resetLock(); return true;
  }
  bool rotate() {
    if (over_ || clearSeconds_ > 0 || kind_ == 1) return false;
    static const int8_t kicks[9][2] = {{0,0},{-1,0},{1,0},{-2,0},{2,0},{0,-1},{-1,-1},{1,-1},{0,-2}};
    const uint8_t turn = (rotation_+1)&3;
    for (const auto &kick : kicks) if (fits(kind_, turn, x_+kick[0], y_+kick[1])) {
      x_ += kick[0]; y_ += kick[1]; rotation_ = turn; resetLock(); return true;
    }
    return false;
  }
  bool hardDrop() {
    if (over_ || clearSeconds_ > 0) return false;
    const int target = ghostY(); score_ += 2*(target-y_); y_ = target; lock();
    return true;
  }
  void fillFrame(Frame &frame, bool sensorPaused = false) const {
    memset(&frame, 0, sizeof(frame));
    memcpy(frame.board, board_, sizeof(board_));
    frame.score = score_; frame.lines = lines_; frame.clearMask = clearMask_;
    frame.kind = kind_; frame.rotation = rotation_; frame.next = next_; frame.level = level();
    frame.x = x_; frame.y = y_; frame.ghostY = ghostY();
    frame.time = time_; frame.clearSeconds = clearSeconds_;
    frame.gameOver = over_; frame.sensorPaused = sensorPaused;
  }
#ifdef TETRIS_TESTING
  void testSetCell(int x, int y, uint8_t value) { if (x>=0 && x<kColumns && y>=0 && y<kRows) board_[y][x] = value; }
  void testSetPiece(uint8_t kind, uint8_t rotation, int x, int y, bool resetTimers = true) {
    kind_ = kind; rotation_ = rotation; x_ = x; y_ = y;
    if (resetTimers) fallPhase_ = lockSeconds_ = 0;
  }
  void testSetLines(uint16_t lines) { lines_ = lines; }
  uint8_t testCell(int x, int y) const { return board_[y][x]; }
  uint8_t testTakePiece() { return takePiece(); }
#endif
 private:
  uint32_t randomBits() { random_ ^= random_ << 13; random_ ^= random_ >> 17; random_ ^= random_ << 5; return random_; }
  uint8_t takePiece() {
    if (bagIndex_ >= kPieceCount) {
      for (uint8_t i = 0; i < kPieceCount; ++i) bag_[i] = i;
      for (int i = kPieceCount-1; i > 0; --i) { const int j = randomBits()%(i+1); const uint8_t saved = bag_[i]; bag_[i] = bag_[j]; bag_[j] = saved; }
      bagIndex_ = 0;
    }
    return bag_[bagIndex_++];
  }
  bool fits(uint8_t kind, uint8_t rotation, int x, int y) const {
    for (int dy = 0; dy < 4; ++dy) for (int dx = 0; dx < 4; ++dx) if (cell(kind, rotation, dx, dy)) {
      const int column = x+dx, row = y+dy;
      if (column < 0 || column >= kColumns || row < -2 || row >= kRows || (row >= 0 && board_[row][column])) return false;
    }
    return true;
  }
  int ghostY() const { int row = y_; while (row < kRows && fits(kind_,rotation_,x_,row+1)) ++row; return row; }
  void spawn() {
    kind_ = next_; next_ = takePiece(); rotation_ = 0; x_ = (kColumns-4)/2; y_ = -1;
    fallPhase_ = lockSeconds_ = repeatPhase_ = 0; direction_ = 0; lockResets_ = 0;
    if (!fits(kind_, rotation_, x_, y_)) over_ = true;
  }
  void resetLock() { if (lockSeconds_ > 0 && lockResets_ < 8) { lockSeconds_ = 0; ++lockResets_; } }
  void lock() {
    // Check all four cells before writing: a partial lock-out cannot corrupt rows.
    for (int dy = 0; dy < 4; ++dy) for (int dx = 0; dx < 4; ++dx)
      if (cell(kind_,rotation_,dx,dy) && y_+dy < 0) { over_ = true; return; }
    for (int dy = 0; dy < 4; ++dy) for (int dx = 0; dx < 4; ++dx)
      if (cell(kind_,rotation_,dx,dy)) board_[y_+dy][x_+dx] = kind_+1;
    clearMask_ = 0;
    for (int row = 0; row < kRows; ++row) {
      bool full = true; for (int col = 0; col < kColumns; ++col) full &= board_[row][col] != 0;
      if (full) clearMask_ |= static_cast<uint16_t>(1u << row);
    }
    if (clearMask_) clearSeconds_ = .24f; else spawn();
  }
  void clearRows() {
    int dest = kRows-1, count = 0;
    for (int source = kRows-1; source >= 0; --source) {
      if (clearMask_ & (1u << source)) { ++count; continue; }
      if (dest != source) memcpy(board_[dest], board_[source], kColumns);
      --dest;
    }
    while (dest >= 0) memset(board_[dest--], 0, kColumns);
    static const uint16_t rewards[5] = {0,100,300,500,800};
    score_ += rewards[count <= 4 ? count : 4]*level();
    lines_ = static_cast<uint16_t>(lines_ > 65535-count ? 65535 : lines_+count);
    clearMask_ = 0; clearSeconds_ = 0; spawn();
  }
  void update(float dt) {
    time_ += dt;
    if (clearSeconds_ > 0) {
      rotatePending_ = false; clearSeconds_ -= dt;
      if (clearSeconds_ <= .000001f) clearRows();
      return;
    }
    if (rotatePending_) { rotate(); rotatePending_ = false; }
    int direction = direction_;
    if (tiltX_ >= kLateralEngageG) direction = 1;
    else if (tiltX_ <= -kLateralEngageG) direction = -1;
    else if ((direction > 0 && tiltX_ <= kLateralReleaseG) ||
             (direction < 0 && tiltX_ >= -kLateralReleaseG)) direction = 0;
    if (direction != direction_) {
      direction_ = direction; repeatPhase_ = 0;
      if (direction) move(direction);
    }
    else if (direction) {
      // Integrate cells, not a changing delay. A held angle has one steady
      // repeat rate; changing the angle changes speed without an acceleration
      // timer. Each fixed tick can move at most once, including at the wall.
      repeatPhase_ += dt*lateralRateForTilt(tiltX_);
      if (repeatPhase_ >= 1) { repeatPhase_ -= 1; move(direction); }
    }
    const float rate = fallRate();
    const bool softDrop = rate > fallRateForTilt(0);
    // Integrating fractional rows avoids releasing stored elapsed time as a
    // burst when the player suddenly tilts farther in the boost direction.
    fallPhase_ += dt*rate;
    if (fallPhase_ >= 1) {
      fallPhase_ -= 1;
      if (fits(kind_,rotation_,x_,y_+1)) { ++y_; lockSeconds_ = 0; if (softDrop) ++score_; }
      else fallPhase_ = 0;
    }
    if (!fits(kind_,rotation_,x_,y_+1)) { lockSeconds_ += dt; if (lockSeconds_ >= .35f) lock(); }
    else lockSeconds_ = 0;
  }
  uint8_t board_[kRows][kColumns] = {}, bag_[kPieceCount] = {};
  uint32_t random_ = 1, score_ = 0;
  uint16_t lines_ = 0, clearMask_ = 0;
  uint8_t kind_ = 0, rotation_ = 0, next_ = 0, bagIndex_ = 7, lockResets_ = 0;
  int8_t x_ = (kColumns-4)/2, y_ = -1, direction_ = 0;
  float time_ = 0, clearSeconds_ = 0, fallPhase_ = 0, lockSeconds_ = 0, repeatPhase_ = 0, tiltX_ = 0, tiltY_ = 0;
  bool over_ = false, held_ = false, rotatePending_ = false;
};
} }
#endif
