param([string]$Compiler = 'C:\msys64\ucrt64\bin\g++.exe')

$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$artifactDirectory = Join-Path $projectDirectory 'build\imu-native'
$compilerCommand = Get-Command $Compiler -ErrorAction Stop
$previousPath = $env:PATH
try {
    $env:PATH = (Split-Path -Parent $compilerCommand.Source) + ';' + $previousPath
    [void](New-Item -ItemType Directory -Force -Path $artifactDirectory)
    foreach ($suite in @('mpu6050_driver_test', 'icm42670_driver_test')) {
        $source = Join-Path $PSScriptRoot ($suite + '.cpp')
        $executable = Join-Path $artifactDirectory ($suite + '.exe')
        $includeArguments = @()
        if ($suite -eq 'icm42670_driver_test') {
            $includeArguments += @('-I', (Join-Path $PSScriptRoot 'icm_mocks'))
        }
        $includeArguments += @('-I', (Join-Path $PSScriptRoot 'mocks'))
        & $Compiler -std=c++11 -O2 -Wall -Wextra -Werror @includeArguments $source -o $executable
        if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $suite" }
        & $executable | Tee-Object -FilePath (Join-Path $artifactDirectory ($suite + '.log'))
        if ($LASTEXITCODE -ne 0) { throw "Check failed: $suite, exit $LASTEXITCODE" }
    }
} finally {
    $env:PATH = $previousPath
}
