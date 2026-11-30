#!/bin/bash
# Baseline ด้วยวิธีของ lab (Realtime ก่อน แล้ว Whisper)  ปิด Cloud เสมอ  ทำต่อจากเดิมได้
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
caffeinate -i "$PY" tests/lab_baseline.py --models RT WH 2>&1 | tee -a logs/compare/lab_baseline_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
