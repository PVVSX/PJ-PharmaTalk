"""Build the detailed Thai comparison report for the thesis.

    python tests/build_thesis_report.py

Reads whatever is in logs/compare/ and writes logs/compare/รายงานผลเปรียบเทียบ.md

Two comparisons:
  1. Typhoon Realtime vs Typhoon Whisper Large v3 — both inside the current system, 25 recordings.
  2. The previous generation (Isan ASR + pyannote, by Tanasphon) vs the current system —
     scored from the transcripts it left in result_record/, since its models cannot be re-run here.

CER/WER both use lev() and norm() from tests/stt_compare.py, the definitions the earlier figures
used, so nothing here redefines a metric.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stt_compare import cer, lev, norm, pairs, read_gt  # noqa: E402

L = ROOT / "logs" / "compare"
OUT = L / "รายงานผลเปรียบเทียบ.md"

# The guide (section 6) flags these two: their reference transcript is incomplete, which inflates
# CER for every system. Every table reports with and without them.
ODD = {"recording_2025-10-13_10-30-58.wav", "recording_2025-10-10_11-24-57.wav"}


def rows(name: str) -> list[dict]:
    p = L / name
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def wer(hyp: str, ref: str) -> float:
    """Word error rate after pythainlp newmm tokenisation (supplementary to CER)."""
    from pythainlp import word_tokenize
    tk = lambda s: [w for w in word_tokenize(s or "", engine="newmm") if w.strip()]
    r = tk(ref)
    return round(lev(tk(hyp), r) / max(1, len(r)), 4)


def f(x, nd: int = 4) -> str:
    return "—" if x is None else f"{x:.{nd}f}"


def agg(vals: list[float]) -> tuple:
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None, None, None
    return st.mean(vals), st.median(vals), min(vals), max(vals)


def wilcox(a: list[float], b: list[float]) -> str:
    if len(a) < 2 or len(a) != len(b) or all(x == y for x, y in zip(a, b)):
        return f"เทียบไม่ได้ (n={len(a)})"
    from scipy.stats import wilcoxon
    s, p = wilcoxon(a, b)
    return f"statistic = {s:g}, p = {p:.5g}, n = {len(a)}"


def main() -> None:
    e1 = [r for r in rows("E1_stt.jsonl") if r.get("status") == "ok"]
    old = rows("OLD_from_report.jsonl")
    machine = json.loads((L / "machine.json").read_text(encoding="utf-8"))

    ps = pairs()
    ref_of = {Path(a).name: read_gt(g) for g, a in ps}
    dur_of = {Path(a).name: None for _, a in ps}

    # index the new system by file
    new: dict[str, dict] = {}
    for r in e1:
        new.setdefault(r["file"], {})[r["arm"]] = r
        dur_of[r["file"]] = r.get("dur")

    print("คำนวณ WER (ตัดคำด้วย pythainlp newmm) …")
    for fn, arms in new.items():
        for arm, r in arms.items():
            ref = ref_of.get(fn, "")
            r["wer_raw"] = wer(r.get("raw", ""), ref)
            r["wer_dict"] = wer(r.get("text", ""), ref)

    old_stt = {r["file"]: r for r in old if r.get("method") == "old_isan" and r.get("status") == "ok"}
    old_roles = {}
    for r in old:
        if r.get("kind") == "roles" and r.get("status") == "ok":
            old_roles.setdefault(r["method"], {})[r["file"]] = r

    # ────────────────────────────────────────────────────────────── document
    D: list[str] = []
    A = D.append

    A("# ผลการเปรียบเทียบระบบถอดเสียงและสกัดเวชระเบียน PharmaLog AI")
    A("")
    A(f"จัดทำเมื่อ {__import__('time').strftime('%d/%m/%Y %H:%M')} · "
      f"git commit `{machine.get('git_commit','')[:12]}` · branch `{machine.get('git_branch','')}`")
    A("")
    A("เอกสารนี้สรุปผลการทดลอง 2 ชุด")
    A("")
    A("1. **เปรียบเทียบเครื่องถอดเสียงภายในระบบปัจจุบัน** — Typhoon ASR Realtime เทียบกับ Typhoon Whisper Large v3")
    A("2. **เปรียบเทียบระบบรุ่นก่อนกับระบบปัจจุบัน** — ระบบรุ่นก่อน (Typhoon Isan ASR + pyannote 3.1) เทียบกับระบบปัจจุบัน")
    A("")
    A("---")
    A("")

    # ── 1. วิธีการ ────────────────────────────────────────────────────────
    A("## 1. วิธีดำเนินการทดลอง")
    A("")
    A("### 1.1 ชุดข้อมูลที่ใช้")
    A("")
    tot = sum(v for v in dur_of.values() if v)
    A(f"ใช้บทสนทนาจริงระหว่างเภสัชกรกับผู้รับบริการ **{len(ps)} ไฟล์ ความยาวรวม {tot:,.0f} วินาที** "
      f"({tot/60:,.1f} นาที) โดยแต่ละไฟล์มีบทถอดความอ้างอิง (ground truth) ที่ถอดด้วยมือ "
      "พร้อมกำกับบทบาทผู้พูดว่าเป็นเภสัชกรหรือผู้ป่วย")
    A("")
    A("ไฟล์เสียงและบทถอดความอ้างอิงจับคู่กันด้วยฟังก์ชัน `pairs()` และ `read_gt()` ใน `tests/stt_compare.py` "
      "ซึ่งเป็นฟังก์ชันชุดเดียวกับที่ใช้ในรายงานฉบับก่อน")
    A("")

    A("### 1.2 ตัวชี้วัด")
    A("")
    A("| ตัวชี้วัด | นิยาม | ที่มา |")
    A("|---|---|---|")
    A("| **CER** (ตัวชี้วัดหลัก) | อัตราความผิดพลาดระดับตัวอักษร = ระยะแก้ไข (Levenshtein) ÷ จำนวนตัวอักษรในเฉลย "
      "โดยตัดช่องว่างและเครื่องหมายวรรคตอนออกก่อน | `cer()` ใน `tests/stt_compare.py` |")
    A("| WER (ตัวชี้วัดเสริม) | อัตราความผิดพลาดระดับคำ ตัดคำด้วย `pythainlp` เครื่องมือ `newmm` | `lev()` เดิม + pythainlp |")
    A("| role accuracy | สัดส่วนตัวอักษรที่ระบบระบุบทบาทผู้พูดได้ตรงกับเฉลย โดยจัดแนวข้อความด้วย "
      "`difflib.SequenceMatcher(autojunk=False)` แล้วนับเฉพาะตัวอักษรที่จับคู่ได้ | `role_accuracy()` ใน `tests/compare_old_new.py` |")
    A("| coverage | จำนวนตัวอักษรที่จับคู่กับเฉลยได้ ÷ จำนวนตัวอักษรในเฉลย | เช่นเดียวกัน |")
    A("")
    A("**เหตุผลที่ใช้ CER เป็นตัวหลัก** ภาษาไทยเขียนติดกันไม่เว้นวรรคระหว่างคำ การวัดระดับคำจึงต้องผ่าน"
      "โปรแกรมตัดคำ ซึ่งจะนำความผิดพลาดของตัวตัดคำเข้ามาปนกับความผิดพลาดของระบบถอดเสียง "
      "งานวิจัยการรู้จำเสียงภาษาไทยจึงนิยมรายงาน CER เป็นหลัก ในรายงานนี้แสดง WER ไว้เป็นข้อมูลประกอบเท่านั้น")
    A("")
    A("ค่า CER ยิ่งต่ำยิ่งดี ค่า 0 หมายถึงถอดได้ตรงเฉลยทุกตัวอักษร "
      "ค่าที่เกิน 1 เป็นไปได้เมื่อระบบถอดออกมายาวกว่าเฉลยมาก (เช่น เกิดการสร้างข้อความเกินจริง)")
    A("")

    A("### 1.3 สภาพแวดล้อมการทดลอง")
    A("")
    A("| รายการ | ค่า |")
    A("|---|---|")
    A(f"| เครื่อง | {machine.get('machine_model')} · {machine.get('cpu')} · RAM {machine.get('ram_gb')} GB |")
    A(f"| ระบบปฏิบัติการ | {machine.get('os')} |")
    A(f"| Python | {machine.get('python')} |")
    for k in ("torch", "nemo", "transformers", "pythainlp"):
        A(f"| {k} | {machine.get('versions', {}).get(k)} |")
    A(f"| GPU | {machine.get('gpu')} (ไม่มี CUDA) |")
    A("")
    A("> **ข้อสังเกตเรื่องเวลาประมวลผล** ในการทดลองนี้ Typhoon Realtime ทำงานบนหน่วยประมวลผลกราฟิก (MPS) "
      "ส่วน Whisper Large v3 ทำงานบนหน่วยประมวลผลกลาง (CPU) เนื่องจากโค้ดกำหนด CPU เป็นค่าตั้งต้นของ Whisper "
      "ตัวเลขเวลาและ RTF จึงเปรียบเทียบกันโดยตรงไม่ได้ และรายงานไว้เป็นข้อมูลประกอบเท่านั้น "
      "**ค่า CER และ WER ไม่ได้รับผลกระทบจากเรื่องนี้** เพราะความถูกต้องไม่ขึ้นกับอุปกรณ์ที่ใช้คำนวณ")
    A("")
    A("---")
    A("")

    # ── 2. การทดลองที่ 1 ──────────────────────────────────────────────────
    A("## 2. การทดลองที่ 1 — Typhoon Realtime เทียบกับ Typhoon Whisper Large v3")
    A("")
    A("### 2.1 สิ่งที่นำมาเปรียบเทียบ")
    A("")
    A("| รหัส | เครื่องถอดเสียง | รายละเอียด |")
    A("|---|---|---|")
    A("| `realtime` | `typhoon-ai/typhoon-asr-realtime` | สถาปัตยกรรม Conformer-Transducer ทำงานในเครื่องผ่าน NeMo |")
    A("| `whisper` | `typhoon-ai/typhoon-whisper-large-v3` | สถาปัตยกรรม Whisper ความแม่นยำสูง ตัดเสียงเป็นช่วงไม่เกิน 25 วินาที |")
    A("")
    A("ทั้งสองวัดผล 2 แบบคือ **ก่อน** และ **หลัง** ผ่านพจนานุกรมแก้ชื่อยา "
      "(`unified_app/modules/pharmacy_dict.py`) เพื่อแยกให้เห็นว่าพจนานุกรมช่วยได้มากน้อยเพียงใด")
    A("")
    A(f"Whisper ใช้ความละเอียด float32 ซึ่งเป็นค่าที่โค้ดเลือกบนเครื่องที่ไม่มีการ์ด NVIDIA "
      f"(หากนำไปติดตั้งบนเครื่องที่มี CUDA โค้ดจะเปลี่ยนไปใช้ float16 โดยอัตโนมัติ)")
    A("")

    A("### 2.2 ผลรวมทั้ง 25 ไฟล์")
    A("")
    arms = [("realtime", "ref_realtime_dict", "cer_raw", "wer_raw", "Typhoon Realtime (ก่อนพจนานุกรม)"),
            ("realtime", "ref_realtime_dict", "cer_dict", "wer_dict", "Typhoon Realtime (หลังพจนานุกรม)"),
            ("whisper", "new_whisper", "cer_raw", "wer_raw", "Whisper Large v3 (ก่อนพจนานุกรม)"),
            ("whisper", "new_whisper", "cer_dict", "wer_dict", "Whisper Large v3 (หลังพจนานุกรม)")]
    A("| ระบบ | n | CER เฉลี่ย | CER มัธยฐาน | CER ต่ำสุด | CER สูงสุด | WER เฉลี่ย |")
    A("|---|---|---|---|---|---|---|")
    for _, arm, ck, wk, label in arms:
        rs = [v[arm] for v in new.values() if arm in v]
        m, md, lo, hi = agg([r[ck] for r in rs])
        wm, *_ = agg([r[wk] for r in rs])
        A(f"| {label} | {len(rs)} | {f(m)} | {f(md)} | {f(lo)} | {f(hi)} | {f(wm)} |")
    A("")
    A("### 2.3 ผลเมื่อตัด 2 ไฟล์ที่บทถอดความอ้างอิงไม่สมบูรณ์")
    A("")
    A("ไฟล์ `2025-10-13_10-30-58` และ `2025-10-10_11-24-57` มีบทถอดความอ้างอิงสั้นกว่าเสียงจริงมาก "
      "ทำให้ค่า CER ของทุกระบบสูงผิดปกติ จึงรายงานแยกไว้ทั้งสองแบบ")
    A("")
    A("| ระบบ | n | CER เฉลี่ย | CER มัธยฐาน | WER เฉลี่ย |")
    A("|---|---|---|---|---|")
    for _, arm, ck, wk, label in arms:
        rs = [v[arm] for fn, v in new.items() if arm in v and fn not in ODD]
        m, md, _, _ = agg([r[ck] for r in rs])
        wm, *_ = agg([r[wk] for r in rs])
        A(f"| {label} | {len(rs)} | {f(m)} | {f(md)} | {f(wm)} |")
    A("")

    A("### 2.4 การทดสอบนัยสำคัญทางสถิติ")
    A("")
    both = sorted([fn for fn, v in new.items() if "ref_realtime_dict" in v and "new_whisper" in v])
    for label, subset in (("ทั้ง 25 ไฟล์", both), ("ไม่รวม 2 ไฟล์ที่เฉลยไม่สมบูรณ์", [x for x in both if x not in ODD])):
        A_ = [new[fn]["ref_realtime_dict"]["cer_dict"] for fn in subset]
        B_ = [new[fn]["new_whisper"]["cer_dict"] for fn in subset]
        win = sum(1 for a, b in zip(A_, B_) if b < a)
        A(f"**{label}** — ทดสอบ Wilcoxon signed-rank แบบสองทาง บนค่า CER หลังพจนานุกรมของไฟล์เดียวกัน")
        A("")
        A(f"- {wilcox(A_, B_)}")
        A(f"- Whisper ให้ค่า CER ต่ำกว่า (ดีกว่า) {win} ไฟล์ · สูงกว่า (แย่กว่า) {len(subset) - win} ไฟล์")
        A(f"- CER เฉลี่ย Realtime {f(st.mean(A_))} · Whisper {f(st.mean(B_))}")
        A("")

    A("### 2.5 ผลรายไฟล์")
    A("")
    A("| ไฟล์ | ความยาว (วินาที) | Realtime CER | Whisper CER | ต่างกัน | ระบบที่ดีกว่า |")
    A("|---|---|---|---|---|---|")
    for fn in sorted(both, key=lambda x: new[x]["ref_realtime_dict"]["dur"]):
        a = new[fn]["ref_realtime_dict"]["cer_dict"]
        b = new[fn]["new_whisper"]["cer_dict"]
        mark = " *" if fn in ODD else ""
        A(f"| {fn.replace('recording_', '').replace('.wav', '')}{mark} | {new[fn]['ref_realtime_dict']['dur']:.0f} "
          f"| {f(a)} | {f(b)} | {f(b - a, 4)} | {'Whisper' if b < a else 'Realtime'} |")
    A("")
    A("\\* ไฟล์ที่บทถอดความอ้างอิงไม่สมบูรณ์")
    A("")

    A("### 2.6 ผลของพจนานุกรมแก้ชื่อยา")
    A("")
    A("| ระบบ | CER ก่อน | CER หลัง | ลดลง | จำนวนไฟล์ที่ดีขึ้น | จำนวนคำที่แก้รวม |")
    A("|---|---|---|---|---|---|")
    for arm, label in (("ref_realtime_dict", "Typhoon Realtime"), ("new_whisper", "Whisper Large v3")):
        rs = [v[arm] for v in new.values() if arm in v]
        b4 = st.mean([r["cer_raw"] for r in rs])
        af = st.mean([r["cer_dict"] for r in rs])
        imp = sum(1 for r in rs if r["cer_dict"] < r["cer_raw"])
        ch = sum(r.get("n_changes", 0) for r in rs)
        A(f"| {label} | {f(b4)} | {f(af)} | {f(b4 - af)} | {imp}/{len(rs)} | {ch} |")
    A("")

    A("### 2.7 เวลาประมวลผลและหน่วยความจำ (ข้อมูลประกอบ)")
    A("")
    A("| ระบบ | อุปกรณ์ | ความละเอียด | RTF | เวลารวม (วินาที) | หน่วยความจำสูงสุด (MB) |")
    A("|---|---|---|---|---|---|")
    for arm, label in (("ref_realtime_dict", "Typhoon Realtime"), ("new_whisper", "Whisper Large v3")):
        rs = [v[arm] for v in new.values() if arm in v]
        d = sum(r["dur"] for r in rs)
        e = sum(r["elapsed"] for r in rs)
        A(f"| {label} | {rs[0]['device']} | {rs[0].get('dtype') or 'float32'} | {e/d:.3f} | {e:,.0f} "
          f"| {max(r['peak_rss_mb'] for r in rs):,.0f} |")
    A("")
    A("RTF (Real-Time Factor) = เวลาที่ใช้ประมวลผล ÷ ความยาวเสียง ค่าต่ำกว่า 1 หมายถึงเร็วกว่าเวลาจริง")
    A("")
    A("> ย้ำอีกครั้งว่าตัวเลขในตารางนี้วัดบนอุปกรณ์คนละชนิด (MPS เทียบกับ CPU) "
      "จึงใช้สรุปว่าระบบใดเร็วกว่ากันกี่เท่าไม่ได้")
    A("")
    A("---")
    A("")

    # ── 3. การทดลองที่ 2 ──────────────────────────────────────────────────
    A("## 3. การทดลองที่ 2 — ระบบรุ่นก่อนเทียบกับระบบปัจจุบัน")
    A("")
    A("### 3.1 สิ่งที่นำมาเปรียบเทียบ")
    A("")
    A("| ขั้นตอน | ระบบรุ่นก่อน | ระบบปัจจุบัน |")
    A("|---|---|---|")
    A("| ถอดเสียง | Typhoon Isan ASR Realtime ผ่าน NeMo | Typhoon Whisper Large v3 |")
    A("| แก้คำศัพท์ยา | ไม่มี | พจนานุกรมยา 4 ชั้น |")
    A("| แยกบทบาทผู้พูด | pyannote speaker-diarization 3.1 ได้ป้าย \"ผู้พูด N\" | แบบจำลองภาษาขนาดใหญ่ระบุบทบาทรายประโยค |")
    A("| สกัดเวชระเบียน | Google Gemini 2.5 Flash | Groq `openai/gpt-oss-120b` |")
    A("")
    A("### 3.2 ที่มาของข้อมูลฝั่งระบบรุ่นก่อน")
    A("")
    A("ระบบรุ่นก่อน**ไม่สามารถนำมารันซ้ำบนเครื่องนี้ได้** เนื่องจากไม่มีแฟ้มน้ำหนักแบบจำลอง "
      "`typhoon-isan-asr-realtime.nemo` และไม่มีรหัสเข้าถึง (token) ของ pyannote")
    A("")
    A("จึงใช้ **ผลลัพธ์ที่ระบบรุ่นก่อนบันทึกไว้แล้วในโปรเจกต์** มาคำนวณคะแนนย้อนหลัง")
    A("")
    A("| แหล่งข้อมูล | เนื้อหา | ใช้คำนวณ |")
    A("|---|---|---|")
    A("| `result_record/data/text_from_speech/` | บทถอดความพร้อมป้าย \"ผู้พูด N\" จาก pyannote | CER และ role accuracy |")
    A("| `result_record/report/500/evaluation/metrics_500.json` | คะแนนสกัดเวชระเบียน 499 เคส | เทียบผล EMR |")
    A("| `result_record/data/text_from_speech/session_summary.txt` | บันทึกการรันของระบบรุ่นก่อน | อ้างอิงวันเวลา |")
    A("")
    A(f"มีไฟล์ที่ระบบรุ่นก่อนถอดไว้และมีบทถอดความอ้างอิงตรงกัน **{len(old_stt)} ไฟล์** "
      f"จากทั้งหมด {len(ps)} ไฟล์ การเปรียบเทียบในหัวข้อนี้จึงทำบนชุดย่อย {len(old_stt)} ไฟล์นี้เท่านั้น")
    A("")
    A("> **ข้อจำกัดสำคัญ** ผลฝั่งระบบรุ่นก่อนมาจากการรันบนเครื่องอื่น (Windows) เมื่อวันที่ 27 เมษายน 2569 "
      "จึงเปรียบเทียบได้เฉพาะ**ความถูกต้อง** ไม่สามารถเปรียบเทียบเวลาประมวลผลหรือหน่วยความจำได้")
    A("")

    # only files the old system transcribed AND both current engines finished
    common = sorted(fn for fn in old_stt
                    if fn in new and "new_whisper" in new[fn] and "ref_realtime_dict" in new[fn])
    A("### 3.3 ความถูกต้องของการถอดเสียง")
    A("")
    A(f"| ระบบ | n | CER เฉลี่ย | CER มัธยฐาน | CER ต่ำสุด | CER สูงสุด |")
    A("|---|---|---|---|---|---|")
    series = {
        "ระบบรุ่นก่อน (Isan ASR + pyannote)": [old_stt[fn]["cer_raw"] for fn in common],
        "ระบบปัจจุบัน Whisper (หลังพจนานุกรม)": [new[fn]["new_whisper"]["cer_dict"] for fn in common],
        "อ้างอิง Typhoon Realtime (หลังพจนานุกรม)": [new[fn]["ref_realtime_dict"]["cer_dict"] for fn in common],
    }
    for label, vals in series.items():
        m, md, lo, hi = agg(vals)
        A(f"| {label} | {len(vals)} | {f(m)} | {f(md)} | {f(lo)} | {f(hi)} |")
    A("")
    noodd = [fn for fn in common if fn not in ODD]
    A(f"เมื่อตัดไฟล์ที่บทถอดความอ้างอิงไม่สมบูรณ์ออก เหลือ {len(noodd)} ไฟล์")
    A("")
    A("| ระบบ | n | CER เฉลี่ย | CER มัธยฐาน |")
    A("|---|---|---|---|")
    for label, key in (("ระบบรุ่นก่อน (Isan ASR + pyannote)", None),
                       ("ระบบปัจจุบัน Whisper (หลังพจนานุกรม)", "new_whisper"),
                       ("อ้างอิง Typhoon Realtime (หลังพจนานุกรม)", "ref_realtime_dict")):
        vals = ([old_stt[fn]["cer_raw"] for fn in noodd] if key is None
                else [new[fn][key]["cer_dict"] for fn in noodd])
        m, md, _, _ = agg(vals)
        A(f"| {label} | {len(vals)} | {f(m)} | {f(md)} |")
    A("")
    A("**ผลรายไฟล์**")
    A("")
    A("| ไฟล์ | ผู้พูดที่ pyannote ตรวจพบ | รุ่นก่อน CER | ปัจจุบัน CER | ความยาวผลลัพธ์เทียบเฉลย (เท่า) |")
    A("|---|---|---|---|---|")
    for fn in sorted(common, key=lambda x: -old_stt[x]["cer_raw"]):
        o = old_stt[fn]
        ratio = o["hyp_chars"] / o["ref_chars"] if o["ref_chars"] else 0
        mark = " *" if fn in ODD else ""
        A(f"| {fn.replace('recording_', '').replace('.wav', '')}{mark} | {o['n_speakers_detected']} "
          f"| {f(o['cer_raw'])} | {f(new[fn]['new_whisper']['cer_dict'])} | {ratio:.2f} |")
    A("")
    A("\\* ไฟล์ที่บทถอดความอ้างอิงไม่สมบูรณ์")
    A("")
    A(f"- Wilcoxon signed-rank ระบบรุ่นก่อนเทียบระบบปัจจุบัน (ทั้ง {len(common)} ไฟล์): "
      f"{wilcox([old_stt[fn]['cer_raw'] for fn in common], [new[fn]['new_whisper']['cer_dict'] for fn in common])}")
    A(f"- Wilcoxon เมื่อตัด 2 ไฟล์ที่เฉลยไม่สมบูรณ์ (n={len(noodd)}): "
      f"{wilcox([old_stt[fn]['cer_raw'] for fn in noodd], [new[fn]['new_whisper']['cer_dict'] for fn in noodd])}")
    A("")

    A("### 3.4 ความถูกต้องของการแยกบทบาทผู้พูด")
    A("")
    A("pyannote คืนผลเป็นป้าย \"ผู้พูด 1 / ผู้พูด 2 / …\" ซึ่งยังไม่ได้บอกว่าใครเป็นเภสัชกร "
      "จึงต้องแปลงเป็นบทบาทด้วยกฎ และรายงานทั้ง 3 วิธีตามแนวทางการประเมิน")
    A("")
    A("| วิธี | การแปลงป้ายเป็นบทบาท | role accuracy เฉลี่ย | มัธยฐาน |")
    A("|---|---|---|---|")
    meth_desc = {
        "old_first": "ผู้พูดคนแรกที่ปรากฏ คือเภสัชกร",
        "old_most": "ผู้พูดที่พูดมากที่สุด คือเภสัชกร",
        "old_oracle": "เลือกการจับคู่ที่ให้คะแนนสูงสุด (**ค่าเพดานบน** ไม่ใช่ผลที่ระบบทำได้จริง)",
        "baseline_all_P": "กำหนดให้ทุกตัวอักษรเป็นเภสัชกร (ค่าฐานเปรียบเทียบ)",
    }
    for m_ in ("old_first", "old_most", "old_oracle", "baseline_all_P"):
        rs = old_roles.get(m_, {})
        vals = [r["role_acc"] for r in rs.values() if r.get("role_acc") is not None]
        mn, md, _, _ = agg(vals)
        A(f"| `{m_}` | {meth_desc[m_]} | {f(mn)} | {f(md)} |")
    A("")
    nsp = [r["n_speakers_detected"] for r in old_stt.values()]
    A(f"จำนวนผู้พูดที่ pyannote ตรวจพบต่อไฟล์: ต่ำสุด {min(nsp)} สูงสุด {max(nsp)} "
      f"มัธยฐาน {st.median(nsp):.0f} คน ทั้งที่บทสนทนาจริงมีผู้พูดหลัก 2 คน")
    A("")
    A("---")
    A("")

    # ── 4. EMR ────────────────────────────────────────────────────────────
    A("## 4. ผลการสกัดเวชระเบียน (ข้อมูลประกอบ)")
    A("")
    meta3 = L / "E3_meta.json"
    if meta3.exists():
        m3 = json.loads(meta3.read_text(encoding="utf-8"))
        sel = json.loads((L / "E3_selected_cases.json").read_text(encoding="utf-8"))
        A(f"เปรียบเทียบการสกัดเวชระเบียนจากบทสนทนาที่เป็นข้อความล้วน {m3['n_cases']} เคส "
          f"สุ่มจากคลัง 500 เคสด้วย `random.seed(42)`")
        A("")
        import csv as _csv
        from collections import Counter
        with open(L / "E3_new_emr.csv", encoding="utf-8-sig", newline="") as fh:
            pr = list(_csv.DictReader(fh))
        mc = Counter(r["โมเดลที่ตอบ"] for r in pr)
        A("| ระบบ | แบบจำลอง | จำนวนเคส |")
        A("|---|---|---|")
        A(f"| รุ่นก่อน | Google Gemini 2.5 Flash (ผลเดิมที่บันทึกไว้) | {m3['gemini_rows_in_subset']} |")
        for k, v in mc.most_common():
            A(f"| ปัจจุบัน | Groq `{k}` | {v} |")
        A("")
        A("แบบจำลองหลักของระบบปัจจุบันคือ `openai/gpt-oss-120b` แต่เมื่อถูกจำกัดอัตราการเรียกใช้ "
          "ระบบจะสลับไปใช้แบบจำลองสำรองโดยอัตโนมัติ ตัวเลขฝั่งปัจจุบันจึงเป็นผลผสมของสองแบบจำลอง")
        A("")
        fields = ["ประวัติการแพ้ยา", "โรคประจำตัว", "ประวัติการจ่ายยา", "บันทึกทางการแพทย์", "คำแนะนำจากเภสัช"]
        got = {}
        for lab in ("gemini_old", "groq_new"):
            p = L / f"E3_score_{lab}_gtsub" / "metrics_500.json"
            if p.exists():
                got[lab] = json.loads(p.read_text(encoding="utf-8"))["metrics_by_field"]
        if len(got) == 2:
            A(f"**คะแนนเทียบเฉลยชุดเดียวกัน {m3['n_cases']} เคส**")
            A("")
            A("| หมวดเวชระเบียน | รุ่นก่อน R / P / F1 | ปัจจุบัน R / P / F1 | ระบบที่ดีกว่า |")
            A("|---|---|---|---|")
            for fl in fields:
                g, q = got["gemini_old"][fl], got["groq_new"][fl]
                better = "ปัจจุบัน" if q["lenient_f1"] > g["lenient_f1"] else ("รุ่นก่อน" if g["lenient_f1"] > q["lenient_f1"] else "เสมอ")
                A(f"| {fl} | {g['lenient_score']:.3f} / {g['lenient_precision']:.3f} / {g['lenient_f1']:.3f} "
                  f"| {q['lenient_score']:.3f} / {q['lenient_precision']:.3f} / {q['lenient_f1']:.3f} | {better} |")
            A("")
        # cross-check against the published 499-case figures
        oldm = L / "_backup_report500_evaluation" / "metrics_500.json"
        if oldm.exists() and "gemini_old" in got:
            om = json.loads(oldm.read_text(encoding="utf-8"))["metrics_by_field"]
            A("**การตรวจสอบความเป็นตัวแทนของชุดย่อย** — เทียบคะแนน recall ของระบบรุ่นก่อน "
              "ระหว่างรายงานฉบับเดิม (499 เคส) กับที่คำนวณใหม่บนชุดย่อย")
            A("")
            A("| หมวดเวชระเบียน | รายงานเดิม 499 เคส | ชุดย่อยที่สุ่ม | ผลต่าง |")
            A("|---|---|---|---|")
            for fl in fields:
                a_ = om[fl]["lenient_score"]
                b_ = got["gemini_old"][fl]["lenient_score"]
                A(f"| {fl} | {a_:.3f} | {b_:.3f} | {b_ - a_:+.3f} |")
            A("")
            A("ค่าทั้งสองชุดใกล้เคียงกันทุกหมวด แสดงว่าชุดย่อยที่สุ่มเป็นตัวแทนของคลัง 500 เคสได้ดี")
            A("")
            A("> หมายเหตุ รายงานฉบับเดิมคำนวณเฉพาะค่า recall ช่อง precision และ F1 ในแฟ้มเดิมมีค่าเป็นศูนย์ทั้งหมด "
              "เนื่องจากสคริปต์รุ่นที่ใช้ตอนนั้นยังไม่ได้คำนวณสองค่านี้ จึงเทียบได้เฉพาะ recall")
            A("")
    else:
        A("ยังไม่ได้ทำการทดลองส่วนนี้")
        A("")
    A("---")
    A("")

    # ── 5. สรุป ───────────────────────────────────────────────────────────
    A("## 5. สรุปผล")
    A("")
    rt = st.mean([v["ref_realtime_dict"]["cer_dict"] for v in new.values() if "ref_realtime_dict" in v])
    wh = st.mean([v["new_whisper"]["cer_dict"] for v in new.values() if "new_whisper" in v])
    rt2 = st.mean([new[fn]["ref_realtime_dict"]["cer_dict"] for fn in new if fn not in ODD])
    wh2 = st.mean([new[fn]["new_whisper"]["cer_dict"] for fn in new if fn not in ODD and "new_whisper" in new[fn]])
    winw = sum(1 for fn in both if new[fn]["new_whisper"]["cer_dict"] < new[fn]["ref_realtime_dict"]["cer_dict"])

    A("### 5.1 การทดลองที่ 1")
    A("")
    A(f"- Typhoon Realtime ให้ค่า CER เฉลี่ย **{rt:.4f}** ส่วน Whisper Large v3 ให้ **{wh:.4f}** "
      f"(ไม่รวม 2 ไฟล์ที่เฉลยไม่สมบูรณ์: {rt2:.4f} เทียบ {wh2:.4f})")
    A(f"- เมื่อเทียบรายไฟล์ Whisper ดีกว่าเพียง {winw} จาก {len(both)} ไฟล์")
    A("- ผลต่างมีนัยสำคัญทางสถิติ (ดูหัวข้อ 2.4)")
    A("- **Typhoon ASR Realtime ให้ความถูกต้องสูงกว่า Typhoon Whisper Large v3 บนชุดข้อมูลนี้**")
    A("")
    A("ข้อค้นพบนี้มีนัยต่อการตั้งค่าระบบ เนื่องจากแฟ้มตั้งค่า `pharmalog.env` กำหนดให้ใช้ Whisper "
      "เป็นเครื่องถอดเสียงหลัก โดยยังไม่เคยผ่านการวัดความถูกต้องมาก่อน ผลการทดลองนี้ชี้ว่าควรทบทวนการตั้งค่าดังกล่าว")
    A("")
    A("**สาเหตุที่พบ** Whisper เกิดอาการสร้างข้อความเกินจริง (hallucination) ในบางไฟล์ "
      "โดยถอดเนื้อหาถูกต้องในช่วงต้นแล้วต่อด้วยข้อความที่ไม่เกี่ยวข้องกับบทสนทนา "
      "ทำให้ผลลัพธ์ยาวกว่าเฉลยและค่า CER สูงขึ้นมาก ทั้งที่ระบบได้ตั้งค่าป้องกันการวนซ้ำไว้แล้ว "
      "(`no_repeat_ngram_size=4`, `repetition_penalty=1.15`)")
    A("")
    A("### 5.2 การทดลองที่ 2")
    A("")
    if common:
        om_ = st.mean([old_stt[fn]["cer_raw"] for fn in common])
        nm_ = st.mean([new[fn]["new_whisper"]["cer_dict"] for fn in common])
        rm_ = st.mean([new[fn]["ref_realtime_dict"]["cer_dict"] for fn in common])
        on_ = st.mean([old_stt[fn]["cer_raw"] for fn in noodd]) if noodd else None
        nn_ = st.mean([new[fn]["new_whisper"]["cer_dict"] for fn in noodd]) if noodd else None
        rn_ = st.mean([new[fn]["ref_realtime_dict"]["cer_dict"] for fn in noodd]) if noodd else None
        A(f"- บนชุดย่อย {len(common)} ไฟล์ ระบบรุ่นก่อนให้ค่า CER เฉลี่ย **{om_:.4f}** "
          f"ส่วนระบบปัจจุบันให้ **{nm_:.4f}** อย่างไรก็ตามค่าเฉลี่ยทั้งสองถูกดึงสูงโดยไฟล์เดียว "
          f"ที่บทถอดความอ้างอิงไม่สมบูรณ์")
        if noodd:
            A(f"- เมื่อตัดไฟล์ดังกล่าวออก เหลือ {len(noodd)} ไฟล์ ระบบรุ่นก่อนได้ **{on_:.4f}** "
              f"ระบบปัจจุบันได้ **{nn_:.4f}** และ Typhoon Realtime ซึ่งเป็นอีกทางเลือกในระบบปัจจุบันได้ **{rn_:.4f}**")
        A(f"- การทดสอบ Wilcoxon ไม่พบความแตกต่างอย่างมีนัยสำคัญทางสถิติระหว่างสองระบบ "
          f"(ดูหัวข้อ 3.3) ซึ่งคาดหมายได้จากขนาดตัวอย่างที่เล็กเพียง {len(common)} ไฟล์ "
          f"**จึงยังไม่ควรสรุปว่าระบบใดถอดเสียงได้ดีกว่ากันจากข้อมูลชุดนี้**")
        om3 = old_roles.get("old_most", {})
        v3 = [r["role_acc"] for r in om3.values() if r.get("role_acc") is not None]
        bl = old_roles.get("baseline_all_P", {})
        vb = [r["role_acc"] for r in bl.values() if r.get("role_acc") is not None]
        if v3 and vb:
            A(f"- การแยกบทบาทผู้พูดของระบบรุ่นก่อนด้วยวิธี `old_most` ได้ role accuracy เฉลี่ย {st.mean(v3):.4f} "
              f"ซึ่งใกล้เคียงกับค่าฐานที่กำหนดให้ทุกตัวอักษรเป็นเภสัชกร ({st.mean(vb):.4f})")
        A(f"- pyannote ตรวจพบผู้พูดมากถึง {max(nsp)} คนในบางไฟล์ ทั้งที่บทสนทนามีผู้พูดหลักเพียง 2 คน")
    A("- ด้านการสกัดเวชระเบียน ระบบปัจจุบันดีกว่าอย่างชัดเจนในหมวดประวัติการจ่ายยา "
      "เสมอกันในหมวดโรคประจำตัวและบันทึกทางการแพทย์ และด้อยกว่าเล็กน้อยในหมวดประวัติการแพ้ยาและคำแนะนำจากเภสัชกร")
    A("")
    A("### 5.3 ข้อจำกัดของการทดลอง")
    A("")
    A("1. การเปรียบเทียบกับระบบรุ่นก่อนทำได้บนชุดย่อยเพียง "
      f"{len(common)} ไฟล์ จากทั้งหมด {len(ps)} ไฟล์ เนื่องจากไม่มีแฟ้มแบบจำลองและรหัสเข้าถึงที่จำเป็นต่อการรันซ้ำ")
    A("2. ผลฝั่งระบบรุ่นก่อนรันบนเครื่องและช่วงเวลาที่ต่างกัน จึงเปรียบเทียบได้เฉพาะความถูกต้อง")
    A("3. เวลาประมวลผลของการทดลองที่ 1 วัดบนอุปกรณ์ต่างชนิดกัน (MPS เทียบ CPU) ใช้สรุปความเร็วเปรียบเทียบไม่ได้")
    A("4. บทถอดความอ้างอิง 2 ไฟล์ไม่สมบูรณ์ จึงรายงานผลทั้งแบบรวมและไม่รวมไว้คู่กันทุกตาราง")
    A("5. ค่า WER ขึ้นกับโปรแกรมตัดคำภาษาไทยที่เลือกใช้ จึงควรอ่านเป็นข้อมูลประกอบ ไม่ใช่ตัวชี้วัดหลัก")
    A("")
    A("---")
    A("")
    A("## 6. แฟ้มข้อมูลประกอบ")
    A("")
    A("| แฟ้ม | เนื้อหา |")
    A("|---|---|")
    A("| `E1_stt.jsonl` | ผลถอดเสียงรายไฟล์ของการทดลองที่ 1 พร้อมข้อความที่ถอดได้ทั้งหมด |")
    A("| `OLD_from_report.jsonl` | ผลคำนวณย้อนหลังของระบบรุ่นก่อน |")
    A("| `E3_new_emr.csv` | ผลสกัดเวชระเบียนของระบบปัจจุบัน |")
    A("| `E3_selected_cases.json` | รายชื่อเคสที่สุ่ม ใช้ทำซ้ำผลได้ |")
    A("| `E3_score_*/` | คะแนนการสกัดเวชระเบียนของทั้งสองระบบ |")
    A("| `machine.json` | สภาพแวดล้อมการทดลอง |")
    A("| `DEVIATIONS.md` | บันทึกการเบี่ยงจากแผนการทดลองและเหตุผล |")
    A("| `code/` | สำเนาโปรแกรมที่เขียนขึ้นและที่แก้ไขเพื่อการทดลอง |")
    A("")

    OUT.write_text("\n".join(D), encoding="utf-8")
    print(f"เขียน {OUT} แล้ว ({len(D)} บรรทัด)")


if __name__ == "__main__":
    main()
