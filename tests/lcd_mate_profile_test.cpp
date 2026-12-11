#include "../shared/BoardConfig.h"
#include "../shared/BoardMotion.h"
#include "../shared/ShakeInput.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <type_traits>

TwoWire Wire;
static uint64_t fakeTimeUs = 1000000;
uint32_t micros() { return static_cast<uint32_t>(fakeTimeUs); }
uint32_t millis() { return static_cast<uint32_t>(fakeTimeUs / 1000); }
void delay(uint32_t ms) { fakeTimeUs += ms * uint64_t(1000); }

#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
static bool near(float a, float b) { return fabsf(a-b) < .0001f; }
static void rearMotion() {
  using motion::Vec3;
  // Front F0 physical tests: +X/-X and +Y/-Y tilt, plus upright/inverted flat.
  // Rear B0 changes the chip readings by the proper rotation (x,-y,-z).
  const Vec3 poses[] = {Vec3(.6f,0,.8f),Vec3(-.6f,0,.8f),
                        Vec3(0,.6f,.8f),Vec3(0,-.6f,.8f),
                        Vec3(0,0,1),Vec3(0,0,-1)};
  for (const auto &old : poses) {
    const Vec3 rear(old.x,-old.y,-old.z);
    const auto expected=motion::mapGravity(old,true,true,true);
    const auto actual=motion::mapGravity(rear,hardware::kImuSwapAxes,
                                       hardware::kImuFlipX,hardware::kImuFlipY);
    assert(near(expected.x,actual.x) && near(expected.y,actual.y));
  }
  motion::StationaryCalibrator collector;
  for(int i=0;i<400;++i) collector.add(Vec3(.01f,-.02f,-.99f),Vec3(.2f,-.1f,.05f));
  const auto result=collector.finishFlat(hardware::kImuCalibrationFaceDown);
  assert(result.ok());
  const auto corrected=motion::correctAcceleration(Vec3(.01f,-.02f,-.99f),result.calibration);
  assert(near(corrected.x,0) && near(corrected.y,0) && near(corrected.z,-1));
  assert(collector.finish().error==motion::CalibrationError::NotFlat);

  // Retain chip-coordinate gyro/accel: rigid mounting must not create shake.
  motion::ShakeInput front,back;
  for(int i=0;i<500;++i) {
    const float t=i*.005f;
    const Vec3 a(.2f*sinf(t*3),.3f*cosf(t*4),1+.1f*sinf(t*6));
    const Vec3 w(10*cosf(t),20*sinf(t*2),15*cosf(t*3));
    front.update(a,w,.005f);
    back.update(Vec3(a.x,-a.y,-a.z),Vec3(w.x,-w.y,-w.z),.005f);
    assert(near(front.latestLinear.x,back.latestLinear.x));
    assert(near(front.latestLinear.y,-back.latestLinear.y));
    assert(near(front.latestLinear.z,-back.latestLinear.z));
    assert(near(front.activity,back.activity));
  }
}
static void calibrationIsolationAndRawAxes() {
  Preferences::clearAll();
  Preferences old;
  assert(old.begin("motion-icm",false));
  const uint8_t sentinel[]={12,34,56,78};
  assert(old.putBytes("cal",sentinel,sizeof sentinel)==sizeof sentinel);
  TwoWire bus;
  motion::BoardMotion imu(bus,hardware::kImuCompatibilityId);
  assert(imu.begin() && !imu.calibration.valid);
  bus.publish(8192,-4096,-2048,655,-1310,-1965);
  fakeTimeUs+=5000;
  assert(imu.update());
  assert(near(imu.rawAccel.x,1) && near(imu.rawAccel.y,-.5f) && near(imu.rawAccel.z,-.25f));
  assert(near(imu.rawGyro.x,10) && near(imu.rawGyro.y,-20) && near(imu.rawGyro.z,-30));
  const motion::Calibration calibration(motion::Vec3(.01f,-.02f,.03f),motion::Vec3(.1f,-.2f,.3f),true);
  assert(imu.saveCalibration(calibration));
  uint8_t unchanged[sizeof sentinel]={};
  assert(old.getBytes("cal",unchanged,sizeof unchanged)==sizeof unchanged);
  assert(memcmp(unchanged,sentinel,sizeof sentinel)==0);
  motion::BoardMotion reload(bus);
  assert(reload.loadCalibration() && reload.calibration.valid);
  assert(near(reload.calibration.accelBias.y,-.02f));
  assert(near(reload.calibration.gyroBias.z,.3f));
}
#endif

