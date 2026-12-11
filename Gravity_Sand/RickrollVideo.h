#ifndef SIMCIRCLE_RICKROLL_VIDEO_H
#define SIMCIRCLE_RICKROLL_VIDEO_H

#include <stddef.h>
#include <stdint.h>
#include <math.h>

namespace sand { namespace rickroll {

constexpr int kOutputSize = 240;

// Each frame starts on a byte boundary. Its row-major palette indices use
// seven bits each, least-significant bit first; padding ends the last byte.
// The caller supplies all 128 RGB565 palette entries and flash-backed pixels.
struct Clip {
  uint16_t width, height, frameCount, frameMs;
  const uint16_t *palette;
  const uint8_t *pixels;
  size_t byteCount;
};

namespace detail {

inline size_t frameByteCount(const Clip &clip) {
  const size_t maximum = static_cast<size_t>(-1);
  if (!clip.width || !clip.height || clip.height > maximum / clip.width) return 0;
  const size_t pixels = static_cast<size_t>(clip.width) * clip.height;
  if (pixels > (maximum - 7u) / 7u) return 0;
  return (pixels * 7u + 7u) / 8u;
}

inline uint8_t paletteIndex(const uint8_t *frame, size_t pixel) {
  const size_t bit = pixel * 7u;
  const size_t byte = bit / 8u;
  const unsigned shift = static_cast<unsigned>(bit & 7u);
  uint16_t value = frame[byte] >> shift;
  // Only read the second byte when this index actually crosses the boundary.
  if (shift > 1) value |= static_cast<uint16_t>(frame[byte + 1]) << (8 - shift);
  return static_cast<uint8_t>(value & 127u);
}

} // namespace detail

inline bool validClip(const Clip &clip) {
  if (!clip.frameCount || !clip.frameMs || !clip.palette || !clip.pixels) return false;
  const size_t frameBytes = detail::frameByteCount(clip);
  if (!frameBytes || clip.frameCount > static_cast<size_t>(-1) / frameBytes) return false;
  return clip.byteCount >= frameBytes * clip.frameCount;
}

// Loop the stored source frames for however long the controller stays active.
// Divide before modulo so large elapsed times cannot overflow a duration product.
inline uint16_t frameAt(const Clip &clip, uint32_t elapsedMs) {
  if (!clip.frameCount || !clip.frameMs) return 0;
  return static_cast<uint16_t>((elapsedMs / clip.frameMs) % clip.frameCount);
}

// Nearest-neighbor scaling fills the 240x240 panel. stripCapacity is a count
// of uint16_t pixels, not bytes. The existing LCD strip can be borrowed without
// allocating a framebuffer or decoder workspace. Each callback is synchronous:
// emit(x, y, width, height, const uint16_t *pixels).
template <class Emit>
bool drawFrame(const Clip &clip, size_t frameIndex, uint16_t *strip,
               size_t stripCapacity, Emit emit) {
  if (!validClip(clip) || frameIndex >= clip.frameCount || !strip ||
      stripCapacity < static_cast<size_t>(kOutputSize)) return false;

  const size_t frameBytes = detail::frameByteCount(clip);
  const uint8_t *frame = clip.pixels + frameIndex * frameBytes;
  const size_t availableRows = stripCapacity / kOutputSize;
  const int bandRows = availableRows < static_cast<size_t>(kOutputSize)
      ? static_cast<int>(availableRows) : kOutputSize;
  for (int top = 0; top < kOutputSize; top += bandRows) {
    const int height = bandRows < kOutputSize - top ? bandRows : kOutputSize - top;
    size_t output = 0;
    for (int row = 0; row < height; ++row) {
      const size_t sourceY = static_cast<uint32_t>(top + row) * clip.height / kOutputSize;
      const size_t sourceRow = sourceY * clip.width;
      for (int x = 0; x < kOutputSize; ++x) {
        const size_t sourceX = static_cast<uint32_t>(x) * clip.width / kOutputSize;
        strip[output++] = clip.palette[detail::paletteIndex(frame, sourceRow + sourceX)];
      }
    }
    emit(0, top, kOutputSize, height, static_cast<const uint16_t *>(strip));
  }
  return true;
}

// Rotate the scaled picture about the panel center; positive angles turn
// clockwise in screen coordinates (+Y down). Inverse mapping samples the same
// nearest-neighbor 240x240 picture as drawFrame, with black outside its square.
// That square always covers the visible circular display. Only two fixed-point
// additions are needed to advance the mapping per pixel: no trig, float work,
// or variable division in the pixel loop, and no additional frame buffer.
template <class Emit>
bool drawRotatedFrame(const Clip &clip, size_t frameIndex, uint16_t *strip,
                      size_t stripCapacity, float angle, Emit emit) {
  if (!isfinite(angle) || !validClip(clip) || frameIndex >= clip.frameCount ||
      !strip || stripCapacity < static_cast<size_t>(kOutputSize)) return false;
  // Preserve the original scaling exactly at the ordinary orientation.
  if (angle == 0) return drawFrame(clip, frameIndex, strip, stripCapacity, emit);

  const float c = cosf(angle), s = sinf(angle);
  constexpr int32_t unit = 65536;
  constexpr float center = (kOutputSize - 1) * .5f;
  const int32_t stepX = static_cast<int32_t>(lroundf(c * unit));
  const int32_t stepY = static_cast<int32_t>(lroundf(-s * unit));
  const uint8_t *frame = clip.pixels + frameIndex * detail::frameByteCount(clip);
  const size_t availableRows = stripCapacity / kOutputSize;
  const int bandRows = availableRows < static_cast<size_t>(kOutputSize)
      ? static_cast<int>(availableRows) : kOutputSize;
  for (int top = 0; top < kOutputSize; top += bandRows) {
    const int height = bandRows < kOutputSize - top ? bandRows : kOutputSize - top;
    size_t output = 0;
    for (int row = 0; row < height; ++row) {
      const float dy = top + row - center;
      // The half-pixel term rounds to the closest pixel in the scaled image.
      int32_t sourceXQ = static_cast<int32_t>(lroundf((center - center*c + dy*s + .5f) * unit));
      int32_t sourceYQ = static_cast<int32_t>(lroundf((center + center*s + dy*c + .5f) * unit));
      for (int x = 0; x < kOutputSize; ++x) {
        // Unsigned bounds reject negative coordinates without relying on the
        // implementation-defined right shift of a negative signed integer.
        if (static_cast<uint32_t>(sourceXQ) < static_cast<uint32_t>(kOutputSize * unit) &&
            static_cast<uint32_t>(sourceYQ) < static_cast<uint32_t>(kOutputSize * unit)) {
          const uint32_t sourceX = (static_cast<uint32_t>(sourceXQ) >> 16) * clip.width / kOutputSize;
          const uint32_t sourceY = (static_cast<uint32_t>(sourceYQ) >> 16) * clip.height / kOutputSize;
          const size_t pixel = static_cast<size_t>(sourceY) * clip.width + sourceX;
          strip[output++] = clip.palette[detail::paletteIndex(frame, pixel)];
        } else strip[output++] = 0;
        sourceXQ += stepX;
        sourceYQ += stepY;
      }
    }
    emit(0, top, kOutputSize, height, static_cast<const uint16_t *>(strip));
  }
  return true;
}

} } // namespace sand::rickroll

#endif
