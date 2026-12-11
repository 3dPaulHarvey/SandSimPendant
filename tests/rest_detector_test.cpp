#include "../shared/RestDetector.h"
#include <assert.h>
#include <stdio.h>

int main() {
  motion::RestDetector detector;
  uint32_t now = 1000;
  assert(!detector.sample(now, true, .6f, .0f, .8f, 0, 0, 0).enter);
  for (int i = 1; i < 600; ++i) {
    now += 5000;
    assert(!detector.sample(now, true, .6f, 0, .8f, 0, 0, 0).enter);
  }
  assert(detector.quietProgress() > .99f && !detector.active());
  now += 5000;
  assert(detector.sample(now, true, .6f, 0, .8f, 0, 0, 0).enter);
  assert(detector.active());
  now += 5000;
  assert(detector.sample(now, true, .7f, 0, .7f, 0, 0, 0).wake);
  assert(!detector.active());
  // A fault, stale data, or intermediate movement restarts all three seconds.
  detector.reset();
  for (int i = 0; i < 550; ++i) {
    now += 5000; assert(!detector.sample(now, true, 0, 0, 1, 0, 0, 0).enter);
  }
  detector.poll(now + 60000, true);
  assert(detector.quietProgress() == 0);
  now += 65000;
  for (int i = 0; i < 550; ++i) {
    now += 5000; assert(!detector.sample(now, true, 0, 0, 1, 0, 0, 0).enter);
  }
  detector.poll(now, false);
  for (int i = 0; i < 550; ++i) {
    now += 5000; assert(!detector.sample(now, true, 0, 0, 1, 0, 0, 0).enter);
  }
  now += 5000;
  assert(!detector.sample(now, true, .04f, 0, 1, 0, 0, 0).enter);
  assert(detector.quietProgress() == 0);
  // Duplicate timestamps cannot progress, slow sustained gyro cannot qualify.
  detector.reset();
  for (int i = 0; i < 1000; ++i) assert(!detector.sample(now, true, 0, 0, 1, 0, 0, 0).enter);
  assert(detector.quietProgress() == 0);
  for (int i = 0; i < 1000; ++i) {
    now += 5000; assert(!detector.sample(now, true, 0, 0, 1, 0, 0, 4).enter);
  }
  // uint32 micros wrap works with a genuinely continuous stream.
  detector.reset(); now = UINT32_MAX - 1000000;
  detector.sample(now, true, 0, 1, 0, 0, 0, 0);
  for (int i = 1; i <= 600; ++i) {
    now += 5000;
    const auto result = detector.sample(now, true, 0, 1, 0, 0, 0, 0);
    assert(result.enter == (i == 600));
  }
  now += 5000;
  assert(detector.sample(now, true, 0, 1, 0, 0, 7, 0).wake);
  detector.setActive(); assert(detector.active());
  now += 5000;
  assert(detector.sample(now, true, 0, 1, 0, 8, 0, 0).wake);
  printf("Rest detector: three-second fresh tilted rest, cancellation, faults, stale reads, gyro and wrap passed.\n");
}
