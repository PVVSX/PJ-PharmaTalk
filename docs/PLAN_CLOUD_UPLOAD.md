# แผนงาน: ทำให้ปุ่ม "อัปโหลด Cloud" ของเภสัชกรทำงานจริง

เอกสารนี้เขียนให้ผู้รับงานไปทำต่อ · เขียนเมื่อ 30 พ.ย. 2569
repo: `Pharmalog_AI` · branch ที่ควรแตกงานออกไป: `fix/demo-ready-20261129`

---

## 1. เป้าหมาย

> เมื่อเภสัชกรกดปุ่ม **"อัปโหลด Cloud"** ให้ไฟล์เสียงถูกอัปโหลดขึ้น Firebase Storage จริง
> และเก็บไว้บน cloud **เฉพาะไฟล์ที่เภสัชกรกดเอง** เท่านั้น ไม่อัปโหลดอัตโนมัติ

เจ้าของโครงงานต้องการเสียงเหล่านี้ไปใช้เทรนโมเดลต่อ

**หลักการที่ต้องรักษาไว้** — การอัปโหลดต้องเป็นการกระทำที่เภสัชกรตั้งใจเสมอ ห้ามทำให้เป็นอัตโนมัติ
เพราะ `docs/PHARMALOG_SYSTEM_GUIDE.md` และบทที่ 3.9 ของเล่มรายงานระบุไว้ว่า
*"Cloud upload ทำเมื่อผู้ใช้กดปุ่มเท่านั้น"*

---

## 2. สภาพปัจจุบัน (ตรวจสอบแล้ว 30 พ.ย. 2569)

### 2.1 ระบบมีไฟล์เสียง 2 สำเนา — สำคัญมาก

| ที่อยู่ | ใครเขียน | ถูกลบเมื่อไหร่ |
|---|---|---|
| `record/audio/<ชื่อ>.wav` | หน้าเว็บ `unified_app/pages/recorder.py:237` | **ไม่เคยถูกลบอัตโนมัติ** เภสัชกรต้องกดลบเอง |
| `core_api/temp_audio/<task_id>_<ชื่อ>.wav` | Core API `core_api/main.py:199` | **ลบทันทีเมื่องานสำเร็จ** (`main.py:174`) |

**ปุ่มอัปโหลดอ่านจากสำเนาแรก ซึ่งยังอยู่** จึงไม่ต้องแก้เรื่องการลบไฟล์เลย

### 2.2 ปุ่มมีอยู่แล้ว

`unified_app/pages/recorder.py:281-287` (คอลัมน์ขวา รายการไฟล์ที่บันทึกไว้)

```python
if st.button("อัปโหลด Cloud", ...):
    if upload_file_to_storage is None:
        st.error("ระบบ Firebase ยังไม่พร้อมใช้งาน")
    else:
        upload_file_to_storage(str(wf), f"recordings/{wf.name}")
        st.success("อัปโหลดขึ้น Cloud สำเร็จแล้ว")
```

ฟังก์ชันปลายทาง `core_api/firebase_config.py:52` `upload_file_to_storage(file_path, destination)`

### 2.3 ทำไมตอนนี้ยังไม่ทำงาน

| # | สาเหตุ | หลักฐาน |
|---|---|---|
| A | ระบบรันด้วย `PHARMALOG_DISABLE_CLOUD=1` | `upload_file_to_storage` โยน `RuntimeError("Cloud ถูกปิดอยู่")` ทันที (`firebase_config.py:50`) |
| B | ชื่อ storage bucket อาจผิด | `firebase_config.py:26` ใช้ค่าเริ่มต้น `pharmatalkproject.appspot.com` แต่ Firebase เปลี่ยนมาใช้ `<project>.firebasestorage.app` แล้ว **ยังไม่มีใครยืนยันว่าชื่อไหนถูก** |
| C | ไม่มีการบันทึกว่าไฟล์ไหนถูกอัปโหลดไปแล้ว | กดซ้ำได้ไม่จำกัด ไม่รู้ว่าอันไหนขึ้นไปแล้ว ไม่มีร่องรอยตรวจสอบย้อนหลัง |

---

## 3. งานที่ต้องทำ

### งานที่ 1 — ยืนยันชื่อ bucket (ทำก่อนเสมอ · 10 นาที)