int main() {
  assert(hardware::kButtonPrimary==10 && hardware::kButtonSecondary==11);
  assert(hardware::kPowerButton==5 && hardware::kPowerHold==6);
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
  assert(hardware::kI2cSda==33 && hardware::kI2cScl==34);
  assert(hardware::routedImuPin(33) && hardware::routedImuPin(34));
  assert(!hardware::routedImuPin(35));
  assert(hardware::kLcdCS==8 && hardware::kLcdDC==7 && hardware::kLcdReset==9);
  assert(hardware::kLcdClock==2 && hardware::kLcdMosi==4);
  assert(hardware::kChargerEn1==36 && hardware::kChargerEn2==37);
  assert(hardware::chargerControlPin(36) && hardware::chargerControlPin(37));
  assert(!hardware::chargerControlPin(14) && !hardware::chargerControlPin(15));
#else
  assert(hardware::kI2cSda==12 && hardware::kI2cScl==13);
  assert(!hardware::routedImuPin(33) && !hardware::routedImuPin(34));
  assert(hardware::kLcdCS==1 && hardware::kLcdDC==2 && hardware::kLcdReset==8);
  assert(hardware::kLcdClock==7 && hardware::kLcdMosi==9);
#endif
  assert(hardware::validPins() && hardware::uniquePins());
#if defined(SIMCIRCLE_REV_B) && SIMCIRCLE_REV_B
  static_assert(std::is_same<motion::BoardMotion,motion::ICM42670Motion>::value,"bare boards require ICM");
  assert(!hardware::kRgbLedPresent && hardware::kImuCompatibilityId==0);
#if !defined(SIMCIRCLE_LCD_MATE) || !SIMCIRCLE_LCD_MATE
  assert(hardware::kChargerEn1==14 && hardware::kChargerEn2==15);
  assert(hardware::chargerControlPin(14) && hardware::chargerControlPin(15));
  assert(!hardware::chargerControlPin(36) && !hardware::chargerControlPin(37));
#endif
  assert(hardware::kChargerInputLimitMa==100);
#else
  static_assert(std::is_same<motion::BoardMotion,motion::MPU6050Motion>::value,"default requires MPU");
  assert(hardware::kRgbLedPresent && hardware::kImuCompatibilityId==0x75);
#endif
#if defined(SIMCIRCLE_LCD_MATE) && SIMCIRCLE_LCD_MATE
  assert(hardware::kImuSwapAxes && !hardware::kImuFlipX && hardware::kImuFlipY);
  assert(hardware::kImuCalibrationFaceDown);
  assert(strcmp(hardware::kMountPreferencesNamespace,"gravity-mate")==0);
  assert(strcmp(motion::ICM42670Backend::calibrationNamespace(),"motion-mate")==0);
  rearMotion(); calibrationIsolationAndRawAxes();
  puts("PASS LCD_MATE: routed LCD/I2C/charger pins, unchanged power/button pins, four-direction tilt, raw axes, calibration and isolated NVS.");
#else
  assert(hardware::kImuSwapAxes && hardware::kImuFlipX && hardware::kImuFlipY);
  assert(!hardware::kImuCalibrationFaceDown);
  assert(strcmp(hardware::kMountPreferencesNamespace,"gravity-sand")==0);
  motion::StationaryCalibrator collector;
  for(int i=0;i<400;++i) collector.add(motion::Vec3(0,0,1),motion::Vec3());
  assert(collector.finishFlat(hardware::kImuCalibrationFaceDown).ok());
#if defined(SIMCIRCLE_REV_B) && SIMCIRCLE_REV_B
  assert(strcmp(motion::ICM42670Backend::calibrationNamespace(),"motion-icm")==0);
  puts("PASS RevB: original driver, mapping, chip-up pose, namespaces and pins unchanged.");
#else
  puts("PASS wired prototype: original driver, mapping, chip-up pose, namespace and pins unchanged.");
#endif
#endif
}
