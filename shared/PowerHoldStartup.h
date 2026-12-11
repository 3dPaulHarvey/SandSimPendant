#pragma once

#include <stdint.h>

namespace powerhold {
// Direct register hold runs at CORE priority 0, before all global constructors.
bool earlyStartupAsserted();
bool heldAtConstructorCheckpoint();
uint32_t coreToConstructorMicros();
uint32_t constructorCheckpointMicros();
}  // namespace powerhold
