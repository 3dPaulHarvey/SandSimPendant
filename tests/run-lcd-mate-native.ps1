param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\LCDMate\native'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    $source = Join-Path $PSScriptRoot 'lcd_mate_profile_test.cpp'
    $includes = @('-I', (Join-Path $PSScriptRoot 'icm_mocks'), '-I', (Join-Path $PSScriptRoot 'mocks'))
    foreach ($profile in @('prototype','revb','lcd_mate')) {
        $flags = @()
        if ($profile -ne 'prototype') { $flags += '-DSIMCIRCLE_REV_B=1' }
        if ($profile -eq 'lcd_mate') { $flags += '-DSIMCIRCLE_LCD_MATE=1' }
        $executable = Join-Path $artifactDirectory ($profile + '.exe')
        & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror @flags @includes $source -o $executable
        if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $profile" }
        & $executable | Tee-Object -FilePath (Join-Path $artifactDirectory ($profile + '.log'))
        if ($LASTEXITCODE -ne 0) { throw "Checks failed: $profile" }
    }
    # Invalid profile must fail at the intended guard, not through a linker error.
    $guardLog = Join-Path $artifactDirectory 'profile_guard.log'
    $savedErrorPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $Compiler -std=c++11 -DSIMCIRCLE_LCD_MATE=1 -x c++ -fsyntax-only (Join-Path $projectDirectory 'shared\BoardConfig.h') 2>&1 | Out-File -FilePath $guardLog
    $guardExit = $LASTEXITCODE
    $ErrorActionPreference = $savedErrorPreference
    if ($guardExit -eq 0 -or -not (Select-String -LiteralPath $guardLog -SimpleMatch 'SIMCIRCLE_LCD_MATE requires SIMCIRCLE_REV_B=1' -Quiet)) {
        throw 'Missing or incorrect profile guard failure.'
    }
    Write-Host 'PASS LCD_MATE without RevB is rejected by the explicit profile guard.'
} finally {
    $env:PATH = $previousPath
}
