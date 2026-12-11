param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\Soft_Latch_Test'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    $executable = Join-Path $artifactDirectory 'soft_latch_test.exe'
    & $compilerCommand.Source -std=c++11 -O2 -Wall -Wextra -Werror `
        (Join-Path $PSScriptRoot 'soft_latch_test.cpp') -o $executable
    if ($LASTEXITCODE -ne 0) { throw 'Latch test compilation failed.' }
    & $executable | Tee-Object -FilePath (Join-Path $artifactDirectory 'native-test.log')
    if ($LASTEXITCODE -ne 0) { throw 'Latch behavior tests failed.' }
} finally {
    $env:PATH = $previousPath
}
