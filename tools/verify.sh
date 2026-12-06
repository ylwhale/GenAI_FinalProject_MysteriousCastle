#!/usr/bin/env bash
# Formally verify the rules model with Dafny, then regenerate its Python
# translation used by tests/test_dafny_differential.py.
# Requires Dafny 4.x (brew install dafny). Tested with Dafny 4.11.0.
set -euo pipefail
cd "$(dirname "$0")/../verification"
dafny --version
dafny verify GameRules.dfy
rm -rf generated_py
dafny translate py --no-verify --include-runtime GameRules.dfy --output generated_py/GameRules
rm -f generated_py/GameRules-py/GameRules-py.dtr
echo "verified and translated -> verification/generated_py/GameRules-py"
