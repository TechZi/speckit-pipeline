#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset PYTHONOPTIMIZE SPECIFY_FEATURE_DIRECTORY SPECIFY_FEATURE_NO_PERSIST
bash test/run-tests.sh
python3 -B test/discovery.py
python3 -B test/regression.py -v
echo "PASS standalone Pipeline (offline)"
