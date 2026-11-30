# อ่านก่อนเริ่ม — PharmaLog AI (ชุดส่งต่อผู้รับงาน)

แพ็กเกจนี้จัดทำเมื่อ 30 พ.ย. 2569 สำหรับให้พัฒนางานต่อ

---

## อ่าน 3 ไฟล์นี้ตามลำดับ

| ลำดับ | ไฟล์ | เนื้อหา |
|---|---|---|
| 1 | `HANDOVER.md` | ภาพรวมทั้งหมด · ทำอะไรไปแล้ว · เหลืออะไร · แผนวันนำเสนอ · คำสั่งที่ใช้บ่อย |
| 2 | `docs/PLAN_CLOUD_UPLOAD.md` | **งานหลักที่ต้องทำ** — ทำปุ่มอัปโหลด Cloud ให้ใช้งานจริง (~4 ชม.) |
| 3 | `CLAUDE.md` | บันทึกเทคนิคของโปรเจกต์ · พอร์ต · ตัวแปรสภาพแวดล้อม · ข้อจำกัดที่เคยเจอ |

---

## สิ่งที่ **ไม่ได้** รวมมาในแพ็กเกจนี้ (ต้องขอจากเจ้าของโครงงาน)

ตัดออกเพราะเป็นข้อมูลผู้ป่วยจริง ความลับ หรือไฟล์ขนาดใหญ่

| สิ่งที่ขาด | ทำไมถึงตัดออก | ต้องทำยังไง |
|---|---|---|
| `.groq_api_key` · `.gemini_api_key` | คีย์ความลับ | ขอจากเจ้าของโครงงานทางช่องทางส่วนตัว วางที่โฟลเดอร์หลัก |
| `.tigris_credentials` | credential ของ Tigris S3 Object Storage | ขอแยกต่างหาก วางที่โฟลเดอร์หลัก (สำหรับปุ่มสำรองไฟล์เสียง) |
| `models/typhoon-asr-realtime.nemo` (441 MB) | โมเดลขนาดใหญ่ | ขอจากเจ้าของ หรือระบบจะดาวน์โหลดจาก Hugging Face เองเมื่อรันครั้งแรก |
| `ground_truth/` · `result_record/` | **บทสนทนาและเสียงผู้ป่วยจริง** | ไม่จำเป็นสำหรับงาน cloud |
| `record/` · `logs/` · `*.db` | ข้อมูลที่เกิดจากการใช้งานจริง | ระบบสร้างใหม่เองเมื่อรัน |
| `docs/screens/` · `docs/thesis/` · `docs/reports/` | ภาพหน้าจอและเล่มรายงานมีข้อมูลผู้ป่วย | ไม่จำเป็น |
| `.git/` | ประวัติ repo มีไฟล์เสียงผู้ป่วยค้างอยู่ 45 ไฟล์ | เริ่ม git ใหม่ หรือขอ repo จากเจ้าของโดยตรง |

---

## ติดตั้งและรันครั้งแรก

ต้องใช้ **Python 3.10–3.12** (NeMo ยังไม่รองรับ 3.13 ขึ้นไป)

```bash
cd PharmaLog_AI_for_dev
python3.11 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # ใช้เวลานาน มี torch กับ nemo
```

วางไฟล์คีย์ที่ขอมาให้ครบ แล้วเปิดระบบ

```bash
set -a; source pharmalog.env; set +a
export PHARMALOG_DISABLE_CLOUD=1        # สำคัญ: ปิดไว้ตอนพัฒนา
python3 api.py > logs/api.log 2>&1 &
(cd core_api && python3 main.py) > logs/core_api.log 2>&1 &
python3 -m streamlit run pharmacist_app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true > logs/pharmacist_app.log 2>&1 &
python3 -m streamlit run unified_app/app.py --server.address 127.0.0.1 --server.port 8515 --server.headless true > logs/unified_app.log 2>&1 &
```

| พอร์ต | หน้าจอ |
|---|---|
| 8500 | หน้าขอความยินยอม (คนไข้) |
| 8501 | หน้าเภสัชกร (อัดได้เมื่อคนไข้ยินยอม) |
| 8515 | หน้าหลังบ้าน (อัดได้ทันที + อัปโหลดไฟล์เสียงทดสอบได้) |
| 8080 | Core API — `/docs` ดู endpoint ทั้งหมด |

**ปิดระบบ**

```bash
pkill -f "core_api/main.py"; pkill -f "api.py"; pkill -f "streamlit run"
```

---

## ตรวจว่าทุกอย่างทำงานโดยไม่ต้องใช้โควตา API

