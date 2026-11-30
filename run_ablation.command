#!/bin/bash
# Whisper vs Realtime ablation (ผลลง logs/compare/ablation/, รันซ้ำจะทำต่อจากเดิม). ปิด Cloud เสมอ ไม่อัปโหลดเสียงจริง
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
export PHARMALOG_WHISPER_DEVICE=${PHARMALOG_WHISPER_DEVICE:-mps}   # ให้ตรงกับรอบ E1 (MPS, float32)
export PHARMALOG_WHISPER_DTYPE=${PHARMALOG_WHISPER_DTYPE:-float32}
export PYTORCH_ENABLE_MPS_FALLBACK=1
RAM=$(( $(sysctl -n hw.memsize) / 1073741824 ))
echo "RAM ${RAM} GB"
if [ "$RAM" -lt 14 ] && [ "$ABL_FORCE" != "1" ]; then
  echo "เครื่องนี้ RAM ${RAM} GB น้อยเกินไปสำหรับ Typhoon Whisper Large v3 (fp32 ~7 GB) จะไม่รัน เพื่อกันเครื่องค้าง"
  echo "ถ้าต้องการลองจริง ๆ: ABL_FORCE=1 ./run_ablation.command"
  read -p "กด Enter เพื่อปิด"; exit 1
fi
if [ -f venv/bin/activate ]; then
  source venv/bin/activate; PY=python
else
  PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3   # เครื่องนี้ใช้ Python ระบบ (เหมือนรอบ E1: machine.json venv=false)
  [ -x "$PY" ] || PY=python3
  echo "ไม่พบ venv → ใช้ $PY"
fi
caffeinate -i "$PY" tests/whisper_ablation.py --arms RC B C D 2>&1 | tee -a logs/compare/ablation_console.txt
read -p "เสร็จแล้ว กด Enter เพื่อปิด"
