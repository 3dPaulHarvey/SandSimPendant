#include "../Gravity_Sand/LcdWindowWriter.h"

#include <assert.h>
#include <stdio.h>
#include <vector>

struct Event {
  enum Kind { Mode, Byte, Word } kind;
  uint32_t value;
};

struct WireByte { uint8_t value; bool data; };

struct RecordingBus {
  bool data = true;
  std::vector<Event> events;
  std::vector<WireByte> wire;

  void dataMode(bool value) {
    data = value;
    events.push_back({Event::Mode, value ? 1u : 0u});
  }
  void write8(uint8_t value) {
    events.push_back({Event::Byte, value});
    wire.push_back({value, data});
  }
  void write32(uint32_t value) {
    events.push_back({Event::Word, value});
    // SPIClass::write32 sends the most significant byte first when the
    // Adafruit transaction uses MSBFIRST, just like its previous write16s.
    for (int shift = 24; shift >= 0; shift -= 8)
      wire.push_back({static_cast<uint8_t>(value >> shift), data});
  }
};

static void exactSequence(const RecordingBus &bus, size_t eventStart, size_t byteStart,
                          const uint8_t (&expected)[11]) {
  assert(bus.events.size() == eventStart + 11);
  assert(bus.wire.size() == byteStart + 11);
  const Event::Kind kinds[] = {
    Event::Mode, Event::Byte, Event::Mode, Event::Word,
    Event::Mode, Event::Byte, Event::Mode, Event::Word,
    Event::Mode, Event::Byte, Event::Mode
  };
  const unsigned modeIndices[] = {0, 2, 4, 6, 8, 10};
  for (unsigned i = 0; i < 11; ++i) {
    assert(bus.events[eventStart + i].kind == kinds[i]);
    assert(bus.wire[byteStart + i].value == expected[i]);
    const bool parameter = i != 0 && i != 5 && i != 10;
    assert(bus.wire[byteStart + i].data == parameter);
  }
  for (unsigned i = 0; i < 6; ++i)
    assert(bus.events[eventStart + modeIndices[i]].value == i % 2);
  assert(bus.data); // The normal RGB565 transfer must begin in data mode.
}

static void knownWindows() {
  RecordingBus bus;
  const uint8_t full[] = {0x2A, 0, 0, 0, 239, 0x2B, 0, 0, 0, 239, 0x2C};
  sand::render::writeGc9a01Window(bus, 0, 0, 240, 240);
  exactSequence(bus, 0, 0, full);

  const uint8_t corner[] = {0x2A, 0, 239, 0, 239, 0x2B, 0, 239, 0, 239, 0x2C};
  sand::render::writeGc9a01Window(bus, 239, 239, 1, 1);
  exactSequence(bus, 11, 11, corner);

  // Check every byte of the coordinate pair; ordinary 240px windows have a
  // zero high byte and alone would miss several endian/packing mistakes.
  const uint8_t wide[] = {0x2A, 0x12, 0x34, 0x12, 0x78,
                          0x2B, 0xAB, 0xCD, 0xAB, 0xEF, 0x2C};
  sand::render::writeGc9a01Window(bus, 0x1234, 0xABCD, 0x45, 0x23);
  exactSequence(bus, 22, 22, wide);
}

static uint16_t coordinate(const RecordingBus &bus, size_t first) {
  return static_cast<uint16_t>((static_cast<uint16_t>(bus.wire[first].value) << 8) |
                               bus.wire[first + 1].value);
}

static void repeatedAxesAndPixelAddresses() {
  const uint16_t windows[][4] = {
    {4, 8, 12, 16}, {4, 24, 12, 16}, // Same columns, changed rows.
    {32, 24, 20, 16}, {32, 24, 20, 16}, // Same rows, then an exact repeat.
    {0, 0, 240, 1}, {0, 239, 240, 1}, {239, 0, 1, 240},
    {0, 0, 240, 240}, {119, 119, 2, 2}
  };
  RecordingBus bus;
  for (const auto &window : windows) {
    const size_t first = bus.wire.size(), eventStart = bus.events.size();
    const uint16_t x = window[0], y = window[1], width = window[2], height = window[3];
    sand::render::writeGc9a01Window(bus, x, y, width, height);
    assert(bus.wire.size() == first + 11 && bus.events.size() == eventStart + 11);
    assert(!bus.wire[first].data && bus.wire[first].value == 0x2A);
    assert(!bus.wire[first + 5].data && bus.wire[first + 5].value == 0x2B);
    assert(!bus.wire[first + 10].data && bus.wire[first + 10].value == 0x2C);
    const uint16_t left = coordinate(bus, first + 1), right = coordinate(bus, first + 3);
    const uint16_t top = coordinate(bus, first + 6), bottom = coordinate(bus, first + 8);
    assert(left == x && top == y && right == x + width - 1 && bottom == y + height - 1);
    // Replay GC9A01's inclusive address counters to check the exact row-major
    // placement of the following existing pixel strip, including narrow strips.
    unsigned column = left, row = top;
    for (unsigned pixel = 0; pixel < unsigned(width) * height; ++pixel) {
      assert(column == x + pixel % width && row == y + pixel / width);
      if (++column > right) { column = left; if (++row > bottom) row = top; }
    }
    assert(column == left && row == top && bus.data);
  }
}

int main() {
  knownWindows();
  repeatedAxesAndPixelAddresses();
  puts("LCD windows preserve command/DC order, MSB-first bytes, repeated axes, and exact pixel addresses.");
}
