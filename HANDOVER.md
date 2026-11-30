# บันทึกส่งต่องาน — เตรียมระบบก่อนนำเสนอ

อัปเดตล่าสุด 30 พ.ย. 2569 · branch `fix/demo-ready-20261129`

---

## เป้าหมาย

เล่มรายงานส่งไปแล้ว แก้ไม่ได้ เหลือพรีเซนต์พรีโปรเจกต์
หลักคิด: **ปิดช่องที่ระบบทำได้น้อยกว่าเล่ม · เก็บจุดที่ระบบทำได้ดีกว่าเล่มไว้**

ตั้งใจ **ไม่ทำ** 3 อย่างนี้ (ถ้าทำจะทำให้ระบบแย่ลงเพื่อให้ตรงกระดาษ)
- ไม่ลบหมวด `ข้อควรระวังด้านความปลอดภัยของยา` (หมวดที่ 6)
- ไม่ปิด `PHARMALOG_ROLE_RULES` (ปิดแล้วแย่ลง 13.2 จุด และต่ำกว่าการเดามั่ว)
- ไม่แตะ pip (`fpdf` 1.7.2 กับ `fpdf2` 2.8.7 ติดตั้งคู่กัน แต่ `import fpdf` ชี้ไป fpdf2 ถูกแล้ว)

---

## ทำเสร็จแล้ว — ครบทั้ง 6 ขั้น

commit `51194a2` (checkpoint งานเดิม 20 วัน) · `75d6f1d` (ขั้น 1-4 + PDF) · ขั้น 5-6 รอ commit

| # | งาน | ไฟล์ |
|---|---|---|
| 0 | จุดกู้คืน | commit `51194a2` + สำเนาที่ `~/Projects/_Pharmalog_backup_20261129/` |
| 1 | หน้าประวัติอ่านจากเครื่องเมื่อปิด cloud (เดิม `st.stop()` หน้าตาย) | `unified_app/pages/history.py` |
| 2 | อัปโหลดไฟล์เสียงเฉพาะโหมดหลังบ้าน | `unified_app/pages/recorder.py` |
| 3 | ปุ่มดาวน์โหลด PDF ในหน้า EMR | `unified_app/pages/emr.py` |
| 4 | บั๊กพจนานุกรมลบขนาดยา | `unified_app/modules/pharmacy_dict.py` |
| + | บั๊กช่องลงนามตกไปหน้าใหม่ลำพัง | `lab/modules/emr_pdf.py` |
| 5 | สวิตช์กฎแยกผู้พูด ต่อสายเข้า Core API จริง | `core_api/main.py` · `task_api.py` · `settings.py` |
| 6 | ฟอร์มเพิ่ม/ลบคำในพจนานุกรมยา | `unified_app/pages/settings.py` |

**ขั้นที่ 5 ทำยังไง** เพิ่ม `POST /config` และคีย์ `role_rules` ใน `/health` ที่ `core_api/main.py`
(เพิ่มใหม่ล้วน ไม่แตะเส้นทางเดิม) · `set_role_rules()` ใน `task_api.py` · `st.toggle` ในหน้าตั้งค่า
ทดสอบแล้วว่าสลับค่าได้จริงและสะท้อนใน `_meta.role_rules` ของงานที่ประมวลผลจริง

**ขั้นที่ 6 ทำยังไง** ฟอร์ม 2 ช่อง + ปุ่ม เรียก `add_custom_word()` / `remove_custom_word()`
`correct_transcript()` อ่านไฟล์ใหม่ทุกครั้ง คำที่เพิ่มจึงมีผลกับ Core API ทันทีไม่ต้องรีสตาร์ต

ตรวจแล้ว: compile + import 10 โมดูลผ่าน · หน้าเว็บ 4 หน้า × 2 โหมดผ่านหมด (8/8) ·
PDF 12 สถานการณ์ไม่มีหน้าโล่ง · พจนานุกรม regression เท่าเดิม (50 คำ, 19 ไฟล์ดีขึ้น, 0 แย่ลง) ·
`POST /config` สลับได้จริงและปฏิเสธค่าผิดชนิดด้วย HTTP 422

