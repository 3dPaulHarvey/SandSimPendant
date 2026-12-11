#include "../Gravity_Sand/RickrollVideo.h"
#include <assert.h>
#include <stdio.h>
#include <vector>

using sand::rickroll::Clip;
using sand::rickroll::drawFrame;
using sand::rickroll::drawRotatedFrame;
using sand::rickroll::frameAt;
using sand::rickroll::validClip;

// Two independently byte-aligned 3x3 frames. Nine seven-bit indices occupy
// 63 bits: the unused top bit must not shift the next frame's first pixel.
static const uint8_t packed[] = {
  128, 128, 96, 240, 3, 6, 253, 127,
  127, 127, 16, 248, 27, 8, 2, 0
};
static const uint8_t expected[2][9] = {
  {0, 1, 2, 3, 63, 64, 65, 126, 127},
  {127, 126, 65, 64, 63, 3, 2, 1, 0}
};
static uint16_t palette[128];

static Clip sampleClip() { return {3, 3, 2, 100, palette, packed, sizeof(packed)}; }

static void timingChecks() {
  Clip clip = sampleClip();
  clip.frameCount = 23;
  assert(frameAt(clip, 0) == 0);
  assert(frameAt(clip, 99) == 0);
  assert(frameAt(clip, 100) == 1);
  assert(frameAt(clip, 2199) == 21);
  assert(frameAt(clip, 2200) == 22);
  assert(frameAt(clip, 2299) == 22);
  assert(frameAt(clip, 2300) == 0);
  assert(frameAt(clip, 2999) == 6);
  assert(frameAt(clip, 4600) == 0);
  assert(frameAt(clip, UINT32_MAX) == 1);
  clip.frameMs = 0;
  assert(frameAt(clip, 999) == 0);
  clip.frameMs = 100;
  clip.frameCount = 0;
  assert(frameAt(clip, 999) == 0);
  puts("PASS Frame timing, 2300ms source looping and large elapsed values");
}

static void renderChecks() {
  const Clip clip = sampleClip();
  assert(validClip(clip));
  for (size_t capacity : {size_t(240), size_t(241), size_t(1703), size_t(3840), size_t(60000)}) {
    for (size_t frame = 0; frame < 2; ++frame) {
      const uint16_t canary = 0xA55A;
      std::vector<uint16_t> storage(capacity + 2, canary);
      int nextY = 0, calls = 0;
      size_t totalPixels = 0;
      const bool drawn = drawFrame(clip, frame, storage.data() + 1, capacity,
          [&](int x, int y, int width, int height, const uint16_t *pixels) {
        assert(x == 0 && y == nextY && width == 240 && height > 0);
        assert(height <= 240 - y);
        assert(static_cast<size_t>(width * height) <= capacity);
        assert(pixels == storage.data() + 1);
        for (int row = 0; row < height; ++row) {
          for (int column = 0; column < width; ++column) {
            // Each of the nine source pixels independently owns an 80x80 tile.
            const int tile = ((y + row) / 80) * 3 + column / 80;
            assert(pixels[row * width + column] == palette[expected[frame][tile]]);
          }
        }
        nextY += height;
        totalPixels += width * height;
        ++calls;
      });
      assert(drawn && nextY == 240 && totalPixels == 240u * 240u);
      const size_t rows = capacity / 240 < 240 ? capacity / 240 : 240;
      assert(calls == static_cast<int>((240 + rows - 1) / rows));
      assert(storage.front() == canary && storage.back() == canary);
      const size_t maxWritten = rows * 240;
      for (size_t i = maxWritten; i < capacity; ++i) assert(storage[i + 1] == canary);
    }
  }
  puts("PASS Packed cross-byte indices, frame alignment, every scaled pixel and strip canaries");

  const uint8_t singlePixel[] = {127};
  const Clip single = {1, 1, 1, 100, palette, singlePixel, sizeof(singlePixel)};
  uint16_t row[240];
  int calls = 0;
  assert(drawFrame(single, 0, row, 240,
      [&](int, int, int width, int height, const uint16_t *pixels) {
    assert(width == 240 && height == 1);
    for (int x = 0; x < width; ++x) assert(pixels[x] == palette[127]);
    ++calls;
  }));
  assert(calls == 240);
  puts("PASS One-byte final pixel renders without needing an extra packed byte");
}

