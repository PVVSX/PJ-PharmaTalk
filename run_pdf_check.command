#!/bin/bash
# ตรวจเฉพาะ PDF Thai text shaping (ต้องมี uharfbuzz ตาม requirements.txt) — ปิดคลาวด์
cd "$(dirname "$0")"
export PHARMALOG_DISABLE_CLOUD=1
PY=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3; [ -x "$PY" ] || PY=python3
"$PY" -c "import uharfbuzz" 2>/dev/null && echo "uharfbuzz: มีอยู่แล้ว" || { echo "uharfbuzz: ไม่มี → ติดตั้ง"; "$PY" -m pip install uharfbuzz; }
"$PY" - <<'PYEOF' 2>&1 | tee logs/pdf_check.txt
import sys; sys.path.insert(0,"lab")
import uharfbuzz; print("uharfbuzz", uharfbuzz.__version__ if hasattr(uharfbuzz,"__version__") else "ok")
from lab.modules.emr_pdf import generate_emr_pdf, PharmaLogEMRPDF
demo={"ประวัติการแพ้ยา":"ไอบูโพรเฟน (ตาบวม)","บันทึกทางการแพทย์":"ปวดฟันกรามล่างซ้าย 2 วัน","บทสนทนาที่จัดเรียงแล้ว":"เภสัชกร: เป็นมากี่วันแล้วครับ\nผู้ป่วย: สองวันค่ะ"}
d=generate_emr_pdf(demo,model_name="check")
print("PDF bytes",len(d),"text_shaping",bool(getattr(PharmaLogEMRPDF(),"text_shaping",None)))
PYEOF
echo PDFCHECK_DONE | tee -a logs/pdf_check.txt
read -p "กด Enter เพื่อปิด"
