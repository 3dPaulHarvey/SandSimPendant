param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')

$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$outputDirectory = Join-Path $repositoryRoot 'build/screensaver-preview'
New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
$probeExecutable = Join-Path $outputDirectory 'size_probe.exe'
$savedPath=$env:PATH
try {
  $env:PATH=(Split-Path -Parent $Compiler)+';'+$savedPath
  & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror (Join-Path $PSScriptRoot 'size_probe.cpp') -o $probeExecutable
  if($LASTEXITCODE -ne 0){throw 'Compile failed'}
  & $probeExecutable | Tee-Object -FilePath (Join-Path $outputDirectory 'size-probe.log')
  if($LASTEXITCODE -ne 0){throw 'Probe failed'}
} finally { $env:PATH=$savedPath }
