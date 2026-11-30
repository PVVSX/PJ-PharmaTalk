# -*- coding: utf-8 -*-
"""
ถ่ายภาพหน้าจอ 4 หน้าสำหรับเล่มรายงาน (รูป 4.1-4.4) ด้วย Chrome headless -> docs/screens/
ใช้เคสสาธิตที่แต่งขึ้นเอง (ไม่ใช่บทสนทนาจริง) ใส่ชั่วคราวใน core_api/api_queue.db แล้วลบทิ้งตอนท้าย
ปิด Cloud เสมอ ไม่ใช้เสียงจริง
"""
import json, os, socket, subprocess, sys, time, urllib.request
from pathlib import Path
os.environ["PHARMALOG_DISABLE_CLOUD"] = "1"
os.environ["PHARMALOG_STT_ENGINE"] = "realtime"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "core_api"))
OUT = ROOT / "docs" / "screens"; OUT.mkdir(parents=True, exist_ok=True)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
TASK_ID = "demo0000-screenshot-0001"

def busy(p):
    with socket.socket() as s: return s.connect_ex(("127.0.0.1", p)) == 0
bad = [p for p in (8500, 8080, 8501, 8515) if busy(p)]
if bad: sys.exit(f"พอร์ต {bad} ถูกใช้อยู่ — ปิดระบบที่เปิดค้างก่อน")
assert os.path.exists(CHROME), "ไม่พบ Google Chrome"

from database import SessionLocal, TaskTracker, utcnow
DIALOGUE = ("เภสัชกร: สวัสดีค่ะ วันนี้เป็นอะไรมาคะ\nผู้ป่วย: ปวดฟันกรามล่างซ้ายมาสองวันแล้วครับ เหงือกบวมนิดหน่อย\n"
            "เภสัชกร: มีไข้หรือแพ้ยาอะไรไหมคะ\nผู้ป่วย: ไม่มีไข้ครับ แพ้ไอบูโพรเฟน ตาบวมทุกครั้ง\n"
            "เภสัชกร: มีโรคประจำตัวหรือกินยาอะไรอยู่ไหมคะ\nผู้ป่วย: ความดันสูงครับ กินแอมโลดิพีนห้ามิลลิกรัมทุกเช้า\n"
            "เภสัชกร: งั้นให้พาราเซตามอลห้าร้อยมิลลิกรัม ครั้งละหนึ่งเม็ด ทุกหกชั่วโมงเวลาปวดค่ะ ถ้าไม่ดีขึ้นใน 3 วัน ให้ไปพบทันตแพทย์นะคะ")
EMR = {
    "บทสนทนาที่จัดเรียงแล้ว": DIALOGUE,
    "ประวัติการแพ้ยา": "ไอบูโพรเฟน (ตาบวม)",
    "โรคประจำตัว": "ความดันโลหิตสูง",
    "ประวัติการจ่ายยา": "แอมโลดิพีน 5 มก. ทุกเช้า (ยาประจำ)",
    "บันทึกทางการแพทย์": "ปวดฟันกรามล่างซ้าย 2 วัน เหงือกบวมเล็กน้อย ไม่มีไข้",
    "คำแนะนำจากเภสัช": "พาราเซตามอล 500 มก. ครั้งละ 1 เม็ด ทุก 6 ชั่วโมงเมื่อปวด หากไม่ดีขึ้นใน 3 วันให้พบทันตแพทย์",
    "ข้อควรระวังด้านความปลอดภัยของยา": "-",
    "_meta": {"model": "openai/gpt-oss-120b", "elapsed_s": 6.2, "warnings": []},
}
RAW = " ".join(l.split(": ", 1)[1] for l in DIALOGUE.splitlines())

def seed():
    now = utcnow()
    with SessionLocal() as db:
        db.query(TaskTracker).filter(TaskTracker.id == TASK_ID).delete()
        db.add(TaskTracker(id=TASK_ID, status="COMPLETED", stt_text=RAW, raw_stt_text=RAW, emr_json=json.dumps(EMR, ensure_ascii=False),
                           stt_meta=json.dumps({"engine": "realtime", "model": "typhoon-ai/typhoon-asr-realtime", "elapsed_s": 1.1, "duration_s": 150, "changes": [], "segments": []}),
                           source="pharmacist", audio_filename="demo.wav", created_at=now, updated_at=now))
        db.commit()
