# Builds dist/elektronika-im.gba. What to install: README, "For developers".
param([switch]$Preview)
$ErrorActionPreference = 'Stop'; $env:PYTHONUTF8 = '1'; Set-Location $PSScriptRoot
function Test-Exit { if ($LASTEXITCODE) { throw "step failed: $LASTEXITCODE" } }
if (-not (Test-Path tools/node_modules)) { npm --prefix tools ci; Test-Exit }
New-Item -ItemType Directory -Force build | Out-Null
python tools/gen_strings.py; Test-Exit
if ($Preview) { python tools/build_assets.py --preview } else { python tools/build_assets.py }; Test-Exit
wsl -d Ubuntu --cd "$PSScriptRoot" -- make -B; Test-Exit
