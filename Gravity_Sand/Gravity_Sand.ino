/*
  Reactive fluid test: ESP32-S3 Super Mini / GC9A01 / GY-521 MPU6050.
  Pin assignments are shared with MPU_Visualizer in shared/BoardConfig.h.

  GY-521 I2C wiring:
    VCC -> Q1 drain / switched B+, GND -> GND, SDA -> GPIO12, SCL -> GPIO13.
    INT is unused. AD0 low/floating = 0x68, high = 0x69.

  Board: ESP32S3 Dev Module, USB Mode: Hardware CDC and JTAG,
  USB CDC On Boot: Enabled. No PSRAM or new libraries needed.
  GPIO10 explodes; GPIO11 randomizes, or morphs while GPIO10 is held. Buttons connect to GND.
  GPIO5 senses the active-HIGH power button; GPIO6 drives the Q2 latch hold.
  Tune SandConfig.h. Serial monitor: 115200; '?' for help.
*/

#include <Arduino.h>
#include <HWCDC.h>
#include <SPI.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_GC9A01A.h>
#include <Preferences.h>
#include <esp_system.h>
#include <esp_random.h>
#include <bootloader_random.h>
#include <driver/gpio.h>
#include <stdarg.h>
#include <new>
#include <atomic>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include "PowerHoldStartup.h" // Direct GPIO6 HIGH in CORE startup, before all global constructors.
#include "SandConfig.h" // Edit the documented performance/feel controls here.
#include "SandSimulation.h"
#include "FluidVariation.h"
#include "FluidCluster.h"
#include "../shared/BoardConfig.h"
#include "../shared/PendantButtons.h"
#include "FluidRenderer.h"
#include "LcdWindowWriter.h"
#include "FluidMorphControl.h"
#include "FluidBackground.h"
#include "FluidCoverage.h"
#include "FluidPopulation.h"
#include "Screensaver.h"
#include "ScreensaverPowerTimer.h"
#include "ArcadeGames.h"
#include "GameButtonActions.h"
#include "ArcadeMotionInput.h"
#include "RickrollControl.h"
#include "RickrollOrientation.h"
#include "RickrollAsset.h"
#include "AsteroidsRenderer.h"
#include "BulletHellRenderer.h"
#include "TetrisRenderer.h"
#include "AsteroidsModePolicy.h"
#include "../shared/RestDetector.h"
#include "../shared/BoardMotion.h"
#include "../shared/ShakeInput.h"
#include "../shared/MotionHealth.h"
#include "../shared/TiltRgbLed.h"
#include "../shared/LatchController.h"

#if !ARDUINO_USB_MODE || !ARDUINO_USB_CDC_ON_BOOT
#error "Use the supplied uploader: hardware USB CDC must be enabled for the power guard."
#endif

constexpr int LCD_CS = hardware::kLcdCS, LCD_DC = hardware::kLcdDC;
constexpr int LCD_RST = hardware::kLcdReset;
constexpr int LCD_SCK = hardware::kLcdClock, LCD_MOSI = hardware::kLcdMosi;
constexpr int I2C_SDA = hardware::kI2cSda, I2C_SCL = hardware::kI2cScl;
constexpr uint32_t LCD_SPI_HZ = sand::config::kLcdSPIHz;
constexpr uint32_t STEP_US = (1000000UL + sand::config::kPhysicsHz / 2) / sand::config::kPhysicsHz;
constexpr uint32_t FRAME_US = (1000000UL + sand::config::kDisplayHz / 2) / sand::config::kDisplayHz;
constexpr int DISPLAY_SIZE = sand::Simulation::kDisplaySize;
constexpr int TILE_SIZE = sand::render::FluidRaster::kTileSize;

// Raw GPIO numbers. This write-only display does not need an SPI MISO pin.
constexpr int BUTTON_EXPLOSION = sand::config::kButtonExplosionPin;
constexpr int BUTTON_POPULATION = sand::config::kButtonPopulationPin;
constexpr bool usedHardwarePin(int pin) {
  return pin == LCD_CS || pin == LCD_DC || pin == LCD_RST || pin == LCD_SCK ||
         pin == LCD_MOSI || pin == I2C_SDA || pin == I2C_SCL ||
         pin == hardware::kRgbLed || pin == hardware::kPowerButton ||
         pin == hardware::kPowerHold || hardware::chargerControlPin(pin) || pin == 19 || pin == 20;
}
static_assert(BUTTON_EXPLOSION != BUTTON_POPULATION && !usedHardwarePin(BUTTON_EXPLOSION) &&
              !usedHardwarePin(BUTTON_POPULATION), "Button pin conflicts with LCD, I2C, RGB LED, power latch or USB");
static_assert(DISPLAY_SIZE == hardware::kDisplaySize, "Simulation and panel dimensions must match");
static_assert(sand::config::kPhysicsHz > 0 && sand::config::kDisplayHz > 0,
              "Update rates must be positive");
static_assert(sand::config::kRenderBandRows >= 1 && sand::config::kRenderBandRows <= 8,
              "Render bands must be 1..8 tile rows (bounded pixel buffer)");
static_assert(DISPLAY_SIZE == sand::render::FluidRaster::kSize, "Raster and panel dimensions must match");
static_assert(sand::config::kDotRadius * sand::config::kMaxVisualVariation * sand::config::kVisualSizeScale <=
              sand::render::FluidRaster::kMaxDotRadius, "Dot size exceeds renderer capacity");

Adafruit_GC9A01A tft(&SPI, LCD_DC, LCD_CS, LCD_RST);
#if defined(ARDUINO_ARCH_ESP32) && defined(CONFIG_IDF_TARGET_ESP32S3)
sand::render::Esp32S3LcdWindowWriter lcdWindowWriter(SPI);
#endif
sand::Simulation simulation;
// The loop core owns saver/visual state; the LCD still receives copies only.
sand::saver::Controller screensaver;
motion::RestDetector restDetector;
bool saverActive = false, saverEnabled = true, sceneVisualsActive = false;
sand::arcade::Arena arcadeGames; // Mutually exclusive games share one fixed arena.
bool arcadeSensorPaused = false;
sand::arcade::MotionInput arcadeMotion;
sand::rickroll::Controller rickroll;
sand::rickroll::Orientation rickrollOrientation;
uint32_t rickrollEntries = 0;
uint32_t asteroidsEntries = 0, bulletHellEntries = 0, tetrisEntries = 0, arcadeRandomizeRolls = 0;
uint32_t asteroidsRandomEntries = 0, bulletHellRandomEntries = 0, tetrisRandomEntries = 0;
uint32_t arcadeUpdates = 0, arcadeUpdateUs = 0, arcadeUpdateMaxUs = 0;
uint32_t arcadeSerialFireUntilMs = 0;
bool arcadeSerialFire = false;
sand::saver::Effect nextManualSaverEffect = sand::saver::Effect::Spiral;
sand::Simulation::SceneParticle sceneSeeds[sand::Simulation::kMaxParticleCount];
float sceneMorphFrom[sand::Simulation::kMaxParticleCount][4] = {};
sand::render::Shape sceneMorphTargets[sand::Simulation::kMaxParticleCount];
bool sceneMorphActive = false;
uint32_t sceneMorphStartedMs = 0, lastSaverUpdateUs = 0, lastVisualUpdateUs = 0;
uint32_t saverEntries = 0, saverWakes = 0;
float restingCenterX = 0, restingCenterY = 0;
bool haveRestingCenter = false;
uint8_t overlayMode = 1; // 0 off, 1 occasional fade, 2 forced for measurement.
bool overlayBudgetAllows = true;
float displayedOverlay = 0;
uint32_t overlayEpochMs = 0;
void startScreensaver(sand::saver::Effect effect);
bool wakeScreensaver(const char *reason);
void startArcade(sand::arcade::Mode mode, uint32_t seed, const char *reason);
bool leaveArcade(const char *reason);
void startRickroll(const char *reason);
bool leaveRickroll(const char *reason);
void fillLiveDots(sand::render::Dot *dots);
Preferences preferences;
bool preferencesReady = false;

// Great Wave on boot. A swatch remains locked until randomize or serial p.
uint8_t palette = 1;
uint32_t backgroundSeed = 0x6D726F34u;
uint8_t visualColors[sand::Simulation::kMaxParticleCount] = {};
sand::render::Shape particleShape = sand::render::Shape::Circle;
sand::variation::OddShape visualOddShape;
sand::render::MorphControl shapeMorph;
uint32_t morphStarts = 0, morphCompletions = 0;
float visualSizeVariation = 3.0f;
float visualStretchMax = 2.0f;
float spawnFill = 0;
sand::render::SpawnCoverage spawnCoverage; // Physics core only; no per-frame coverage scan.
uint32_t lcdSPIHz = LCD_SPI_HZ;
bool lcdTestActive = false;
uint8_t lcdWireMode = 0;
uint32_t lcdTestRequest = 0;
std::atomic<uint32_t> lcdTestPaints{0};
std::atomic<bool> lcdTestRunning{false};
std::atomic<bool> lcdSpiRestoreFailed{false};
std::atomic<uint32_t> lcdWireResult{0}, lcdWireLowResult{0}, lcdWireResultSequence{0};
constexpr int kLcdProbePins[] = {LCD_CS, LCD_DC, LCD_RST, LCD_SCK, LCD_MOSI};
struct LcdSignalReport {
  std::atomic<uint32_t> baselineAnd{0}, baselineOr{0}, observedAnd{0}, observedOr{0};
  std::atomic<uint32_t> weakFailures{0}, driveFailures{0}, otherChanges{0};
};
LcdSignalReport lcdSignalReports[4]; // MOSI HIGH/LOW, SCK HIGH/LOW.
std::atomic<uint32_t> lcdSignalSequence{0}, lcdSignalAbort{0};
std::atomic<uint32_t> lcdHoldStatus{0}, lcdHoldSequence{0};
constexpr unsigned kLcdSignalSamples = 128;
constexpr uint32_t kLcdHoldMs = 120000;
uint32_t impactSnapshots = 0;
int peakImpactDots = 0;

// The loop owns simulation, Wire, input, settings and Serial. The LCD task
// exclusively owns tft/SPI after setup. Frames contain copies, never pointers
// into live particles. A one-frame mailbox replaces stale pending frames.
struct RenderFrame {
  sand::render::Dot dots[sand::Simulation::kMaxParticleCount];
  sand::arcade::Frame arcade; // Shared snapshot payload, separate from retained fluid dots.
  int dotCount;
  float dotRadius; // Twice the scaled round physics radius, retaining visual overlap.
  float stretchMax;
  sand::render::Shape shape;
  sand::render::MorphFrame morph;
  uint8_t palette;
  uint32_t backgroundSeed;
  uint32_t spiHz;
  uint32_t capturedUs;
  uint32_t lcdTestRequest;
  bool lcdTestActive;
  uint8_t lcdWireMode;
  uint8_t overlayAlpha;
  bool screensaver;
  sand::arcade::Mode gameMode;
  bool rickrollActive;
  uint16_t rickrollFrame;
  float rickrollAngle;
};
static_assert(std::is_trivially_copyable<RenderFrame>::value, "Mailbox snapshots must remain byte-copyable");
void renderSand(const RenderFrame &frame); // Keep Arduino's prototype after this type.
struct RenderStageStats {
  uint32_t samples = 0;
  uint32_t rasterUs = 0, backgroundUs = 0, planUs = 0, composeUs = 0, spiUs = 0;
  uint32_t rasterMaxUs = 0, backgroundMaxUs = 0, spiMaxUs = 0;

  void record(uint32_t raster, uint32_t background, uint32_t plan,
              uint32_t compose, uint32_t spi) {
    ++samples;
    rasterUs += raster; backgroundUs += background; planUs += plan;
    composeUs += compose; spiUs += spi;
    if (raster > rasterMaxUs) rasterMaxUs = raster;
    if (background > backgroundMaxUs) backgroundMaxUs = background;
    if (spi > spiMaxUs) spiMaxUs = spi;
  }
};
struct RenderStats {
  uint32_t frames, changedFrames, totalUs, maxUs, pixels, windows;
  uint32_t ageTotalUs, maxAgeUs;
  uint32_t backgroundFields, backgroundTiles;
  uint32_t morphFrames, morphTotalUs, morphMaxUs;
  uint32_t overlayFrames, overlayTotalUs;
  RenderStageStats stages, morphStages;
};
QueueHandle_t renderQueue = nullptr;
TaskHandle_t renderTaskHandle = nullptr;
portMUX_TYPE renderStatsMux = portMUX_INITIALIZER_UNLOCKED;
RenderStats renderStats = {};
// The LCD copy is reserved once at setup from internal heap. This avoids
// exhausting the static DRAM linker region without changing total RAM use.
RenderFrame outgoingFrame;
RenderFrame *drawingFrame = nullptr;
// The loop-owned outgoing snapshot also retains per-dot visual attributes.
// Queue publication copies the frame; the LCD never reads this pointer.
sand::render::Dot *const sceneVisuals = outgoingFrame.dots;
sand::render::FluidRaster fluidRaster; // LCD task only; allocated in internal SRAM.
sand::render::FluidBackground fluidBackground; // Two small color grids; LCD core only.
uint16_t pixelStrip[DISPLAY_SIZE * TILE_SIZE * sand::config::kRenderBandRows];
// Preserve the decorative rim even when merged rectangles include blank
// exterior cells. A 1-bit background uses 7.2KB, rather than a full RGB frame.
GFXcanvas1 rimMask(DISPLAY_SIZE, DISPLAY_SIZE);
input::PendantButtons pendantButtons(sand::config::kButtonDebounceMs);
uint32_t explosionButtonEdges = 0, populationButtonEdges = 0;
uint32_t explosionButtonPresses = 0, populationButtonPresses = 0;
uint32_t morphButtonPresses = 0;

// This sketch uses neither ADC nor radio. Enable the internal ADC noise source
// only while drawing button choices, then release it. RF/ADC features added
// later must coordinate this source (see Espressif's RNG documentation).
class RandomEntropyScope {
public:
  RandomEntropyScope() { bootloader_random_enable(); }
  ~RandomEntropyScope() { bootloader_random_disable(); }
  RandomEntropyScope(const RandomEntropyScope &) = delete;
  RandomEntropyScope &operator=(const RandomEntropyScope &) = delete;
};

// Small bounded USB log queue: an absent monitor never blocks the sim.
char logQueue[16][200];
uint8_t logHead = 0, logTail = 0;
size_t logOffset = 0;
void logMessage(const char *format, ...) {
  uint8_t next = (logHead + 1) % 16;
  if (next == logTail) return;
  va_list args;
  va_start(args, format);
  vsnprintf(logQueue[logHead], sizeof(logQueue[0]), format, args);
  va_end(args);
  logHead = next;
}

void pumpLogs() {
  if (!Serial) {
    logHead = logTail = 0;
    logOffset = 0;
    return;
  }
  if (logHead == logTail) return;
  int room = Serial.availableForWrite();
  if (room <= 0) return;
  size_t remaining = strlen(logQueue[logTail]) - logOffset;
  size_t count = min(remaining, (size_t)min(room, 64));
  logOffset += Serial.write((uint8_t *)logQueue[logTail] + logOffset, count);
  if (logOffset == strlen(logQueue[logTail])) {
    logTail = (logTail + 1) % 16;
    logOffset = 0;
  }
}

bool readRegisters(uint8_t address, uint8_t reg, uint8_t *out,
                   uint8_t count, bool stopBetween = false) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  if (Wire.endTransmission(stopBetween) != 0) return false;
  if (Wire.requestFrom(address, count) != count) {
    while (Wire.available()) Wire.read();
    return false;
  }
  for (uint8_t i = 0; i < count; ++i) out[i] = Wire.read();
  return true;
}

motion::BoardMotion motionSensor(Wire, hardware::kImuCompatibilityId);
motion::ShakeInput shakeInput;
motion::MotionHealth motionHealth;
motion::StationaryCalibrator imuCalibrator(400);
bool imuCalibrationActive = false, imuCalibrationFaceDown = false;
uint32_t imuCalibrationStartedUs = 0, imuCalibrationLastSampleUs = 0;
motion::TiltRgbLed tiltRgbLed(LED_COLOR_ORDER_RGB);
// Main auto-off follows uninterrupted screensaver time, never device uptime.
LatchController powerLatch(0);
sand::power::ScreensaverTimer screensaverPowerTimer(sand::config::kPowerAutoOffMs);
uint32_t lastPowerReportMs = 0;
uint32_t powerSetupHoldUs = 0;

