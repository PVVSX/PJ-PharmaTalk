# -*- coding: utf-8 -*-
"""Realtime: ตัดช่วง ≤25 วินาที เทียบกับถอดทั้งไฟล์ (เฉพาะไฟล์ ≤130 วินาทีใน 22 ไฟล์) -> logs/compare/whole_vs_chunk.json  ปิด Cloud เสมอ"""
import os, sys, json, time
from pathlib import Path
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
import soundfile as sf
from stt_compare import pairs, read_gt, cer
EXCL = ("2025-10-13_10-30-58", "2025-10-10_11-24-57", "2025-10-13_16-19-36")
ps = [(g, a) for g, a in pairs() if not any(e in str(a) for e in EXCL) and sf.info(str(a)).duration <= 130]
print(len(ps), "files <=130s", flush=True)
from unified_app.modules.stt_typhoon import TyphoonASRRecognizer, _hyp_text, _clean
rt = TyphoonASRRecognizer(engine="realtime"); assert rt.load_model(), rt.load_error
rows = []
for g, a in ps:
    ref = read_gt(g)
    d = rt.transcribe_detailed(a, apply_dictionary=False)
    t0 = time.time(); out = rt.model.transcribe([str(a)], batch_size=1, verbose=False)
    if isinstance(out, tuple): out = out[0]
    whole = _hyp_text(out[0]) if out else ""
    r = {"file": Path(a).name, "dur": round(sf.info(str(a)).duration), "chunked": cer(d["raw_text"], ref),
         "whole_clean": cer(_clean(whole), ref), "whole_rawtext": cer(whole, ref), "whole_s": round(time.time() - t0, 2)}
    rows.append(r); print(r, flush=True)
m = lambda k: round(100 * sum(x[k] for x in rows) / len(rows), 2)
res = {"n": len(rows), "chunked_mean": m("chunked"), "whole_clean_mean": m("whole_clean"), "whole_rawtext_mean": m("whole_rawtext"), "rows": rows}
(ROOT / "logs" / "compare" / "whole_vs_chunk.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("RESULT", {k: v for k, v in res.items() if k != "rows"}, flush=True); print("WVC_DONE")