```bash
PHARMALOG_DISABLE_CLOUD=1 python3 -c "
from streamlit.testing.v1 import AppTest
for p,bo in [('recorder.py',True),('recorder.py',False),('emr.py',True),('settings.py',True),('history.py',True)]:
    at=AppTest.from_file(f'unified_app/pages/{p}',default_timeout=180)
    at.session_state['is_backoffice']=bo; at.run()
    print(p, bo, [str(e.value)[:100] for e in at.exception] or 'OK')"
```

ควรได้ `OK` ทุกบรรทัด

---

## กฎที่ต้องรักษา

1. **ตั้ง `PHARMALOG_DISABLE_CLOUD=1` เสมอระหว่างพัฒนา** ห้ามให้ข้อมูลทดสอบขึ้น cloud
2. **ห้าม commit** `*.wav` · ไฟล์คีย์ · `*.db` — `.gitignore` ครอบไว้แล้ว อย่าเอาออก
3. **ห้ามทำให้การอัปโหลดขึ้น cloud เป็นอัตโนมัติ** ต้องให้เภสัชกรกดเองเสมอ (เหตุผลอยู่ใน `PLAN_CLOUD_UPLOAD.md` หัวข้อ 1 และ 4)
4. **ห้ามแก้เส้นทางเดิมใน `core_api/main.py`** เป็นท่อถอดเสียงและสรุปเวชระเบียน ให้เพิ่ม endpoint ใหม่เท่านั้น
5. ทดสอบด้วยไฟล์เสียงทดสอบก่อนเสมอ อย่าใช้เสียงผู้ป่วยจริงในการทดสอบครั้งแรก

---

## โควตา Groq (สำคัญ)

บัญชีที่ใช้เป็นแบบฟรี จำกัด **8,000 โทเคนต่อนาที** และ **200,000 โทเคนต่อวันต่อโมเดล**
โมเดลที่ใช้ได้มี 3 ตัว: `openai/gpt-oss-120b` · `qwen/qwen3.8-27b` · `openai/gpt-oss-20b`

- การรัน `tests/e2e_check.py` หนึ่งรอบกินโควตาราวครึ่งวัน
- บทสนทนายาวเกิน ~2 นาทีเคยเจอ `429 Request too large`
- ระบบสลับไปโมเดลสำรองเองเมื่อโมเดลหลักเต็ม

---

## ถ้าติดปัญหา

ดู log ที่ `logs/core_api.log` และ `logs/api.log` เป็นอันดับแรก
ปัญหาที่เคยเจอและวิธีแก้อยู่ใน `CLAUDE.md` หัวข้อ "Facts learned while testing"

---

## ข้อมูลที่แนบมาในแพ็กเกจนี้ (เพิ่มเติมจากรายการด้านบน)

| สิ่งที่แนบ | หมายเหตุ |
|---|---|
| `.groq_api_key` · `.gemini_api_key` | คีย์ใช้งานจริงของเจ้าของโครงงาน **ห้ามเผยแพร่ต่อ ห้าม commit ขึ้น git** |
| `.tigris_credentials` | credential ของ Tigris Object Storage (`pharmalog-audio`) สำหรับสำรองไฟล์เสียง |
| `test_audio/` | ไฟล์เสียงบทสนทนา **ผู้ป่วยจริง** สำหรับทดสอบระบบ |

### กฎการใช้ไฟล์เสียงใน `test_audio/`

เป็นบทสนทนาจริงระหว่างเภสัชกรกับผู้รับบริการ ถือเป็นข้อมูลสุขภาพและระบุตัวบุคคลได้ (voiceprint)
ตามที่แจ้งผู้รับบริการไว้ว่า *"เก็บข้อมูลเป็นความลับ ไม่เปิดเผยต่อบุคคลภายนอก"*

1. ใช้เพื่อทดสอบระบบเท่านั้น ห้ามนำไปใช้อย่างอื่นหรือส่งต่อให้ผู้อื่น
2. เก็บไว้ในเครื่องส่วนตัวเท่านั้น ห้ามอัปขึ้นคลาวด์สาธารณะ (Google Drive ที่แชร์, Dropbox ฯลฯ)
3. ห้าม commit ขึ้น git — `.gitignore` ครอบ `*.wav` ไว้แล้ว อย่าเอาออก
4. **ลบออกจากเครื่องเมื่อทำงานเสร็จ** พร้อมกับไฟล์คีย์ทั้ง 3 ไฟล์

### ถ้าต้องการไฟล์เสียงครบทั้ง 45 ไฟล์

แพ็กเกจนี้แนบมา 4 ไฟล์ (สั้น 3 วินาที ถึงยาว 570 วินาที) ซึ่งพอสำหรับทดสอบการอัปโหลดและ pipeline
ชุดเต็ม 45 ไฟล์ขนาด 739 MB ให้ขอจากเจ้าของโครงงานโดยตรงผ่าน USB หรือ AirDrop