const char *powerReasonName() {
  switch (powerLatch.reason()) {
    case LatchController::Reason::Button: return "button";
    case LatchController::Reason::Timer: return "timer";
    case LatchController::Reason::Serial: return "serial";
    default: return "none";
  }
}

const char *powerStateName() {
  if (powerLatch.reason() != LatchController::Reason::None)
    return powerLatch.usbGuard() ? "OFF_WAIT_USB" : "HOLD_RELEASED";
  if (!powerLatch.armed()) return "WAIT_RELEASE";
  return powerLatch.pressed() ? "BUTTON_HELD" : "RUN";
}

void reportPowerConfig() {
  logMessage("POWER_CONFIG version=2 sense=5 hold=6 debounce_ms=%lu auto_off_ms=%lu auto_off_mode=screensaver uptime_auto_off_ms=0 led_order=RGB\n",
    (unsigned long)LatchController::kDebounceMs, (unsigned long)sand::config::kPowerAutoOffMs);
  logMessage("POWER_STARTUP stage=core0 direct=1 early_ok=%d ctor_hold=%d core_to_ctor_us=%lu ctor_us=%lu setup_us=%lu\n",
    powerhold::earlyStartupAsserted(), powerhold::heldAtConstructorCheckpoint(),
    (unsigned long)powerhold::coreToConstructorMicros(),
    (unsigned long)powerhold::constructorCheckpointMicros(),
    (unsigned long)powerSetupHoldUs);
}

void reportPower(uint32_t now) {
  logMessage("POWER ms=%lu state=%s raw5=%d hold6=%s read6=%d usb_guard=%d remaining_ms=%lu reason=%s saver=%d saver_ms=%lu\n",
    (unsigned long)now, powerStateName(), digitalRead(hardware::kPowerButton),
    powerLatch.holdPower() ? "HIGH" : "LOW", digitalRead(hardware::kPowerHold),
    powerLatch.usbGuard(),
    (unsigned long)(powerLatch.reason() == LatchController::Reason::None ? screensaverPowerTimer.remainingMs(now) : 0),
    powerReasonName(), saverActive, (unsigned long)screensaverPowerTimer.elapsedMs(now));
  lastPowerReportMs = now;
}

bool servicePower() {
  const uint32_t now = millis();
  // SOF-based detection covers an awake USB data host, not every VBUS source.
  powerLatch.update(now, digitalRead(hardware::kPowerButton) == HIGH, HWCDC::isPlugged());
  const bool hold = powerLatch.holdPower();
  digitalWrite(hardware::kPowerHold, hold ? HIGH : LOW);
  // Single LED owner: a power indication cannot be overwritten by tilt updates.
  if (!sand::config::kRgbLedEnabled || !hold) tiltRgbLed.setOverride(true, motion::TiltRgb());
  else if (powerLatch.reason() != LatchController::Reason::None)
    tiltRgbLed.setOverride(true, motion::TiltRgb(16, 0, 16));
  else if (powerLatch.pressed()) tiltRgbLed.setOverride(true, motion::TiltRgb(0, 16, 0));
  else tiltRgbLed.setOverride(false);

  static bool previousHold = true, previousPressed = false, previousArmed = false;
  static bool previousGuard = true;
  static LatchController::Reason previousReason = LatchController::Reason::None;
  if (hold != previousHold || powerLatch.pressed() != previousPressed ||
      powerLatch.armed() != previousArmed || powerLatch.usbGuard() != previousGuard ||
      powerLatch.reason() != previousReason || (uint32_t)(now - lastPowerReportMs) >= 1000) {
    reportPower(now);
    previousHold = hold;
    previousPressed = powerLatch.pressed();
    previousArmed = powerLatch.armed();
    previousGuard = powerLatch.usbGuard();
    previousReason = powerLatch.reason();
  }
  return hold;
}

void serviceScreensaverShutdown() {
  // Called only after serial, IMU and buttons: a wake at the deadline wins.
  const bool expired = screensaverPowerTimer.update(millis(), saverActive);
  // USB keeps the latch on without queuing a timer request. A subsequent wake
  // cancels the whole episode, including one that reached 60 seconds on USB.
  if (expired && !powerLatch.usbGuard()) powerLatch.requestOff(LatchController::Reason::Timer);
}
bool shakeEnabled = true;
float shakeGain = sand::config::kShakeGain, peakShakeImpulse = 0, peakShoveImpulse = 0;
uint32_t lastShakeSampleUs = 0, shakePulses = 0;
uint8_t imuAddress = 0;
bool imuOnline = false;
bool swapAxes = hardware::kImuSwapAxes;
bool invertX = hardware::kImuFlipX, invertY = hardware::kImuFlipY;
float accelX = 0, accelY = 0, accelZ = 0;
float filteredX = 0, filteredY = 0;
float gravityX = 0, gravityY = 1;
uint32_t imuErrors = 0;
int gravityMode = 0; // 0: automatic, 1..4: down/left/up/right, 5: demo.

void updateIMUState() {
  bool previous = imuOnline;
  imuOnline = motionSensor.online;
  imuAddress = motionSensor.address;
  accelX = motionSensor.accel.x;
  accelY = motionSensor.accel.y;
  accelZ = motionSensor.accel.z;
  filteredX = motionSensor.gravity.x;
  filteredY = motionSensor.gravity.y;
  imuErrors = motionSensor.errors;
  if (previous != imuOnline) {
    if (imuOnline) logMessage("IMU connected 0x%02X ID=0x%02X compat=%d; requested 200Hz/94Hz filter, tau8ms, calibration=%s.\n",
      imuAddress, motionSensor.identity, motionSensor.compatibilityMode(), motionSensor.calibration.valid ? "SAVED" : "NONE");
    else logMessage("%s disconnected; using screen-bottom gravity.\n", motion::kBoardImuName);
  }
}

bool beginIMU() {
  motionSensor.setMapping(swapAxes, invertX, invertY);
  bool ok = motionSensor.begin();
  updateIMUState();
  return ok;
}

int16_t signedWord(const uint8_t *bytes) {
  return (int16_t)(((uint16_t)bytes[0] << 8) | bytes[1]);
}

void failIMUCalibration(const char *reason) {
  imuCalibrationActive = false;
  restDetector.reset();
  logMessage("CAL FAIL: %s; previous offsets preserved.\n", reason);
}

void startIMUCalibration() {
  if (imuCalibrationActive) { failIMUCalibration("cancelled"); return; }
  if (!motionSensor.online || !motionSensor.motionReady || !motionHealth.trusted(micros())) {
    logMessage("CAL unavailable: wait for a healthy, fresh IMU stream.\n"); return;
  }
  if (arcadeGames.active() || rickroll.active() || lcdTestActive) {
    logMessage("CAL unavailable during a game or clip; w returns to fluid.\n"); return;
  }
  if (saverActive && !wakeScreensaver("calibration")) return;
  imuCalibrator.reset();
  imuCalibrationFaceDown = motionSensor.rawAccel.z < 0;
  imuCalibrationStartedUs = micros();
  imuCalibrationLastSampleUs = motionSensor.lastSampleUs;
  imuCalibrationActive = true;
  restDetector.reset(); shakeInput.reset(); lastShakeSampleUs = 0;
  logMessage("CAL START: keep flat and still for 400 fresh samples; chip %s. C cancels.\n",
    imuCalibrationFaceDown ? "down" : "up");
}

void updateIMUCalibration(bool fresh, bool fault) {
  const uint32_t nowUs = micros();
  if (fault || !motionSensor.online || !motionSensor.motionReady) {
    failIMUCalibration("sensor fault"); return;
  }
  if (static_cast<uint32_t>(nowUs - imuCalibrationLastSampleUs) > 100000) {
    failIMUCalibration("sensor reading gap"); return;
  }
  if (static_cast<uint32_t>(nowUs - imuCalibrationStartedUs) > 8000000) {
    failIMUCalibration("capture timed out"); return;
  }
  if (!fresh || motionSensor.lastSampleUs == imuCalibrationLastSampleUs) return;
  imuCalibrationLastSampleUs = motionSensor.lastSampleUs;
  if (!imuCalibrator.add(motionSensor.rawAccel, motionSensor.rawGyro)) {
    failIMUCalibration("invalid reading"); return;
  }
  if (!imuCalibrator.ready()) return;
  const auto result = imuCalibrator.finishFlat(imuCalibrationFaceDown);
  if (!result.ok()) {
    const char *reason = "invalid calibration";
    switch (result.error) {
      case motion::CalibrationError::AccelMoving: reason = "device moved"; break;
      case motion::CalibrationError::GyroMoving: reason = "device rotated"; break;
      case motion::CalibrationError::GyroTooFast: reason = "rotation too large"; break;
      case motion::CalibrationError::GravityMagnitude: reason = "need stationary 1g"; break;
      case motion::CalibrationError::NotFlat: reason = "place sensor flat"; break;
      default: break;
    }
    failIMUCalibration(reason); return;
  }
  if (!motionSensor.saveCalibration(result.calibration)) {
    failIMUCalibration("could not save offsets"); return;
  }
  imuCalibrationActive = false;
  motionHealth = motion::MotionHealth();
  shakeInput.reset(); lastShakeSampleUs = 0; restDetector.reset();
  logMessage("CAL SAVED n=%lu accelBias=(%.5f,%.5f,%.5f)g gyroBias=(%.3f,%.3f,%.3f)dps\n",
    (unsigned long)result.sampleCount,
    result.calibration.accelBias.x, result.calibration.accelBias.y, result.calibration.accelBias.z,
    result.calibration.gyroBias.x, result.calibration.gyroBias.y, result.calibration.gyroBias.z);
}

void sampleIMU() {
  motionSensor.setMapping(swapAxes, invertX, invertY);
  bool fresh = motionSensor.update();
  const bool fault = motionHealth.update(micros(), motionSensor.errors, motionSensor.online,
                                        motionSensor.motionReady, fresh);
  if (imuCalibrationActive) {
    updateIMUCalibration(fresh, fault);
    updateIMUState();
    return; // Requalify corrected samples before rest/shake detection resumes.
  }
  if (fault) {
    shakeInput.reset();
    lastShakeSampleUs = 0;
  }
  if (fresh && motionSensor.online && motionSensor.motionReady) {
    uint32_t sampleUs = motionSensor.lastSampleUs;
    float dt = lastShakeSampleUs ? (uint32_t)(sampleUs - lastShakeSampleUs) * 0.000001f : 0.005f;
    shakeInput.update(motionSensor.motionAccel, motionSensor.motionGyro, dt);
    lastShakeSampleUs = sampleUs;
  }
  updateIMUState();
  if (arcadeGames.active()) {
    sand::arcade::TiltInput tilt;
    if (arcadeGames.mode() == sand::arcade::Mode::Asteroids) {
      const auto flight = sand::asteroids::tiltFromGravity(filteredX, filteredY);
      tilt = {flight.x, flight.y};
    } else if (arcadeGames.mode() == sand::arcade::Mode::Tetris) {
      tilt = sand::arcade::mountedTetrisTiltFromGravity(filteredX, filteredY);
    } else tilt = sand::arcade::mountedGameTiltFromGravity(filteredX, filteredY);
    arcadeMotion.update(micros(), imuOnline, motionSensor.motionReady, fresh,
      motionSensor.lastSampleUs, motionSensor.motionAccel, motionSensor.motionGyro, tilt.x, tilt.y);
  }
  const bool qualified = !fault && imuOnline && motionSensor.motionReady && gravityMode == 0;
  if (arcadeGames.active() || rickroll.active() || lcdTestActive) {
    // Games, clips and explicit LCD tests must not start a rest screensaver.
    restDetector.reset();
    return;
  }
  if (fault && saverActive) wakeScreensaver("sensor requalification");
  if (fresh) {
    const auto status = restDetector.sample(micros(), qualified,
        motionSensor.motionAccel.x, motionSensor.motionAccel.y, motionSensor.motionAccel.z,
        motionSensor.motionGyro.x, motionSensor.motionGyro.y, motionSensor.motionGyro.z);
    if (status.wake && saverActive) wakeScreensaver("motion");
    if (status.enter && !saverActive && qualified && saverEnabled) startScreensaver(screensaver.randomEffect());
  } else restDetector.poll(micros(), qualified);
}

void updateGravity() {
  gravityX = 0; gravityY = 1;
  if (gravityMode == 0 && imuOnline) {
    gravityX = filteredX; gravityY = filteredY;
  } else if (gravityMode == 2) { gravityX = -1; gravityY = 0;
  } else if (gravityMode == 3) { gravityX = 0; gravityY = -1;
  } else if (gravityMode == 4) { gravityX = 1; gravityY = 0;
  } else if (gravityMode == 5) {
    float angle = millis() * 0.0018f;
    gravityX = sinf(angle); gravityY = cosf(angle);
  }
}

void assignVisualColors(uint32_t seed) {
  uint32_t state = seed ? seed : 1;
  auto random = [&state]() -> uint32_t {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return state;
  };
  sand::variation::assignColorSlots(visualColors, simulation.particleCount(), random);
}

void logSwatch() {
  const sand::palette::Swatch &swatch = sand::palette::get(palette);
  logMessage("Swatch=%u/%d id=%s name=\"%s\" foreground=5 background=3 animation=gradient.\n",
             palette + 1, sand::palette::kCount, swatch.id, swatch.name);
  logMessage("Background seed=%lu layers=3 motion=8..18px/s; wandering shapes, saturation and intensity pulses.\n",
             (unsigned long)backgroundSeed);
}

void randomizeBackground() {
  {
    RandomEntropyScope entropy;
    backgroundSeed = esp_random();
  }
  logSwatch();
}

void logDeformation() {
  logMessage("Deformation stretchMax=%.3fx squashMin=%.3fx (velocity-aligned).\n",
             visualStretchMax, 1.0f / visualStretchMax);
}

void logOddShape() {
  const int index = visualOddShape.index(simulation.particleCount());
  if (index >= 0 && visualOddShape.shape != particleShape)
    logMessage("Odd count=1 index=%d shape=%s; exactly one on every Randomize.\n",
               index, sand::render::shapeName(visualOddShape.shape));
  else logMessage("Odd count=0; no alternate shape configured.\n");
}

void randomizeStretch() {
  {
    RandomEntropyScope entropy;
    auto random = []() -> uint32_t { return esp_random(); };
    visualStretchMax = sand::variation::sampleStretch(random);
  }
  logDeformation();
}

void resetSand() {
  leaveRickroll("reset fluid");
  leaveArcade("reset fluid");
  wakeScreensaver("reset");
  restDetector.reset();
  sceneVisualsActive = sceneMorphActive = false;
  haveRestingCenter = false;
  shapeMorph.cancel();
  const uint32_t seed = esp_random();
  simulation.reset(seed);
  assignVisualColors(seed);
  spawnFill = spawnCoverage.measure(simulation.particleCount(),
    simulation.dotRadius() * sand::config::kVisualSizeScale, particleShape,
    [](int index) -> const sand::Particle & { return simulation.particle(index); },
    visualOddShape.index(simulation.particleCount()), visualOddShape.shape);
  shakeInput.consume();
  logMessage("Reset %d fluid dots at %.1f%% visual size.\n", simulation.particleCount(), visualSizeVariation * 100);
}

void explodeSand() {
  leaveRickroll("fluid explosion");
  leaveArcade("fluid explosion");
  wakeScreensaver("explosion");
  restDetector.reset();
  haveRestingCenter = false;
  const sand::cluster::Point origin = sand::cluster::explosionOrigin(
    simulation.particleCount(), simulation.dotRadius(),
    [](int index) -> const sand::Particle & { return simulation.particle(index); });
  float strength;
  {
    RandomEntropyScope entropy;
    auto random = []() -> uint32_t { return esp_random(); };
    strength = sand::variation::sampleExplosionStrength(random);
  }
  simulation.explode(origin.x, origin.y, strength);
  float peakSpeedSquared = 0;
  for (int i = 0; i < simulation.particleCount(); ++i) {
    const sand::Particle &particle = simulation.particle(i);
    const float speedSquared = particle.vx * particle.vx + particle.vy * particle.vy;
    if (speedSquared > peakSpeedSquared) peakSpeedSquared = speedSquared;
  }
  logMessage("Explosion cluster=(%.1f,%.1f) impulse=%.1fpx/s strength=%.1f%% peak=%.1fpx/s (100%%=previous maximum).\n",
             origin.x, origin.y, strength, strength * 100 / sand::config::kExplosionMinImpulse,
             sqrtf(peakSpeedSquared));
}

