#ifndef SIMCIRCLE_ASTEROIDS_STRUCTURES_H
#define SIMCIRCLE_ASTEROIDS_STRUCTURES_H

#include <stdint.h>

namespace sand { namespace asteroids {

constexpr int kMaxStructures = 6;
enum StructureKind : uint8_t { Relay = 0, Station = 1, Bulkhead = 2, Wreck = 3 };
enum SegmentKind : uint8_t { Hull = 0, Gate = 1, Cargo = 2, Detail = 3 };
struct StructureSegment {
  int16_t ax, ay, bx, by;
  uint8_t kind, bit;
};

// Geometry stays in flash. A whole gate/cargo pod shares a break bit, so all
// of its outline opens together. Dimensions leave ample room for the ship.
static constexpr StructureSegment kRelaySegments[] = {
  {-54,-46,54,-46,Hull,0}, {-54,-46,-54,46,Hull,0},
  {54,-46,54,46,Hull,0}, {-54,46,-18,46,Hull,0}, {18,46,54,46,Hull,0},
  {-18,46,18,46,Gate,0}, {-54,0,2,0,Hull,0},
  {28,18,42,18,Cargo,1}, {42,18,42,32,Cargo,1},
  {42,32,28,32,Cargo,1}, {28,32,28,18,Cargo,1}
};
static constexpr StructureSegment kStationSegments[] = {
  {-100,-90,-24,-90,Hull,0}, {24,-90,100,-90,Hull,0},
  {-100,-90,-100,90,Hull,0}, {100,-90,100,90,Hull,0},
  {-100,90,-24,90,Hull,0}, {24,90,100,90,Hull,0},
  {-24,90,24,90,Gate,0}, {-24,-90,24,-90,Gate,1},
  {-100,30,28,30,Hull,0}, {-28,-30,100,-30,Hull,0},
  {-72,-70,-72,-48,Detail,0}, {-72,-48,-50,-48,Detail,0},
  {56,52,80,52,Cargo,2}, {80,52,80,72,Cargo,2},
  {80,72,56,72,Cargo,2}, {56,72,56,52,Cargo,2},
  {-100,-64,-112,-64,Detail,0}, {-112,-64,-112,-24,Detail,0},
  {100,44,112,44,Detail,0}, {112,44,112,76,Detail,0}
};
static constexpr StructureSegment kBulkheadSegments[] = {
  {-210,-9,130,-9,Hull,0}, {-210,9,130,9,Hull,0},
  {-210,-9,-210,9,Hull,0}, {130,-9,130,9,Hull,0},
  {174,-24,210,-24,Hull,0}, {210,-24,210,24,Hull,0},
  {210,24,174,24,Hull,0}, {174,24,174,-24,Hull,0},
  {130,0,174,0,Gate,0},
  {-186,-9,-186,9,Detail,0}, {-126,-9,-126,9,Detail,0},
  {-66,-9,-66,9,Detail,0}, {-6,-9,-6,9,Detail,0},
  {54,-9,54,9,Detail,0}, {192,-14,192,14,Detail,0}
};
static constexpr StructureSegment kWreckSegments[] = {
  {-36,-18,-8,-18,Hull,0}, {-36,-18,-36,18,Hull,0},
  {-36,18,16,18,Hull,0}, {16,18,16,8,Hull,0},
  {16,-18,38,-18,Cargo,0},
  {38,-18,38,4,Cargo,0}, {38,4,16,4,Cargo,0}, {16,4,16,-18,Cargo,0}
};

enum OrnamentKind : uint8_t { LightRow = 0, Panel = 1, Dish = 2 };
struct StructureOrnament {
  int16_t x, y;
  uint8_t kind, quarter;
  int8_t a, b;
};
// Render-only details never enter collision or state arrays. LightRow uses
// (count, spacing); Panel uses (width, height); Dish uses (radius, powered).
// Coordinates remain inside each preset's existing visible bounding radius.
static constexpr StructureOrnament kRelayOrnaments[] = {
  {-27,-39,Panel,0,40,8}, {27,-39,Panel,0,40,8},
  {-42,-39,LightRow,0,4,10}, {12,-39,LightRow,0,4,10},
  {-43,40,LightRow,0,3,8}, {27,40,LightRow,0,3,8},
  {48,-28,LightRow,1,6,10}, {0,-60,Dish,0,12,1}
};
static constexpr StructureOrnament kStationOrnaments[] = {
  {-62,-84,Panel,0,60,8}, {62,-84,Panel,0,60,8},
  {-62,84,Panel,0,60,8}, {62,84,Panel,0,60,8},
  {-86,-84,LightRow,0,5,12}, {38,-84,LightRow,0,5,12},
  {-86,84,LightRow,0,5,12}, {38,84,LightRow,0,5,12},
  {-86,24,LightRow,0,7,16}, {-14,-36,LightRow,0,7,16},
  {-94,-62,LightRow,1,7,20}, {94,-62,LightRow,1,7,20},
  {-48,-106,Dish,0,14,1}, {110,60,Dish,1,9,0}
};
static constexpr StructureOrnament kBulkheadOrnaments[] = {
  {-170,0,Panel,0,48,14}, {-110,0,Panel,0,48,14},
  {-50,0,Panel,0,48,14}, {10,0,Panel,0,48,14}, {70,0,Panel,0,48,14},
  {-194,0,LightRow,0,26,12}, {192,0,Panel,0,28,38},
  {184,-13,LightRow,0,3,8}, {184,13,LightRow,0,3,8}, {192,-34,Dish,0,9,0}
};
static constexpr StructureOrnament kWreckOrnaments[] = {
  {-16,11,Panel,0,30,8}, {-28,11,LightRow,0,4,8},
  {-28,-12,LightRow,0,2,12}, {-18,-29,Dish,0,9,0}
};

inline const StructureOrnament *structureOrnaments(uint8_t kind, int &count) {
  switch (kind) {
    case Relay: count = sizeof(kRelayOrnaments) / sizeof(kRelayOrnaments[0]); return kRelayOrnaments;
    case Station: count = sizeof(kStationOrnaments) / sizeof(kStationOrnaments[0]); return kStationOrnaments;
    case Bulkhead: count = sizeof(kBulkheadOrnaments) / sizeof(kBulkheadOrnaments[0]); return kBulkheadOrnaments;
    case Wreck: count = sizeof(kWreckOrnaments) / sizeof(kWreckOrnaments[0]); return kWreckOrnaments;
    default: count = 0; return nullptr;
  }
}

inline const StructureSegment *structureSegments(uint8_t kind, int &count) {
  switch (kind) {
    case Relay: count = sizeof(kRelaySegments) / sizeof(kRelaySegments[0]); return kRelaySegments;
    case Station: count = sizeof(kStationSegments) / sizeof(kStationSegments[0]); return kStationSegments;
    case Bulkhead: count = sizeof(kBulkheadSegments) / sizeof(kBulkheadSegments[0]); return kBulkheadSegments;
    case Wreck: count = sizeof(kWreckSegments) / sizeof(kWreckSegments[0]); return kWreckSegments;
    default: count = 0; return nullptr;
  }
}
inline float structureRadius(uint8_t kind) {
  return kind == Station ? 145.0f : kind == Bulkhead ? 214.0f : kind == Wreck ? 62.0f : 83.0f;
}
inline bool segmentPresent(const StructureSegment &segment, uint16_t broken) {
  return (segment.kind != Gate && segment.kind != Cargo) || !(broken & (1u << segment.bit));
}
inline void turnStructure(float &x, float &y, uint8_t quarter) {
  const float originalX = x;
  switch (quarter & 3) {
    case 1: x = -y; y = originalX; break;
    case 2: x = -x; y = -y; break;
    case 3: x = y; y = -originalX; break;
    default: break;
  }
}

} } // namespace sand::asteroids
#endif
