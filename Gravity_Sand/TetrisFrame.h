#ifndef SIMCIRCLE_TETRIS_FRAME_H
#define SIMCIRCLE_TETRIS_FRAME_H
#include <stdint.h>

namespace sand { namespace tetris {
constexpr int kColumns = 8, kRows = 10, kCell = 20, kBoardX = 40, kBoardY = 20;
constexpr uint8_t kPieceCount = 7;
// I, O, T, S, Z, J, L. A bit at y*4+x is one occupied square.
inline bool cell(uint8_t kind, uint8_t rotation, int x, int y) {
  static const uint16_t masks[kPieceCount] = {0x00f0,0x0066,0x0072,0x0036,0x0063,0x0071,0x0074};
  if (kind >= kPieceCount || x < 0 || x > 3 || y < 0 || y > 3) return false;
  if (kind != 1) {
    const int last = kind == 0 ? 3 : 2;
    if (x > last || y > last) return false;
    for (int i = 0; i < (rotation & 3); ++i) { const int oldX = x; x = y; y = last-oldX; }
  }
  return (masks[kind] & (1u << (y*4+x))) != 0;
}
struct Frame {
  uint8_t board[kRows][kColumns]; // 0 empty, 1..7 fixed tetromino type.
  uint32_t score;
  uint16_t lines, clearMask;
  uint8_t kind, rotation, next, level;
  int8_t x, y, ghostY;
  float time, clearSeconds;
  bool gameOver, sensorPaused;
};
} }
#endif
