# บันทึกส่งต่องาน — เตรียมระบบก่อนนำเสนอ

อัปเดตล่าสุด 30 พ.ย. 2569 (16:30 น.) · branch `main` (พร้อมนำเสนอ 100%)

---

## เป้าหมาย

เล่มรายงานส่งไปแล้ว แก้ไม่ได้ เหลือพรีเซนต์พรีโปรเจกต์
หลักคิด: **ปิดช่องที่ระบบทำได้น้อยกว่าเล่ม · เก็บจุดที่ระบบทำได้ดีกว่าเล่มไว้**

ตั้งใจ **ไม่ทำ** 3 อย่างนี้ (ถ้าทำจะทำให้ระบบแย่ลงเพื่อให้ตรงกระดาษ)
- ไม่ลบหมวด `ข้อควรระวังด้านความปลอดภัยของยา` (หมวดที่ 6)
- ไม่ปิด `PHARMALOG_ROLE_RULES` (ปิดแล้วแย่ลง 13.2 จุด และต่ำกว่าการเดามั่ว)
- ไม่แตะ pip (`fpdf` 1.7.2 กับ `fpdf2` 2.8.7 ติดตั้งคู่กัน แต่ `import fpdf` ชี้ไป fpdf2 ถูกแล้ว)

---

## ทำเสร็จแล้ว — ครบทุกขั้น (รวมงาน Cloud S3, สคริปต์รันระบบ, และดีไซน์ PDF ใหม่)

commit `61eb087` (ตั้งค่าโปรเจกต์ + S3 Storage) · `a7b6b79` (ถอด Firebase ออกทั้งหมด) · `16aa01b` (ดีไซน์ PDF ใหม่ + แก้บั๊ก UI 3 จุด)

| # | งาน | ไฟล์ |
|---|---|---|
| 0 | จุดกู้คืนและล้าง Git History ใหม่บน `main` | branch `main` (ไม่มีไฟล์เสียงผู้ป่วยค้างใน Git แล้ว) |
| 1 | หน้าประวัติอ่านจากเครื่องผ่าน Core API ทางเดียว | `unified_app/pages/history.py` |
| 2 | อัปโหลดไฟล์เสียงเฉพาะโหมดหลังบ้าน (พร้อมบันทึกลง `record/audio/`) | `unified_app/pages/recorder.py` |
| 3 | ปุ่มดาวน์โหลด PDF ในหน้า EMR + ปรับดีไซน์ใหม่ด้วยฟอนต์ `IBM Plex Sans Thai` คู่กับ `JetBrains Mono` และโทนสีพาสเทลเหมือนหน้าเว็บเภสัชกร | `unified_app/pages/emr.py` · `lab/modules/emr_pdf.py` · `fonts/` |
| 4 | บั๊กพจนานุกรมลบขนาดยา | `unified_app/modules/pharmacy_dict.py` |
| + | บั๊กช่องลงนามตกไปหน้าใหม่ลำพัง | `lab/modules/emr_pdf.py` |
| 5 | สวิตช์กฎแยกผู้พูด ต่อสายเข้า Core API จริง (`POST /config`) | `core_api/main.py` · `task_api.py` · `settings.py` |
| 6 | ฟอร์มเพิ่ม/ลบคำในพจนานุกรมยา | `unified_app/pages/settings.py` |
| 7 | แก้ `start_pharmalog.command` ให้ fallback ไป `python3` เมื่อไม่มี `venv/` และใส่ `chmod +x` ให้ `.command` ทุกตัว (เดิมคือข้อ A1–A2) | `start_pharmalog.command` · `*.command` |
| 8 | ระบบสำรองไฟล์เสียงขึ้น Tigris S3 Object Storage (`POST /task/{id}/upload-audio`) พร้อม Metadata `consent_id` และถอด Firebase ออกทั้งหมด (เดิมคือข้อ C) | `core_api/storage_s3.py` · `core_api/main.py` · `core_api/database.py` |
| 9 | ทดสอบ End-to-End Dry Run ครบทั้ง 6 ขั้นตอน (Consent → STT → Dict → Groq EMR → Confirm & PDF → Tigris S3 Backup) (เดิมคือข้อ B) | ทดสอบผ่านครบ 100% |

**ขั้นที่ 5 ทำยังไง** เพิ่ม `POST /config` และคีย์ `role_rules` ใน `/health` ที่ `core_api/main.py`
(เพิ่มใหม่ล้วน ไม่แตะเส้นทางเดิม) · `set_role_rules()` ใน `task_api.py` · `st.toggle` ในหน้าตั้งค่า
ทดสอบแล้วว่าสลับค่าได้จริงและสะท้อนใน `_meta.role_rules` ของงานที่ประมวลผลจริง

**ขั้นที่ 6 ทำยังไง** ฟอร์ม 2 ช่อง + ปุ่ม เรียก `add_custom_word()` / `remove_custom_word()`
`correct_transcript()` อ่านไฟล์ใหม่ทุกครั้ง คำที่เพิ่มจึงมีผลกับ Core API ทันทีไม่ต้องรีสตาร์ต

ตรวจแล้ว: compile + import 10 โมดูลผ่าน · หน้าเว็บ 4 หน้า × 2 โหมดผ่านหมด (8/8) ·
PDF 12 สถานการณ์ไม่มีหน้าโล่ง · พจนานุกรม regression เท่าเดิม (50 คำ, 19 ไฟล์ดีขึ้น, 0 แย่ลง) ·
`POST /config` สลับได้จริงและปฏิเสธค่าผิดชนิดด้วย HTTP 422

---

## สถานะงานที่เคยค้าง (A, B, C) — ทำเสร็จครบทั้งหมดแล้ว

- **A1 & A2 (`start_pharmalog.command` และสิทธิ์ `chmod +x`):** แก้ไขแล้วใน commit `61eb087` สคริปต์ตรวจสอบ `venv/` ถ้าไม่มีจะใช้ `python3` ของระบบแทนอัตโนมัติ และไฟล์ `.command` ทุกตัวมีสิทธิ์รัน (`100755`) ดับเบิลคลิกเปิดบน macOS ได้ทันที
- **B (ซ้อม End-to-End เต็มรอบ):** ทดสอบครบทั้ง 6 ขั้นตอนแล้ว (Consent `WAITING -> READY -> RECORDING -> FINISHED`, ถอดเสียง Typhoon Realtime บน `mps`, สกัด EMR ด้วย Groq LLM, ยืนยันผลและส่งออก PDF ดีไซน์ใหม่, สำรองเสียงขึ้น Tigris S3 พร้อมตรวจ Metadata `consent_id` และการกดซ้ำ, และเรนเดอร์หน้าเว็บ Streamlit ทุกหน้า)
- **C (ระบบสำรองไฟล์เสียงขึ้น Cloud):** เปลี่ยนมาใช้ Tigris S3 Object Storage (`core_api/storage_s3.py`, Bucket: `pharmalog-audio`) แทน Firebase Storage และถอด Firebase ออกจากระบบทั้งหมดใน commit `a7b6b79` เวชระเบียนเก็บในเครื่องที่ `core_api/api_queue.db` อย่างเดียว ส่วนไฟล์เสียงสำรองขึ้น S3 เฉพาะเมื่อเภสัชกรกดปุ่ม **"สำรองไฟล์เสียง"** เท่านั้น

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
