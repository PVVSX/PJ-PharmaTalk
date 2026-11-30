#!/bin/bash
# ควบคุมตัวแปร: รัน Whisper ค่าปัจจุบัน (arm A) บน MPS เทียบกับผล CPU เดิม (E1) กับ 4 ไฟล์  ปิด Cloud เสมอ
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1 PHARMALOG_WHISPER_DEVICE=mps PHARMALOG_WHISPER_DTYPE=float32 PYTORCH_ENABLE_MPS_FALLBACK=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -f venv/bin/activate ] && { source venv/bin/activate; PY=python; }
caffeinate -i "$PY" tests/whisper_ablation.py --arms A --tag _mps --only 2025-10-14_09-53-14 2025-10-14_11-02-52 2025-10-10_10-05-37 2025-10-13_16-03-42 2>&1 | tee -a logs/compare/ablation_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