void finishPopulation(uint32_t seed, sand::render::Shape shape) {
  leaveRickroll("population");
  leaveArcade("population");
  screensaver.stop();
  saverActive = sceneVisualsActive = sceneMorphActive = false;
  screensaverPowerTimer.reset();
  restDetector.reset();
  haveRestingCenter = false;
  shapeMorph.cancel();
  particleShape = sand::render::validShape(shape) ? shape : sand::render::Shape::Circle;
  visualSizeVariation = simulation.sizeScale();
  assignVisualColors(seed);
  shakeInput.consume();
  logMessage("Population size=%.1f%% diameter=%.2fpx dots=%d shape=%s physicsDiameter=%.2fpx spawnFill=%.2f%%.\n",
    visualSizeVariation * 100,
    simulation.dotRadius() * 2 * sand::config::kVisualSizeScale,
    simulation.particleCount(), sand::render::shapeName(particleShape),
    simulation.dotRadius() * 2, spawnFill * 100);
  logOddShape();
}

// Explicit serial previews/stress tests retain the requested size and count.
void setPopulation(float scale, int count, uint32_t seed, sand::render::Shape shape) {
  if (!sand::variation::validVisualScale(scale) || count < sand::palette::kForegroundCount ||
      !simulation.configurePacked(scale, count, seed)) {
    logMessage("Population rejected: scale=%.3f count=%d.\n", scale, count);
    return;
  }
  spawnFill = spawnCoverage.measure(count,
    simulation.dotRadius() * sand::config::kVisualSizeScale, shape,
    [](int index) -> const sand::Particle & { return simulation.particle(index); },
    visualOddShape.index(count), visualOddShape.shape);
  finishPopulation(seed, shape);
}

void fitPopulation(float preferredScale, float targetCoverage, uint32_t seed,
                   sand::render::Shape shape) {
  const uint32_t started = micros();
  const sand::variation::FittedPopulation fitted = sand::variation::fitPopulation(
    simulation, spawnCoverage, preferredScale, targetCoverage, seed, shape, visualOddShape);
  const uint32_t elapsed = micros() - started;
  spawnFill = fitted.coverage;
  finishPopulation(seed, shape);
  logMessage("Fill target=%.2f%% checks=%d fit=%.2fms preferredSize=%.1f%%.\n",
    targetCoverage * 100, fitted.measurements,
    elapsed / 1000.0f, preferredScale * 100);
}

void randomizePopulation() {
  // Clip exits never reroll or replace the retained fluid population.
  if (leaveRickroll("randomize skip")) return;
  // One draw: 10% Asteroids, 10% Bullet Hell, 10% Rickroll, 5% Tetris, 65% fluid.
  // A game exit and a fluid morph modifier never draw another surprise.
  const bool wasGame = arcadeGames.active();
  uint32_t modeRoll = 0, gameSeed = 0;
  if (!wasGame) {
    RandomEntropyScope entropy;
    modeRoll = esp_random();
    gameSeed = esp_random();
    ++arcadeRandomizeRolls;
  }
  if (!wasGame && sand::rickroll::Controller::shouldEnter(modeRoll)) {
    startRickroll("randomize");
    return;
  }
  const auto choice = sand::arcade::randomizeMode(arcadeGames.mode(), modeRoll);
  if (choice != sand::arcade::Mode::Fluid) {
    if (choice == sand::arcade::Mode::Asteroids) ++asteroidsRandomEntries;
    else if (choice == sand::arcade::Mode::BulletHell) ++bulletHellRandomEntries;
    else ++tetrisRandomEntries;
    startArcade(choice, gameSeed, "randomize");
    return;
  }
  leaveArcade("randomize");
  wakeScreensaver("randomize");
  sand::variation::Population population;
  sand::render::Shape shape;
  uint8_t nextPalette;
  uint32_t seed;
  {
    RandomEntropyScope entropy;
    auto random = []() -> uint32_t { return esp_random(); };
    shape = sand::variation::sampleShape(random, particleShape);
    visualOddShape = sand::variation::sampleOddShape(random, shape);
    population = sand::variation::samplePopulation(random);
    visualStretchMax = sand::variation::sampleStretch(random);
    nextPalette = sand::variation::samplePalette(random, palette);
    seed = random();
    backgroundSeed = random();
  }
  fitPopulation(population.scale, population.targetCoverage, seed, shape);
  palette = nextPalette;
  logDeformation();
  logSwatch();
}

void advanceMorph() {
  if (sceneMorphActive) {
    const uint32_t elapsed = millis() - sceneMorphStartedMs;
    const uint16_t progress = elapsed >= 600 ? 65535 : static_cast<uint16_t>(elapsed * 65535u / 600u);
    const float amount = sand::render::morphEase(progress);
    for (int i = 0; i < simulation.particleCount(); ++i) {
      for (int shape = 0; shape < 4; ++shape)
        sceneVisuals[i].shapeWeights[shape] = sceneMorphFrom[i][shape] * (1 - amount) +
            (shape == static_cast<int>(sceneMorphTargets[i]) ? amount : 0);
      if (progress == 65535) {
        sceneVisuals[i].shape = sceneMorphTargets[i];
        for (float &weight : sceneVisuals[i].shapeWeights) weight = 0;
      }
    }
    if (progress == 65535) {
      sceneMorphActive = false;
      ++morphCompletions;
      logMessage("MORPH complete adopted scene shape=%s completed=%lu.\n",
        sand::render::shapeName(particleShape), (unsigned long)morphCompletions);
    }
    return;
  }
  if (!shapeMorph.update(millis())) return;
  particleShape = shapeMorph.frame().to;
  visualOddShape.shape = shapeMorph.frame().oddTo;
  ++morphCompletions;
  logMessage("MORPH complete shape=%s odd=%s completed=%lu.\n",
    sand::render::shapeName(particleShape), sand::render::shapeName(visualOddShape.shape),
    (unsigned long)morphCompletions);
}

void morphSand(bool cycle) {
  leaveRickroll("morph");
  leaveArcade("morph");
  wakeScreensaver("morph");
  restDetector.reset();
  advanceMorph();
  const bool retargeting = shapeMorph.active();
  const sand::render::Shape previousTarget = retargeting ? shapeMorph.frame().to : particleShape;
  sand::render::Shape target;
  if (cycle) {
    target = static_cast<sand::render::Shape>(
      (static_cast<uint8_t>(previousTarget) + 1) % static_cast<uint8_t>(sand::render::Shape::Count));
  } else {
    RandomEntropyScope entropy;
    auto random = []() -> uint32_t { return esp_random(); };
    target = sand::variation::sampleShape(random, previousTarget);
  }
  if (sceneVisualsActive) {
    const int odd = visualOddShape.index(simulation.particleCount());
    const auto oddTarget = static_cast<sand::render::Shape>((static_cast<unsigned>(target) + 1) % 4);
    for (int i = 0; i < simulation.particleCount(); ++i) {
      const auto &dot = sceneVisuals[i];
      const bool weighted = sand::render::validMorphWeights(dot.shapeWeights);
      for (int s = 0; s < 4; ++s) sceneMorphFrom[i][s] = weighted ? dot.shapeWeights[s] :
          (s == static_cast<int>(dot.shape) ? 1.0f : 0.0f);
      sceneMorphTargets[i] = i == odd ? oddTarget : target;
    }
    particleShape = target; visualOddShape.shape = oddTarget;
    shapeMorph.cancel();
    sceneMorphStartedMs = millis(); sceneMorphActive = true; ++morphStarts;
    logMessage("MORPH adopted scene ->%s duration=600ms started=%lu.\n",
      sand::render::shapeName(target), (unsigned long)morphStarts);
    return;
  }
  if (!shapeMorph.start(particleShape, visualOddShape.shape, target, millis())) return;
  ++morphStarts;
  logMessage("MORPH %s %s->%s odd=%s->%s duration=%lums started=%lu.\n",
    retargeting ? "retarget" : "begin",
    sand::render::shapeName(previousTarget), sand::render::shapeName(target),
    sand::render::shapeName(visualOddShape.shape), sand::render::shapeName(shapeMorph.frame().oddTo),
    (unsigned long)sand::render::MorphControl::kDurationMs, (unsigned long)morphStarts);
}

void fillLiveDots(sand::render::Dot *dots) {
  advanceMorph();
  const int odd = visualOddShape.index(simulation.particleCount());
  const uint32_t nowUs = micros();
  const float dt = lastVisualUpdateUs ? min(0.05f, (nowUs - lastVisualUpdateUs) * 0.000001f) : 0;
  lastVisualUpdateUs = nowUs;
  for (int i = 0; i < simulation.particleCount(); ++i) {
    const sand::Particle &p = simulation.particle(i);
    if (sceneVisualsActive) {
      sceneVisuals[i].opacity = min(1.0f, sceneVisuals[i].opacity + dt * 4);
      dots[i] = sceneVisuals[i];
    } else {
      dots[i] = sand::render::Dot();
      dots[i].shape = i == odd ? visualOddShape.shape : particleShape;
      dots[i].color = visualColors[i];
    }
    auto &dot = dots[i];
    dot.x = p.x; dot.y = p.y; dot.vx = p.vx; dot.vy = p.vy;
    dot.radius = simulation.particleRadius(i) * sand::config::kVisualSizeScale;
    const auto &impact = simulation.impact(i);
    dot.impactWeight = impact.weight();
    dot.impactX = impact.normalX; dot.impactY = impact.normalY;
    dot.impactScale = impact.scale();
  }
}

void trackRestingPile() {
  if (saverActive) return;
  if (restDetector.quietProgress() <= 0) { haveRestingCenter = false; return; }
  float x = 0, y = 0, total = 0;
  for (int i = 0; i < simulation.particleCount(); ++i) {
    const auto &p = simulation.particle(i);
    if (p.vx * p.vx + p.vy * p.vy > 625) continue;
    const float r = simulation.particleRadius(i), area = r * r;
    x += (p.x - sand::Simulation::kCenter) * area;
    y += (p.y - sand::Simulation::kCenter) * area; total += area;
  }
  if (total <= 0) return;
  x /= total; y /= total;
  if (!haveRestingCenter) { restingCenterX = x; restingCenterY = y; haveRestingCenter = true; }
  else { restingCenterX += (x - restingCenterX) * 0.025f; restingCenterY += (y - restingCenterY) * 0.025f; }
}

void startScreensaver(sand::saver::Effect effect) {
  leaveRickroll("manual screensaver");
  leaveArcade("manual screensaver");
  if (saverActive) {
    screensaver.setEffect(effect);
    logMessage("SAVER effect=%s count=%d.\n", sand::saver::effectId(effect), screensaver.count());
    return;
  }
  fillLiveDots(outgoingFrame.dots);
  if (!sceneVisualsActive && sand::render::validMorph(shapeMorph.frame())) {
    float main[4], odd[4];
    sand::render::captureMorphWeights(shapeMorph.frame(), main, odd);
    for (int i = 0; i < simulation.particleCount(); ++i) {
      const bool isOdd = outgoingFrame.dots[i].shape != shapeMorph.frame().from;
      for (int s = 0; s < 4; ++s) outgoingFrame.dots[i].shapeWeights[s] = isOdd ? odd[s] : main[s];
    }
  }
  float dx = haveRestingCenter ? restingCenterX : gravityX;
  float dy = haveRestingCenter ? restingCenterY : gravityY;
  if (dx * dx + dy * dy < 16) { dx = gravityX; dy = gravityY; }
  if (dx * dx + dy * dy < 0.0001f) { dx = 0; dy = 1; }
  if (!screensaver.begin(outgoingFrame.dots, simulation.particleCount(),
      simulation.dotRadius() * sand::config::kVisualSizeScale, effect, dx, dy)) {
    logMessage("SAVER entry rejected; fluid remains active.\n");
    restDetector.reset(); return;
  }
  shapeMorph.cancel(); sceneMorphActive = false;
  saverActive = true; ++saverEntries;
  screensaverPowerTimer.reset();
  screensaverPowerTimer.update(millis(), true);
  restDetector.setActive();
  lastSaverUpdateUs = micros();
  shakeInput.consume();
  logMessage("SAVER enter effect=%s count=%d timeout=3000ms entries=%lu.\n",
    sand::saver::effectId(effect), screensaver.count(), (unsigned long)saverEntries);
}

bool wakeScreensaver(const char *reason) {
  if (!saverActive) return false;
  const int count = screensaver.count();
  for (int i = 0; i < count; ++i) {
    const auto &dot = screensaver.dot(i);
    sceneSeeds[i] = {dot.x, dot.y, dot.vx, dot.vy, dot.radius * 0.5f, dot.color};
  }
  if (!simulation.adoptScene(sceneSeeds, count)) {
    logMessage("SAVER handoff rejected; retaining current scene for diagnosis.\n");
    return false;
  }
  for (int i = 0; i < count; ++i) {
    sceneVisuals[i] = screensaver.dot(i);
    sceneVisuals[i].impactWeight = 0;
    visualColors[i] = sceneVisuals[i].color;
  }
  nextManualSaverEffect = static_cast<sand::saver::Effect>((static_cast<unsigned>(screensaver.effect()) + 1) %
      static_cast<unsigned>(sand::saver::Effect::Count));
  screensaver.stop(); saverActive = false; sceneVisualsActive = true;
  screensaverPowerTimer.reset();
  sceneMorphActive = false; shapeMorph.cancel();
  restDetector.reset(); haveRestingCenter = false;
  lastVisualUpdateUs = micros(); shakeInput.consume(); ++saverWakes;
  visualSizeVariation = simulation.sizeScale();
  logMessage("SAVER wake reason=%s dots=%d mixed=%d wakes=%lu; current geometry retained.\n",
    reason, count, simulation.mixedSizes(), (unsigned long)saverWakes);
  return true;
}

const char *arcadeId(sand::arcade::Mode mode) {
  return mode == sand::arcade::Mode::Tetris ? "tetris" :
    (mode == sand::arcade::Mode::BulletHell ? "bullet-hell" : "asteroids");
}

const char *arcadeLogName(sand::arcade::Mode mode) {
  return mode == sand::arcade::Mode::Tetris ? "TETRIS" :
    (mode == sand::arcade::Mode::BulletHell ? "BULLETHELL" : "ASTEROIDS");
}

void startArcade(sand::arcade::Mode mode, uint32_t seed, const char *reason) {
  if (mode == sand::arcade::Mode::Fluid) return;
  leaveRickroll("arcade selection");
  if (saverActive && !wakeScreensaver(arcadeId(mode))) return;
  // All engines and their snapshots share memory; fluid attributes remain
  // separate. The LCD receives a copy before the arena can change modes.
  arcadeGames.start(mode, seed);
  arcadeMotion.reset();
  arcadeSensorPaused = false;
  arcadeSerialFire = false;
  arcadeSerialFireUntilMs = 0;
  restDetector.reset();
  haveRestingCenter = false;
  shakeInput.consume();
  uint32_t &entries = mode == sand::arcade::Mode::Asteroids ? asteroidsEntries :
    (mode == sand::arcade::Mode::BulletHell ? bulletHellEntries : tetrisEntries);
  const uint32_t randomEntries = mode == sand::arcade::Mode::Asteroids ? asteroidsRandomEntries :
    (mode == sand::arcade::Mode::BulletHell ? bulletHellRandomEntries : tetrisRandomEntries);
  ++entries;
  logMessage("%s enter reason=%s entries=%lu random=%lu/%lu; primary=boost/bomb/hard-drop, secondary=fire/rotate, game-over=fluid.\n",
    arcadeLogName(mode), reason, (unsigned long)entries, (unsigned long)randomEntries,
    (unsigned long)arcadeRandomizeRolls);
  if (mode == sand::arcade::Mode::BulletHell || mode == sand::arcade::Mode::Tetris)
    logMessage("ARCADE orientation=ccw90 up=left controls=rotated.\n");
}