1. เปิด Firebase Console → โปรเจกต์ `pharmatalkproject` → Storage
2. ดูชื่อ bucket จริงที่แสดงอยู่ด้านบน
3. ถ้า**ไม่ใช่** `pharmatalkproject.appspot.com` ให้เพิ่มลง `pharmalog.env`

```
FIREBASE_STORAGE_BUCKET=pharmatalkproject.firebasestorage.app
```

**ห้ามแก้ค่าเริ่มต้นในโค้ด** ใช้ env แทน เพราะเครื่องอื่นอาจใช้โปรเจกต์คนละตัว

**เกณฑ์ผ่าน** รันสคริปต์นี้แล้วได้ `bucket พร้อมใช้งาน`

```bash
cd Pharmalog_AI
python3 -c "
import sys; sys.path.insert(0,'.')
from core_api.firebase_config import init_firebase
import firebase_admin
from firebase_admin import storage
init_firebase()
b = storage.bucket()
print('bucket:', b.name, '· มีอยู่จริง:', b.exists())
print('bucket พร้อมใช้งาน' if b.exists() else 'bucket ไม่มีอยู่จริง -> ชื่อผิด')
"
```

### งานที่ 2 — เปิด cloud แบบควบคุมได้

ตอนนี้ `PHARMALOG_DISABLE_CLOUD=1` ปิดทุกอย่างรวมกัน ทั้งการเขียน Firestore และการอัปโหลด Storage

**ต้องแยกเป็น 2 สวิตช์** เพราะเจ้าของโครงงานต้องการอัปโหลดเสียงได้ แต่ยังไม่อยากให้เวชระเบียนขึ้น Firestore อัตโนมัติ

แก้ `core_api/firebase_config.py` เพิ่มฟังก์ชันใหม่ ไม่แตะของเดิม

```python
def storage_disabled() -> bool:
    """ปิดเฉพาะการอัปโหลดไฟล์เสียง แยกจาก PHARMALOG_DISABLE_CLOUD ที่คุม Firestore"""
    v = os.environ.get("PHARMALOG_DISABLE_STORAGE", "").strip().lower()
    if v in ("1", "true", "yes"):
        return True
    if v in ("0", "false", "no"):
        return False
    return cloud_disabled()      # ไม่ได้ตั้งค่า -> ตามค่า DISABLE_CLOUD เดิม
```

แล้วใน `upload_file_to_storage` เปลี่ยนบรรทัดที่เช็ค `cloud_disabled()` เป็น `storage_disabled()`

**ผลที่ได้** ตั้งค่าแบบนี้ใน `pharmalog.env` ได้

```
PHARMALOG_DISABLE_CLOUD=1      # เวชระเบียนไม่ขึ้น Firestore
PHARMALOG_DISABLE_STORAGE=0    # แต่เภสัชกรกดอัปโหลดเสียงได้
```

**เกณฑ์ผ่าน** เมื่อตั้งสองค่านี้ `get_firestore_client()` ยังคืน `None` แต่ `upload_file_to_storage()` ทำงานได้

### งานที่ 3 — ตั้งชื่อไฟล์บน cloud ให้ตรวจสอบย้อนหลังได้

ตอนนี้อัปโหลดไปที่ `recordings/<ชื่อไฟล์>.wav` เฉย ๆ ไม่มีข้อมูลว่าเป็นของเคสไหน

**เปลี่ยนเป็น** `recordings/<ปี-เดือน>/<ชื่อไฟล์>.wav` และแนบ metadata

```python
blob = storage.bucket().blob(destination)
blob.metadata = {
    "consent_id": consent_id or "",
    "task_id": task_id or "",
    "uploaded_by": "pharmacist",
    "uploaded_at": datetime.now(timezone.utc).isoformat(),
}
blob.upload_from_filename(file_path)
```

**เหตุผล** ถ้าคนไข้มาขอให้ลบเสียงของตัวเองภายหลัง (สิทธิ์ตาม PDPA) ต้องหาไฟล์เจอจาก `consent_id`

**ข้อควรระวัง** หน้าประวัติ `unified_app/pages/history.py:166` หาไฟล์จาก `recordings/{audio_filename}`
ถ้าเปลี่ยนโครงสร้างโฟลเดอร์ ต้องแก้ตรงนี้ให้ค้นหาเจอด้วย

### งานที่ 4 — บันทึกสถานะว่าอัปโหลดแล้ว

เพิ่มคอลัมน์ใน `core_api/database.py` คลาส `TaskTracker`

