#!/bin/bash
# All tests, independent parts side by side. Usage (Git Bash): bash tests/run-all.sh
cd "$(dirname "$0")/.."; L=build/logs; mkdir -p $L; P="pwsh -NoProfile -File tests/run-e2e.ps1"
($P -To 4 > $L/e2e.txt 2>&1; python tests/audio_check.py > $L/audio.txt 2>&1) &
$P -Name e2e-b -From 5 -To 8 > $L/e2e-b.txt 2>&1 &
$P -Name e2e-c -From 9 -To 12 > $L/e2e-c.txt 2>&1 &
$P -Script clones.lua -Name clones > $L/clones.txt 2>&1 &
$P -Script lang.lua -Name lang > $L/lang.txt 2>&1 &
(node tests/reference_trace.cjs roms/im-02.bin > build/ref.txt && wsl -d Ubuntu -- bash tests/run-core-test.sh) > $L/core.txt 2>&1 &
wait
for f in e2e e2e-b e2e-c clones lang; do echo "$f: $(grep -c ^PASS $L/$f.txt) PASS, $(tail -1 $L/$f.txt)"; grep ^FAIL $L/$f.txt; done
cat $L/audio.txt; tail -1 $L/core.txt
