#include "../Gravity_Sand/RickrollAsset.h"
#include <assert.h>
#include <stdio.h>

// Host-only dump: verify the actual compiled asset through the firmware renderer.
// The independent Python conversion oracle checks every resulting RGB565 pixel.
int main(int argc, char **argv) {
  using namespace sand::rickroll;
  assert(argc == 2);
  assert(validClip(asset::kClip));
  assert(asset::kClip.width == 160 && asset::kClip.height == 160);
  assert(asset::kClip.frameCount == 23 && asset::kClip.frameMs == 100);
  assert(asset::kClip.byteCount == 515200);
  FILE *output = fopen(argv[1], "wb");
  assert(output);
  uint16_t strip[3840];
  unsigned bands = 0, pixels = 0;
  for (unsigned frame = 0; frame < asset::kClip.frameCount; ++frame) {
    int nextY = 0;
    assert(drawFrame(asset::kClip, frame, strip, 3840,
      [&](int x, int y, int width, int height, const uint16_t *data) {
        assert(x == 0 && y == nextY && width == 240);
        nextY += height;
        ++bands;
        for (int index = 0; index < width * height; ++index) {
          assert(fputc(data[index] & 255, output) != EOF);
          assert(fputc(data[index] >> 8, output) != EOF);
          ++pixels;
        }
      }));
    assert(nextY == 240);
  }
  assert(fclose(output) == 0);
  assert(pixels == 23u * 240u * 240u);
  printf("Rickroll asset: %u frames, %u bands, %u pixels rendered.\n",
    asset::kClip.frameCount, bands, pixels);
  return 0;
}