```python
audio_cloud_path = Column(String, nullable=True)   # path บน Storage, ว่าง = ยังไม่อัปโหลด
audio_uploaded_at = Column(String, nullable=True)
```

ไฟล์นี้มีระบบ migration อัตโนมัติอยู่แล้วด้านล่าง (`ALTER TABLE tasks ADD COLUMN ...`) ให้เพิ่มชื่อคอลัมน์ใหม่เข้าไปในลิสต์นั้น

เพิ่ม endpoint ใน `core_api/main.py` (เพิ่มใหม่ ห้ามแก้ของเดิม)

```
POST /task/{task_id}/upload-audio   -> อัปโหลดไฟล์เสียงของงานนั้นขึ้น Storage แล้วบันทึก path
```

แล้วให้ปุ่มในหน้าเว็บเรียก endpoint นี้แทนการเรียก `upload_file_to_storage` ตรง ๆ

**เหตุผลที่ต้องย้ายไปฝั่ง Core API** หน้าเว็บ Streamlit กับ Core API เป็นคนละโปรเซส
ตอนนี้หน้าเว็บ import `firebase_config` เองซึ่งทำให้มี credential อยู่ 2 ที่ ควรให้ Core API
เป็นตัวเดียวที่คุยกับ Firebase

**เกณฑ์ผ่าน** กดปุ่มแล้ว
- ไฟล์ขึ้นไปบน Storage จริง (เห็นใน Firebase Console)
- แถวใน `api_queue.db` มี `audio_cloud_path` และ `audio_uploaded_at`
- กดซ้ำปุ่มเดิม ระบบบอกว่า "อัปโหลดแล้ว" ไม่อัปซ้ำ

### งานที่ 5 — ปรับหน้าจอให้เภสัชกรเห็นสถานะ

ในรายการไฟล์ที่ `recorder.py` คอลัมน์ขวา

- ไฟล์ที่ยังไม่อัปโหลด → ปุ่ม "อัปโหลด Cloud"
- ไฟล์ที่อัปโหลดแล้ว → ป้าย "อยู่บน Cloud แล้ว" + วันเวลา และ**ซ่อนปุ่ม**
- ระหว่างอัปโหลด → `st.spinner` เพราะไฟล์ใหญ่อาจใช้เวลาหลายวินาที

---

## 4. เรื่องที่ต้องคุยกับเจ้าของโครงงานก่อนเริ่ม

**อย่าข้ามส่วนนี้** ข้อมูลที่จะอัปโหลดคือเสียงบทสนทนาผู้ป่วยจริง

ข้อความที่คนไข้เห็นในหน้าขอความยินยอม (`consent_app/index-popup-scenes.html`) ระบุไว้ว่า

> "เพื่อรวบรวมข้อมูลประกอบการดำเนินโครงงานของนักศึกษามหาวิทยาลัยกรุงเทพ"
> "แปลงเสียงเป็นข้อความ บันทึกบทสนทนาเป็นเวชระเบียนอัตโนมัติ"
> **"เก็บข้อมูลเป็นความลับ ไม่เปิดเผยต่อบุคคลภายนอก"**

**สิ่งที่ไม่มีในข้อความ** การเก็บเสียงไว้ถาวร · ระยะเวลาเก็บ · การนำไปฝึกโมเดล ·
การเก็บบนบริการคลาวด์ของบริษัทภายนอก

เสียงพูดระบุตัวบุคคลได้ และบทสนทนาในร้านยาเป็นข้อมูลสุขภาพ ซึ่งเป็นข้อมูลอ่อนไหวตาม PDPA

**คำถามที่ต้องได้คำตอบก่อนเขียนโค้ด**
1. จะแก้ข้อความ consent ให้ครอบคลุมการเก็บบน cloud และการนำไปฝึกโมเดลหรือไม่
2. เสียงที่เก็บไว้แล้วก่อนหน้านี้ (ยินยอมด้วยข้อความเดิม) จะนำมาใช้ได้หรือไม่
3. จะเก็บบน cloud นานเท่าไร มีกระบวนการลบเมื่อคนไข้ขอหรือไม่

ถ้ายังไม่มีคำตอบ **แนะนำให้ทำงานที่ 1-5 ไว้ก่อนแต่ตั้ง `PHARMALOG_DISABLE_STORAGE=1`**
ระบบจะพร้อมใช้ทันทีที่ได้ข้อสรุป โดยยังไม่มีข้อมูลจริงขึ้น cloud