---

## ยังไม่ได้ทำ

### A. สองเรื่องที่ทำให้ **เปิดระบบไม่ได้ในวันเดโม** — เร่งด่วนที่สุด

**A1. `start_pharmalog.command` ใช้ไม่ได้บนเครื่องนี้** (15 นาที)

บรรทัดที่ 8 บังคับ

```bash
source venv/bin/activate || { echo "ยังไม่ได้ติดตั้ง ให้รัน setup_pharmalog.command ก่อน"; exit 1; }
```

เครื่องนี้ไม่มี `venv/` ใช้ `python3` ของระบบ (3.14.0) สคริปต์จะหยุดทันทีเมื่อดับเบิลคลิก

แก้ได้ 2 ทาง — สร้าง venv จริงด้วย `./setup_pharmalog.command` (ใช้เวลานาน ต้องลง torch/nemo ใหม่)
หรือแก้สคริปต์ให้ fallback ไป `python3` เมื่อไม่มี venv (เร็วกว่า แนะนำ)

**A2. `.command` ทั้ง 5 ไฟล์ไม่มี exec bit** (2 นาที)

`git ls-files -s` แสดง `100644` ทั้ง `compare_stt` `run_all` `setup_pharmalog` `start_pharmalog`
`test_pharmalog` และ `tests/test_api_flow.sh` macOS จะปฏิเสธการดับเบิลคลิก

```bash
git update-index --chmod=+x start_pharmalog.command setup_pharmalog.command \
  test_pharmalog.command run_all.command compare_stt.command tests/test_api_flow.sh
```

### B. ยังไม่เคยซ้อมเต็มรอบเลย (1 ชม.) — เรื่องที่น่าห่วงที่สุด

การทดสอบทั้งหมดที่ทำมาเป็นแบบ headless (`streamlit.testing.v1.AppTest`) **ยังไม่เคยเปิดเว็บกดใช้จริงสักครั้ง**
headless ผ่านไม่ได้แปลว่ากดใช้จริงแล้วสวย

ลำดับที่ควรซ้อม

1. ที่ 8500 กดผ่านหน้า consent จนกด "ยินยอม"
2. ที่ 8501 ปุ่มอัดปลดล็อก → อัด 30-40 วินาที → ฟังทวน → ส่งประมวลผล
3. หน้า วิเคราะห์ EMR → ดูบทสนทนาแยกผู้พูด → แก้ข้อความ → ยืนยัน → **กดดาวน์โหลด PDF**
4. หน้า ประวัติข้อมูล → ต้องเห็นเคสและเล่นเสียงได้ ไม่ใช่กล่องแดง
5. ที่ 8515 ลองอัปโหลดไฟล์เสียง · ลองสวิตช์กฎแยกผู้พูด · ลองเพิ่มคำพจนานุกรม

### C. งาน cloud upload

อยู่ใน `docs/PLAN_CLOUD_UPLOAD.md` ครบแล้ว (~4 ชั่วโมง) ส่งต่อผู้รับงานได้เลย
สรุปสั้น ๆ: ปุ่มและไฟล์เสียงมีอยู่แล้ว ติดแค่ 3 จุด — ชื่อ bucket ยังไม่ยืนยัน ·
`PHARMALOG_DISABLE_CLOUD=1` ปิดรวมกับ Firestore · ไม่มีการบันทึกว่าอัปโหลดอะไรไปแล้ว

---

## แผนวันนำเสนอ

