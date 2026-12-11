# ESP32-S3 Super Mini reference photos

Retrieved 2026-12-07 for the photo-based wiring guide. These depict the reference
Super Mini layout, not a photograph of the owner's particular Aideepen board.

- `esp32s3-front.webp`: [ESP32 Bit Pirate board page](https://geo-tp.github.io/ESP32-Bit-Pirate/boards/esp32-s3-super-mini/),
  [original transparent front image](https://geo-tp.github.io/ESP32-Bit-Pirate/boards/images/large/esp32-s3-super-mini.webp).
  The original is 960 x 960; USB points right. The diagram rotates the embedded
  image -90 degrees so USB points up. The PDF renderer preserves its alpha channel.
- `esp32s3-front-back.jpg`: [Nologo reference page](https://www.nologo.tech/product/esp32/esp32s3/esp32s3supermini/esp32S3SuperMini.html),
  [original front/back photo](https://www.nologo.tech/assets/img/esp32/esp32s3supermini/esp32s3.jpg).
  The original is 1260 x 1260. A vector clipping window shows the rear battery pads.

Both original files are retained unchanged. The front image is losslessly
transcoded to PNG in memory for SVG/PDF compatibility, without changing pixels.
Photo attribution is retained in the diagram footer. No image license is asserted.

## Physical positions

Verified against the photos and the saved [Nologo pinout](../../fritzing-latch/reference/esp32s3-pinout.jpg)
and [schematic](../../fritzing-latch/reference/esp32s3-schematic.png).

With **USB at the top, looking at the front**:

| Row from top | Left | Right |
| --- | --- | --- |
| 1 | TX | 5V |
| 2 | RX | GND |
| 3 | GPIO1 | 3V3 |
| 4 | GPIO2 | GPIO13 |
| 5 | GPIO3 | GPIO12 |
| 6 | GPIO4 | GPIO11 |
| 7 | GPIO5 | GPIO10 |
| 8 | GPIO6 | GPIO9 |
| 9 | GPIO7 | GPIO8 |

The rear inset uses Nologo photo coordinates B+ approximately (319, 684) and B-
approximately (367, 633). These are the large rectangular pads with matching
silkscreen. This oblique photo differs from a straight-on USB-top rear view,
where B+ is the left pad and B- is the right pad.

Front photo hole centers, coordinate transforms, net names and destinations are
saved in [photo-connections.json](../photo-connections.json). The project's
connections follow [FINAL_WIRING.md](../../../../FINAL_WIRING.md); the generic
pinout's default SPI/I2C functions do not override the configured GPIO mapping.