bool leaveArcade(const char *reason) {
  if (!arcadeGames.active()) return false;
  logMessage("%s exit reason=%s score=%lu lives=%u; fluid resumes.\n",
    arcadeLogName(arcadeGames.mode()), reason, (unsigned long)arcadeGames.score(), (unsigned)arcadeGames.lives());
  arcadeGames.stop();
  arcadeMotion.reset();
  arcadeSensorPaused = arcadeSerialFire = false;
  restDetector.reset(); haveRestingCenter = false;
  shakeInput.consume(); lastVisualUpdateUs = micros();
  return true;
}

void startRickroll(const char *reason) {
  if (rickroll.active()) return;
  if (!sand::rickroll::validClip(sand::rickroll::asset::kClip)) {
    logMessage("RICKROLL invalid asset; retaining fluid.\n");
    return;
  }
  if (saverActive && !wakeScreensaver("rickroll")) return;
  leaveArcade("rickroll");
  rickroll.start(millis());
  restDetector.reset();
  haveRestingCenter = false;
  shakeInput.consume();
  ++rickrollEntries;
  logMessage("RICKROLL enter reason=%s duration=3000ms entries=%lu; Randomize=skip.\n",
    reason, (unsigned long)rickrollEntries);
  logMessage("RICKROLL orientation=gravity angle=%.1fdeg; flat/invalid tilt holds heading.\n",
    rickrollOrientation.angle() * 57.2957795f);
}

bool leaveRickroll(const char *reason) {
  if (!rickroll.stop()) return false;
  restDetector.reset();
  haveRestingCenter = false;
  shakeInput.consume();
  lastVisualUpdateUs = micros();
  logMessage("RICKROLL exit reason=%s; retained fluid resumes without a new roll.\n", reason);
  return true;
}

void setMixedPour(bool uniform) {
  leaveRickroll("pour preset");
  leaveArcade("pour preset");
  wakeScreensaver("pour preset");
  constexpr int count = 36;
  const float radii[] = {4, 6, 8, 12, 17, 20};
  float area = 0;
  for (float radius : radii) area += radius * radius;
  const float common = sqrtf(area / 6);
  for (int i = 0; i < count; ++i) {
    const float angle = i * 2.39996323f, distance = 66 * sqrtf((i + 0.5f) / count);
    sceneSeeds[i] = {119.5f + cosf(angle) * distance, 107.5f + sinf(angle) * distance,
      0, 0, (uniform ? common : radii[i % 6]) * 0.5f, static_cast<uint8_t>(i % 5)};
  }
  if (!simulation.adoptScene(sceneSeeds, count)) { logMessage("Pour preset rejected.\n"); return; }
  sceneVisualsActive = sceneMorphActive = false; shapeMorph.cancel();
  restDetector.reset(); haveRestingCenter = false;
  for (int i = 0; i < count; ++i) visualColors[i] = static_cast<uint8_t>(i % 5);
  visualSizeVariation = simulation.sizeScale();
  logMessage("POUR %s count=36 visualRadius=%.2f..%.2f area=equal.\n",
    uniform ? "uniform" : "mixed", uniform ? common : 4, uniform ? common : 20);
}

uint8_t currentOverlayAlpha() {
  float target = 0;
  if (overlayMode == 2) target = 112;
  else if (overlayMode == 1 && overlayBudgetAllows &&
      !(saverActive && (sand::saver::isOptical(screensaver.effect()) ||
                       sand::saver::isGeometric(screensaver.effect()) ||
                       sand::saver::isVisualizer(screensaver.effect()) ||
                       sand::saver::isFish(screensaver.effect())))) {
    const float phase = ((millis() - overlayEpochMs) % 24000) * 0.001f;
    if (phase >= 7 && phase < 13) {
      float amount = phase < 8.5f ? (phase - 7) / 1.5f : (phase > 11.5f ? (13 - phase) / 1.5f : 1);
      amount = amount * amount * (3 - 2 * amount);
      target = 112 * amount;
    }
  }
  // Also ease out if a busy scene temporarily exceeds the render budget.
  displayedOverlay += constrain(target - displayedOverlay, -8.0f, 8.0f);
  return static_cast<uint8_t>(displayedOverlay + 0.5f);
}

uint32_t physicsSteps = 0, physicsTotalUs = 0, maxPhysicsUs = 0;
uint32_t skippedPhysicsSteps = 0, lastImuSamples = 0;

bool backgroundTileVisible(int x, int y) {
  // Skip tiles wholly outside the physical round panel, with a corner margin.
  const int dx = 2 * x + 3 - (DISPLAY_SIZE - 1);
  const int dy = 2 * y + 3 - (DISPLAY_SIZE - 1);
  if (dx * dx + dy * dy > 245 * 245) return false;
  for (int row = y; row < y + TILE_SIZE; ++row) {
    const uint8_t *pixels = fluidRaster.row(row) + x;
    for (int column = 0; column < TILE_SIZE; ++column) {
      const uint8_t color = sand::render::FluidRaster::basePixel(pixels[column]);
      if (!color || (color & 3)) return true; // Empty or antialiased: backdrop is visible.
    }
  }
  return false;
}

void releaseLcdProbePins(uint8_t mode = INPUT_PULLDOWN) {
  for (int pin : kLcdProbePins) pinMode(pin, mode);
}

uint32_t readLcdProbePins() {
  uint32_t mask = 0;
  for (unsigned i = 0; i < 5; ++i) if (digitalRead(kLcdProbePins[i])) mask |= 1u << i;
  return mask;
}

uint32_t remainingLcdOutputs() {
  uint32_t mask = 0;
  for (int pin : kLcdProbePins) mask |= 1u << pin;
  return GPIO.enable & mask;
}

void renderSand(const RenderFrame &frame) {
  const uint32_t began = micros();
  static uint32_t previousSPIHz = LCD_SPI_HZ;
  static uint32_t previousDrawUs = 0;
  static sand::arcade::Mode previousGameMode = sand::arcade::Mode::Fluid;
  static bool previousRickroll = false;
  static uint16_t previousRickrollFrame = 0;
  static float previousRickrollAngle = 0;
  static uint32_t lastRickrollDrawUs = 0;
  static bool previousLcdTest = false;
  static bool lcdSpiDetached = false;
  static uint32_t previousLcdTestRequest = 0, lastLcdTestPaintMs = 0;
  static uint32_t lcdHoldBeganMs = 0;
  static bool lcdHoldActive = false;
  if (frame.lcdTestActive && frame.lcdWireMode) {
    if (!previousLcdTest || previousLcdTestRequest != frame.lcdTestRequest) {
      SPI.end();
      lcdSpiDetached = true;
      lcdHoldActive = false;
      lcdTestRunning.store(false);
      // A single output at a time avoids opposing push-pull drivers on any
      // bridged LCD nets. Weak pulldowns provide a known baseline for inputs.
      releaseLcdProbePins();
      delay(20);
      const uint32_t outputsRemaining = remainingLcdOutputs();
      if (frame.lcdWireMode == 'W') {
        uint32_t result = outputsRemaining ? (0x80000000u | outputsRemaining) : (readLcdProbePins() << 25);
        for (unsigned i = 0; !outputsRemaining && i < 5; ++i) {
          digitalWrite(kLcdProbePins[i], HIGH); // Preload while still an input.
          pinMode(kLcdProbePins[i], OUTPUT);
          delay(20);
          result |= readLcdProbePins() << (5 * i);
          pinMode(kLcdProbePins[i], INPUT_PULLDOWN);
          delay(20);
        }
        releaseLcdProbePins(INPUT_PULLUP);
        delay(20);
        const uint32_t lowOutputsRemaining = remainingLcdOutputs();
        uint32_t lowResult = lowOutputsRemaining ? (0x80000000u | lowOutputsRemaining) : (readLcdProbePins() << 25);
        for (unsigned i = 0; !lowOutputsRemaining && i < 5; ++i) {
          digitalWrite(kLcdProbePins[i], LOW);
          pinMode(kLcdProbePins[i], OUTPUT);
          delay(20);
          lowResult |= readLcdProbePins() << (5 * i);
          pinMode(kLcdProbePins[i], INPUT_PULLUP);
          delay(20);
        }
        releaseLcdProbePins();
        lcdWireResult.store(result);
        lcdWireLowResult.store(lowResult);
        lcdWireResultSequence.fetch_add(1);
      } else if (frame.lcdWireMode == 'V') {
        // Never actively drive RST during the SDA/SCL test. Each target is
        // tested against weak pulls before driving it; other nets stay inputs.
        uint32_t aborted = outputsRemaining;
        for (unsigned row = 0; !aborted && row < 4; ++row) {
          const int pin = row < 2 ? LCD_MOSI : LCD_SCK;
          const uint32_t bit = row < 2 ? 16u : 8u;
          const bool high = (row & 1) == 0;
          const uint8_t bias = high ? INPUT_PULLDOWN : INPUT_PULLUP;
          releaseLcdProbePins(bias);
          uint32_t baseAnd = 31, baseOr = 0, observedAnd = 31, observedOr = 0;
          uint32_t weakFailures = 0, driveFailures = 0, otherChanges = 0;
          for (unsigned sample = 0; sample < kLcdSignalSamples; ++sample) {
            delayMicroseconds(200);
            const uint32_t baseline = readLcdProbePins();
            baseAnd &= baseline; baseOr |= baseline;
            if (((baseline & bit) != 0) == high) ++weakFailures;
            aborted = remainingLcdOutputs();
            if (aborted) break;
            digitalWrite(pin, high ? HIGH : LOW);
            pinMode(pin, OUTPUT);
            delayMicroseconds(200);
            const uint32_t observed = readLcdProbePins();
            observedAnd &= observed; observedOr |= observed;
            if (((observed & bit) != 0) != high) ++driveFailures;
            if ((observed ^ baseline) & (31u ^ bit)) ++otherChanges;
            pinMode(pin, bias);
            if ((sample & 15) == 15) delay(1);
          }
          lcdSignalReports[row].baselineAnd.store(baseAnd);
          lcdSignalReports[row].baselineOr.store(baseOr);
          lcdSignalReports[row].observedAnd.store(observedAnd);
          lcdSignalReports[row].observedOr.store(observedOr);
          lcdSignalReports[row].weakFailures.store(weakFailures);
          lcdSignalReports[row].driveFailures.store(driveFailures);
          lcdSignalReports[row].otherChanges.store(otherChanges);
        }
        releaseLcdProbePins();
        lcdSignalAbort.store(aborted);
        lcdSignalSequence.fetch_add(1);
      } else {
        // D/E = MOSI HIGH/LOW, F/G = SCK HIGH/LOW; U = release.
        const bool hold = frame.lcdWireMode >= 'D' && frame.lcdWireMode <= 'G';
        const bool high = frame.lcdWireMode == 'D' || frame.lcdWireMode == 'F';
        const int pin = frame.lcdWireMode <= 'E' ? LCD_MOSI : LCD_SCK;
        if (hold && !outputsRemaining) {
          releaseLcdProbePins(high ? INPUT_PULLDOWN : INPUT_PULLUP);
          if (!remainingLcdOutputs()) {
            digitalWrite(pin, high ? HIGH : LOW);
            pinMode(pin, OUTPUT);
            lcdHoldBeganMs = millis();
            lcdHoldActive = true;
          }
        }
        delay(2);
        const uint32_t observed = readLcdProbePins();
        const uint32_t bit = pin == LCD_MOSI ? 16u : 8u;
        const bool failed = hold && (!lcdHoldActive || (((observed & bit) != 0) != high));
        if (failed) { releaseLcdProbePins(); lcdHoldActive = false; }
        lcdHoldStatus.store((lcdHoldActive ? frame.lcdWireMode : 'U') | (observed << 8) | (failed ? 0x10000u : 0));
        lcdHoldSequence.fetch_add(1);
      }
      previousLcdTestRequest = frame.lcdTestRequest;
    }
    if (lcdHoldActive) {
      const uint32_t observed = readLcdProbePins();
      const uint32_t bit = frame.lcdWireMode <= 'E' ? 16u : 8u;
      const bool high = frame.lcdWireMode == 'D' || frame.lcdWireMode == 'F';
      const bool failed = ((observed & bit) != 0) != high;
      if (failed || static_cast<uint32_t>(millis() - lcdHoldBeganMs) >= kLcdHoldMs) {
        releaseLcdProbePins();
        lcdHoldActive = false;
        lcdHoldStatus.store('U' | (observed << 8) | (failed ? 0x10000u : 0));
        lcdHoldSequence.fetch_add(1);
      }
    }
    previousLcdTest = true;
    return; // Leave all five pins released until L or l restores normal SPI.
  }
  if (frame.lcdTestActive) {
    const bool reinitialize = !previousLcdTest || frame.lcdTestRequest != previousLcdTestRequest;
    if (reinitialize) {
      if (lcdSpiDetached) {
        if (!SPI.begin(LCD_SCK, -1, LCD_MOSI, LCD_CS)) {
          SPI.end();
          for (int pin : kLcdProbePins) pinMode(pin, INPUT_PULLDOWN);
          lcdSpiRestoreFailed.store(true);
          return; // Never let Adafruit fall back to unrelated default SPI pins.
        }
        lcdSpiRestoreFailed.store(false);
        // CS/DC/RST were released by the wiring probe; begin initializes them.
        tft.begin(1000000);
        lcdSpiDetached = false;
      }
      // The LCD task remains the sole SPI owner. Use both software and hardware
      // reset, then the unmodified library's initialization and drawing paths.
      tft.setSPISpeed(1000000);
      tft.sendCommand(0x01); // SWRESET also works if the physical RST lead is open.
      delay(150);
      tft.begin(1000000);
      tft.setRotation(0);
      previousSPIHz = 1000000;
      previousLcdTestRequest = frame.lcdTestRequest;
    }
    if (reinitialize || static_cast<uint32_t>(millis() - lastLcdTestPaintMs) >= 2000) {
      // Every rectangle uses Adafruit's normal window writer, bypassing the
      // optimized LCD adapter, renderer, cached backgrounds and dirty regions.
      tft.fillRect(0, 0, 120, 120, 0xF800);
      tft.fillRect(120, 0, 120, 120, 0x07E0);
      tft.fillRect(0, 120, 120, 120, 0x001F);
      tft.fillRect(120, 120, 120, 120, 0xFFFF);
      tft.fillRect(83, 108, 74, 24, 0x0000);
      tft.setTextColor(0xFFFF, 0x0000);
      tft.setTextSize(1);
      tft.setCursor(96, 116);
      tft.print("LCD TEST");
      lastLcdTestPaintMs = millis();
      lcdTestRunning.store(true);
      lcdTestPaints.fetch_add(1);
    }
    previousLcdTest = true;
    return;
  }
  if (previousLcdTest) {
    if (lcdSpiDetached) {
      if (!SPI.begin(LCD_SCK, -1, LCD_MOSI, LCD_CS)) {
        SPI.end();
        for (int pin : kLcdProbePins) pinMode(pin, INPUT_PULLDOWN);
        lcdSpiRestoreFailed.store(true);
        return;
      }
      lcdSpiRestoreFailed.store(false);
      tft.begin(frame.spiHz);
      tft.setRotation(0);
      previousSPIHz = frame.spiHz;
      lcdSpiDetached = false;
    }
    previousLcdTest = false;
    lcdTestRunning.store(false);
    previousRickroll = false;
    lastRickrollDrawUs = 0;
    previousDrawUs = 0;
    fluidRaster.invalidate(0, 0, DISPLAY_SIZE, DISPLAY_SIZE);
  }
  if (frame.rickrollActive) {
    if (frame.spiHz != previousSPIHz) {
      tft.setSPISpeed(frame.spiHz);
      previousSPIHz = frame.spiHz;
    }
    uint32_t pixels = 0, windows = 0;
    const float angleChange = fabsf(sand::rickroll::Orientation::difference(frame.rickrollAngle, previousRickrollAngle));
    const bool orientationChanged = angleChange >= .017453293f &&
      static_cast<uint32_t>(began - lastRickrollDrawUs) >= 50000;
    if (!previousRickroll || frame.rickrollFrame != previousRickrollFrame || orientationChanged) {
      tft.startWrite();
      sand::rickroll::drawRotatedFrame(sand::rickroll::asset::kClip, frame.rickrollFrame,
        pixelStrip, sizeof(pixelStrip) / sizeof(pixelStrip[0]), frame.rickrollAngle,
        [&](int x, int y, int width, int height, const uint16_t *) {
#if defined(ARDUINO_ARCH_ESP32) && defined(CONFIG_IDF_TARGET_ESP32S3)
          lcdWindowWriter.setAddrWindow(x, y, width, height);
#else
          tft.setAddrWindow(x, y, width, height);
#endif
          tft.writePixels(pixelStrip, width * height, true, false);
          pixels += width * height;
          ++windows;
        });
      tft.endWrite();
      previousRickrollFrame = frame.rickrollFrame;
      previousRickrollAngle = frame.rickrollAngle;
      lastRickrollDrawUs = began;
    }
    previousRickroll = true;
    const uint32_t duration = micros() - began;
    const uint32_t age = micros() - frame.capturedUs;
    portENTER_CRITICAL(&renderStatsMux);
    ++renderStats.frames;
    if (pixels) ++renderStats.changedFrames;
    renderStats.totalUs += duration;
    if (duration > renderStats.maxUs) renderStats.maxUs = duration;
    renderStats.pixels += pixels;
    renderStats.windows += windows;
    renderStats.ageTotalUs += age;
    if (age > renderStats.maxAgeUs) renderStats.maxAgeUs = age;
    portEXIT_CRITICAL(&renderStatsMux);
    return;
  }
  const bool returningFromRickroll = previousRickroll;
  previousRickroll = false;
  const bool isGame = frame.gameMode != sand::arcade::Mode::Fluid;
  // Sample one in seventeen renders: per-window clocks should not burden every
  // frame. The interval also shifts through the nominal six-frame BG cycle.
  // Separate morph samples expose the temporary 24-vertex workload.
  static uint8_t stageSampleCountdown = 0;
  const bool sampleStages = stageSampleCountdown == 0;
  stageSampleCountdown = sampleStages ? 16 : stageSampleCountdown - 1;
  if (frame.spiHz != previousSPIHz) {
    tft.setSPISpeed(frame.spiHz);
    previousSPIHz = frame.spiHz;
  }
  const uint32_t rasterBegan = sampleStages ? micros() : 0;
  if (frame.gameMode == sand::arcade::Mode::Asteroids)
    sand::asteroids::drawAsteroids(fluidRaster, frame.arcade.asteroids);
  else if (frame.gameMode == sand::arcade::Mode::BulletHell)
    sand::bullethell::drawBulletHell(fluidRaster, frame.arcade.bulletHell, true);
  else if (frame.gameMode == sand::arcade::Mode::Tetris)
    sand::tetris::drawTetris(fluidRaster, frame.arcade.tetris, true);
  else fluidRaster.draw(frame.dots, frame.dotCount, frame.dotRadius, frame.shape,
    frame.stretchMax, frame.morph, frame.overlayAlpha, 4);
  if (returningFromRickroll || frame.gameMode != previousGameMode) {
    // The same index value means different RGB colors in the two renderers.
    // Repaint the complete panel once, including empty backgrounds and rim.
    fluidRaster.invalidate(0, 0, DISPLAY_SIZE, DISPLAY_SIZE);
    previousGameMode = frame.gameMode;
  }
  const uint32_t rasterEnded = sampleStages ? micros() : 0;
  // Bound LCD work rather than freezing motion under a busy foreground.
  const int backgroundBudget = previousDrawUs < 8000 ? 160 :
      (previousDrawUs < 12000 ? 96 : (previousDrawUs < 17000 ? 64 : 32));
  uint32_t backgroundTiles = 0;
  const uint32_t backgroundRevision = fluidBackground.revision();
  if (!isGame) fluidBackground.prepare(frame.palette, frame.backgroundSeed, millis(), backgroundBudget,
    backgroundTileVisible, [&](int x, int y, int width, int height) {
      fluidRaster.invalidate(x, y, width, height);
      backgroundTiles += width * height / (TILE_SIZE * TILE_SIZE);
    });
  const uint32_t backgroundEnded = sampleStages ? micros() : 0;
  bool transaction = false;
  uint32_t pixels = 0, windows = 0;
  uint32_t composeUs = 0, spiUs = 0;
  const uint8_t *rim = rimMask.getBuffer();
  const uint16_t rimColor = fluidBackground.rimColor();
  const sand::render::Options options(sand::config::kRenderMergeGapCells,
    sand::config::kRenderBandRows, sand::config::kRenderMergeOverdrawCells);
  fluidRaster.planPixels(options,
    [&](const sand::render::PixelRect &rect) {
      const uint32_t composeBegan = sampleStages ? micros() : 0;
      const int left = rect.x, top = rect.y;
      const int width = rect.w, height = rect.h;
      for (int y = 0; y < height; ++y) {
        const int pixelY = top + y;
        const uint8_t *row = fluidRaster.row(pixelY) + left;
        const uint8_t *rimRow = rim ? rim + pixelY * ((DISPLAY_SIZE + 7) / 8) : nullptr;
        for (int x = 0; x < width; ++x) {
          const int pixelX = left + x;
          const uint8_t encoded = row[x];
          if (isGame) {
            pixelStrip[y * width + x] = sand::asteroids::composite(encoded);
            continue;
          }
          const uint8_t color = sand::render::FluidRaster::basePixel(encoded);
          const bool onRim = !color && rimRow &&
            (rimRow[pixelX / 8] & (0x80 >> (pixelX & 7)));
          const uint16_t base = onRim ? rimColor : fluidBackground.composite(color, pixelX, pixelY);
          pixelStrip[y * width + x] = sand::render::FluidRaster::blendOverlay(base, encoded, frame.overlayAlpha);
        }
      }
      const uint32_t spiBegan = sampleStages ? micros() : 0;
      if (sampleStages) composeUs += spiBegan - composeBegan;
      if (!transaction) { tft.startWrite(); transaction = true; }
#if defined(ARDUINO_ARCH_ESP32) && defined(CONFIG_IDF_TARGET_ESP32S3)
      lcdWindowWriter.setAddrWindow(left, top, width, height);
#else
      tft.setAddrWindow(left, top, width, height);
#endif
      tft.writePixels(pixelStrip, width * height, true, false);
      if (sampleStages) spiUs += micros() - spiBegan;
      pixels += width * height;
      ++windows;
    });
  if (transaction) {
    const uint32_t spiBegan = sampleStages ? micros() : 0;
    tft.endWrite();
    if (sampleStages) spiUs += micros() - spiBegan;
  }
  fluidRaster.commit();
  const uint32_t ended = micros();
  const uint32_t duration = ended - began;
  previousDrawUs = duration;
  const uint32_t age = micros() - frame.capturedUs;
  portENTER_CRITICAL(&renderStatsMux);
  ++renderStats.frames;
  if (transaction) ++renderStats.changedFrames;
  renderStats.totalUs += duration;
  if (duration > renderStats.maxUs) renderStats.maxUs = duration;
  renderStats.pixels += pixels;
  renderStats.windows += windows;
  renderStats.ageTotalUs += age;
  renderStats.backgroundFields += fluidBackground.revision() != backgroundRevision;
  renderStats.backgroundTiles += backgroundTiles;
  if (frame.overlayAlpha) { ++renderStats.overlayFrames; renderStats.overlayTotalUs += duration; }
  if (sampleStages) {
    const uint32_t rasterUs = rasterEnded - rasterBegan;
    const uint32_t backgroundUs = backgroundEnded - rasterEnded;
    // planPixels emits synchronously, so subtract its measured callbacks.
    // The remainder includes planning, commit, and timing/bookkeeping overhead.
    const uint32_t planUs = ended - backgroundEnded - composeUs - spiUs;
    renderStats.stages.record(rasterUs, backgroundUs, planUs, composeUs, spiUs);
    if (frame.morph.active)
      renderStats.morphStages.record(rasterUs, backgroundUs, planUs, composeUs, spiUs);
  }
  if (frame.morph.active) {
    ++renderStats.morphFrames;
    renderStats.morphTotalUs += duration;
    if (duration > renderStats.morphMaxUs) renderStats.morphMaxUs = duration;
  }
  if (age > renderStats.maxAgeUs) renderStats.maxAgeUs = age;
  portEXIT_CRITICAL(&renderStatsMux);
}

