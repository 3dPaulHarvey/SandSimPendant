param([string]$Port = '', [switch]$BuildOnly)

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
& (Join-Path $projectDirectory 'upload-firmware.ps1') -Sketch Soft_Latch_Test -Port $Port -BuildOnly:$BuildOnly
