#include <iomanip>
#include <iostream>
#include "../Gravity_Sand/SandSimulation.h"

// Read-only native oracle: copy the actual firmware solver's public snapshots.
// Browser tests use its initial state and compare short uniform-radius motion.
int main() {
  std::cout << std::setprecision(9);
  const float scales[] = {1.0f, 2.2f, 3.6f};
  const int counts[] = {36, 16, 8};
  std::cout << "{\"cases\":[";
  for (int test = 0; test < 3; ++test) {
    sand::Simulation simulation;
    if (!simulation.configure(scales[test], counts[test], 314159)) return 1;
    if (test) std::cout << ',';
    std::cout << "{\"radius\":" << simulation.dotRadius()
            << ",\"boundaryRadius\":" << sand::Simulation::kCircleRadius
            << ",\"gx\":0.18,\"gy\":0.29,\"dt\":" << 1.0f / 240.0f
            << ",\"snapshots\":[";
  for (int frame = 0; frame <= 16; ++frame) {
    if (frame) {
      simulation.step(0.18f, 0.29f, 1.0f / 240.0f);
      std::cout << ',';
    }
    std::cout << '[';
    for (int i = 0; i < simulation.particleCount(); ++i) {
      if (i) std::cout << ',';
      const sand::Particle &p = simulation.particle(i);
      std::cout << "{\"id\":" << i + 1 << ",\"x\":" << p.x - sand::Simulation::kCenter
                << ",\"y\":" << p.y - sand::Simulation::kCenter
                << ",\"vx\":" << p.vx << ",\"vy\":" << p.vy
                << ",\"radius\":" << simulation.dotRadius() * 2.0f << '}';
    }
    std::cout << ']';
  }
    std::cout << "]}";
  }
  std::cout << "]}\n";
}
