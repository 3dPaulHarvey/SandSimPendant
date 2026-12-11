param(
    [ValidateSet('MPU_Visualizer', 'Gravity_Sand', 'ESP32S3_Diagnostics', 'Battery_Blink', 'Soft_Latch_Test', 'Latch_Bringup')]
    [string]$Sketch = 'MPU_Visualizer',
    [string]$Port = '',
    [switch]$BuildOnly
)

# Pure selection helper: device enumeration is kept outside it for validation.
function Resolve-EspressifPort {
    param([object[]]$Devices, [string[]]$ConnectedPorts)

    $candidates = @(
        foreach ($device in $Devices) {
            if ($device.InstanceId -notmatch '^USB\\VID_303A&') { continue }
            if ($device.FriendlyName -notmatch '\((COM[0-9]+)\)\s*$') { continue }
            $candidate = $Matches[1].ToUpperInvariant()
            if ($ConnectedPorts -contains $candidate) { $candidate }
        }
    ) | Sort-Object -Unique
    $candidates = @($candidates)
    if ($candidates.Count -eq 0) {
        throw 'No connected Espressif USB serial port (VID 303A) was found. Connect the board or pass -Port COMx.'
    }
    if ($candidates.Count -ne 1) {
        throw "Multiple connected Espressif USB serial ports found: $($candidates -join ', '). Pass -Port COMx to select one."
    }
    return $candidates[0]
}

$ErrorActionPreference = 'Stop'
$cliCommand = Get-Command arduino-cli -ErrorAction SilentlyContinue
if ($cliCommand) {
    $arduinoCli = $cliCommand.Source
} else {
    $arduinoCli = Join-Path $env:LOCALAPPDATA 'Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
    if (-not (Test-Path -LiteralPath $arduinoCli)) {
        throw 'arduino-cli was not found. Install Arduino IDE or put arduino-cli on PATH.'
    }
}

$sketchDirectory = Join-Path $PSScriptRoot $Sketch
# Keep build intermediates out of Dropbox; retain logs in the ignored build folder.
$buildDirectory = Join-Path $env:LOCALAPPDATA "SimCircle\build\$Sketch"
$logDirectory = Join-Path $PSScriptRoot "build\$Sketch"
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$board = 'esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,UploadMode=default,FlashSize=4M,PartitionScheme=default,PSRAM=disabled,FlashMode=dio,CPUFreq=240,LoopCore=1,UploadSpeed=115200'

& $arduinoCli compile --fqbn $board --build-path $buildDirectory $sketchDirectory |
    Tee-Object -FilePath (Join-Path $logDirectory 'compile.log')
if ($LASTEXITCODE -ne 0) { throw "Compilation failed (exit $LASTEXITCODE); upload skipped." }
if ($BuildOnly) { return }

# A replacement board can receive a different COM number. Only choose a board
# automatically when exactly one present Espressif USB serial port is available.
# An explicit -Port is never redirected, including when it is disconnected.
if ([string]::IsNullOrWhiteSpace($Port)) {
    $devices = @(Get-PnpDevice -Class Ports -PresentOnly -ErrorAction Stop)
    $Port = Resolve-EspressifPort -Devices $devices -ConnectedPorts ([System.IO.Ports.SerialPort]::GetPortNames())
    Write-Host "Auto-detected Espressif serial port $Port."
}
if (-not ([System.IO.Ports.SerialPort]::GetPortNames() -contains $Port)) {
    throw "$Port is not connected. Reconnect the Super Mini and run this command again."
}

# Use the uploader installed with this board core, not an unrelated Python package.
$detailsJson = & $arduinoCli board details --fqbn $board --format json
if ($LASTEXITCODE -ne 0) { throw 'Could not read ESP32 board settings.' }
$details = $detailsJson | ConvertFrom-Json
$toolProperty = $details.build_properties | Where-Object { $_ -like 'tools.esptool_py.path=*' } | Select-Object -First 1
if (-not $toolProperty) { throw 'Could not locate the ESP32 uploader.' }
$esptool = Join-Path ($toolProperty.Substring($toolProperty.IndexOf('=') + 1)) 'esptool.exe'
if (-not (Test-Path -LiteralPath $esptool)) { throw "Uploader not found: $esptool" }

