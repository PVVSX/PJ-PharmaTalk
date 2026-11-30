"""Old vs new system comparison runner (COMPARE_OLD_NEW_GUIDE.md).

    python tests/compare_old_new.py --exp E1        # STT: ref_realtime_dict + new_whisper_raw/dict
    python tests/compare_old_new.py --exp E2        # speaker roles from audio (new side + baseline + GT repro)
    python tests/compare_old_new.py --exp E3        # EMR over the 500-case text set (100-case subset on a free key)
    python tests/compare_old_new.py --exp E4        # new system end to end (wraps tests/e2e_check.py)
    python tests/compare_old_new.py --exp E6        # whisper fp16 vs fp32
    python tests/compare_old_new.py --summary       # rebuild SUMMARY.md from whatever results exist

Every experiment appends to logs/compare/ and skips work already recorded there, so an
interrupted run can simply be started again.

Metric definitions are imported from tests/stt_compare.py (pairs/read_gt/norm/lev/cer) so the
numbers stay comparable with the figures already published; nothing here redefines them.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

# Rule 3: never write to the cloud from a benchmark run.
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")

OUT_DIR = ROOT / "logs" / "compare"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Reuse the published metric definitions verbatim (guide section 4).
from stt_compare import cer, lev, norm, pairs, read_gt  # noqa: E402

CASES_DIR = ROOT / "result_record" / "data" / "บท500_split"
REPORT_500 = ROOT / "result_record" / "report" / "500"
GEMINI_CSV = REPORT_500 / "gemini_extract.csv"
GT_500_CSV = REPORT_500 / "บท500_ground_truth.csv"
EVAL_SCRIPT = ROOT / "result_record" / "evaluation" / "evaluate_500_ground_truth.py"

# The five EMR fields both systems produce (guide section E3).
SHARED_FIELDS = [
    "ประวัติการแพ้ยา",
    "โรคประจำตัว",
    "ประวัติการจ่ายยา",
    "บันทึกทางการแพทย์",
    "คำแนะนำจากเภสัช",
]


# ────────────────────────────────────────────────────────── logging / resume
def log(*a: Any) -> None:
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def jsonl_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def append(path: Path, row: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def done_keys(path: Path, *fields: str) -> set[tuple]:
    return {tuple(r.get(f) for f in fields) for r in jsonl_rows(path)}


# ────────────────────────────────────────────────────────── resource metrics
def peak_rss_mb() -> float:
    """Peak resident set size of this process, in MB (guide section 4)."""
    import resource
    v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(v / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)  # macOS reports bytes


def peak_vram_mb() -> float | None:
    try:
        import torch
        if torch.cuda.is_available():
            return round(torch.cuda.max_memory_allocated() / 1e6, 1)
    except Exception:
        pass
    return None  # Apple Silicon: no CUDA, see DEVIATIONS B9


# ────────────────────────────────────────────── role accuracy (guide section 4)
PHARM = "P"
CLIENT = "C"
_ROLE_RE = re.compile(r"^\s*\**\s*(เภสัช\w*|ผู้ป่วย\w*|คนไข้\w*|ผู้พูด\s*\d+|SPEAKER_\d+)\s*\**\s*[:：]\s*(.*)$")


def role_char_seq(labelled_lines: Iterable[tuple[str, str]]) -> tuple[str, str]:
    """Flatten (role, text) turns into (chars, role-per-char) after norm()."""
    chars: list[str] = []
    roles: list[str] = []
    for role, text in labelled_lines:
        t = norm(text)
        chars.append(t)
        roles.append(role * len(t))
    return "".join(chars), "".join(roles)


def parse_labelled(text: str, pharm_markers: tuple[str, ...] = ("เภสัช",)) -> list[tuple[str, str]]:
    """Turn 'เภสัช: …' / 'ผู้ป่วย: …' lines into (P|C, text) turns."""
    turns: list[tuple[str, str]] = []
    for line in str(text or "").splitlines():
        m = _ROLE_RE.match(line.strip())
        if not m:
            continue
        who, said = m.group(1), m.group(2).strip()
        if not said:
            continue
        turns.append((PHARM if any(k in who for k in pharm_markers) else CLIENT, said))
    return turns


_GT_RE = re.compile(r"^(เภสัช\S*|คนไข้\S*|ผู้ป่วย\S*)\s*[:：]\s*(.*)")


def gt_turns(gt_path: Path) -> list[tuple[str, str]]:
    """Ground truth turns as (P|C, text) — byte-for-byte the parser in tests/e2e_check.py
    (guide section 4 says to use that one). The timestamp prefix '[ 0.0s-0.03s ]' is dropped."""
    out: list[tuple[str, str]] = []
    for ln in Path(gt_path).read_text(encoding="utf-8").splitlines():
        ln = re.sub(r"^\s*\[[^\]]*\]\s*", "", ln.strip())
        m = _GT_RE.match(ln)
        if m:
            out.append((PHARM if "เภสัช" in m.group(1) else CLIENT, m.group(2).strip()))
    return out


def role_accuracy(hyp_turns: list[tuple[str, str]], ref_turns: list[tuple[str, str]]) -> dict:
    """Character-level role accuracy over difflib-aligned characters (guide section 4)."""
    from difflib import SequenceMatcher
    h_chars, h_roles = role_char_seq(hyp_turns)
    r_chars, r_roles = role_char_seq(ref_turns)
    if not r_chars:
        return {"role_acc": None, "coverage": None, "matched_chars": 0, "ref_chars": 0}
    sm = SequenceMatcher(None, h_chars, r_chars, autojunk=False)
    matched = correct = 0
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            matched += 1
            if h_roles[i + k] == r_roles[j + k]:
                correct += 1
    return {
        "role_acc": round(correct / matched, 4) if matched else None,
        "coverage": round(matched / len(r_chars), 4),
        "matched_chars": matched,
        "ref_chars": len(r_chars),
    }


# ══════════════════════════════════════════════════════════════════════ E1
E1_OUT = OUT_DIR / "E1_stt.jsonl"


def run_e1(only: str | None = None) -> None:
    """STT arms that do not need the retired Isan model (see DEVIATIONS B2)."""
    from unified_app.modules.stt_typhoon import TyphoonASRRecognizer

    ps = pairs()
    log(f"E1: {len(ps)} recordings with ground truth")
    done = done_keys(E1_OUT, "file", "arm")

    arms: list[tuple[str, str, dict]] = [
        ("ref_realtime_dict", "realtime", {}),
        ("new_whisper", "whisper", {"PHARMALOG_WHISPER_DTYPE": "float32"}),
    ]
    for arm, engine, env in arms:
        if only and only != arm:
            continue
        for k, v in env.items():
            os.environ[k] = v
        log(f"E1 {arm}: loading engine={engine} env={env or '-'}")
        rec = TyphoonASRRecognizer(engine=engine)
        t_load = time.time()
        if not rec.load_model():
            log(f"E1 {arm}: LOAD FAILED {rec.load_error}")
            append(E1_OUT, {"arm": arm, "file": "-", "error": f"load failed: {rec.load_error}"[:300]})
            continue
        load_s = round(time.time() - t_load, 1)
        log(f"E1 {arm}: loaded in {load_s}s device={rec.device} dtype={getattr(rec, 'dtype', '')}")

        for g, a in ps:
            name = Path(a).name
            if (name, arm) in done:
                continue
            ref = read_gt(g)
            try:
                d = rec.transcribe_detailed(a)
                row = {
                    "arm": arm, "file": name, "engine": rec.engine, "model": rec.model_name,
                    "device": rec.device, "dtype": getattr(rec, "dtype", ""), "load_s": load_s,
                    "dur": d["duration_s"], "elapsed": d["elapsed_s"],
                    "rtf": round(d["elapsed_s"] / d["duration_s"], 4) if d["duration_s"] else None,
                    "cer_raw": cer(d["raw_text"], ref), "cer_dict": cer(d["text"], ref),
                    "n_changes": len(d["changes"]), "chunks": d["chunks"],
                    "peak_rss_mb": peak_rss_mb(), "peak_vram_mb": peak_vram_mb(),
                    "status": "ok", "raw": d["raw_text"], "text": d["text"],
                }
                append(E1_OUT, row)
                log(f"E1 {arm} {name} {d['duration_s']}s -> {d['elapsed_s']}s "
                    f"RTF {row['rtf']}  CER raw {row['cer_raw']} / dict {row['cer_dict']}")
            except Exception as exc:
                append(E1_OUT, {"arm": arm, "file": name, "status": "error", "error": str(exc)[:300]})
                log(f"E1 {arm} {name} ERROR {exc}")
        del rec
        import gc
        gc.collect()
        os.environ.pop("PHARMALOG_WHISPER_DTYPE", None)
    log("E1 DONE")


# ════════════════════════════════════════════════════ Groq pacing (free tier)
TPM = int(os.environ.get("PHARMALOG_EMR_TPM", "8000"))
_last_call = [0.0]


def pace(est_tokens: int) -> None:
    """Sleep so the run averages under the account's tokens-per-minute ceiling.

    The free Groq tier allows 8000 TPM. extract_emr() retries on 429, but pacing up front
    keeps the run from burning the daily request budget on rejected calls."""
    need = est_tokens / max(1, TPM) * 60.0
    wait = need - (time.time() - _last_call[0])
    if _last_call[0] and wait > 0:
        time.sleep(wait)
    _last_call[0] = time.time()


def est_tokens(text: str) -> int:
    return int(len(text) / 1.8) + 1400  # prompt overhead, matches emr_groq CHARS_PER_TOKEN


# ══════════════════════════════════════════════════════════════════════ E2
E2_OUT = OUT_DIR / "E2_roles.jsonl"


def _new_side_roles(text: str, rules: bool) -> tuple[list[tuple[str, str]], dict]:
    """extract_emr() on `text`, returning its dialogue as (P|C, line) turns plus its _meta."""
    import unified_app.modules.emr_groq as eg
    prev = eg.USE_ROLE_RULES
    eg.USE_ROLE_RULES = rules
    try:
        pace(est_tokens(text))
        out = eg.extract_emr(text)
    finally:
        eg.USE_ROLE_RULES = prev
    turns = parse_labelled(out.get(eg.DIALOGUE_FIELD, ""), pharm_markers=("เภสัช",))
    return turns, out.get("_meta", {})


def run_e2() -> None:
    """Speaker roles for the new system: rules off/on from audio, plus the ground-truth-text repro."""
    # NOTE: do not `import e2e_check` for its read_gt — that module runs the whole end-to-end
    # suite at import time (it starts api.py and core_api and spends Groq quota). gt_turns()
    # below is the same parser, copied verbatim. See DEVIATIONS B10.
    read_gt_roles = gt_turns

    e1 = {r["file"]: r for r in jsonl_rows(E1_OUT) if r.get("arm") == "new_whisper" and r.get("status") == "ok"}
    if not e1:
        raise SystemExit("E2 ต้องมีผล E1 arm=new_whisper ก่อน (รัน --exp E1)")

    ps = pairs()
    done = done_keys(E2_OUT, "file", "method")
    log(f"E2: {len(ps)} files, {len(e1)} with new_whisper transcripts")

    for g, a in ps:
        name = Path(a).name
        ref = read_gt_roles(g)
        gold_p = sum(len(norm(t)) for r, t in ref if r == PHARM)
        gold_all = sum(len(norm(t)) for _, t in ref)

        # baseline: label every character as the pharmacist
        if (name, "baseline_all_P") not in done:
            append(E2_OUT, {"file": name, "method": "baseline_all_P", "status": "ok",
                            "role_acc": round(gold_p / gold_all, 4) if gold_all else None,
                            "coverage": 1.0, "ref_chars": gold_all, "n_speakers_detected": None})

        # new system from its own Whisper transcript, rules off and on
        for method, rules in (("new_rules_off", False), ("new_rules_on", True)):
            if (name, method) in done:
                continue
            row = {"file": name, "method": method, "source": "new_whisper_dict"}
            tx = e1.get(name, {}).get("text")
            if not tx:
                append(E2_OUT, {**row, "status": "skipped", "error": "no new_whisper transcript in E1"})
                continue
            try:
                turns, meta = _new_side_roles(tx, rules)
                row.update(role_accuracy(turns, ref), status="ok", llm_model=meta.get("model"),
                           windows=meta.get("windows"), warnings=meta.get("warnings"),
                           n_speakers_detected=None)
            except Exception as exc:
                row.update(status="error", error=str(exc)[:300])
            append(E2_OUT, row)
            log(f"E2 {method} {name} -> {row.get('role_acc')} (cov {row.get('coverage')}) {row.get('error','')}")

        # reproduce the published figure: same LLM on the ground-truth text with labels removed
        if (name, "new_rules_on_from_gt") not in done:
            row = {"file": name, "method": "new_rules_on_from_gt", "source": "ground_truth_text_unlabelled"}
            try:
                turns, meta = _new_side_roles(" ".join(t for _, t in ref), True)
                row.update(role_accuracy(turns, ref), status="ok", llm_model=meta.get("model"),
                           windows=meta.get("windows"), n_speakers_detected=None)
            except Exception as exc:
                row.update(status="error", error=str(exc)[:300])
            append(E2_OUT, row)
            log(f"E2 from_gt {name} -> {row.get('role_acc')} {row.get('error','')}")
    log("E2 DONE")


# ══════════════════════════════════════════════════════════════════════ E3
E3_PRED = OUT_DIR / "E3_new_emr.csv"
E3_SELECTED = OUT_DIR / "E3_selected_cases.json"
E3_META = OUT_DIR / "E3_meta.json"
E3_CSV_COLS = ["ชื่อไฟล์", "เวลาที่ใช้ (วินาที)", "ประเภท", *SHARED_FIELDS, "โมเดลที่ตอบ"]


def e3_cases(limit: int | None) -> list[str]:
    """The case list, sampled with seed 42 when a subset is requested (guide E3)."""
    allc = sorted(p.name for p in CASES_DIR.glob("case_*.txt"))
    if not limit or limit >= len(allc):
        return allc
    if E3_SELECTED.exists():
        return json.loads(E3_SELECTED.read_text(encoding="utf-8"))["cases"]
    random.seed(42)
    sel = sorted(random.sample(allc, limit))
    E3_SELECTED.write_text(json.dumps(
        {"seed": 42, "n": limit, "population": len(allc),
         "method": "random.sample(sorted(cases), n) after random.seed(42); data/README.md does not "
                   "mark which cases are real vs synthetic, so a plain sample was used (guide E3)",
         "cases": sel}, ensure_ascii=False, indent=2), encoding="utf-8")
    return sel


def run_e3(limit: int | None = 100) -> None:
    import csv
    from unified_app.modules.emr_groq import extract_emr

    cases = e3_cases(limit)
    log(f"E3: {len(cases)} cases (population {len(list(CASES_DIR.glob('case_*.txt')))})")

    have: dict[str, dict] = {}
    if E3_PRED.exists():
        with open(E3_PRED, encoding="utf-8-sig", newline="") as f:
            have = {r["ชื่อไฟล์"]: r for r in csv.DictReader(f)}

    with open(E3_PRED, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=E3_CSV_COLS)
        w.writeheader()
        for i, name in enumerate(cases, 1):
            if name in have:
                w.writerow({k: have[name].get(k, "") for k in E3_CSV_COLS})
                f.flush()
                continue
            text = (CASES_DIR / name).read_text(encoding="utf-8")
            row = {"ชื่อไฟล์": name, "ประเภท": "-"}  # the new system has no 'ประเภท' field
            t0 = time.time()
            try:
                pace(est_tokens(text))
                out = extract_emr(text)
                for fld in SHARED_FIELDS:
                    row[fld] = str(out.get(fld, "-"))
                row["โมเดลที่ตอบ"] = (out.get("_meta") or {}).get("model", "")
            except Exception as exc:
                for fld in SHARED_FIELDS:
                    row[fld] = "-"
                row["โมเดลที่ตอบ"] = f"ERROR: {str(exc)[:120]}"
            row["เวลาที่ใช้ (วินาที)"] = round(time.time() - t0, 2)
            w.writerow(row)
            f.flush()
            log(f"E3 {i}/{len(cases)} {name} {row['เวลาที่ใช้ (วินาที)']}s {row['โมเดลที่ตอบ'][:40]}")

    # Gemini's published predictions, restricted to the same cases so both sides are scored alike
    gem_subset = OUT_DIR / "E3_gemini_subset.csv"
    with open(GEMINI_CSV, encoding="utf-8-sig", newline="") as f:
        grows = list(csv.DictReader(f))
        gcols = list(grows[0].keys())
    keep = [r for r in grows if r.get("ชื่อไฟล์") in set(cases)]
    with open(gem_subset, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=gcols)
        w.writeheader()
        w.writerows(keep)

    E3_META.write_text(json.dumps({
        "n_requested": limit, "n_cases": len(cases),
        "gemini_csv": str(GEMINI_CSV),
        "gemini_csv_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(GEMINI_CSV.stat().st_mtime)),
        "gemini_rows_total": len(grows), "gemini_rows_in_subset": len(keep),
        "gemini_missing_from_subset": sorted(set(cases) - {r.get("ชื่อไฟล์") for r in keep}),
        "note": "gemini_extract.csv has 499 of 500 rows and Gemini 2.5 Flash is retired, so it was "
                "reused as published rather than topped up (guide section 8, DEVIATIONS B4).",
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # Ground truth narrowed to the same cases. evaluate_field() walks every GT row and counts a
    # missing prediction as a false negative, so scoring 100 cases against all 500 divides recall
    # by 500. Both variants are produced: "gt500" is what the guide literally asks for (and is
    # directly comparable between the two systems), "gtsub" gives per-case figures that can be
    # read next to the published 500-case numbers.
    gt_subset = OUT_DIR / "E3_gt_subset.csv"
    with open(GT_500_CSV, encoding="utf-8-sig", newline="") as f:
        gt_rows = list(csv.DictReader(f))
        gt_cols = list(gt_rows[0].keys())
    want = {re.sub(r"\D", "", c).lstrip("0") or "0" for c in cases}
    gt_keep = [r for r in gt_rows if (re.sub(r"\D", "", str(r.get("บทที่", ""))).lstrip("0") or "0") in want]
    with open(gt_subset, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=gt_cols)
        w.writeheader()
        w.writerows(gt_keep)
    log(f"E3 ground truth: {len(gt_rows)} rows total, {len(gt_keep)} in the subset")

    for label, pred in (("gemini_old", gem_subset), ("groq_new", E3_PRED)):
        for variant, gt in (("gt500", None), ("gtsub", gt_subset)):
            out = OUT_DIR / f"E3_score_{label}_{variant}"
            cmd = [sys.executable, str(EVAL_SCRIPT), "--pred", str(pred), "--out", str(out)]
            if gt:
                cmd += ["--gt", str(gt)]
            log(f"E3 scoring {label} [{variant}] -> {out.name}")
            r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
            (OUT_DIR / f"E3_score_{label}_{variant}.log").write_text(
                (r.stdout or "") + (r.stderr or ""), encoding="utf-8")
            log(f"E3 scoring {label} [{variant}] rc={r.returncode}")
    log("E3 DONE")


# ══════════════════════════════════════════════════════════════════════ E6
E6_OUT = OUT_DIR / "E6_fp16.jsonl"


def run_e6() -> None:
    """new_whisper_dict again in fp16, to show what deploying in fp16 would cost."""
    from unified_app.modules.stt_typhoon import TyphoonASRRecognizer

    ps = pairs()
    done = done_keys(E6_OUT, "file")
    os.environ["PHARMALOG_WHISPER_DTYPE"] = "float16"
    rec = TyphoonASRRecognizer(engine="whisper")
    t_load = time.time()
    if not rec.load_model():
        raise SystemExit(f"E6: โหลด Whisper fp16 ไม่ได้: {rec.load_error}")
    load_s = round(time.time() - t_load, 1)
    log(f"E6: whisper fp16 loaded in {load_s}s device={rec.device} dtype={getattr(rec, 'dtype', '')}")
    for g, a in ps:
        name = Path(a).name
        if (name,) in done:
            continue
        ref = read_gt(g)
        try:
            d = rec.transcribe_detailed(a)
            append(E6_OUT, {"file": name, "dtype": getattr(rec, "dtype", ""), "device": rec.device,
                            "load_s": load_s, "dur": d["duration_s"], "elapsed": d["elapsed_s"],
                            "rtf": round(d["elapsed_s"] / d["duration_s"], 4) if d["duration_s"] else None,
                            "cer_raw": cer(d["raw_text"], ref), "cer_dict": cer(d["text"], ref),
                            "chunks": d["chunks"], "peak_rss_mb": peak_rss_mb(),
                            "peak_vram_mb": peak_vram_mb(), "status": "ok", "text": d["text"]})
            log(f"E6 {name} RTF {round(d['elapsed_s'] / max(1e-9, d['duration_s']), 3)} "
                f"CER {cer(d['raw_text'], ref)} / dict {cer(d['text'], ref)}")
        except Exception as exc:
            append(E6_OUT, {"file": name, "status": "error", "error": str(exc)[:300]})
            log(f"E6 {name} ERROR {exc}")
    os.environ.pop("PHARMALOG_WHISPER_DTYPE", None)
    log("E6 DONE")


# ══════════════════════════════════════════════════════════════════════ E4
def run_e4() -> None:
    """New system end to end: run the project's own e2e_check and copy its report in."""
    env = dict(os.environ, PHARMALOG_DISABLE_CLOUD="1", PHARMALOG_STT_ENGINE="whisper",
               PHARMALOG_ROLE_RULES="1", PHARMALOG_WHISPER_DTYPE="float32")
    log("E4: running tests/e2e_check.py (ports 8500 and 8080 must be free)")
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "e2e_check.py")],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=14400)
    (OUT_DIR / "E4_run.log").write_text((r.stdout or "") + (r.stderr or ""), encoding="utf-8")
    for src, dst in (("e2e_report.md", "E4_e2e_report.md"), ("e2e_results.json", "E4_e2e_results.json")):
        p = ROOT / "logs" / src
        if p.exists():
            (OUT_DIR / dst).write_bytes(p.read_bytes())
            log(f"E4: copied {src} -> {dst}")
    log(f"E4 DONE rc={r.returncode}")


