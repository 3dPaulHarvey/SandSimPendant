param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\revb-power'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    $executable = Join-Path $artifactDirectory 'revb_power_test.exe'
    & $compilerCommand.Source -std=c++11 -O2 -Wall -Wextra -Werror `
        -I (Join-Path $PSScriptRoot 'mocks') `
        (Join-Path $PSScriptRoot 'revb_power_test.cpp') -o $executable
    if ($LASTEXITCODE -ne 0) { throw 'Rev B power test compilation failed.' }
    & $executable | Tee-Object -FilePath (Join-Path $artifactDirectory 'native-test.log')
    if ($LASTEXITCODE -ne 0) { throw 'Rev B power adapter tests failed.' }
} finally {
    $env:PATH = $previousPath
}
