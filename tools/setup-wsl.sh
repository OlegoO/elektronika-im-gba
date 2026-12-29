#!/bin/bash
# Installs the ARM cross-compiler (and tcc for the core test) into WSL Ubuntu: wsl -d Ubuntu -u root -- bash tools/setup-wsl.sh
set -e
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gcc-arm-none-eabi make python3 tcc libc6-dev
arm-none-eabi-gcc --version | head -1
