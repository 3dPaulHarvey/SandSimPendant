param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\rickroll-native'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    $regeneratedHeader = Join-Path $artifactDirectory 'RickrollAsset.h'
    & python (Join-Path $projectDirectory 'tools\prepare-rickroll.py') `
        --input (Join-Path $projectDirectory 'Gravity_Sand\assets\rickroll\source.gif') `
        --output-dir (Join-Path $artifactDirectory 'regenerated') `
        --header $regeneratedHeader --preview-dir $artifactDirectory |
        Set-Content -LiteralPath (Join-Path $artifactDirectory 'conversion.log')
    if ($LASTEXITCODE -ne 0) { throw 'Rickroll conversion failed' }
    $renderedFile = Join-Path $artifactDirectory 'all-frames.rgb565'
    foreach ($name in @('rickroll_control_test', 'rickroll_video_test', 'rickroll_asset_test')) {
        $executable = Join-Path $artifactDirectory ($name + '.exe')
        & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror -I (Join-Path $PSScriptRoot 'mocks') `
            (Join-Path $PSScriptRoot ($name + '.cpp')) -o $executable
        if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $name" }
        if ($name -eq 'rickroll_asset_test') {
            & $executable $renderedFile | Tee-Object -FilePath (Join-Path $artifactDirectory ($name + '.log'))
        } else {
            & $executable | Tee-Object -FilePath (Join-Path $artifactDirectory ($name + '.log'))
        }
        if ($LASTEXITCODE -ne 0) { throw "Check failed: $name" }
    }
    & python (Join-Path $PSScriptRoot 'verify_rickroll_render.py') `
        (Join-Path $artifactDirectory 'expected-render-sha256.json') $renderedFile `
        (Join-Path $projectDirectory 'Gravity_Sand\RickrollAsset.h') $regeneratedHeader |
        Tee-Object -FilePath (Join-Path $artifactDirectory 'pixel-verification.log')
    if ($LASTEXITCODE -ne 0) { throw 'Rickroll frame comparison failed' }
} finally {
    $env:PATH = $previousPath
}
