#ifndef SIMCIRCLE_ASTEROIDS_RENDERER_H
#define SIMCIRCLE_ASTEROIDS_RENDERER_H

#include <math.h>
#include <stdint.h>
#include "AsteroidsFrame.h"
#include "FluidRenderer.h"

namespace sand {
namespace asteroids {

namespace detail {
struct Ray { float x, y; };
static constexpr Ray kSeven[7] = {{1.0000000f,0.0000000f},{0.6234898f,0.7818315f},{-0.2225209f,0.9749279f},{-0.9009689f,0.4338837f},{-0.9009689f,-0.4338837f},{-0.2225209f,-0.9749279f},{0.6234898f,-0.7818315f}};
static constexpr Ray kTen[10] = {{1.0000000f,0.0000000f},{0.8090170f,0.5877853f},{0.3090170f,0.9510565f},{-0.3090170f,0.9510565f},{-0.8090170f,0.5877853f},{-1.0000000f,0.0000000f},{-0.8090170f,-0.5877853f},{-0.3090170f,-0.9510565f},{0.3090170f,-0.9510565f},{0.8090170f,-0.5877853f}};
static constexpr Ray kShield[16] = {{1.0000000f,0.0000000f},{0.9238795f,0.3826834f},{0.7071068f,0.7071068f},{0.3826834f,0.9238795f},{0.0000000f,1.0000000f},{-0.3826834f,0.9238795f},{-0.7071068f,0.7071068f},{-0.9238795f,0.3826834f},{-1.0000000f,0.0000000f},{-0.9238795f,-0.3826834f},{-0.7071068f,-0.7071068f},{-0.3826834f,-0.9238795f},{-0.0000000f,-1.0000000f},{0.3826834f,-0.9238795f},{0.7071068f,-0.7071068f},{0.9238795f,-0.3826834f}};
static constexpr uint8_t kStars[36][2] = {{19,43},{92,97},{165,225},{238,187},{71,223},{144,93},{217,37},{50,55},{123,147},{196,73},{29,73},{102,147},{175,55},{8,37},{81,93},{154,223},{227,187},{60,225},{133,97},{206,43},{39,63},{112,157},{185,85},{18,87},{91,163},{164,73},{237,57},{70,115},{143,7},{216,213},{49,13},{122,127},{195,75},{28,97},{101,193},{174,123}};

inline uint16_t glyph(char ch) {
  // Three columns by five rows, top row in the low three bits.
  switch (ch) {
    case '0': return 0x7b6f;
    case '1': return 0x74b2;
    case '2': return 0x79cf;
    case '3': return 0x73cf;
    case '4': return 0x13ed;
    case '5': return 0x73e7;
    case '6': return 0x7be7;
    case '7': return 0x248f;
    case '8': return 0x7bef;
    case '9': return 0x73ef;
    case 'A': return 0x5bea;
    case 'E': return 0x79a7;
    case 'F': return 0x49a7;
    case 'G': return 0x7b67;
    case 'I': return 0x7497;
    case 'M': return 0x5bfd;
    case 'O': return 0x7b6f;
    case 'P': return 0x49ae;
    case 'R': return 0x5bae;
    case 'S': return 0x73e7;
    case 'T': return 0x2497;
    case 'U': return 0x7b6d;
    case 'V': return 0x2b6d;
    case 'Y': return 0x24ad;
    case 'D': return 0x6b6e;
    case 'N': return 0x5bfd;
    case 'X': return 0x5aad;
    case 'W': return 0x5fed;
    default: return 0;
  }
}

inline void text(render::FluidRaster &raster, const char *value, int x, int y,
                 uint8_t color, float opacity = 1) {
  for (; *value; ++value, x += 4) {
    const uint16_t bits = glyph(*value);
    for (int row = 0; row < 5; ++row) {
      const unsigned ink = (bits >> (row * 3)) & 7;
      for (int column = 0; column < 3; ++column)
        if (ink & (4 >> column)) raster.vectorPoint(x + column, y + row, color, opacity, 1.1f);
    }
  }
}

inline void ship(render::FluidRaster &raster, float x, float y, float angle,
                 float scale, uint8_t color, float width) {
  const float c = cosf(angle), s = sinf(angle);
  static constexpr Ray points[4] = {{10,0},{-6.5f,-6.5f},{-3.4f,0},{-6.5f,6.5f}};
  float previousX = x + scale * (points[3].x * c - points[3].y * s);
  float previousY = y + scale * (points[3].x * s + points[3].y * c);
  for (int i = 0; i < 4; ++i) {
    const float nextX = x + scale * (points[i].x * c - points[i].y * s);
    const float nextY = y + scale * (points[i].x * s + points[i].y * c);
    raster.vectorLine(previousX, previousY, nextX, nextY, color, 1, width);
    previousX = nextX; previousY = nextY;
  }
}

inline void flame(render::FluidRaster &raster, const Frame &frame, float c, float s) {
  const float length = 5 + fminf(1, fmaxf(0, frame.thrust)) * 8 + sinf(frame.time * 52) * 2;
  const Ray points[3] = {{-6,-3},{-7-length,0},{-6,3}};
  for (int i = 1; i < 3; ++i)
    raster.vectorLine(119.5f + points[i-1].x*c - points[i-1].y*s,
                      119.5f + points[i-1].x*s + points[i-1].y*c,
                      119.5f + points[i].x*c - points[i].y*s,
                      119.5f + points[i].x*s + points[i].y*c, 5, 1, .9f);
}

inline void structureLine(render::FluidRaster &raster, const StructureFrame &structure,
                          float ax, float ay, float bx, float by,
                          uint8_t color, float opacity, float width) {
  turnStructure(ax, ay, structure.quarter); turnStructure(bx, by, structure.quarter);
  raster.vectorLine(119.5f + structure.x + ax, 119.5f + structure.y + ay,
                    119.5f + structure.x + bx, 119.5f + structure.y + by,
                    color, opacity, width);
}

inline void ornamentLine(render::FluidRaster &raster, const StructureFrame &object,
                         const StructureOrnament &ornament, float ax, float ay, float bx, float by,
                         uint8_t color, float opacity, float width) {
  turnStructure(ax, ay, ornament.quarter); turnStructure(bx, by, ornament.quarter);
  structureLine(raster, object, ornament.x + ax, ornament.y + ay,
                ornament.x + bx, ornament.y + by, color, opacity, width);
}

inline void ornaments(render::FluidRaster &raster, const StructureFrame &object, float time) {
  int count = 0;
  const StructureOrnament *items = structureOrnaments(object.kind, count);
  for (int index = 0; index < count; ++index) {
    const StructureOrnament &item = items[index];
    if (item.kind == LightRow) {
      for (int lamp = 0; lamp < item.a; ++lamp) {
        // Local preset/index seeds keep dead windows fixed to the hull while
        // the camera travels. Most lamps remain steady; only a few dim slowly.
        const int seed = object.kind * 37 + index * 11 + lamp * 7;
        const bool dark = seed % 9 == 0 || (object.kind == Wreck && seed % 4 != 0);
        const bool dim = !dark && seed % 17 == 0 && sinf(time * 1.3f + seed) > .94f;
        const float x = lamp * item.b;
        ornamentLine(raster, object, item, x - 1.6f, 0, x + 1.6f, 0,
                     dark ? 7 : 5, dark ? .16f : dim ? .28f : .78f, dark ? 1.25f : 1.8f);
      }
    } else if (item.kind == Panel) {
      const float w = item.a * .5f, h = item.b * .5f;
      const Ray corners[8] = {{-w+2,-h},{w-2,-h},{w,-h+2},{w,h-2},
                               {w-2,h},{-w+2,h},{-w,h-2},{-w,-h+2}};
      for (int edge = 0; edge < 8; ++edge) {
        const Ray &a = corners[edge], &b = corners[(edge+1)%8];
        ornamentLine(raster, object, item, a.x, a.y, b.x, b.y, 7, .65f, .8f);
      }
    } else if (item.kind == Dish) {
      const float radius = item.a;
      // Side-on parabolic reflector: rim, curved bowl, feed horn and a sturdy
      // mast read as a dish even on the tiny round screen.
      for (int arc = 0; arc < 8; ++arc) {
        const float ax = -1.0f + arc * .25f, bx = ax + .25f;
        ornamentLine(raster, object, item, ax * radius, .42f * radius * (1 - ax * ax),
                     bx * radius, .42f * radius * (1 - bx * bx), 0, .9f, 1.15f);
      }
      ornamentLine(raster, object, item, -radius, 0, radius, 0, 7, .65f, .8f);
      ornamentLine(raster, object, item, -radius * .85f, radius * .12f, 0, -radius * .55f, 1, .75f, .85f);
      ornamentLine(raster, object, item, radius * .85f, radius * .12f, 0, -radius * .55f, 1, .75f, .85f);
      ornamentLine(raster, object, item, -radius * .13f, -radius * .55f,
                   radius * .13f, -radius * .55f, item.b ? 5 : 7, item.b ? .9f : .55f, 1.5f);
      ornamentLine(raster, object, item, 0, radius * .42f, 0, radius * 1.15f, 0, .85f, 1.5f);
      ornamentLine(raster, object, item, -radius * .35f, radius * 1.15f,
                   radius * .35f, radius * 1.15f, 0, .85f, 1.3f);
      if (item.b && sinf(time * 1.15f + index) > .86f)
        ornamentLine(raster, object, item, -1, -radius * .55f, 1, -radius * .55f, 4, 1, 2.0f);
    }
  }
}

inline void structure(render::FluidRaster &raster, const StructureFrame &object, float time) {
  if (!isfinite(object.x) || !isfinite(object.y) || object.kind > Wreck || object.quarter > 3) return;
  int count = 0;
  const StructureSegment *segments = structureSegments(object.kind, count);
  uint16_t markedCargo = 0;
  for (int j = 0; j < count; ++j) {
    const StructureSegment &segment = segments[j];
    const bool present = segmentPresent(segment, object.broken);
    if (segment.kind == Gate) {
      const float dx = segment.bx - segment.ax, dy = segment.by - segment.ay;
      const float length = sqrtf(dx * dx + dy * dy), nx = -dy / length, ny = dx / length;
      // Heavy posts remain when the luminous gate has been shot open.
      structureLine(raster, object, segment.ax - nx * 6, segment.ay - ny * 6,
                    segment.ax + nx * 6, segment.ay + ny * 6, 3, 1, 2.0f);
      structureLine(raster, object, segment.bx - nx * 6, segment.by - ny * 6,
                    segment.bx + nx * 6, segment.by + ny * 6, 3, 1, 2.0f);
      if (!present) continue;
      const float mx = (segment.ax + segment.bx) * .5f, my = (segment.ay + segment.by) * .5f;
      const float tx = dx / length, ty = dy / length;
      structureLine(raster, object, segment.ax, segment.ay, segment.bx, segment.by, 4, .85f, 1.5f);
      structureLine(raster, object, mx - tx * 5, my - ty * 5, mx + nx * 5, my + ny * 5, 4, 1, 1.5f);
      structureLine(raster, object, mx + nx * 5, my + ny * 5, mx + tx * 5, my + ty * 5, 4, 1, 1.5f);
      structureLine(raster, object, mx + tx * 5, my + ty * 5, mx - nx * 5, my - ny * 5, 4, 1, 1.5f);
      structureLine(raster, object, mx - nx * 5, my - ny * 5, mx - tx * 5, my - ty * 5, 4, 1, 1.5f);
      continue;
    }
    if (!present) continue;
    const bool detail = segment.kind == Detail, cargo = segment.kind == Cargo;
    structureLine(raster, object, segment.ax, segment.ay, segment.bx, segment.by,
                  detail ? 7 : cargo ? 2 : 0, detail ? .62f : 1.0f,
                  detail ? .85f : cargo ? 1.3f : 1.8f);
    if (cargo && !(markedCargo & (1u << segment.bit))) {
      markedCargo |= static_cast<uint16_t>(1u << segment.bit);
      float left = segment.ax, right = segment.ax, top = segment.ay, bottom = segment.ay;
      for (int n = j; n < count; ++n) if (segments[n].kind == Cargo && segments[n].bit == segment.bit) {
        left = fminf(left, fminf(segments[n].ax, segments[n].bx));
        right = fmaxf(right, fmaxf(segments[n].ax, segments[n].bx));
        top = fminf(top, fminf(segments[n].ay, segments[n].by));
        bottom = fmaxf(bottom, fmaxf(segments[n].ay, segments[n].by));
      }
      structureLine(raster, object, left, top, right, bottom, 2, .72f, .9f);
      structureLine(raster, object, left, bottom, right, top, 2, .72f, .9f);
    }
  }
  ornaments(raster, object, time);
  if (object.kind == Relay || object.kind == Station) {
    float x = object.kind == Relay ? 0.0f : -84.0f;
    float y = object.kind == Relay ? -62.0f : -90.0f;
    turnStructure(x, y, object.quarter);
    const float phase = sinf(time * 2.3f + object.kind * 2.0f);
    raster.vectorPoint(119.5f + object.x + x, 119.5f + object.y + y,
                       4, phase > .65f ? 1.0f : .28f, phase > .65f ? 2.5f : 1.6f);
  }
}
} // namespace detail

constexpr uint16_t rgb565(unsigned r, unsigned g, unsigned b) {
  return static_cast<uint16_t>(((r & 248) << 8) | ((g & 252) << 3) | (b >> 3));
}

inline uint16_t composite(uint8_t encoded) {
  static constexpr uint16_t colors[8] = {
    rgb565(196,215,205), rgb565(164,197,180), rgb565(209,220,186),
    rgb565(241,244,221), rgb565(229,246,177), rgb565(216,234,166),
    rgb565(150,178,119), rgb565(132,158,141)
  };
  const uint8_t ink = render::FluidRaster::basePixel(encoded);
  return ink ? render::FluidRaster::shade(colors[(ink - 1) >> 2], ((ink - 1) & 3) + 1) : 0;
}

inline void drawAsteroids(render::FluidRaster &raster, const Frame &frame) {
  raster.beginVectorFrame();
  for (int i = 0; i < 36; ++i) {
    float x = detail::kStars[i][0] - frame.starOffsetX;
    float y = detail::kStars[i][1] - frame.starOffsetY;
    if (x < 0) x += 240;
    if (y < 0) y += 240;
    raster.vectorPoint(x, y, 7, .40f, .9f);
  }
  const int structureCount = frame.structureCount < kMaxStructures ? frame.structureCount : kMaxStructures;
  for (int i = 0; i < structureCount; ++i) detail::structure(raster, frame.structures[i], frame.time);
  const int rockCount = frame.rockCount < kMaxRocks ? frame.rockCount : kMaxRocks;
  for (int index = 0; index < rockCount; ++index) {
    const RockFrame &rock = frame.rocks[index];
    if (!isfinite(rock.x) || !isfinite(rock.y) || !isfinite(rock.angle) ||
        !rock.radius || rock.radius > 50 || rock.tier < 1 || rock.tier > 3) continue;
    const int count = rock.tier == 1 ? 7 : 10;
    const detail::Ray *rays = count == 7 ? detail::kSeven : detail::kTen;
    const float c = cosf(rock.angle), s = sinf(rock.angle);
    const float radius = rock.radius / 255.0f;
    const uint8_t color = static_cast<uint8_t>(3 - rock.tier);
    float previousX = 0, previousY = 0;
    for (int i = 0; i <= count; ++i) {
      const int vertex = i == count ? 0 : i;
      const float r = radius * rock.vertices[vertex];
      const float localX = rays[vertex].x * r, localY = rays[vertex].y * r;
      const float x = 119.5f + rock.x + localX * c - localY * s;
      const float y = 119.5f + rock.y + localX * s + localY * c;
      if (i) raster.vectorLine(previousX, previousY, x, y, color, 1, rock.tier == 3 ? 1.15f : .95f);
      previousX = x; previousY = y;
    }
  }
  const int bulletCount = frame.bulletCount < kMaxBullets ? frame.bulletCount : kMaxBullets;
  for (int i = 0; i < bulletCount; ++i)
    raster.vectorPoint(119.5f + frame.bullets[i].x, 119.5f + frame.bullets[i].y, 4, 1, 2.1f);
  const int particleCount = frame.particleCount < kMaxParticles ? frame.particleCount : kMaxParticles;
  for (int i = 0; i < particleCount; ++i) {
    const ParticleFrame &particle = frame.particles[i];
    const float x = 119.5f + particle.x * .25f, y = 119.5f + particle.y * .25f;
    raster.vectorLine(x, y, x - particle.dx * .0625f, y - particle.dy * .0625f,
                      5, particle.alpha / 255.0f, .8f);
  }
  if (!frame.gameOver && isfinite(frame.heading)) {
    if (frame.thrust > .02f && !frame.sensorPaused)
      detail::flame(raster, frame, cosf(frame.heading), sinf(frame.heading));
    if (frame.shieldSeconds > 0) {
      for (int i = 0; i < 16; i += 2) {
        raster.vectorLine(119.5f + detail::kShield[i].x * 15,
                          119.5f + detail::kShield[i].y * 15,
                          119.5f + detail::kShield[i+1].x * 15,
                          119.5f + detail::kShield[i+1].y * 15, 6, .7f, .8f);
      }
    }
    detail::ship(raster, 119.5f, 119.5f, frame.heading, 1, 3, 1.2f);
  }
  // The exploration view has no persistent score or life HUD.
  if (frame.gameOver) {
    detail::text(raster, "GAME OVER", 102, 102, 3);
    detail::text(raster, "FIRE TO RETRY", 94, 137, 6);
  } else if (frame.sensorPaused) {
    detail::text(raster, "IMU PAUSED", 100, 147, 6);
  }
}

} // namespace asteroids
} // namespace sand

#endif

