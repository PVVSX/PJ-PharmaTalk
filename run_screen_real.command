#!/bin/bash
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1 PHARMALOG_STT_ENGINE=realtime PYTORCH_ENABLE_MPS_FALLBACK=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
mkdir -p logs
caffeinate -i "$PY" tests/make_screenshot_real.py 2>&1 | tee logs/screens_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