void lcdTask(void *) {
  for (;;) {
    if (xQueueReceive(renderQueue, drawingFrame, portMAX_DELAY) == pdTRUE) renderSand(*drawingFrame);
    // Give core 0's idle/system tasks time even during continuous full motion.
    vTaskDelay(1);
  }
}

void beginRenderer() {
  fluidRaster.setClipCircle(sand::config::kCircleRadius + 0.5f);
  drawingFrame = new (std::nothrow) RenderFrame;
  if (!drawingFrame) {
    logMessage("LCD snapshot allocation failed; using single-task rendering.\n");
    return;
  }
  renderQueue = xQueueCreate(1, sizeof(RenderFrame));
#if CONFIG_FREERTOS_UNICORE
  const BaseType_t displayCore = 0;
#else
  const BaseType_t displayCore = 1 - xPortGetCoreID();
#endif
  if (renderQueue && xTaskCreatePinnedToCore(lcdTask, "fluidLCD",
      sand::config::kRenderTaskStackBytes, nullptr, sand::config::kRenderTaskPriority,
      &renderTaskHandle, displayCore) == pdPASS) {
    logMessage("Cores: input/physics=%d LCD=%d; latest-frame mailbox, no WiFi/Bluetooth.\n",
               xPortGetCoreID(), displayCore);
  } else {
    if (renderQueue) vQueueDelete(renderQueue);
    renderQueue = nullptr;
    delete drawingFrame;
    drawingFrame = nullptr;
    logMessage("LCD task allocation failed; using single-task rendering.\n");
  }
}

void publishFrame() {
  const uint32_t nowUs = micros();
  // Track real tilt even between clips so entry already faces the viewer.
  // Synthetic game gravity must not alter physical video orientation.
  rickrollOrientation.update(nowUs, filteredX, filteredY,
    imuOnline && motionSensor.motionReady && !imuCalibrationActive && motionHealth.trusted(nowUs),
    motionSensor.lastSampleUs);
  outgoingFrame.gameMode = arcadeGames.mode();
  outgoingFrame.lcdTestActive = lcdTestActive;
  outgoingFrame.lcdWireMode = lcdWireMode;
  outgoingFrame.lcdTestRequest = lcdTestRequest;
  outgoingFrame.rickrollActive = rickroll.active();
  if (outgoingFrame.rickrollActive) {
    // Preserve outgoingFrame.dots: adopted fluid visuals are stored there.
    outgoingFrame.rickrollFrame = sand::rickroll::frameAt(
      sand::rickroll::asset::kClip, rickroll.elapsedMs(millis()));
    outgoingFrame.rickrollAngle = rickrollOrientation.angle();
    outgoingFrame.spiHz = lcdSPIHz;
    outgoingFrame.capturedUs = micros();
    if (renderQueue) xQueueOverwrite(renderQueue, &outgoingFrame);
    else renderSand(outgoingFrame);
    return;
  }
  if (arcadeGames.active()) {
    arcadeGames.fillFrame(outgoingFrame.arcade, arcadeSensorPaused);
    outgoingFrame.dotCount = 0;
    outgoingFrame.morph = sand::render::MorphFrame();
    outgoingFrame.overlayAlpha = 0;
    outgoingFrame.screensaver = false;
    outgoingFrame.spiHz = lcdSPIHz;
    outgoingFrame.capturedUs = micros();
    if (renderQueue) xQueueOverwrite(renderQueue, &outgoingFrame);
    else renderSand(outgoingFrame);
    return;
  }
  if (saverActive) {
    screensaver.update((nowUs - lastSaverUpdateUs) * 0.000001f);
    lastSaverUpdateUs = nowUs;
    outgoingFrame.dotCount = screensaver.count();
    for (int i = 0; i < outgoingFrame.dotCount; ++i) outgoingFrame.dots[i] = screensaver.dot(i);
  } else {
    fillLiveDots(outgoingFrame.dots);
    outgoingFrame.dotCount = simulation.particleCount();
  }
  outgoingFrame.dotRadius = simulation.dotRadius() * sand::config::kVisualSizeScale;
  outgoingFrame.stretchMax = saverActive ? 1 : visualStretchMax;
  outgoingFrame.shape = particleShape;
  outgoingFrame.morph = saverActive || sceneVisualsActive ? sand::render::MorphFrame() : shapeMorph.frame();
  int impactDots = 0;
  for (int i = 0; i < outgoingFrame.dotCount; ++i) {
    if (outgoingFrame.dots[i].impactWeight > 0) ++impactDots;
  }
  if (impactDots) ++impactSnapshots;
  if (impactDots > peakImpactDots) peakImpactDots = impactDots;
  outgoingFrame.palette = palette;
  outgoingFrame.backgroundSeed = backgroundSeed;
  outgoingFrame.spiHz = lcdSPIHz;
  outgoingFrame.capturedUs = micros();
  outgoingFrame.overlayAlpha = currentOverlayAlpha();
  outgoingFrame.screensaver = saverActive;
  if (renderQueue) xQueueOverwrite(renderQueue, &outgoingFrame);
  else renderSand(outgoingFrame);
}

void cyclePalette() {
  palette = (palette + 1) % sand::palette::kCount;
  randomizeBackground();
}

bool arcadeInputQualified() {
  if (gravityMode != 0) return true;
  return !arcadeMotion.paused(micros());
}

void triggerArcadeSecondary(const char *source) {
  const bool inputQualified = arcadeInputQualified();
  const auto action = sand::arcade::triggerSecondaryAction(arcadeGames, inputQualified,
    millis(), arcadeSerialFire, arcadeSerialFireUntilMs);
  const char *name = action == sand::arcade::SecondaryAction::FirePulse ? "fire-pulse" :
    (action == sand::arcade::SecondaryAction::Rotate ? "rotate" : "ignored");
  logMessage("ARCADE secondary source=%s game=%s action=%s accepted=%d score=%lu; mode retained until game completion.\n",
    source, arcadeId(arcadeGames.mode()), name, action != sand::arcade::SecondaryAction::Ignored,
    (unsigned long)arcadeGames.score());
}

void triggerArcadePrimary(const char *source) {
  const auto mode = arcadeGames.mode();
  const bool inputQualified = arcadeInputQualified();
  const unsigned before = mode == sand::arcade::Mode::Asteroids ? arcadeGames.asteroids().rockCount() :
    (mode == sand::arcade::Mode::BulletHell ? arcadeGames.bulletHell().enemyCount() + arcadeGames.bulletHell().enemyBulletCount() : 0);
  const auto action = sand::arcade::triggerPrimaryAction(arcadeGames, inputQualified);
  const unsigned after = mode == sand::arcade::Mode::Asteroids ? arcadeGames.asteroids().rockCount() :
    (mode == sand::arcade::Mode::BulletHell ? arcadeGames.bulletHell().enemyCount() + arcadeGames.bulletHell().enemyBulletCount() : 0);
  const uint32_t fired = mode == sand::arcade::Mode::Asteroids ? arcadeGames.asteroids().stats().shots :
    (mode == sand::arcade::Mode::BulletHell ? arcadeGames.bulletHell().stats().shots : 0);
  const char *name = action == sand::arcade::PrimaryAction::Boost ? "boost" :
    (action == sand::arcade::PrimaryAction::Bomb ? "bomb" :
    (action == sand::arcade::PrimaryAction::HardDrop ? "hard-drop" : "ignored"));
  logMessage("ARCADE primary source=%s game=%s action=%s accepted=%d threats_before=%u threats_after=%u shots_fired=%lu score=%lu; mode retained until game completion.\n",
    source, arcadeId(mode), name, action != sand::arcade::PrimaryAction::Ignored,
    before, after, (unsigned long)fired, (unsigned long)arcadeGames.score());
}

