#!/bin/bash
# e2e รอบ 22 ไฟล์ (ตัด 3 ไฟล์ที่เฉลยไม่ครบ) — ใช้ Typhoon ASR Realtime, ปิด Cloud เสมอ, ไม่อัปโหลดเสียงจริง
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
export PHARMALOG_STT_ENGINE=realtime
export E2E_EXCLUDE=2025-10-13_10-30-58,2025-10-10_11-24-57,2025-10-13_16-19-36
export PYTORCH_ENABLE_MPS_FALLBACK=1
set -a; [ -f pharmalog.env ] && source pharmalog.env; set +a
export PHARMALOG_STT_ENGINE=realtime   # ทับค่าใน pharmalog.env เฉพาะรอบนี้ (ไม่แก้ไฟล์)
if [ -f venv/bin/activate ]; then source venv/bin/activate; PY=python
else PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -x "$PY" ] || PY=python3; echo "ไม่พบ venv → ใช้ $PY"; fi
mkdir -p logs
caffeinate -i "$PY" tests/e2e_check.py 2>&1 | tee -a logs/e2e22_console.txt
echo E2E22_FINISHED $(date) | tee -a logs/e2e22_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
