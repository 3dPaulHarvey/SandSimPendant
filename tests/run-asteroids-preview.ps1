param([switch]$Browser)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\asteroids-preview'
[void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$runtime = if ($nodeCommand) { $nodeCommand.Source } else {
    Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code\Code.exe'
}
if (-not (Test-Path -LiteralPath $runtime)) { throw 'A Node.js runtime is required.' }
$previousElectronMode = $env:ELECTRON_RUN_AS_NODE
try {
    if (-not $nodeCommand) { $env:ELECTRON_RUN_AS_NODE = '1' }
    $sources = @(@{ File = 'asteroids_engine_test.js'; Label = 'engine-tests' })
    if ($Browser) { $sources += @{ File = 'asteroids_browser_test.js'; Label = 'browser-tests' } }
    foreach ($source in $sources) {
        $stdout = Join-Path $artifactDirectory ($source.Label + '.log')
        $stderr = Join-Path $artifactDirectory ($source.Label + '.err')
        $scriptPath = Join-Path $PSScriptRoot $source.File
        $child = Start-Process -FilePath $runtime -ArgumentList ('"' + $scriptPath + '"') `
            -WorkingDirectory $projectDirectory -Wait -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        Get-Content -LiteralPath $stdout
        if ((Get-Item -LiteralPath $stderr).Length) { Get-Content -LiteralPath $stderr }
        if ($child.ExitCode -ne 0) { throw "Asteroids $($source.Label) failed: $($child.ExitCode)" }
    }
} finally {
    if ($null -eq $previousElectronMode) { Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue }
    else { $env:ELECTRON_RUN_AS_NODE = $previousElectronMode }
}
