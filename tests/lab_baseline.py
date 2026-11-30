# -*- coding: utf-8 -*-
"""Baseline วัดผลด้วยวิธีของ lab/pipeline.py (ไม่แก้ไฟล์ใดๆ ของ lab หรือระบบ)
  Realtime : lab.run_raw_typhoon        (บีบช่วงเงียบ >1.2s -> 0.4s, ถอดทั้งไฟล์, NeMo บน MPS ถ้ามี)
  Whisper  : lab.run_raw_typhoon_large  (บีบช่วงเงียบ, HF pipeline chunk 30s/stride 4s, no_repeat_ngram 4, rep_penalty 1.15, CPU fp32 ตามค่า lab)
เฉลย/ตัวทำให้เป็นมาตรฐาน/CER ใช้ของ tests/stt_compare.py เดียวกับรอบก่อน  ผลลง logs/compare/lab_baseline/{RT,WH}.jsonl (ทำต่อจากเดิมได้)
รัน: PHARMALOG_DISABLE_CLOUD=1 python tests/lab_baseline.py [--models RT WH] [--limit N]"""
import argparse, json, os, sys, time
from pathlib import Path
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests")); sys.path.insert(0, str(ROOT / "lab"))
OUT = ROOT / "logs" / "compare" / "lab_baseline"; OUT.mkdir(parents=True, exist_ok=True)
from stt_compare import norm, read_gt, pairs
sys.path.insert(0, str(ROOT / "tests")); from whisper_ablation import sdi
import pipeline as lab   # lab/pipeline.py

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--models", nargs="+", default=["RT", "WH"]); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
    EXCL = ("2025-10-13_10-30-58", "2025-10-10_11-24-57", "2025-10-13_16-19-36")   # เฉลยไม่ครบ (เกณฑ์กำหนดไว้ก่อน: ทั้งสองโมเดลถอดยาวกว่าเฉลย >1.4 เท่า)
    files = [x for x in pairs() if not any(e in str(x[1]) for e in EXCL)][: a.limit or None]
    logf = open(OUT / "progress.txt", "a", encoding="utf-8")
    def log(s): s = time.strftime("%H:%M:%S ") + s; print(s, flush=True); logf.write(s + "\n"); logf.flush()
    fn = {"RT": lab.run_raw_typhoon, "WH": lab.run_raw_typhoon_large}
    log(f"{len(files)} files; models {a.models}")
    for m in a.models:
        path = OUT / f"{m}.jsonl"
        done = {json.loads(l)["file"] for l in path.read_text(encoding="utf-8").splitlines()} if path.exists() else set()
        for gt, wav in files:
            nm = Path(wav).name
            if nm in done: continue
            audio = Path(wav).read_bytes(); t0 = time.time()
            raw, lat = fn[m](audio)
            try: dic, _ = lab.apply_pharmacy_dictionary(raw)
            except Exception: dic = raw
            ref = norm(read_gt(gt)); row = dict(model=m, file=nm, elapsed=round(time.time() - t0, 1), ref_len=len(ref), text=raw)
            for tag, txt in (("raw", raw), ("dict", dic)):
                h = norm(txt); S, D, I = sdi(h, ref); row[tag] = dict(S=S, D=D, I=I, hyp_len=len(h), cer=round((S + D + I) / max(1, len(ref)), 4))
            with open(path, "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
            log(f"{m} {nm} CER raw {row['raw']['cer']:.3f} dict {row['dict']['cer']:.3f} S{row['raw']['S']} D{row['raw']['D']} I{row['raw']['I']} {row['elapsed']}s")
    log("DONE")
if __name__ == "__main__": main()
