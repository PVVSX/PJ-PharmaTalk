#!/bin/bash
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
"$PY" tests/lab_diag_empty.py 2>&1 | tail -n 40
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