void sampleButtons() {
  if (!sand::config::kButtonsEnabled) return;
  const uint32_t now = millis();
  const bool explosionDown = digitalRead(BUTTON_EXPLOSION) == LOW;
  const bool populationDown = digitalRead(BUTTON_POPULATION) == LOW;
  static bool initialized = false, previousExplosion = false, previousPopulation = false;
  if (initialized) {
    if (explosionDown != previousExplosion) ++explosionButtonEdges;
    if (populationDown != previousPopulation) ++populationButtonEdges;
  }
  previousExplosion = explosionDown; previousPopulation = populationDown;
  initialized = true;
  // Sample/debounce both inputs before either action changes the fluid.
  const input::PendantButtonActions actions = pendantButtons.update(explosionDown, populationDown, now);
  if (imuCalibrationActive && (actions.explode || actions.randomize || actions.morph))
    failIMUCalibration("interrupted by button press");
  if (rickroll.active()) {
    if (actions.randomize || actions.morph) {
      ++populationButtonPresses;
      leaveRickroll("button skip");
    }
    return;
  }
  if (arcadeGames.active()) {
    // A modifier chord still supplies a secondary edge. Both forms perform
    // the game's action; only natural game completion exits to fluid.
    if (actions.randomize || actions.morph) {
      ++populationButtonPresses;
      triggerArcadeSecondary("button");
    }
    if (actions.explode) {
      ++explosionButtonPresses;
      triggerArcadePrimary("button");
    }
    return;
  }
  if (actions.explode) {
    ++explosionButtonPresses;
    logMessage("BUTTON GPIO%d explosion press #%lu.\n", BUTTON_EXPLOSION, (unsigned long)explosionButtonPresses);
    explodeSand();
  }
  if (actions.morph) {
    ++populationButtonPresses;
    ++morphButtonPresses;
    logMessage("BUTTON GPIO%d morph combo #%lu (GPIO%d held).\n",
      BUTTON_POPULATION, (unsigned long)morphButtonPresses, BUTTON_EXPLOSION);
    morphSand(false);
  } else if (actions.randomize) {
    ++populationButtonPresses;
    logMessage("BUTTON GPIO%d randomize press #%lu.\n", BUTTON_POPULATION, (unsigned long)populationButtonPresses);
    randomizePopulation();
  }
}

void diagnoseButtons() {
  const int pins[] = {BUTTON_EXPLOSION, BUTTON_POPULATION};
  for (int pin : pins) {
    gpio_io_config_t config = {};
    const esp_err_t result = gpio_get_io_config(static_cast<gpio_num_t>(pin), &config);
    logMessage("BUTTON CONFIG GPIO%d level=%s input=%d output=%d pullup=%d pulldown=%d mux=%lu read=%d\n",
      pin, digitalRead(pin) == LOW ? "LOW" : "HIGH", config.ie, config.oe,
      config.pu, config.pd, (unsigned long)config.fun_sel, result);
  }
}

void showHelp() {
  logMessage("Power: GPIO5 button, GPIO6 HOLD; auto OFF after %lu ms continuously in screensaver. Wake resets. P=status O=OFF R=restart timer.\n",
    (unsigned long)sand::config::kPowerAutoOffMs);
  logMessage("Randomize: 10%% Asteroids, 10%% Bullet Hell, 10%% Rickroll, 5%% Tetris, 65%% fluid. Surprise exits never reroll.\n");
  logMessage("K=Rickroll: silent 3s clip, then retained fluid; Randomize or q/w skips.\n");
  logMessage("Rickroll follows physical tilt; flat/invalid input holds orientation, default top=panel left.\n");
  logMessage("Flight games: one life; first damaging hit returns to new fluid. Entry shield=2.4s.\n");
  logMessage("In games, Randomize/n fires a shooter pulse (hold Randomize for sustained fire) or rotates Tetris. It never exits. q/w are diagnostic exits.\n");
  logMessage("A=Asteroids, B=Bullet Hell, T=Tetris, q/w=fluid; r=restart, e=boost/bomb/hard-drop, 0..4/d=test tilt. Explode=boost/bomb/hard-drop; rest saver suspended.\n");
  logMessage("Mounted games: up=panel left. Bullet Hell fires left; Tetris falls left-to-right. Tilt controls turn with the artwork.\n");
  logMessage("Tetris: panel up/down moves across rows, tilt panel left to gradually boost falling; Randomize/n rotates, Explode/e hard-drops and locks once per press; top-out=fluid.\n");
  logMessage("Tetris lateral: engage=.20g release=.16g, linear 1.5..6 cells/s through .75g; immediate first step, no hold acceleration.\n");
  logMessage("Shooters never auto-fire: Randomize fires; Explode boosts Asteroids for 2 seconds at 96px/s or bombs Bullet Hell enemies. Hostile bullets survive bombs; tilt moves only.\n");
  logMessage("Bullet Hell: direct tilt position with 25ms smoothing; forward tilt boosts approaching enemies, hostile bullets and scenery up to 1.8x. No shake action.\n");
  logMessage("Bosses: every 5 ordinary kills, 1..5 evolving stages with sparser attacks; shoot bright weakpoints. Bombs leave bosses and bullets intact.\n");
  logMessage("Asteroids: max %.0fpx/s, radial neutral zone engage=%.2fg release=%.2fg; gentle thrust and firm neutral braking.\n",
    sand::asteroids::kMaxSpeed, sand::asteroids::kTiltEngageG, sand::asteroids::kTiltReleaseG);
  logMessage("All games retain accepted tilt through brief rejected packets; no shake-recovery pause. Offline/unready or >150ms without accepted input pauses until fresh data returns.\n");
  logMessage("Tetris fall: one-way proportional boost from .07g to .65g, up to 3x natural rate capped at 8 rows/s; never slows faster levels.\n");
  logMessage("Savers: 3s fresh IMU rest; motion/buttons wake current mixed dots. z=next scene, w=wake, a=auto on/off.\n");
  logMessage("j=mixed pour, u=same-area uniform pour; o=overlay off/auto/forced (four collision circles).\n");
  logMessage("Fluid: e=100%%-200%% explosion, n=randomize (exactly one odd shape), r=reset current dots.\n");
  logMessage("p=cycle %u locked swatches; g=randomize gradient only. Three wandering shapes pulse in saturation/intensity.\n",
    (unsigned)sand::palette::kCount);
  logMessage("f=morph to another shape; c=morph to next circle/triangle/square/star. Duration=600ms; physics stays round.\n");
  logMessage("5..9=100/162.5/225/287.5/350%% size; !=dense fill at current size.\n");
  const float baselineDiameter = 2 * sand::config::kDotRadius * sand::config::kVisualSizeScale;
  logMessage("Original visual baseline=%.1fpx; random sizes=%.1f..%.1fpx. Physics spacing grows with size; 2x overlap.\n",
    baselineDiameter, baselineDiameter * sand::config::kMinVisualVariation,
    baselineDiameter * sand::config::kMaxVisualVariation);
  logMessage("Randomize: uniform 100-350%% sizes, roughly 15-35%% fill favoring the lower end. No crowded rolls.\n");
  logMessage("d=swirling demo, 0=live IMU.\n");
  logMessage("1=down, 2=left, 3=up, 4=right (manual gravity).\n");
  logMessage("Mount mapping: s=swap axes, x=flip X, y=flip Y (saved). v=%lu/8MHz LCD.\n",
             (unsigned long)(LCD_SPI_HZ / 1000000));
  logMessage("No on-screen IMU indicators. Diagnostics are serial only. ?=help, i=scan, m=MPU diagnostic.\n");
  logMessage("LCD: L=reset and repeat 1MHz library color test; l=normal display. SDA=MOSI GPIO%d, SCL=SCK GPIO%d, CS%d DC%d RST%d; no readback wire.\n",
    LCD_MOSI, LCD_SCK, LCD_CS, LCD_DC, LCD_RST);
  logMessage("LCD: W=single-pin HIGH/LOW wiring probe, then leaves LCD pins released. L or l restores display.\n");
  logMessage("LCD: V=128 HIGH/LOW + weak-pull checks of SDA9/SCL7; D/E=hold SDA HIGH/LOW, F/G=hold SCL HIGH/LOW (120s), U=release. Other LCD pins inputs.\n");
  logMessage("Shake: h=on/off, +/-=strength, t=test splash. Tilt drives fluid pressure and flow.\n");
  logMessage("b=toggle 100/400kHz IMU bus; m=motion diagnostics.\n");
  logMessage("C=save flat, stationary accel/gyro calibration (chip up or down); repeat C to cancel.\n");
  logMessage("k=button pin diagnostics; BUTTONS telemetry counts physical edges and accepted presses.\n");
  logMessage("Targets: physics=%luHz, snapshots=%luHz; PERF reports actual rates.\n",
    (unsigned long)sand::config::kPhysicsHz, (unsigned long)sand::config::kDisplayHz);
  logMessage("Buttons: GPIO%d=explosion on press, GPIO%d=randomize; hold Explode then press Randomize to morph. Release has no action.\n",
             BUTTON_EXPLOSION, BUTTON_POPULATION);
}

void diagnoseIMU() {
  const bool savedMapping = preferencesReady && preferences.isKey("swap") &&
    preferences.isKey("flipX") && preferences.isKey("flipY") &&
    preferences.getBool("swap") == swapAxes &&
    preferences.getBool("flipX") == invertX && preferences.getBool("flipY") == invertY;
  logMessage("MOUNT swap=%d flipX=%d flipY=%d saved=%d\n",
             swapAxes, invertX, invertY, savedMapping);
  logMessage("Shake %s gain=%.2f transient=(%.3f,%.3f,%.3f)g activity=%.3f.\n",
    shakeEnabled ? "ON" : "OFF", shakeGain,
    shakeInput.latestLinear.x, shakeInput.latestLinear.y, shakeInput.latestLinear.z, shakeInput.activity);
  logMessage("Motion mode=FAST, 200Hz sensor, %uHz filter, tau8ms; calibration=%s.\n",
    motion::kBoardImuFastFilterHz, motionSensor.calibration.valid ? "SAVED" : "NONE");
  logMessage("Saved accel bias=(%.5f,%.5f,%.5f)g. C=flat stationary calibration.\n",
    motionSensor.calibration.accelBias.x, motionSensor.calibration.accelBias.y, motionSensor.calibration.accelBias.z);
  logMessage("Saved gyro bias=(%.3f,%.3f,%.3f)dps; capture=%d n=%lu.\n",
    motionSensor.calibration.gyroBias.x, motionSensor.calibration.gyroBias.y, motionSensor.calibration.gyroBias.z,
    imuCalibrationActive, (unsigned long)imuCalibrator.count());
  logMessage("Gyro raw=(%.2f,%.2f,%.2f)dps qualified=(%.2f,%.2f,%.2f)dps I2C=%luHz rejected=%lu ready=%d\n",
    motionSensor.rawGyro.x, motionSensor.rawGyro.y, motionSensor.rawGyro.z,
    motionSensor.motionGyro.x, motionSensor.motionGyro.y, motionSensor.motionGyro.z,
    (unsigned long)Wire.getClock(), (unsigned long)motionSensor.rejectedSamples, motionSensor.motionReady);
  if (motionSensor.rejectedSamples) {
    const uint8_t *packet = motionSensor.lastRejectedPacket;
    logMessage("Last rejected reason=0x%02X packet=%02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X %02X\n",
      motionSensor.lastRejectReason, packet[0], packet[1], packet[2], packet[3], packet[4],
      packet[5], packet[6], packet[7], packet[8], packet[9], packet[10], packet[11],
      packet[12], packet[13], packet[14]);
  }
  logMessage("%s wiring: SDA=GPIO%d, SCL=GPIO%d, VCC=%s, GND=GND.\n",
             motion::kBoardImuName, I2C_SDA, I2C_SCL, motion::kBoardImuSupply);
  logMessage("LCD SDA/SCL are separate SPI signals. IMU I2C idle SDA=%d SCL=%d\n",
             digitalRead(I2C_SDA), digitalRead(I2C_SCL));
  const uint8_t addresses[] = {0x68, 0x69};
  for (uint8_t address : addresses) {
    Wire.beginTransmission(address);
    uint8_t error = Wire.endTransmission(true);
    logMessage("Probe 0x%02X: %s (I2C error=%u)\n", address,
               error == 0 ? "ACK" : "NO ACK", error);
    if (error) continue;
    for (int style = 0; style < 2; ++style) {
      uint8_t who = 0;
      bool ok = readRegisters(address, 0x75, &who, 1, style != 0);
      logMessage("0x%02X WHO_AM_I %s=%s 0x%02X (%s expects 0x%02X)\n",
                 address, style ? "STOP" : "RESTART", ok ? "OK" : "FAIL", who,
                 motion::kBoardImuName, motion::kBoardImuExpectedId);
    }
    uint8_t bytes[6];
    if (readRegisters(address, motion::kBoardImuAccelRegister, bytes, sizeof(bytes)))
      logMessage("0x%02X raw accel: X=%d Y=%d Z=%d\n", address,
                 signedWord(bytes), signedWord(bytes + 2), signedWord(bytes + 4));
  }
}

void scanI2C() {
  logMessage("I2C scan: SDA=GPIO%d, SCL=GPIO%d.\n", I2C_SDA, I2C_SCL);
  for (uint8_t address = 1; address < 127; ++address) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() == 0) logMessage("I2C device at 0x%02X\n", address);
    pumpLogs();
  }
}

