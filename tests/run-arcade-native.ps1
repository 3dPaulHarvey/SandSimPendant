param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\arcade-native'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    $sources = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*_test.cpp' |
        Where-Object { $_.Name -match '^(asteroids_|bullethell_|arcade_|tetris_)' } | Sort-Object Name)
    if ($sources.Count -ne 9) { throw "Expected nine native arcade suites, found $($sources.Count)." }
    foreach ($source in $sources) {
        $executable = Join-Path $artifactDirectory ($source.BaseName + '.exe')
        $log = Join-Path $artifactDirectory ($source.BaseName + '.log')
        Write-Host "Building $($source.Name)"
        & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror -I (Join-Path $PSScriptRoot 'mocks') $source.FullName -o $executable
        if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $($source.Name)" }
        & $executable | Tee-Object -FilePath $log
        if ($LASTEXITCODE -ne 0) { throw "Check failed: $($source.Name), exit $LASTEXITCODE" }
    }
    Write-Host "All $($sources.Count) native arcade suites passed."
} finally {
    $env:PATH = $previousPath
}
