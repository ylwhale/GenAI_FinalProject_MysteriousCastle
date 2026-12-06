#!/bin/sh
set -eu
printf 'Architecture: '; uname -m
printf 'Mac chip: '; sysctl -n machdep.cpu.brand_string 2>/dev/null || true
printf 'Memory bytes: '; sysctl -n hw.memsize
printf 'Available disk space:\n'; df -h .
printf 'Homebrew: '; command -v brew || true
printf 'llama-server: '; command -v llama-server || true
