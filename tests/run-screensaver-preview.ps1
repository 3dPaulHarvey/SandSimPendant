param([switch]$Benchmark, [string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
$artifactDir = Join-Path $projectDir 'build\screensaver-preview'
[void](New-Item -ItemType Directory -Force -Path $artifactDir)
$oracleFixture = Join-Path $artifactDir 'uniform-oracle.json'
if (Test-Path -LiteralPath $Compiler) {
    $oldCompilerPath = $env:PATH
    try {
        $env:PATH = (Split-Path -Parent $Compiler) + ';' + $oldCompilerPath
        $oracleExe = Join-Path $artifactDir 'uniform-oracle.exe'
        & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror (Join-Path $projectDir 'tests/mixed_fluid_uniform_oracle.cpp') -o $oracleExe
        if ($LASTEXITCODE -ne 0) { throw 'Native uniform oracle compilation failed.' }
        $oracleOutput = & $oracleExe
        if ($LASTEXITCODE -ne 0) { throw 'Native uniform oracle failed.' }
        [System.IO.File]::WriteAllText($oracleFixture, ($oracleOutput -join "`n"), (New-Object System.Text.UTF8Encoding($false)))
    } finally { $env:PATH = $oldCompilerPath }
} elseif (-not (Test-Path -LiteralPath $oracleFixture)) {
    Write-Warning 'Native compiler unavailable: uniform firmware oracle will be skipped. Pass -Compiler to enable it.'
}
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$runtime = if ($nodeCommand) { $nodeCommand.Source } else {
    Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code\Code.exe'
}
if (-not (Test-Path -LiteralPath $runtime)) { throw 'A Node.js runtime is required.' }
$oldElectronMode = $env:ELECTRON_RUN_AS_NODE
try {
    if (-not $nodeCommand) { $env:ELECTRON_RUN_AS_NODE = '1' }
    $sources = @(@{ Path='tests/screensaver_preview_test.js'; Label='preview-tests' },
                 @{ Path='tests/mixed_fluid_test.js'; Label='mixed-fluid-tests' })
    if ($Benchmark) { $sources += @{ Path='tests/screensaver_preview_benchmark.js'; Label='preview-benchmark' } }
    foreach ($source in $sources) {
        $stdout = Join-Path $artifactDir ($source.Label + '.log')
        $stderr = Join-Path $artifactDir ($source.Label + '.err')
        $scriptPath = Join-Path $projectDir $source.Path
        # Wait explicitly: Code.exe is a Windows GUI-subsystem executable,
        # even when Electron runs it as Node. Plain '& Code.exe' can return early.
        $child = Start-Process -FilePath $runtime -ArgumentList ('"' + $scriptPath + '"') `
            -WorkingDirectory $projectDir -Wait -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        Get-Content -LiteralPath $stdout
        if ((Get-Item -LiteralPath $stderr).Length) { Get-Content -LiteralPath $stderr }
        if ($child.ExitCode -ne 0) { throw "$($source.Label) failed: $($child.ExitCode)" }
    }
} finally {
    if ($null -eq $oldElectronMode) { Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue }
    else { $env:ELECTRON_RUN_AS_NODE = $oldElectronMode }
}
