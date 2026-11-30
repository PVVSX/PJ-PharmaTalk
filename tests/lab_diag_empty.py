# -*- coding: utf-8 -*-
"""ตรวจว่าทำไม Realtime ตามวิธีของ lab ถอดไม่ออกในบางไฟล์ (อ่านอย่างเดียว ไม่แก้ระบบ) -> logs/compare/lab_baseline/diag_empty.txt"""
import os, sys, tempfile, time
from pathlib import Path
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests")); sys.path.insert(0, str(ROOT / "lab"))
import numpy as np, soundfile as sf
from stt_compare import pairs
import pipeline as lab
BAD = ["2025-10-14_09-30-39", "2025-10-15_15-26-13", "2025-10-10_15-52-05"]; CTRL = ["2025-10-13_13-03-27"]
out = open(ROOT / "logs/compare/lab_baseline/diag_empty.txt", "a", encoding="utf-8")
def P(*a):
    s = " ".join(map(str, a)); print(s, flush=True); out.write(s + "\n"); out.flush()
P("=== diag", time.strftime("%Y-%m-%d %H:%M:%S"))
rec = lab.get_typhoon_recognizer()
def tr(b):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as t: t.write(b); p = t.name
    try: return rec.transcribe(p)
    finally: os.remove(p)
for gt, wav in pairs():
    if not any(k in str(wav) for k in BAD + CTRL): continue
    b = Path(wav).read_bytes(); info = sf.info(wav); y, sr = sf.read(wav)
    mono = y if y.ndim == 1 else y.mean(axis=1)
    P(f"\n{Path(wav).name} {'BAD' if any(k in wav for k in BAD) else 'CTRL'} dur={info.duration:.0f}s sr={info.samplerate} ch={info.channels} subtype={info.subtype} peak={np.abs(mono).max():.3f} rms={np.sqrt((mono**2).mean()):.4f}")
    cb, dropped = lab.compress_long_silences(b); cinfo = sf.info(__import__('io').BytesIO(cb))
    P(f"  compress: removed {dropped}s -> {cinfo.duration:.0f}s, changed={cb is not b}")
    for tag, data in (("original", b), ("compressed", cb)):
        t0 = time.time(); txt = tr(data); P(f"  {tag:10s}: {len(txt)} chars in {time.time()-t0:.1f}s | {txt[:70]!r}")
P("=== done")