| ข้อ | เหตุผล |
|---|---|
| **ห้ามรัน `run_e2e_22.command` ในวันนำเสนอ** | รอบเดียวกินโควตา Groq ราวครึ่งวัน |
| ซ้อมให้จบตั้งแต่วันก่อน ไม่เกิน 2–3 รอบ | ซ้อมมากกินโควตา |
| เดโมสั้น 30–60 วินาที | ไฟล์ 125 วินาทีเคยล้มด้วย `429 Request too large` |
| เตรียมเคสสำเร็จค้างไว้ในหน้าประวัติ | แผนสำรองถ้าสดล่ม |
| เตรียมไฟล์เสียงไว้กดอัปโหลด (ของขั้นที่ 2) | แผนสำรองถ้าไมค์มีปัญหา |
| ตั้ง `PHARMALOG_DISABLE_CLOUD=1` | ข้อมูลผู้ป่วยไม่ออกนอกเครื่อง · หน้าประวัติยังใช้ได้แล้ว |

**สไลด์ที่ควรมี** "สิ่งที่พัฒนาเพิ่มหลังส่งเล่ม" — หมวดที่ 6 ความปลอดภัยยา, กฎแยกผู้พูดที่เปิดใช้จริง,
ปุ่ม PDF, ประวัติแบบออฟไลน์ เป็นแต้มบวก ไม่ใช่ข้อครหา

---

## เรื่องที่ยังค้างอยู่ (ไม่เกี่ยวกับการนำเสนอ)

1. **ไฟล์เสียงผู้ป่วย 45 ไฟล์ยังอยู่ใน git history** `.git` บวม 491 MB
   เข้าถึงได้จาก `origin/feature/unified-app-v2` และ `origin/master` ต้องเขียน history ใหม่แล้ว force-push
2. `consent_app/index.html` ซ้ำกับ `index-popup-scenes.html` ทุก byte (67 KB)
3. README บรรทัด 13 ยังเขียน `PharmaLog.git` แต่ remote จริงคือ `PJ-PharmaTalk.git`
4. โค้ดแยกผู้พูดซ้ำ 2 ชุด (`lab/pipeline.py` กับ `unified_app/modules/emr_groq.py`)
5. PDF คัดลอก/ค้นหาข้อความไทยไม่ได้ (ข้อจำกัด fpdf2 + HarfBuzz) แต่ภาพที่พิมพ์ถูกต้อง
   ห้ามปิด `text_shaping` เพื่อแก้ เพราะวรรณยุกต์จะหาย

---

## คำสั่งที่ใช้บ่อย

```bash
# ย้อนทุกอย่างที่แก้ในรอบนี้
git checkout feature/unified-app-v2

# เปิดระบบ (สคริปต์นี้ต้องมี venv/ ดูข้อ A1 — ถ้ายังไม่แก้ ใช้ชุดคำสั่งด้านล่างแทน)
./start_pharmalog.command

# เปิดระบบแบบไม่ง้อ venv (ชุดที่ใช้ทดสอบจริงเมื่อ 30 พ.ย.)
set -a; source pharmalog.env; set +a
export PHARMALOG_DISABLE_CLOUD=1
python3 api.py > logs/api.log 2>&1 &
(cd core_api && python3 main.py) > logs/core_api.log 2>&1 &
python3 -m streamlit run pharmacist_app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true > logs/pharmacist_app.log 2>&1 &
python3 -m streamlit run unified_app/app.py --server.address 127.0.0.1 --server.port 8515 --server.headless true > logs/unified_app.log 2>&1 &
# รอ ~10 วินาที แล้วเปิด http://localhost:8500 · :8501 · :8515

# ปิดระบบ
pkill -f "core_api/main.py"; pkill -f "api.py"; pkill -f "streamlit run"

# เปิดเฉพาะ Core API ตอนทดสอบ
PHARMALOG_DISABLE_CLOUD=1 python3 core_api/main.py

# ตรวจว่าหน้าเว็บ render ได้ (ไม่ใช้โควตา)
PHARMALOG_DISABLE_CLOUD=1 python3 -c "
from streamlit.testing.v1 import AppTest
for p,bo in [('recorder.py',True),('recorder.py',False),('emr.py',True),('settings.py',True),('history.py',True)]:
    at=AppTest.from_file(f'unified_app/pages/{p}',default_timeout=180); at.session_state['is_backoffice']=bo; at.run()
    print(p,bo,[str(e.value)[:100] for e in at.exception] or 'OK')"
```