static void invalidChecks() {
  const Clip good = sampleClip();
  uint16_t storage[242];
  for (uint16_t &value : storage) value = 0xCAFE;
  int calls = 0;
  const auto emit = [&](int, int, int, int, const uint16_t *) { ++calls; };
  assert(!drawFrame(good, 2, storage + 1, 240, emit));
  assert(!drawFrame(good, static_cast<size_t>(-1), storage + 1, 240, emit));
  assert(!drawFrame(good, 0, nullptr, 240, emit));
  assert(!drawFrame(good, 0, storage + 1, 239, emit));
  assert(!drawFrame(good, 0, storage + 1, 0, emit));
  for (float invalidAngle : {NAN, INFINITY, -INFINITY})
    assert(!drawRotatedFrame(good, 0, storage + 1, 240, invalidAngle, emit));
  assert(!drawRotatedFrame(good, 2, storage + 1, 240, .4f, emit));
  assert(!drawRotatedFrame(good, 0, nullptr, 240, .4f, emit));
  assert(!drawRotatedFrame(good, 0, storage + 1, 239, .4f, emit));
  for (int defect = 0; defect < 8; ++defect) {
    Clip broken = good;
    if (defect == 0) broken.width = 0;
    if (defect == 1) broken.height = 0;
    if (defect == 2) broken.frameCount = 0;
    if (defect == 3) broken.frameMs = 0;
    if (defect == 4) broken.palette = nullptr;
    if (defect == 5) broken.pixels = nullptr;
    if (defect == 6) broken.byteCount = sizeof(packed) - 1;
    if (defect == 7) broken.byteCount = 0;
    assert(!validClip(broken));
    assert(!drawFrame(broken, 0, storage + 1, 240, emit));
    assert(!drawRotatedFrame(broken, 0, storage + 1, 240, .4f, emit));
  }
  assert(calls == 0);
  for (uint16_t value : storage) assert(value == 0xCAFE);
  puts("PASS Invalid clips, frames and output buffers fail before writes or callbacks");
}

static uint16_t scaledPixel(size_t frame, int x, int y) {
  if (x < 0 || y < 0 || x >= 240 || y >= 240) return 0;
  return palette[expected[frame][(y / 80) * 3 + x / 80]];
}

static void rotatedChecks() {
  const Clip clip = sampleClip();
  const float pi = 3.14159265358979323846f;
  for (size_t capacity : {size_t(240), size_t(241), size_t(1703), size_t(3840), size_t(60000)}) {
    for (size_t frame = 0; frame < 2; ++frame) {
      for (int turn = 0; turn < 5; ++turn) {
        const float angle = turn == 0 ? 0 : (turn == 1 ? -pi*.5f :
            (turn == 2 ? pi*.5f : (turn == 3 ? pi : 35*pi/180)));
        const double c = cos(static_cast<double>(angle)), s = sin(static_cast<double>(angle));
        std::vector<uint16_t> storage(capacity + 2, 0xA55A);
        int nextY = 0, ambiguous = 0;
        assert(drawRotatedFrame(clip, frame, storage.data()+1, capacity, angle,
          [&](int x, int y, int width, int height, const uint16_t *pixels) {
            assert(x == 0 && y == nextY && width == 240 && height > 0 && y+height <= 240);
            assert(static_cast<size_t>(width*height) <= capacity);
            for (int row = 0; row < height; ++row) for (int col = 0; col < width; ++col) {
              int ix = col, iy = y+row;
              if (turn == 1) { ix = 239-(y+row); iy = col; }
              else if (turn == 2) { ix = y+row; iy = 239-col; }
              else if (turn == 3) { ix = 239-col; iy = 239-(y+row); }
              const uint16_t value = pixels[row*width+col];
              if (turn < 4) assert(value == scaledPixel(frame, ix, iy));
              else {
                // Independent double-precision inverse mapping. Q16 rounding
                // may choose either nearest pixel within .003px of a tie.
                const double dx = col-119.5, dy = y+row-119.5;
                const double u = 120+c*dx+s*dy, v = 120-s*dx+c*dy;
                const int minX = static_cast<int>(floor(u-.003)), maxX = static_cast<int>(floor(u+.003));
                const int minY = static_cast<int>(floor(v-.003)), maxY = static_cast<int>(floor(v+.003));
                bool matches = false;
                for (int sy = minY; sy <= maxY; ++sy) for (int sx = minX; sx <= maxX; ++sx)
                  matches |= value == scaledPixel(frame, sx, sy);
                assert(matches);
                ambiguous += minX != maxX || minY != maxY;
                if (dx*dx+dy*dy < 117.5*117.5) assert(value != 0);
              }
            }
            nextY += height;
          }));
        assert(nextY == 240 && ambiguous < 1000);
        assert(storage.front() == 0xA55A && storage.back() == 0xA55A);
        const size_t rows = capacity / 240 < 240 ? capacity / 240 : 240;
        for (size_t i = rows*240; i < capacity; ++i) assert(storage[i+1] == 0xA55A);
      }
    }
  }
  puts("PASS Quarter turns rotate every scaled pixel; arbitrary tilt matches inverse mapping, covers the circle, and preserves strip bounds");
}

int main() {
  for (unsigned i = 0; i < 128; ++i) palette[i] = static_cast<uint16_t>(0x1000 + i * 17);
  timingChecks();
  renderChecks();
  rotatedChecks();
  invalidChecks();
  return 0;
}
