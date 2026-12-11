param(
    [string]$KiCadBin = 'C:\Program Files\KiCad\10.0\bin'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$boardDir = Join-Path $repo 'hardware\pcb\simcircle_rev_a'
$boardFile = Join-Path $boardDir 'simcircle_rev_a.kicad_pcb'
$gerberDir = Join-Path $boardDir 'gerbers'
$cli = Join-Path $KiCadBin 'kicad-cli.exe'
$python = Join-Path $KiCadBin 'python.exe'
New-Item -ItemType Directory -Force -Path $gerberDir | Out-Null
$referenceDir = Join-Path $boardDir 'reference'
New-Item -ItemType Directory -Force -Path (Join-Path $referenceDir 'shared') | Out-Null
Copy-Item -LiteralPath (Join-Path $repo 'FINAL_WIRING.md') -Destination $referenceDir -Force
Copy-Item -LiteralPath (Join-Path $repo 'shared\BoardConfig.h') -Destination (Join-Path $referenceDir 'shared') -Force

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

Invoke-Checked $cli @('pcb','drc','--format','json','--all-track-errors','--severity-all',
    '--exit-code-violations','--refill-zones','--save-board',
    '-o',(Join-Path $boardDir 'drc.json'),$boardFile)
Invoke-Checked $python @((Join-Path $boardDir 'verify_connectivity.py'))
Invoke-Checked $cli @('pcb','export','gerbers','--layers',
    'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
    '--subtract-soldermask','--check-zones','-o',$gerberDir,$boardFile)
Invoke-Checked $cli @('pcb','export','drill','--format','excellon','--excellon-units','mm',
    '--excellon-separate-th','--generate-map','--generate-report','--map-format','svg',
    '-o',$gerberDir,$boardFile)
Invoke-Checked $cli @('pcb','export','ipcd356','-o',(Join-Path $gerberDir 'simcircle_rev_a.d356'),$boardFile)
Invoke-Checked $python @((Join-Path $boardDir 'verify_fabrication.py'))
Invoke-Checked $cli @('pcb','export','svg','--layers','F.Cu,B.Cu,F.Silkscreen,Edge.Cuts',
    '--mode-single','--fit-page-to-board','--exclude-drawing-sheet',
    '-o',(Join-Path $boardDir 'routing.svg'),$boardFile)
Invoke-Checked $cli @('pcb','render','--side','top','--quality','high','--width','1800',
    '--height','1400','--output',(Join-Path $boardDir 'preview_top.png'),$boardFile)
Invoke-Checked $cli @('pcb','render','--side','bottom','--quality','high','--width','1800',
    '--height','1400','--output',(Join-Path $boardDir 'preview_bottom.png'),$boardFile)

$fabricationNotes = @'
SIMCIRCLE REV A - BARE PROTOTYPE PCB
Two copper layers, FR4, 1.6 mm finished thickness, 1 oz / 35 um copper each side.
Nominal finished outline: 65.00 x 50.00 mm, measured at Edge.Cuts centerline.
Lead-free HASL surface finish. Green solder mask, white legend on both sides.
74 plated holes, 4 non-plated 2.20 mm mounting holes; use BOTH Excellon files.
Minimum copper clearance 0.25 mm, minimum trace width 0.30 mm.
Minimum copper-to-outline 0.50 mm. Through vias 0.80 mm pad / 0.40 mm drill.
All exported coordinates share the absolute origin. Do not manually mirror layers.
IPC-D-356 netlist is included for electrical test comparison.
Hand-assembled through-hole design; no paste stencil or assembly service specified.
Circuit operation, enclosure fit and charging behavior remain prototype validation work.
'@
Set-Content -LiteralPath (Join-Path $gerberDir 'FABRICATION.txt') -Value $fabricationNotes -Encoding ascii
Invoke-Checked $python @((Join-Path $PSScriptRoot 'package_simcircle_pcb.py'))
Write-Output 'Verified PCB and fabrication archives created.'
