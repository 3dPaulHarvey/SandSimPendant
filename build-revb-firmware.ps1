param(
    [ValidateSet('MPU_Visualizer', 'Gravity_Sand')]
    [string]$Sketch = 'Gravity_Sand'
)

# Compile only: Rev B uses the bare ESP32-S3FH4R2 with in-package 4MB flash and
# 2MB QSPI PSRAM, native USB, and an ICM-42670-P. Never upload to the wired MPU board.
$ErrorActionPreference = 'Stop'
$cliCommand = Get-Command arduino-cli -ErrorAction SilentlyContinue
if ($cliCommand) {
    $arduinoCli = $cliCommand.Source
} else {
    $arduinoCli = Join-Path $env:LOCALAPPDATA 'Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
    if (-not (Test-Path -LiteralPath $arduinoCli)) { throw 'arduino-cli was not found.' }
}
$sketchDirectory = Join-Path $PSScriptRoot $Sketch
$buildDirectory = Join-Path $env:LOCALAPPDATA "SimCircle\build\RevB\$Sketch"
$logDirectory = Join-Path $PSScriptRoot "build\RevB\$Sketch"
[void](New-Item -ItemType Directory -Force -Path $logDirectory)
$board = 'esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,UploadMode=default,FlashSize=4M,PartitionScheme=default,PSRAM=enabled,FlashMode=dio,CPUFreq=240,LoopCore=1,UploadSpeed=115200'
& $arduinoCli compile --fqbn $board --build-path $buildDirectory `
    --build-property 'compiler.cpp.extra_flags=-DSIMCIRCLE_REV_B=1' $sketchDirectory |
    Tee-Object -FilePath (Join-Path $logDirectory 'compile.log')
if ($LASTEXITCODE -ne 0) { throw "Rev B compilation failed (exit $LASTEXITCODE)." }
Write-Host "Rev B $Sketch compiled. Binaries: $buildDirectory. No device was flashed."