---

## 5. การตั้งค่าความปลอดภัยฝั่ง Firebase

ต้องทำก่อนมีข้อมูลจริงขึ้นไป

1. **Storage Rules** ตั้งให้ปฏิเสธทุกอย่างจากฝั่ง client
   ระบบเขียนผ่าน service account (Admin SDK) ซึ่งข้าม rules อยู่แล้ว

```
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    match /{allPaths=**} { allow read, write: if false; }
  }
}
```

2. **ห้าม commit `serviceAccountKey.json`** ตรวจแล้วว่า `.gitignore` ครอบไว้แล้ว อย่าเผลอเอาออก
3. **เปิด Object Versioning หรือ Lifecycle rule** ถ้าต้องการลบอัตโนมัติเมื่อครบกำหนด

---

## 6. วิธีทดสอบ

```bash
cd Pharmalog_AI

# 1) ตรวจ bucket (งานที่ 1)
python3 -c "import sys;sys.path.insert(0,'.');from core_api.firebase_config import init_firebase;import firebase_admin;from firebase_admin import storage;init_firebase();b=storage.bucket();print(b.name, b.exists())"

# 2) เปิดระบบ
PHARMALOG_DISABLE_CLOUD=1 PHARMALOG_DISABLE_STORAGE=0 ./start_pharmalog.command

# 3) อัดเสียงสั้น ๆ จากหน้า 8515 (หลังบ้าน) 1 ไฟล์ แล้วกด "อัปโหลด Cloud"

# 4) ตรวจว่าขึ้นไปจริง
python3 -c "
import sys;sys.path.insert(0,'.')
from core_api.firebase_config import init_firebase
import firebase_admin; from firebase_admin import storage
init_firebase()
for b in storage.bucket().list_blobs(prefix='recordings/'):
    print(b.name, b.size, b.metadata)
"

# 5) ตรวจว่าบันทึกสถานะใน DB แล้ว
python3 -c "
import sqlite3
for r in sqlite3.connect('core_api/api_queue.db').execute(
    'select id, audio_filename, audio_cloud_path, audio_uploaded_at from tasks order by rowid desc limit 5'):
    print(r)
"
```

**ทดสอบด้วยไฟล์เสียงทดสอบก่อนเสมอ อย่าใช้เสียงผู้ป่วยจริงในการทดสอบครั้งแรก**
ลบไฟล์ทดสอบออกจาก Storage ให้หมดเมื่อทดสอบเสร็จ

---

## 7. สิ่งที่ห้ามทำ

| ห้าม | เหตุผล |
|---|---|
| ทำให้อัปโหลดอัตโนมัติ | ขัดกับ §3.9 ของเล่มและหลักการขอความยินยอม |
| แก้ `core_api/main.py` เส้นทางเดิม | เป็นท่อถอดเสียง/สรุป EMR ให้เพิ่ม endpoint ใหม่เท่านั้น |
| ลบส่วนที่ลบไฟล์ใน `main.py:174` | เป็นสำเนาของ Core API คนละตัวกับที่ปุ่มใช้ ไม่เกี่ยวกัน |
| commit `serviceAccountKey.json` หรือ `*.wav` | มีใน `.gitignore` แล้ว อย่าเอาออก |
| `git push` | repo นี้มีไฟล์เสียงผู้ป่วยค้างใน history อยู่ ต้องล้างก่อนถึงจะ push ได้ปลอดภัย |

---

## 8. สรุปลำดับงาน

```
งานที่ 1  ยืนยันชื่อ bucket                    10 นาที   ทำก่อนเสมอ
งานที่ 2  แยกสวิตช์ Storage ออกจาก Firestore   30 นาที
งานที่ 3  ตั้งชื่อไฟล์ + metadata               45 นาที
งานที่ 4  บันทึกสถานะ + endpoint ใหม่          1.5 ชม.
งานที่ 5  ปรับหน้าจอแสดงสถานะ                  45 นาที
                                     รวมประมาณ 4 ชั่วโมง
```

ถ้าเวลาจำกัด **งานที่ 1 + 2 อย่างเดียวก็ทำให้ปุ่มเดิมใช้งานได้แล้ว** (ประมาณ 40 นาที)
งานที่ 3-5 เป็นการทำให้ตรวจสอบย้อนหลังได้และใช้งานสะดวกขึ้น
