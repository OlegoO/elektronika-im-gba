# Boots a copy of dist/elektronika-im.gba in mGBA and plays all games automatically. Results: build/e2e
param([string]$Mgba = 'C:\Program Files\mGBA\mGBA.exe', [int]$TimeoutSec = 900, [string]$Script = 'e2e.lua', [string]$Name = 'e2e', [int]$From = 1, [int]$To = 0)   # -From/-To: only these games, so parts can run in parallel (shared checks run with game 1)
$ErrorActionPreference = 'Stop'; $root = Split-Path $PSScriptRoot; $out = "$root\build\$Name"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }; New-Item -ItemType Directory $out | Out-Null
Copy-Item "$root\dist\elektronika-im.gba" "$out\test.gba"
$sym = @{}; wsl -d Ubuntu --cd $root -- arm-none-eabi-nm build/rom.elf | ForEach-Object { $p = $_ -split ' '; if ($p.Count -eq 3) { $sym[$p[2]] = '0x' + $p[0] } }
$games = [int]([regex]::Match((Get-Content -Raw "$root\build\assets.h"), 'GAME_COUNT (\d+)').Groups[1].Value)
$built = @([regex]::Matches((Get-Content -Raw "$root\build\assets.c"), '\{"(\w+)",') | ForEach-Object { $_.Groups[1].Value })
$ids = ($built | ForEach-Object { "'$_'" }) -join ','
$egg = @((Get-Content -Raw "$root\games.json" | ConvertFrom-Json).games | Where-Object { $_.id -in $built -and $_.firmware -eq 'im02' }).Count   # these come first in the menu
$o = $out -replace '\\', '/'
"return {out='$o', cpu=$($sym.cpu), written=$($sym.written), played=$($sym.played), ring=$($sym.ring), lang=$($sym.lang), current=$($sym.current), games=$games, egg=$egg, from=$From, to=$(if ($To) { $To } else { $egg }), ids={$ids}}" | Set-Content "$out\config.lua"
"TEST_CONFIG='$o/config.lua'`ndofile('$(($PSScriptRoot -replace '\\','/'))/$Script')" | Set-Content "$out\start.lua"
$p = Start-Process $Mgba -ArgumentList '-C','fastForwardRatio=-1','-C','audioSync=0','-C','videoSync=0','-C','mute=1','-C','updateAutoCheck=0','--script',"`"$out\start.lua`"","`"$out\test.gba`"" -PassThru
$t = Get-Date
while (((Get-Date) - $t).TotalSeconds -lt $TimeoutSec -and -not $p.HasExited) {
  Start-Sleep 2; if ((Test-Path "$out\e2e.log") -and (Get-Content "$out\e2e.log" -Tail 1) -match '^(ALL PASSED|FAILED)') { break } }
if (-not $p.HasExited) { Stop-Process -Id $p.Id }
if (Test-Path "$out\e2e.log") { Get-Content "$out\e2e.log" } else { 'no log produced' }
if (-not (Test-Path "$out\e2e.log") -or (Get-Content "$out\e2e.log" -Tail 1) -ne 'ALL PASSED') { exit 1 }
