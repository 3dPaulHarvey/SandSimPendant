#ifndef SIMCIRCLE_BOARD_MOTION_H
#define SIMCIRCLE_BOARD_MOTION_H

// Existing wired prototypes remain the default. The soldered-down Rev B PCB
// must be compiled with -DSIMCIRCLE_REV_B=1; it uses ICM-42670-P hardware.
#if defined(SIMCIRCLE_REV_B) && SIMCIRCLE_REV_B
#include "ICM42670Motion.h"
namespace motion {
using BoardMotion = ICM42670Motion;
static constexpr const char *kBoardImuName = "ICM-42670-P";
static constexpr const char *kBoardImuSupply = "regulated_3V3";
static constexpr uint8_t kBoardImuExpectedId = 0x67;
static constexpr uint8_t kBoardImuAccelRegister = 0x0B;
static constexpr uint8_t kBoardImuPowerRegister = 0x1F;
static constexpr unsigned kBoardImuFastFilterHz = 53;
}
#else
#include "MPU6050Motion.h"
namespace motion {
using BoardMotion = MPU6050Motion;
static constexpr const char *kBoardImuName = "MPU6050";
static constexpr const char *kBoardImuSupply = "Q1_DRAIN/switched_B+";
static constexpr uint8_t kBoardImuExpectedId = 0x68;
static constexpr uint8_t kBoardImuAccelRegister = 0x3B;
static constexpr uint8_t kBoardImuPowerRegister = 0x6B;
static constexpr unsigned kBoardImuFastFilterHz = 94;
}
#endif

#endif