void handleSerial() {
  // Bound work per loop even if a monitor sends a large burst.
  for (int count = 0; count < 8 && Serial.available(); ++count) {
    char command = Serial.read();
    if (imuCalibrationActive && command != 'C' && command != '?' && command != 'P' &&
        command != '\r' && command != '\n' && command != ' ')
      failIMUCalibration("interrupted by serial command");
    if (command == '?') showHelp();
    else if (command == 'C') startIMUCalibration();
    else if (command == 'P') { reportPowerConfig(); reportPower(millis()); }
    else if (command == 'O') powerLatch.requestOff(LatchController::Reason::Serial);
    else if (command == 'R') {
      powerLatch.begin(millis(), digitalRead(hardware::kPowerButton) == HIGH);
      screensaverPowerTimer.reset();
    }
    else if (command == 'k') diagnoseButtons();
    else if (command == 'K') startRickroll("serial");
    else if (command == 'A') startArcade(sand::arcade::Mode::Asteroids, esp_random(), "serial");
    else if (command == 'B') startArcade(sand::arcade::Mode::BulletHell, esp_random(), "serial");
    else if (command == 'T') startArcade(sand::arcade::Mode::Tetris, esp_random(), "serial");
    else if (command == 'q') { leaveRickroll("serial"); leaveArcade("serial"); }
    else if (command == 'r') {
      if (arcadeGames.active()) startArcade(arcadeGames.mode(), esp_random(), "serial retry");
      else resetSand();
    } else if (command == 'e') {
      if (arcadeGames.active()) triggerArcadePrimary("serial");
      else explodeSand();
    }
    else if (command == 'n') {
      if (arcadeGames.active()) triggerArcadeSecondary("serial");
      else randomizePopulation();
    }
    else if (command == 'f') morphSand(false);
    else if (command == 'c') morphSand(true);
    else if (command == 'z') {
      const auto effect = saverActive ? static_cast<sand::saver::Effect>(
        (static_cast<unsigned>(screensaver.effect()) + 1) % static_cast<unsigned>(sand::saver::Effect::Count)) : nextManualSaverEffect;
      startScreensaver(effect);
    } else if (command == 'w') { leaveRickroll("serial wake"); leaveArcade("serial wake"); wakeScreensaver("serial"); restDetector.reset(); }
    else if (command == 'a') {
      saverEnabled = !saverEnabled;
      if (!saverEnabled) wakeScreensaver("auto disabled");
      restDetector.reset();
      logMessage("SAVER auto=%d timeout=3000ms.\n", saverEnabled);
    } else if (command == 'j') setMixedPour(false);
    else if (command == 'u') setMixedPour(true);
    else if (command == 'o') {
      overlayMode = (overlayMode + 1) % 3;
      overlayEpochMs = millis();
      logMessage("OVERLAY mode=%u (0 off,1 occasional,2 forced) limit=4.\n", overlayMode);
    }
    else if (command >= '5' && command <= '9') {
      const float scale = sand::config::kMinVisualVariation +
          (sand::config::kMaxVisualVariation - sand::config::kMinVisualVariation) *
          ((command - '5') * 0.25f);
      setPopulation(scale, sand::variation::visualCountRange(scale, particleShape).baseline, esp_random(), particleShape);
    } else if (command == '!') {
      setPopulation(visualSizeVariation, sand::Simulation::maxPackedCountForScale(visualSizeVariation),
                    esp_random(), particleShape);
    }
    else if (command == 'h') {
      shakeEnabled = !shakeEnabled;
      shakeInput.consume();
      logMessage("Shake %s, gain=%.2f.\n", shakeEnabled ? "ON" : "OFF", shakeGain);
    } else if (command == '+' || command == '-') {
      shakeGain = constrain(shakeGain + (command == '+' ? 0.25f : -0.25f), 0.25f, 3.0f);
      logMessage("Shake strength=%.2f.\n", shakeGain);
    } else if (command == 't') {
      leaveArcade("test splash");
      wakeScreensaver("splash"); restDetector.reset();
      float impulse = min(sand::config::kMaxKick, 150.0f * shakeGain);
      simulation.kick(0, -impulse, impulse * 0.3f);
      peakShakeImpulse = max(peakShakeImpulse, impulse);
      ++shakePulses;
      logMessage("Test upward splash.\n");
    }
    else if (command == 'p') cyclePalette();
    else if (command == 'g') randomizeBackground();
    else if (command >= '0' && command <= '4') {
      wakeScreensaver("gravity selection"); restDetector.reset();
      gravityMode = command - '0';
    } else if (command == 'd') {
      wakeScreensaver("demo selection"); restDetector.reset();
      gravityMode = gravityMode == 5 ? 0 : 5;
    } else if (command == 's' || command == 'x' || command == 'y') {
      if (command == 's') swapAxes = !swapAxes;
      if (command == 'x') invertX = !invertX;
      if (command == 'y') invertY = !invertY;
      motionSensor.setMapping(swapAxes, invertX, invertY);
      arcadeMotion.reset();
      if (preferencesReady) {
        preferences.putBool("swap", swapAxes);
        preferences.putBool("flipX", invertX);
        preferences.putBool("flipY", invertY);
      }
      logMessage("Mount: swap=%d flipX=%d flipY=%d (saved when NVS available).\n", swapAxes, invertX, invertY);
    } else if (command == 'L' || command == 'W' || command == 'V' ||
               command == 'U' || (command >= 'D' && command <= 'G')) {
      leaveRickroll("LCD test"); leaveArcade("LCD test"); wakeScreensaver("LCD test");
      restDetector.reset();
      lcdTestActive = true;
      lcdWireMode = command == 'L' ? 0 : command;
      ++lcdTestRequest;
      logMessage("LCD_TEST requested=%lu wire_mode=%c; L=color test, l=normal scene.\n", (unsigned long)lcdTestRequest, lcdWireMode ? lcdWireMode : '-');
    } else if (command == 'l') {
      lcdTestActive = false;
      restDetector.reset();
      logMessage("LCD_TEST exit requested; normal scene will repaint at %luMHz.\n", (unsigned long)(lcdSPIHz / 1000000));
    } else if (command == 'v') {
      lcdSPIHz = lcdSPIHz == LCD_SPI_HZ ? 8000000 : LCD_SPI_HZ;
      logMessage("LCD SPI = %lu MHz.\n", (unsigned long)(lcdSPIHz / 1000000));
    } else if (command == 'b') {
      const uint32_t rate = Wire.getClock() == 100000 ? 400000 : 100000;
      const bool changed = Wire.setClock(rate);
      shakeInput.reset();
      arcadeMotion.reset();
      lastShakeSampleUs = 0;
      logMessage("IMU I2C=%luHz change=%s.\n", (unsigned long)Wire.getClock(), changed ? "OK" : "FAILED");
    } else if (command == 'i') scanI2C();
    else if (command == 'm') diagnoseIMU();
  }
}

uint32_t lastStepUs = 0, lastFrameUs = 0, lastStatsMs = 0;

void publishDueFrame(uint32_t nowUs) {
  if ((uint32_t)(nowUs - lastFrameUs) < FRAME_US) return;
  // Deadlines retain a 60Hz cadence through scheduler jitter. Publish between
  // catch-up steps too, so a busy physics core cannot hold the LCD's next frame
  // behind an entire batch of overdue simulation work.
  lastFrameUs += FRAME_US;
  if ((uint32_t)(nowUs - lastFrameUs) >= FRAME_US) lastFrameUs = nowUs;
  publishFrame();
}

void setup() {
  // First setup action: preserve the early hook's HIGH and register Arduino pin
  // ownership before any sketch Serial, LED, preferences, display or sensor setup.
  gpio_set_level(static_cast<gpio_num_t>(hardware::kPowerHold), 1);
  pinMode(hardware::kPowerHold, OUTPUT);
  digitalWrite(hardware::kPowerHold, HIGH);
  powerSetupHoldUs = micros();
  pinMode(hardware::kPowerButton, INPUT_PULLUP);
  powerLatch.begin(millis(), digitalRead(hardware::kPowerButton) == HIGH);
  Serial.begin(115200);
  Serial.setTxTimeoutMs(1);
  tiltRgbLed.begin();
  servicePower();
  reportPowerConfig();
  preferencesReady = preferences.begin(hardware::kMountPreferencesNamespace, false);
  if (preferencesReady) {
    swapAxes = preferences.getBool("swap", hardware::kImuSwapAxes);
    invertX = preferences.getBool("flipX", hardware::kImuFlipX);
    invertY = preferences.getBool("flipY", hardware::kImuFlipY);
  }
  Wire.begin(I2C_SDA, I2C_SCL);
  Wire.setClock(sand::config::kImuI2cHz);
  Wire.setTimeOut(10);
  SPI.begin(LCD_SCK, -1, LCD_MOSI, LCD_CS);
  servicePower();
  tft.begin(LCD_SPI_HZ);
  tft.setRotation(0);
  tft.fillScreen(sand::palette::get(palette).background[0]);
  tft.drawCircle(119, 119, 118, sand::palette::get(palette).background[2]);
  if (rimMask.getBuffer()) rimMask.drawCircle(119, 119, 118, 1);
  servicePower();
  if (sand::config::kButtonsEnabled) {
    pinMode(BUTTON_EXPLOSION, INPUT_PULLUP);
    pinMode(BUTTON_POPULATION, INPUT_PULLUP);
    sampleButtons(); // Seed held-at-boot states before any startup delays.
  }
  if (!beginIMU()) logMessage("Waiting for %s at 0x68/0x69; using screen-bottom gravity.\n", motion::kBoardImuName);
  servicePower();
  {
    RandomEntropyScope entropy;
    auto random = []() -> uint32_t { return esp_random(); };
    visualOddShape = sand::variation::sampleOddShape(random, particleShape);
    screensaver.setRandomSeed(random()); // Seed random rest-entry scenes and independent new-dot colors.
  }
  fitPopulation(visualSizeVariation, 0.22f, esp_random(), particleShape);
  setMixedPour(false); // Start with the same mixed-size study reviewed in the browser.
  randomizeStretch();
  randomizeBackground();
  showHelp();
  beginRenderer(); // All subsequent LCD access belongs to the renderer.
  publishFrame();
  lastStepUs = lastFrameUs = micros();
  lastStatsMs = millis();
  overlayEpochMs = lastStatsMs;
}

