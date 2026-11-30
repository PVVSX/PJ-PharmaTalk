#!/bin/bash
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
export PYTORCH_ENABLE_MPS_FALLBACK=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
caffeinate -i "$PY" tests/whole_vs_chunk.py 2>&1 | tee logs/compare/whole_vs_chunk_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