def unseed():
    with SessionLocal() as db:
        db.query(TaskTracker).filter(TaskTracker.id == TASK_ID).delete(); db.commit()

procs = []
def sp(cmd, log, cwd=ROOT):
    f = open(ROOT / "logs" / log, "w"); procs.append(subprocess.Popen(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT))
import asyncio, base64
def _cdp_all(jobs):
    """jobs = [(url, filename, w, h, wait_s, js_or_None)] — Chrome headless + DevTools protocol (รอจริง ไม่ใช้ virtual time)"""
    from tornado.websocket import websocket_connect
    import urllib.request as ur
    chrome = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "--remote-debugging-port=9333",
                               "--user-data-dir=/tmp/pl_chrome_cdp", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    async def run():
        wsurl = None
        for _ in range(60):
            try:
                tabs = json.loads(ur.urlopen("http://127.0.0.1:9333/json/list", timeout=2).read())
                wsurl = next(t["webSocketDebuggerUrl"] for t in tabs if t.get("type") == "page"); break
            except Exception: await asyncio.sleep(1)
        assert wsurl, "Chrome DevTools ไม่ตอบ"
        ws = await websocket_connect(wsurl, max_message_size=200 * 1024 * 1024)
        n = [0]
        async def call(method, **params):
            n[0] += 1; i = n[0]
            await ws.write_message(json.dumps({"id": i, "method": method, "params": params}))
            while True:
                m = json.loads(await ws.read_message())
                if m.get("id") == i: return m.get("result", {})
        await call("Page.enable")
        for url, name, w, h, wait_s, js in jobs:
            out = OUT / name
            if out.exists(): out.unlink()
            await call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False)
            await call("Page.navigate", url=url); await asyncio.sleep(wait_s)
            if js: await call("Runtime.evaluate", expression=js); await asyncio.sleep(2.5)
            r = await call("Page.captureScreenshot", format="png")
            out.write_bytes(base64.b64decode(r["data"]))
            print(name, "OK" if out.stat().st_size > 5000 else "FAILED", out.stat().st_size, flush=True)
        ws.close()
    try: asyncio.run(run())
    finally: chrome.terminate()

JS_CONSENT = "(()=>{const b=[...document.querySelectorAll('button,a,div[role=button]')].find(e=>(e.innerText||'').includes('ข้ามไป')); if(b){b.click(); return 'clicked'} return 'nobutton'})()"

try:
    seed()
    sp([sys.executable, "api.py"], "shot_api.log")
    sp([sys.executable, "main.py"], "shot_core.log", cwd=ROOT / "core_api")
    sp([sys.executable, "-m", "streamlit", "run", "pharmacist_app.py", "--server.address", "127.0.0.1", "--server.port", "8501", "--server.headless", "true"], "shot_ph.log")
    sp([sys.executable, "-m", "streamlit", "run", "unified_app/app.py", "--server.address", "127.0.0.1", "--server.port", "8515", "--server.headless", "true"], "shot_uni.log")
    for _ in range(120):
        try:
            if json.loads(urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=3).read()).get("asr_loaded"): break
        except Exception: pass
        time.sleep(2)
    time.sleep(8)
    _cdp_all([("http://127.0.0.1:8500", "fig_4_1_consent.png", 1280, 800, 6, JS_CONSENT),
              ("http://127.0.0.1:8501", "fig_4_2_pharmacist.png", 1440, 900, 14, None),
              ("http://127.0.0.1:8515/emr", "fig_4_3_review.png", 1440, 1100, 16, None),
              ("http://127.0.0.1:8515", "fig_4_4_backoffice.png", 1440, 900, 14, None)])
finally:
    for p in procs: p.terminate()
    time.sleep(2); unseed(); print("SHOTS_DONE", flush=True)
