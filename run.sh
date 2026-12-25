#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 evaluate.py
python3 render_samples.py
python3 -m unittest -v test_study.py