# ══════════════════════════════════════════════════════════════ SUMMARY.md
ODD_FILES = {"recording_2025-10-13_10-30-58.wav", "recording_2025-10-10_11-24-57.wav"}  # incomplete GT (guide section 6)
SHORT8 = 8  # the 8 shortest recordings: the set the extra role rules were written against


def _mean(xs: Iterable[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def _median(xs: Iterable[float]) -> float | None:
    import statistics
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 4) if xs else None


def _wilcoxon(a: list[float], b: list[float]) -> str:
    """Two-sided Wilcoxon signed-rank over paired values (guide section 6)."""
    if len(a) < 2 or len(a) != len(b) or all(x == y for x, y in zip(a, b)):
        return f"n={len(a)} (เทียบไม่ได้)"
    try:
        from scipy.stats import wilcoxon
        s, p = wilcoxon(a, b)
        return f"statistic={s:g}, p={p:.5g}, n={len(a)}"
    except Exception as exc:
        return f"คำนวณไม่ได้: {exc}"


def build_summary() -> None:
    L: list[str] = []
    e1 = jsonl_rows(E1_OUT)
    e2 = jsonl_rows(E2_OUT)
    e6 = jsonl_rows(E6_OUT)
    ps = pairs()
    short8 = {Path(a).name for _, a in ps[:SHORT8]}

    machine = json.loads((OUT_DIR / "machine.json").read_text(encoding="utf-8")) if (OUT_DIR / "machine.json").exists() else {}
    e3_sel = json.loads(E3_SELECTED.read_text(encoding="utf-8")) if E3_SELECTED.exists() else {}

    L += ["# ผลเปรียบเทียบระบบเก่า vs ระบบใหม่", "",
          f"วันที่รัน: {time.strftime('%Y-%m-%d %H:%M')} | "
          f"เครื่อง: {machine.get('machine_model','?')} {machine.get('cpu','')} RAM {machine.get('ram_gb','?')} GB | "
          f"Whisper dtype: float32 | "
          f"E3 ใช้: {e3_sel.get('n', '-')} กรณี (seed {e3_sel.get('seed','-')})", "",
          "> ฝั่งระบบเก่าที่ต้องใช้ `typhoon-isan-asr-realtime.nemo` และ pyannote (E1 `old_isan`, E2 ฝั่งเก่า, E5)",
          "> **ยังไม่ได้รัน** เพราะไม่มีโมเดลและ `HF_TOKEN` บนเครื่องนี้ ดู `DEVIATIONS.md` ข้อ B2", ""]

    # ── E1 ─────────────────────────────────────────────────────────────────
    L += ["## E1 ถอดเสียง", ""]
    by_file: dict[str, dict] = {}
    for r in e1:
        if r.get("status") == "ok":
            by_file.setdefault(r["file"], {})[r["arm"]] = r
    arms = [("old_isan", None, "ยังไม่ได้รัน (ไม่มีโมเดล Isan)"),
            ("new_whisper_raw", ("new_whisper", "cer_raw"), ""),
            ("new_whisper_dict", ("new_whisper", "cer_dict"), ""),
            ("ref_realtime_dict", ("ref_realtime_dict", "cer_dict"), "")]
    L += ["| ระบบ | สำเร็จ | CER เฉลี่ย | CER มัธยฐาน | CER ไม่รวม 2 ไฟล์ผิดปกติ | RTF | peak RAM (MB) | peak VRAM |",
          "|---|---|---|---|---|---|---|---|"]
    for label, src, note in arms:
        if src is None:
            L.append(f"| {label} | — | — | — | — | — | — | — | <!-- {note} -->")
            continue
        arm, key = src
        ok = [r for r in e1 if r.get("arm") == arm and r.get("status") == "ok"]
        if not ok:
            L.append(f"| {label} | 0 | — | — | — | — | — | — |")
            continue
        dur = sum(r["dur"] for r in ok)
        ela = sum(r["elapsed"] for r in ok)
        L.append(f"| {label} | {len(ok)}/{len(ps)} | {_mean(r[key] for r in ok)} | {_median(r[key] for r in ok)} "
                 f"| {_mean(r[key] for r in ok if r['file'] not in ODD_FILES)} "
                 f"| {round(ela / dur, 3) if dur else '—'} | {max(r['peak_rss_mb'] for r in ok):.0f} "
                 f"| {ok[0].get('peak_vram_mb') if ok[0].get('peak_vram_mb') is not None else 'ไม่มี GPU'} |")
    paired = [f for f, v in by_file.items() if "new_whisper" in v and "ref_realtime_dict" in v]
    if paired:
        A = [by_file[f]["ref_realtime_dict"]["cer_dict"] for f in paired]
        B = [by_file[f]["new_whisper"]["cer_dict"] for f in paired]
        win = sum(1 for a, b in zip(A, B) if b < a)
        L += ["", f"**เทียบแบบจับคู่ ref_realtime_dict vs new_whisper_dict** (เฉพาะไฟล์ที่ทั้งคู่สำเร็จ): "
                  f"Wilcoxon {_wilcoxon(A, B)} — whisper ดีกว่า {win} ไฟล์ / แย่กว่า {len(paired) - win} ไฟล์",
              "", "> คู่ที่คู่มือข้อ 6 ขอ (`old_isan` vs `new_whisper_dict`) ยังคำนวณไม่ได้ เพราะ `old_isan` ยังไม่ได้รัน", ""]

    # ── E2 ─────────────────────────────────────────────────────────────────
    L += ["## E2 บทบาทผู้พูด จากไฟล์เสียง", ""]
    if not e2:
        L += ["ยังไม่ได้รัน", ""]
    else:
        L += ["| วิธี | n | role_acc 25 ไฟล์ | coverage | role_acc 8 ไฟล์เดิม | role_acc 17 ไฟล์ที่เหลือ |",
              "|---|---|---|---|---|---|"]
        for method in ("old_first", "old_most", "old_oracle", "new_rules_off", "new_rules_on",
                       "baseline_all_P", "new_rules_on_from_gt"):
            rs = [r for r in e2 if r.get("method") == method and r.get("status") == "ok"]
            if not rs:
                L.append(f"| {method} | 0 | — | — | — | — |")
                continue
            s8 = [r for r in rs if r["file"] in short8]
            s17 = [r for r in rs if r["file"] not in short8]
            name = method + (" (เพดานบน)" if method == "old_oracle" else "")
            L.append(f"| {name} | {len(rs)} | {_mean(r.get('role_acc') for r in rs)} "
                     f"| {_mean(r.get('coverage') for r in rs)} | {_mean(r.get('role_acc') for r in s8)} "
                     f"| {_mean(r.get('role_acc') for r in s17)} |")
        for a_m, b_m in (("old_most", "new_rules_on"), ("old_oracle", "new_rules_on")):
            A, B = [], []
            for f in {r["file"] for r in e2}:
                ra = next((r for r in e2 if r["file"] == f and r.get("method") == a_m and r.get("role_acc") is not None), None)
                rb = next((r for r in e2 if r["file"] == f and r.get("method") == b_m and r.get("role_acc") is not None), None)
                if ra and rb:
                    A.append(ra["role_acc"]); B.append(rb["role_acc"])
            L += ["", f"Wilcoxon {a_m} vs {b_m}: {_wilcoxon(A, B) if A else 'ยังรันไม่ได้ (ฝั่งเก่าไม่มีผล)'}"]
        models = sorted({r.get("llm_model") for r in e2 if r.get("llm_model")})
        L += ["", f"โมเดล LLM ที่ตอบ: {', '.join(models) if models else '—'}", ""]

    # ── E3 ─────────────────────────────────────────────────────────────────
    L += ["## E3 สรุป EMR บนชุดข้อความ", ""]
    meta3 = json.loads(E3_META.read_text(encoding="utf-8")) if E3_META.exists() else {}
    if not meta3:
        L += ["ยังไม่ได้รัน", ""]
    else:
        import csv as _csv
        with open(E3_PRED, encoding="utf-8-sig", newline="") as f:
            prows = list(_csv.DictReader(f))
        from collections import Counter
        mc = Counter(r["โมเดลที่ตอบ"] for r in prows)
        L += [f"n = {meta3.get('n_cases')} กรณี (seed 42) · Gemini ใช้ผลเดิมจาก `gemini_extract.csv` "
              f"({meta3.get('gemini_rows_in_subset')} แถวในชุดนี้ จากทั้งไฟล์ {meta3.get('gemini_rows_total')} แถว "
              f"แก้ไขล่าสุด {meta3.get('gemini_csv_mtime')})", "",
              f"สัดส่วนโมเดลที่ตอบฝั่ง Groq: " + ", ".join(f"{k} {v} แถว" for k, v in mc.most_common()), "",
              "**คะแนนเทียบเฉลยชุดเดียวกัน 100 กรณี** (`lenient` = Recall / Precision / F1, `unsup` = unsupported rate)", "",
              "| หมวด | Gemini R / P / F1 | unsup | Groq R / P / F1 | unsup |", "|---|---|---|---|---|"]
        for variant, title in (("gtsub", None), ("gt500", "เทียบเฉลยทั้ง 500 กรณี (ตัวหาร 500 — ตามคู่มือตรง ๆ)")):
            if title:
                L += ["", f"**{title}**", "", "| หมวด | Gemini R / P / F1 | unsup | Groq R / P / F1 | unsup |",
                      "|---|---|---|---|---|"]
            got = {}
            for lab in ("gemini_old", "groq_new"):
                p = OUT_DIR / f"E3_score_{lab}_{variant}" / "metrics_500.json"
                if p.exists():
                    got[lab] = json.loads(p.read_text(encoding="utf-8"))["metrics_by_field"]
            if len(got) < 2:
                L.append("| (ยังไม่มีผล) | | | | |")
                continue
            for fld in SHARED_FIELDS:
                g, q = got["gemini_old"][fld], got["groq_new"][fld]
                L.append(f"| {fld} | {g['lenient_score']:.3f} / {g['lenient_precision']:.3f} / {g['lenient_f1']:.3f} "
                         f"| {g['unsupported_rate']:.2f} "
                         f"| {q['lenient_score']:.3f} / {q['lenient_precision']:.3f} / {q['lenient_f1']:.3f} "
                         f"| {q['unsupported_rate']:.2f} |")
            gt = got["gemini_old"].get("ประเภท", {})
            if gt:
                L.append(f"| ประเภท (เฉพาะ Gemini) | {gt['recall']:.3f} / {gt['precision']:.3f} / {gt['f1']:.3f} | — | ไม่มีหมวดนี้ | — |")
        L += ["", "> `gtsub` คือตัวเลขต่อเคสจริง · `gt500` ต่ำกว่าเพราะ `evaluate_field()` วนทุกแถวใน GT "
                  "เคสที่ไม่มีคำทำนายนับเป็น false negative ดู `DEVIATIONS.md` ข้อ B11", ""]

    # ── E4 / E5 ────────────────────────────────────────────────────────────
    L += ["## E4/E5 ครบกระบวนการ", ""]
    e4 = OUT_DIR / "E4_e2e_results.json"
    if e4.exists():
        d4 = json.loads(e4.read_text(encoding="utf-8"))
        recs = d4.get("recordings", [])
        checks = d4.get("checks", [])
        passed = sum(1 for c in checks if (c.get("ok") if isinstance(c, dict) else False))
        L += ["| ระบบ | สำเร็จ | เวลาถอดเสียงเฉลี่ย | เวลาสรุปเฉลี่ย | เวลารวมเฉลี่ย / สูงสุด | หมวด EMR ที่กรอกเฉลี่ย |",
              "|---|---|---|---|---|---|",
              f"| ระบบเก่า (E5) | ยังไม่ได้รัน | — | — | — | — |",
              f"| ระบบใหม่ (E4) | {sum(1 for r in recs if r.get('status') == 'COMPLETED')}/{len(recs)} "
              f"| — | — | {_mean(r.get('elapsed') for r in recs)} / "
              f"{max((r.get('elapsed') or 0) for r in recs) if recs else '—'} | — |", "",
              f"ผลตรวจระบบใหม่ (E4): ผ่าน {passed} / {len(checks)} รายการ", ""]
    else:
        L += ["ยังไม่ได้รัน", ""]

    # ── E6 ─────────────────────────────────────────────────────────────────
    L += ["## E6 fp16 vs fp32", ""]
    if not e6:
        L += ["ยังไม่ได้รัน", ""]
    else:
        L += ["| dtype | n | CER เฉลี่ย (dict) | RTF |", "|---|---|---|---|"]
        ok32 = [r for r in e1 if r.get("arm") == "new_whisper" and r.get("status") == "ok"]
        ok16 = [r for r in e6 if r.get("status") == "ok"]
        for lab, ok in (("float32", ok32), ("float16", ok16)):
            if not ok:
                continue
            dur = sum(r["dur"] for r in ok)
            ela = sum(r["elapsed"] for r in ok)
            L.append(f"| {lab} | {len(ok)} | {_mean(r['cer_dict'] for r in ok)} | {round(ela / dur, 3) if dur else '—'} |")
        names16 = {r["file"] for r in ok16}
        A = [r["cer_dict"] for r in sorted(ok32, key=lambda r: r["file"]) if r["file"] in names16]
        B = [r["cer_dict"] for r in sorted(ok16, key=lambda r: r["file"]) if r["file"] in {x["file"] for x in ok32}]
        if A and len(A) == len(B):
            L += ["", f"Wilcoxon fp32 vs fp16: {_wilcoxon(A, B)}", ""]

    L += ["## ข้อสังเกตและข้อจำกัด", "",
          "- ฝั่งระบบเก่ายังรันไม่ได้ครบ (ไม่มี `typhoon-isan-asr-realtime.nemo` และ `HF_TOKEN`) "
          "ตัวเลขฝั่งเก่าทุกช่องจึงว่าง และคู่ Wilcoxon ที่คู่มือข้อ 6 ขอยังคำนวณไม่ได้",
          "- `ref_realtime_dict` **ไม่ใช่** ตัวแทนของ `old_isan` เป็นโมเดล Typhoon ทั่วไป ไม่ใช่รุ่น Isan และไม่ผ่าน pyannote",
          "- สองไฟล์ที่เฉลยไม่ครบ (`2025-10-13_10-30-58`, `2025-10-10_11-24-57`) รายงานทั้งแบบรวมและไม่รวมไว้คู่กันในตาราง E1",
          "- รายละเอียดการเบี่ยงจากแผนทั้งหมดอยู่ใน `DEVIATIONS.md`", ""]

    (OUT_DIR / "SUMMARY.md").write_text("\n".join(L), encoding="utf-8")
    log(f"เขียน {OUT_DIR / 'SUMMARY.md'} แล้ว ({len(L)} บรรทัด)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["E1", "E2", "E3", "E4", "E6"])
    ap.add_argument("--only", help="E1: run a single arm")
    ap.add_argument("--limit", type=int, default=100, help="E3: number of cases (0 = all 500)")
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()

    if args.exp == "E1":
        run_e1(args.only)
    elif args.exp == "E2":
        run_e2()
    elif args.exp == "E3":
        run_e3(args.limit or None)
    elif args.exp == "E4":
        run_e4()
    elif args.exp == "E6":
        run_e6()
    elif not args.summary:
        ap.print_help()
        return
    if args.summary or args.exp:
        build_summary()


if __name__ == "__main__":
    main()
