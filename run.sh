#!/bin/bash
# PeakLoop — free TrainingPeaks clone. Run: ./run.sh  (http://127.0.0.1:5000)
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
.venv/bin/python -c "import app; app.init_db(); import peakloop.demo_seed as s; s.seed()" 2>/dev/null || true
.venv/bin/python app.py
