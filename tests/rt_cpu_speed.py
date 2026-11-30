# -*- coding: utf-8 -*-
"""วัด Realtime บน CPU (ตัดช่วงแบบเดียวกับระบบจริง/arm RC) กับ 22 ไฟล์ -> logs/compare/ablation/RC_cpu.jsonl  ปิด Cloud เสมอ"""
import os, sys, time
from pathlib import Path
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
import whisper_ablation as wa
from stt_compare import pairs
EXCL = ("2025-10-13_10-30-58", "2025-10-10_11-24-57", "2025-10-13_16-19-36")
files = [x for x in pairs() if not any(e in str(x[1]) for e in EXCL)]
from unified_app.modules.stt_typhoon import TyphoonASRRecognizer
rec = TyphoonASRRecognizer(engine="realtime"); assert rec.load_model(), rec.load_error
rec.model = rec.model.to("cpu"); rec.device = "cpu"
import torch; torch.set_num_threads(os.cpu_count() or 8)
logf = open(wa.OUT / "progress.txt", "a", encoding="utf-8")
def log(*x): s = time.strftime("%H:%M:%S ") + " ".join(map(str, x)); print(s, flush=True); logf.write(s + "\n"); logf.flush()
log(f"RC on CPU: {len(files)} files, device={rec.device}")
wa.run_arm("RC", files, {"realtime": rec}, "_cpu", log)
log("RC_cpu DONE")
