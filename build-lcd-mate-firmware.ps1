param(
    [ValidateSet('MPU_Visualizer', 'Gravity_Sand')]
    [string]$Sketch = 'Gravity_Sand'
)

# Compile only. LCD Mate retains RevB electronics and mounts U2 on B.Cu at0deg.
# The opt-in profile adjusts screen projection/calibration, never raw chip axes.
$ErrorActionPreference = 'Stop'
$cliCommand = Get-Command arduino-cli -ErrorAction SilentlyContinue
if ($cliCommand) {
    $arduinoCli = $cliCommand.Source
} else {
    $arduinoCli = Join-Path $env:LOCALAPPDATA 'Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
    if (-not (Test-Path -LiteralPath $arduinoCli)) { throw 'arduino-cli was not found.' }
}
$sketchDirectory = Join-Path $PSScriptRoot $Sketch
$buildDirectory = Join-Path $env:LOCALAPPDATA "SimCircle\build\LCDMate\$Sketch"
$logDirectory = Join-Path $PSScriptRoot "build\LCDMate\$Sketch"
[void](New-Item -ItemType Directory -Force -Path $logDirectory)
$board = 'esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,UploadMode=default,FlashSize=4M,PartitionScheme=default,PSRAM=enabled,FlashMode=dio,CPUFreq=240,LoopCore=1,UploadSpeed=115200'
& $arduinoCli compile --fqbn $board --build-path $buildDirectory `
    --build-property 'compiler.cpp.extra_flags=-DSIMCIRCLE_REV_B=1 -DSIMCIRCLE_LCD_MATE=1' $sketchDirectory |
    Tee-Object -FilePath (Join-Path $logDirectory 'compile.log')
if ($LASTEXITCODE -ne 0) { throw "LCD Mate compilation failed (exit $LASTEXITCODE)." }
Write-Host "LCD Mate $Sketch compiled. Binaries: $buildDirectory. No device was flashed."
