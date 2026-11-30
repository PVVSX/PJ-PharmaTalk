#!/bin/bash
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
caffeinate -i "$PY" tests/rt_cpu_speed.py 2>&1 | tee -a logs/compare/ablation_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
