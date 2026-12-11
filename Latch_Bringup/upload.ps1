param([string]$Port = '', [switch]$BuildOnly)

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
& (Join-Path $projectDirectory 'upload-firmware.ps1') -Sketch Latch_Bringup -Port $Port -BuildOnly:$BuildOnly
