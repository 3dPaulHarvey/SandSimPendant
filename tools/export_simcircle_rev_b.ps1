param(
    [string]$KiCadBin = 'C:\Program Files\KiCad\10.0\bin',
    [string]$SystemPython = 'C:\Program Files\Python313\python.exe',
    [switch]$Render
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$boardDir = Join-Path $repo 'hardware\pcb\simcircle_rev_b'
$boardFile = Join-Path $boardDir 'simcircle_rev_b.kicad_pcb'
$gerberDir = Join-Path $boardDir 'gerbers'
$cli = Join-Path $KiCadBin 'kicad-cli.exe'
$python = Join-Path $KiCadBin 'python.exe'
$beforeHash = (Get-FileHash -LiteralPath $boardFile -Algorithm SHA256).Hash
New-Item -ItemType Directory -Force -Path $gerberDir | Out-Null

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

# Audit the already-routed, already-filled saved PCB. Do not save or alter it.
Invoke-Checked $cli @('pcb','drc','--format','json','--all-track-errors','--severity-all',
    '--schematic-parity','--exit-code-violations','-o',(Join-Path $boardDir 'drc.json'),$boardFile)
Invoke-Checked $python @((Join-Path $boardDir 'verify_connectivity.py'))
Invoke-Checked $cli @('pcb','export','gerbers','--layers',
    'F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts',
    '--subtract-soldermask','-o',$gerberDir,$boardFile)
Invoke-Checked $cli @('pcb','export','drill','--format','excellon','--drill-origin','absolute',
    '--excellon-units','mm','--excellon-zeros-format','decimal','--excellon-oval-format','alternate',
    '--excellon-separate-th','--generate-map','--generate-report','--map-format','svg',
    '-o',$gerberDir,$boardFile)
Invoke-Checked $python @((Join-Path $PSScriptRoot 'export_simcircle_rev_b_ipc.py'),
    '--board',$boardFile,'--output',(Join-Path $gerberDir 'simcircle_rev_b.d356'),
    '--report',(Join-Path $boardDir 'ipc_export_audit.json'),'--kicad-cli',$cli)
Invoke-Checked $python @((Join-Path $boardDir 'verify_fabrication.py'))
Invoke-Checked $python @((Join-Path $boardDir 'reference\validate_fabrication_parser.py'))
# Assembly rendering needs system Python/PyMuPDF; its isolated worker uses pcbnew.
# Run against the same final board only after native DRC and fabrication checks pass.
Invoke-Checked $SystemPython @((Join-Path $PSScriptRoot 'export_simcircle_rev_b_assembly.py'),
    '--board-dir',$boardDir)
Invoke-Checked $cli @('pcb','export','svg','--layers','F.Cu,B.Cu,F.Silkscreen,Edge.Cuts',
    '--mode-single','--fit-page-to-board','--exclude-drawing-sheet',
    '-o',(Join-Path $boardDir 'routing.svg'),$boardFile)
if ($Render) {
    Invoke-Checked $cli @('pcb','render','--side','top','--quality','high','--width','1800',
        '--height','1400','--output',(Join-Path $boardDir 'preview_top.png'),$boardFile)
    Invoke-Checked $cli @('pcb','render','--side','bottom','--quality','high','--width','1800',
        '--height','1400','--output',(Join-Path $boardDir 'preview_bottom.png'),$boardFile)
}
if ((Get-FileHash -LiteralPath $boardFile -Algorithm SHA256).Hash -ne $beforeHash) {
    throw 'Board changed during export; rerun after board edits finish.'
}
$manifest = @{
    board_sha256 = $beforeHash.ToLowerInvariant()
    drc_sha256 = (Get-FileHash -LiteralPath (Join-Path $boardDir 'drc.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    completed_utc = [DateTime]::UtcNow.ToString('o')
    board_unchanged_during_export = $true
}
$manifest | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $boardDir 'export_manifest.json') -Encoding ascii
Invoke-Checked $python @((Join-Path $PSScriptRoot 'package_simcircle_rev_b.py'))
Write-Output 'Verified Rev B PCB and fabrication archives created.'
