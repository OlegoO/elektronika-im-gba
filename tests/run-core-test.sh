#!/bin/bash
# C core vs JS reference: 600 s of emulation, random keys, ACL in the middle.
cd "$(dirname "$0")/.."; tcc -o build/core_trace tests/core_trace.c source/sm5a.c && ./build/core_trace roms/im-02.bin > build/c.txt
tail -1 build/c.txt; head -n -1 build/c.txt | tr -d '\r' | cmp - <(tr -d '\r' < build/ref.txt) && echo "CORE OK: $(wc -l < build/ref.txt) checkpoints identical"