$bootloader = Join-Path $buildDirectory "$Sketch.ino.bootloader.bin"
$partitions = Join-Path $buildDirectory "$Sketch.ino.partitions.bin"
$bootApp = Join-Path $buildDirectory 'boot_app0.bin'
$application = Join-Path $buildDirectory "$Sketch.ino.bin"
foreach ($binary in @($bootloader, $partitions, $bootApp, $application)) {
    if (-not (Test-Path -LiteralPath $binary)) { throw "Missing compiled binary: $binary" }
}

# The core's v5 tool supplies the supported S3 watchdog reset. Check this before
# writing, so an older installation cannot leave us without the reset operation.
$versionText = (& $esptool version | Out-String)
if ($LASTEXITCODE -ne 0 -or $versionText -notmatch '(?m)^\s*(\d+\.\d+\.\d+)\s*$') {
    throw 'Could not determine the installed ESP32 uploader version; no flash was written.'
}
$resetToolVersion = [version]$Matches[1]
if ($resetToolVersion.Major -lt 5) {
    throw "This ESP32-S3 reset sequence requires the board core's esptool v5 or later; no flash was written."
}

# On this board, the v5.3.1 compressed transfer left the old application intact.
# Installed v4.5.1 with uncompressed transfer passed both hashes and an independent
# readback. Prefer that compatibility path; keep v5 uncompressed as the fallback.
$toolVersionsDirectory = Split-Path -Parent (Split-Path -Parent $esptool)
$compatibilityTool = Join-Path $toolVersionsDirectory '4.5.1\esptool.exe'
$writeTool = $esptool
$flashArguments = @('--chip', 'esp32s3', '--port', $Port, '--baud', '115200')
if (Test-Path -LiteralPath $compatibilityTool) {
    $writeTool = $compatibilityTool
    $flashArguments += @('--after', 'no_reset', 'write_flash', '--no-compress',
        '--flash_mode', 'dio', '--flash_freq', '80m', '--flash_size', '4MB')
    Write-Host 'Writing with installed esptool v4.5.1, uncompressed transfer.'
} else {
    $flashArguments += @('--after', 'no-reset', 'write-flash', '--no-compress',
        '--flash-mode', 'dio', '--flash-freq', '80m', '--flash-size', '4MB')
    Write-Host "Writing with installed esptool $resetToolVersion, uncompressed transfer."
}
# These offsets match the ESP32-S3 default 4MB partition configuration.
$flashArguments += @('0x0', $bootloader, '0x8000', $partitions,
    '0xe000', $bootApp, '0x10000', $application)
& $writeTool @flashArguments |
    Tee-Object -FilePath (Join-Path $logDirectory 'upload.log')
if ($LASTEXITCODE -ne 0) {
    throw "Flash write/verification failed (exit $LASTEXITCODE); startup reset was not attempted. See build/$Sketch/upload.log."
}
Write-Host 'Flash write verified. Clearing forced download mode and requesting a system reset.'

# ESP32-S3 rtc_cntl_reg.h defines OPTION1 at RTCCNTL_BASE (0x60008000) +
# 0x12C, with FORCE_DOWNLOAD_BOOT at bit 0. This masked clear is the same one
# used by esptool v5.3.1 ESP32S3ROM.hard_reset(); watchdog_reset() alone omits it.
# Keep the clear and watchdog reset in one ROM-only connection, so reconnecting
# cannot force download mode again between the two. No flash or eFuses change.
# Source: https://github.com/espressif/esptool/blob/v5.3.1/esptool/targets/esp32s3.py
& $esptool --chip esp32s3 --port $Port --baud 115200 --no-stub `
    --after watchdog-reset write-mem 0x6000812C 0 0x1 |
    Tee-Object -FilePath (Join-Path $logDirectory 'reset.log')
if ($LASTEXITCODE -ne 0) {
    throw "Flash write verified, but startup reset failed (exit $LASTEXITCODE). See build/$Sketch/reset.log; firmware startup is not confirmed."
}
Write-Host "$Sketch flash verified on $Port; reset command completed. Confirm startup using serial telemetry at 115200 baud."