void loop() {
  // Keep servicing USB/power after OFF, but stop producing new app/LCD work.
  if (!servicePower()) { pumpLogs(); delay(2); return; }
  if (rickroll.active() && rickroll.elapsedMs(millis()) >= sand::rickroll::kDurationMs)
    leaveRickroll("timeout");
  handleSerial();
  {
    static uint32_t lastLcdTestPaints = 0;
    static uint32_t lastLcdWireResult = 0;
    static uint32_t lastLcdSignalSequence = 0, lastLcdHoldSequence = 0;
    static bool lastLcdTestRunning = false;
    static bool lastLcdSpiRestoreFailed = false;
    const uint32_t paints = lcdTestPaints.load();
    const bool running = lcdTestRunning.load();
    const uint32_t wireResultSequence = lcdWireResultSequence.load();
    const bool spiRestoreFailed = lcdSpiRestoreFailed.load();
    if (spiRestoreFailed != lastLcdSpiRestoreFailed) {
      logMessage("LCD_SPI restore_failed=%d; custom pins only, no default-pin fallback.\n", spiRestoreFailed);
      lastLcdSpiRestoreFailed = spiRestoreFailed;
    }
    if (wireResultSequence != lastLcdWireResult) {
      const uint32_t result = lcdWireResult.load();
      logMessage("LCD_WIRE sequence=%lu baseline=0x%02lx aborted=%d bits=CS%d,DC%d,RST%d,SCK%d,MOSI%d; one HIGH output, others pulled down.\n",
        (unsigned long)wireResultSequence, (unsigned long)((result >> 25) & 31), (result >> 31) != 0,
        LCD_CS, LCD_DC, LCD_RST, LCD_SCK, LCD_MOSI);
      for (unsigned i = 0; !(result & 0x80000000u) && i < 5; ++i)
        logMessage("LCD_WIRE drive=GPIO%d high_mask=0x%02lx expected=0x%02lx\n", kLcdProbePins[i],
          (unsigned long)((result >> (5 * i)) & 31), (unsigned long)(1u << i));
      const uint32_t lowResult = lcdWireLowResult.load();
      logMessage("LCD_WIRE_LOW baseline=0x%02lx aborted=%d; one LOW output, others pulled up.\n",
        (unsigned long)((lowResult >> 25) & 31), (lowResult >> 31) != 0);
      for (unsigned i = 0; !(lowResult & 0x80000000u) && i < 5; ++i)
        logMessage("LCD_WIRE_LOW drive=GPIO%d high_mask=0x%02lx expected=0x%02lx\n", kLcdProbePins[i],
          (unsigned long)((lowResult >> (5 * i)) & 31), (unsigned long)(((lowResult >> 25) & 31) & ~(1u << i)));
      logMessage("LCD_WIRE done; all five LCD pins now inputs. L or l restores SPI.\n");
      lastLcdWireResult = wireResultSequence;
    }
    const uint32_t signalSequence = lcdSignalSequence.load();
    if (signalSequence != lastLcdSignalSequence) {
      const uint32_t aborted = lcdSignalAbort.load();
      logMessage("LCD_SIGNAL sequence=%lu samples_per_row=%u aborted_outputs=0x%lx bits=CS%d,DC%d,RST%d,SCK%d,MOSI%d\n",
        (unsigned long)signalSequence, kLcdSignalSamples, (unsigned long)aborted, LCD_CS, LCD_DC, LCD_RST, LCD_SCK, LCD_MOSI);
      for (unsigned row = 0; !aborted && row < 4; ++row) {
        const LcdSignalReport &report = lcdSignalReports[row];
        logMessage("LCD_SIGNAL pin=%d drive=%d base_and=0x%02lx base_or=0x%02lx read_and=0x%02lx read_or=0x%02lx weak_fail=%lu drive_fail=%lu other_change=%lu\n",
          row < 2 ? LCD_MOSI : LCD_SCK, (row & 1) == 0,
          (unsigned long)report.baselineAnd.load(), (unsigned long)report.baselineOr.load(),
          (unsigned long)report.observedAnd.load(), (unsigned long)report.observedOr.load(),
          (unsigned long)report.weakFailures.load(), (unsigned long)report.driveFailures.load(),
          (unsigned long)report.otherChanges.load());
      }
      logMessage("LCD_SIGNAL done; all five LCD pins now inputs; RST was never driven by this test.\n");
      lastLcdSignalSequence = signalSequence;
    }
    const uint32_t holdSequence = lcdHoldSequence.load();
    if (holdSequence != lastLcdHoldSequence) {
      const uint32_t status = lcdHoldStatus.load();
      const char mode = status & 255;
      logMessage("LCD_HOLD mode=%c pin=%d target=%d read_mask=0x%02lx failed=%d timeout_ms=%lu; U=released\n",
        mode, mode == 'U' ? -1 : (mode <= 'E' ? LCD_MOSI : LCD_SCK), mode == 'D' || mode == 'F',
        (unsigned long)((status >> 8) & 31), (status & 0x10000u) != 0, (unsigned long)kLcdHoldMs);
      lastLcdHoldSequence = holdSequence;
    }
    if (paints != lastLcdTestPaints || running != lastLcdTestRunning) {
      logMessage("LCD_TEST active=%d paints=%lu RST%d=%d drive%d=%d oe%d=%d CS%d=%d DC%d=%d; write_only=1\n",
        running, (unsigned long)paints, LCD_RST, digitalRead(LCD_RST), LCD_RST,
        (GPIO.out & (1u << LCD_RST)) != 0, LCD_RST, (GPIO.enable & (1u << LCD_RST)) != 0,
        LCD_CS, digitalRead(LCD_CS), LCD_DC, digitalRead(LCD_DC));
      lastLcdTestPaints = paints;
      lastLcdTestRunning = running;
    }
  }
  if (!servicePower()) { pumpLogs(); delay(2); return; }
  sampleIMU();
  if (!servicePower()) { pumpLogs(); delay(2); return; }
  sampleButtons();
  serviceScreensaverShutdown();
  if (!servicePower()) { pumpLogs(); delay(2); return; }
  updateGravity();
  uint32_t nowUs = micros();
  int steps = 0;
  while ((uint32_t)(nowUs - lastStepUs) >= STEP_US && steps < sand::config::kMaxCatchUpSteps) {
    uint32_t began = micros();
    motion::ShakePulse pulse = shakeInput.consume();
    if (!rickroll.active() && !arcadeGames.active() && !saverActive && shakeEnabled && imuOnline && gravityMode == 0 && motionHealth.trusted(micros())) {
      float impulse = min(sand::config::kMaxKick,
        pulse.agitation * shakeGain * sand::config::kShakePixelScale);
      motion::Vec2 shove = motion::mapGravity(pulse.linearImpulseGSeconds, swapAxes, invertX, invertY);
      // The shared detector's agitation uses legacy 3px cells; convert above.
      // Directional acceleration already uses the fluid's pixel/s^2 scale.
      shove.x *= sand::config::kAcceleration * sand::config::kShoveGain * shakeGain;
      shove.y *= sand::config::kAcceleration * sand::config::kShoveGain * shakeGain;
      float shoveLength = sqrtf(shove.x * shove.x + shove.y * shove.y);
      if (shoveLength > sand::config::kMaxKick) {
        shove.x *= sand::config::kMaxKick / shoveLength;
        shove.y *= sand::config::kMaxKick / shoveLength;
        shoveLength = sand::config::kMaxKick;
      }
      if (impulse > 0 || shoveLength > 0) {
        simulation.kick(shove.x, shove.y, impulse);
        peakShakeImpulse = max(peakShakeImpulse, impulse);
        peakShoveImpulse = max(peakShoveImpulse, shoveLength);
        ++shakePulses;
      }
    }
    if (arcadeGames.active()) {
      const bool wasPaused = arcadeSensorPaused;
      arcadeSensorPaused = !arcadeInputQualified();
      if (wasPaused != arcadeSensorPaused)
        logMessage("%s input paused=%d online=%d ready=%d errors=%lu rejected=%lu\n",
          arcadeLogName(arcadeGames.mode()), arcadeSensorPaused, imuOnline, motionSensor.motionReady,
          (unsigned long)motionSensor.errors, (unsigned long)motionSensor.rejectedSamples);
      if (arcadeSerialFire && static_cast<int32_t>(millis() - arcadeSerialFireUntilMs) >= 0)
        arcadeSerialFire = false;
      if (!arcadeSensorPaused) {
        if (gravityMode == 0) {
          arcadeGames.setTilt(arcadeMotion.tiltX(nowUs), arcadeMotion.tiltY(nowUs));
        } else if (arcadeGames.mode() == sand::arcade::Mode::Asteroids) {
          const auto tilt = sand::asteroids::tiltFromGravity(gravityX, gravityY);
          arcadeGames.setTilt(tilt.x, tilt.y);
        } else if (arcadeGames.mode() == sand::arcade::Mode::Tetris) {
          const auto tilt = sand::arcade::mountedTetrisTiltFromGravity(gravityX, gravityY);
          arcadeGames.setTilt(tilt.x, tilt.y);
        } else {
          const auto tilt = sand::arcade::mountedGameTiltFromGravity(gravityX, gravityY);
          arcadeGames.setTilt(tilt.x, tilt.y);
        }
        arcadeGames.setFiring(sand::arcade::shooterFireHeld(arcadeGames.mode(),
          pendantButtons.randomizeHeld(), arcadeSerialFire));
        arcadeGames.step(1.0f / sand::config::kPhysicsHz);
      } else {
        arcadeSerialFire = false; // Never replay a pulse after sensor recovery.
        arcadeGames.setTilt(0, 0);
        arcadeGames.setFiring(false);
      }
      const uint32_t gameDuration = micros() - began;
      ++arcadeUpdates; arcadeUpdateUs += gameDuration;
      if (gameDuration > arcadeUpdateMaxUs) arcadeUpdateMaxUs = gameDuration;
    } else if (!rickroll.active() && !saverActive) {
      simulation.step(gravityX, gravityY, 1.0f / sand::config::kPhysicsHz);
      trackRestingPile();
    }
    uint32_t duration = micros() - began;
    if (!rickroll.active() && !arcadeGames.active() && !saverActive) {
      physicsTotalUs += duration;
      maxPhysicsUs = max(maxPhysicsUs, duration);
      ++physicsSteps;
    }
    lastStepUs += STEP_US;
    ++steps;
    if (arcadeGames.active() && arcadeGames.gameOver()) {
      // Natural completion uses the population exit while the arena still
      // records a game, guaranteeing new fluid without another game reroll.
      // Do this after timing the step and before publishing another snapshot.
      logMessage("%s %s score=%lu; applying Randomize.\n",
        arcadeLogName(arcadeGames.mode()), arcadeGames.mode() == sand::arcade::Mode::Tetris ? "top out" : "first hit",
        (unsigned long)arcadeGames.score());
      randomizePopulation();
    }
    nowUs = micros();
    if (!servicePower()) { pumpLogs(); delay(2); return; }
    publishDueFrame(nowUs);
    nowUs = micros();
  }
  nowUs = micros();
  if ((uint32_t)(nowUs - lastStepUs) >= STEP_US) {
    skippedPhysicsSteps += (uint32_t)(nowUs - lastStepUs) / STEP_US;
    lastStepUs = nowUs;
  }
  nowUs = micros();
  if (!servicePower()) { pumpLogs(); delay(2); return; }
  publishDueFrame(nowUs);
  // Physical tilt only: manual/demo gravity and explosions do not drive the LED.
  // Service after frame publication, outside the physics catch-up steps.
  if (sand::config::kRgbLedEnabled)
    tiltRgbLed.update(micros(), filteredX, filteredY,
                      imuOnline && motionSensor.motionReady, motionSensor.lastSampleUs);
  uint32_t now = millis(), elapsed = now - lastStatsMs;
  if (elapsed >= sand::config::kStatsIntervalMs) {
    RenderStats drawing;
    portENTER_CRITICAL(&renderStatsMux);
    drawing = renderStats;
    renderStats = {};
    portEXIT_CRITICAL(&renderStatsMux);
    const float achievedFPS = drawing.frames * 1000.0f / elapsed;
    const uint32_t averageDrawUs = drawing.frames ? drawing.totalUs / drawing.frames : 0;
    if (averageDrawUs > 15000 || achievedFPS < 53) overlayBudgetAllows = false;
    else if (averageDrawUs < 12000 && achievedFPS > 57) overlayBudgetAllows = true;
    logMessage("SCENE state=%s effect=%s dots=%d mixed=%d rest=%.2f auto=%d overlay=%u alpha=%u budget=%d entries=%lu wakes=%lu\n",
      rickroll.active() ? "rickroll" : (arcadeGames.active() ? "game" : (saverActive ? "saver" : "fluid")),
      arcadeGames.active() ? arcadeId(arcadeGames.mode()) : sand::saver::effectId(screensaver.effect()),
      outgoingFrame.dotCount, simulation.mixedSizes(), restDetector.quietProgress(), saverEnabled,
      overlayMode, outgoingFrame.overlayAlpha, overlayBudgetAllows,
      (unsigned long)saverEntries, (unsigned long)saverWakes);
    if (arcadeGames.mode() == sand::arcade::Mode::Asteroids) {
      const auto &game = arcadeGames.asteroids();
      logMessage("ASTEROIDS state=%s score=%lu lives=%u rocks=%u shots=%u fired=%lu debris=%u speed=%.1f heading=%.2f paused=%d fps=%.1f avgUs=%lu maxUs=%lu chance=%lu/%lu\n",
        game.gameOver() ? "over" : "play", (unsigned long)game.score(),
        (unsigned)game.lives(), (unsigned)game.rockCount(),
        (unsigned)game.bulletCount(), (unsigned long)game.stats().shots, (unsigned)game.particleCount(),
        game.speed(), game.heading(), arcadeSensorPaused, achievedFPS,
        (unsigned long)(arcadeUpdates ? arcadeUpdateUs / arcadeUpdates : 0),
        (unsigned long)arcadeUpdateMaxUs, (unsigned long)asteroidsRandomEntries,
        (unsigned long)arcadeRandomizeRolls);
      logMessage("DERELICT structures=%u visible=%u gates=%lu cargo=%lu distance=%.1f\n",
        (unsigned)game.structureCount(), (unsigned)outgoingFrame.arcade.asteroids.structureCount,
        (unsigned long)game.stats().gatesOpened, (unsigned long)game.stats().cargoDestroyed,
        game.distance());
    } else if (arcadeGames.mode() == sand::arcade::Mode::BulletHell) {
      const auto &game = arcadeGames.bulletHell();
      logMessage("BULLETHELL state=%s score=%lu lives=%u enemies=%u bullets=%u shots=%u fired=%lu x=%.1f y=%.1f boost=%.2f fire=%d paused=%d fps=%.1f avgUs=%lu maxUs=%lu chance=%lu/%lu\n",
        game.gameOver() ? "over" : "play", (unsigned long)game.score(), (unsigned)game.lives(),
        (unsigned)game.enemyCount(), (unsigned)game.enemyBulletCount(), (unsigned)game.shotCount(), (unsigned long)game.stats().shots,
        game.shipX(), game.shipY(), game.travelBoost(), game.firing(), arcadeSensorPaused, achievedFPS,
        (unsigned long)(arcadeUpdates ? arcadeUpdateUs / arcadeUpdates : 0),
        (unsigned long)arcadeUpdateMaxUs, (unsigned long)bulletHellRandomEntries,
        (unsigned long)arcadeRandomizeRolls);
      logMessage("BOSS active=%d kills=%lu encounter=%lu stage=%u stages=%u hp=%u,%u,%u defeats=%lu\n",
        game.bossActive(), (unsigned long)game.stats().kills,
        (unsigned long)game.bossesStarted(), (unsigned)game.bossStage(), (unsigned)game.bossStages(),
        (unsigned)game.boss().hp[0], (unsigned)game.boss().hp[1], (unsigned)game.boss().hp[2],
        (unsigned long)game.stats().bosses);
    } else if (arcadeGames.mode() == sand::arcade::Mode::Tetris) {
      const auto &game = arcadeGames.tetris();
      sand::tetris::Frame state;
      game.fillFrame(state, arcadeSensorPaused);
      const auto tilt = sand::arcade::mountedTetrisTiltFromGravity(gravityX, gravityY);
      logMessage("TETRIS score=%lu lines=%u level=%u x=%d y=%d tilt=%.3f rate=%.2f dropTilt=%.3f fallRate=%.2f paused=%d fps=%.1f chance=%lu/%lu\n",
        (unsigned long)game.score(), game.lines(), game.level(), state.x, state.y, tilt.x,
        game.lateralRate(), tilt.y, game.fallRate(), arcadeSensorPaused, achievedFPS,
        (unsigned long)tetrisRandomEntries, (unsigned long)arcadeRandomizeRolls);
    }
    if (rickroll.active())
      logMessage("RICKROLL frame=%u angle=%.1fdeg orientation=gravity.\n",
        (unsigned)outgoingFrame.rickrollFrame, outgoingFrame.rickrollAngle * 57.2957795f);
    logMessage("%s mode=%d g=(%.2f,%.2f) accel=(%.2f,%.2f,%.2f) steps=%.1f/s fps=%.1f renderMax=%luus errors=%lu heap=%lu\n",
      imuOnline ? "IMU" : "WAIT", gravityMode, gravityX, gravityY,
      accelX, accelY, accelZ, physicsSteps * 1000.0f / elapsed,
      drawing.frames * 1000.0f / elapsed, (unsigned long)drawing.maxUs,
      (unsigned long)imuErrors, (unsigned long)ESP.getFreeHeap());
    logMessage("MEMORY free=%lu min=%lu largest=%lu psram=%lu\n",
      (unsigned long)ESP.getFreeHeap(), (unsigned long)ESP.getMinFreeHeap(),
      (unsigned long)ESP.getMaxAllocHeap(), (unsigned long)ESP.getFreePsram());
    logMessage("PERF dots=%d size=%.1f%% SPI=%luMHz fps=%.1f changed=%.1f drawAvg=%luus drawMax=%luus stepAvg=%luus stepMax=%luus px/frame=%lu win/frame=%lu shape=%s\n",
      outgoingFrame.dotCount, visualSizeVariation * 100, (unsigned long)(lcdSPIHz / 1000000),
      drawing.frames * 1000.0f / elapsed, drawing.changedFrames * 1000.0f / elapsed,
      (unsigned long)(drawing.frames ? drawing.totalUs / drawing.frames : 0),
      (unsigned long)drawing.maxUs,
      (unsigned long)(physicsSteps ? physicsTotalUs / physicsSteps : 0),
      (unsigned long)maxPhysicsUs,
      (unsigned long)(drawing.frames ? drawing.pixels / drawing.frames : 0),
      (unsigned long)(drawing.frames ? drawing.windows / drawing.frames : 0), sand::render::shapeName(particleShape));
    const RenderStageStats *stageGroups[] = {&drawing.stages, &drawing.morphStages};
    const char *stageLabels[] = {"STAGES", "MORPH-STAGES"};
    for (int group = 0; group < 2; ++group) {
      const RenderStageStats &stage = *stageGroups[group];
      if (!stage.samples) continue;
      logMessage("%s n=%lu avgUs raster=%lu bg=%lu plan=%lu compose=%lu spi=%lu maxUs raster=%lu bg=%lu spi=%lu\n",
        stageLabels[group], (unsigned long)stage.samples,
        (unsigned long)(stage.rasterUs / stage.samples),
        (unsigned long)(stage.backgroundUs / stage.samples),
        (unsigned long)(stage.planUs / stage.samples),
        (unsigned long)(stage.composeUs / stage.samples),
        (unsigned long)(stage.spiUs / stage.samples),
        (unsigned long)stage.rasterMaxUs, (unsigned long)stage.backgroundMaxUs,
        (unsigned long)stage.spiMaxUs);
    }
    logMessage("DISPLAY snapshot-to-draw avg=%luus max=%luus; input/physics core=%d stretchMax=%.3fx impactSnapshots=%lu peakImpactDots=%d oddDots=%d.\n",
      (unsigned long)(drawing.frames ? drawing.ageTotalUs / drawing.frames : 0),
      (unsigned long)drawing.maxAgeUs, xPortGetCoreID(), visualStretchMax,
      (unsigned long)impactSnapshots, peakImpactDots,
      visualOddShape.index(simulation.particleCount()) >= 0 && visualOddShape.shape != particleShape ? 1 : 0);
    impactSnapshots = 0;
    peakImpactDots = 0;
    logMessage("BACKGROUND fields=%.1fHz visibleTiles/frame=%lu seed=%lu.\n",
      drawing.backgroundFields * 1000.0f / elapsed,
      (unsigned long)(drawing.frames ? drawing.backgroundTiles / drawing.frames : 0),
      (unsigned long)backgroundSeed);
    if (drawing.overlayFrames) logMessage("OVERLAY frames=%lu drawAvg=%luus limit=4.\n",
      (unsigned long)drawing.overlayFrames, (unsigned long)(drawing.overlayTotalUs / drawing.overlayFrames));
    if (drawing.morphFrames) {
      logMessage("MORPH frames=%lu drawAvg=%luus drawMax=%luus started=%lu completed=%lu.\n",
        (unsigned long)drawing.morphFrames,
        (unsigned long)(drawing.morphTotalUs / drawing.morphFrames),
        (unsigned long)drawing.morphMaxUs, (unsigned long)morphStarts, (unsigned long)morphCompletions);
    }
    const motion::TiltRgb &led = tiltRgbLed.color();
    logMessage("LED rgb=(%u,%u,%u) writes=%.1fHz writeAvg=%luus writeMax=%luus\n",
      led.r, led.g, led.b, tiltRgbLed.writes * 1000.0f / elapsed,
      (unsigned long)(tiltRgbLed.writes ? tiltRgbLed.totalWriteUs / tiltRgbLed.writes : 0),
      (unsigned long)tiltRgbLed.maxWriteUs);
    tiltRgbLed.resetStats();
    logMessage("RATES physics=%.1fHz target=%luHz IMU=%.1fHz snapshotTarget=%luHz skipped=%lu\n",
      physicsSteps * 1000.0f / elapsed, (unsigned long)sand::config::kPhysicsHz,
      (uint32_t)(motionSensor.samples - lastImuSamples) * 1000.0f / elapsed,
      (unsigned long)sand::config::kDisplayHz, (unsigned long)skippedPhysicsSteps);
    logMessage("SHAKE on=%d gain=%.2f transient=(%.3f,%.3f,%.3f)g activity=%.3f pulses=%lu peak=%.2f shove=%.2f\n",
      shakeEnabled, shakeGain, shakeInput.latestLinear.x, shakeInput.latestLinear.y,
      shakeInput.latestLinear.z, shakeInput.activity, (unsigned long)shakePulses, peakShakeImpulse, peakShoveImpulse);
    float speedSquared = 0, maximumSpeedSquared = 0, centerX = 0, centerY = 0;
    for (int i = 0; i < simulation.particleCount(); ++i) {
      const sand::Particle &p = simulation.particle(i);
      const float squared = p.vx * p.vx + p.vy * p.vy;
      speedSquared += squared;
      if (squared > maximumSpeedSquared) maximumSpeedSquared = squared;
      centerX += p.x; centerY += p.y;
    }
    logMessage("FLUID rms=%.2fpx/s max=%.2fpx/s center=(%.2f,%.2f)\n",
      sqrtf(speedSquared / simulation.particleCount()), sqrtf(maximumSpeedSquared),
      centerX / simulation.particleCount(), centerY / simulation.particleCount());
    logMessage("SENSOR gyro=(%.2f,%.2f,%.2f)dps I2C=%luHz rejected=%lu ready=%d shakeTrusted=%d\n",
      motionSensor.motionGyro.x, motionSensor.motionGyro.y, motionSensor.motionGyro.z,
      (unsigned long)Wire.getClock(), (unsigned long)motionSensor.rejectedSamples, motionSensor.motionReady,
      motionHealth.trusted(micros()));
    logMessage("BUTTONS GPIO%d=%s edges=%lu presses=%lu GPIO%d=%s edges=%lu presses=%lu morph=%lu\n",
      BUTTON_EXPLOSION, digitalRead(BUTTON_EXPLOSION) == LOW ? "LOW" : "HIGH",
      (unsigned long)explosionButtonEdges, (unsigned long)explosionButtonPresses,
      BUTTON_POPULATION, digitalRead(BUTTON_POPULATION) == LOW ? "LOW" : "HIGH",
      (unsigned long)populationButtonEdges, (unsigned long)populationButtonPresses,
      (unsigned long)morphButtonPresses);
    lastStatsMs = now;
    physicsSteps = physicsTotalUs = maxPhysicsUs = 0;
    skippedPhysicsSteps = 0;
    arcadeUpdates = arcadeUpdateUs = arcadeUpdateMaxUs = 0;
    lastImuSamples = motionSensor.samples;
    peakShakeImpulse = peakShoveImpulse = 0; shakePulses = 0;
  }
  pumpLogs();
  delay(sand::config::kLoopDelayMs);
}
