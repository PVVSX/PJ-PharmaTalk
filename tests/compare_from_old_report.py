"""Score the previous generation's stored output, without re-running its models.

The earlier system (result_record/, by Tanasphon: Typhoon Isan ASR + pyannote 3.1) cannot be
re-run here — its .nemo weights and a pyannote HF token are not available on this machine.
But its transcripts were committed to the repo, with the pyannote speaker labels still on them:

    result_record/data/text_from_speech/recording_<stem>.txt
        ผู้พูด 1: ...
        ผู้พูด 2: ...

Seven of those line up with ground_truth/, so its CER and its speaker-role accuracy can be
measured from the stored text using exactly the metric functions the new system was scored with.

    python tests/compare_from_old_report.py

Writes logs/compare/OLD_from_report.jsonl (one row per file per method).
"""
from __future__ import annotations

import json
import re
import sys
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stt_compare import cer, norm, read_gt  # noqa: E402  (published metric definitions)
from compare_old_new import CLIENT, PHARM, gt_turns, role_accuracy  # noqa: E402

OLD_DIR = ROOT / "result_record" / "data" / "text_from_speech"
GT_DIR = ROOT / "ground_truth"
OUT = ROOT / "logs" / "compare" / "OLD_from_report.jsonl"

_SPK = re.compile(r"^\s*(ผู้พูด\s*\d+|SPEAKER_\d+)\s*[:：]\s*(.*)$")


def old_turns(path: Path) -> list[tuple[str, str]]:
    """(speaker-id, text) turns as pyannote labelled them — roles are not assigned yet."""
    out: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _SPK.match(line.strip())
        if m and m.group(2).strip():
            out.append((re.sub(r"\s+", "", m.group(1)), m.group(2).strip()))
    return out


def map_roles(turns: list[tuple[str, str]], pharm_speaker: str) -> list[tuple[str, str]]:
    """One speaker id becomes the pharmacist, everyone else the patient (guide E2)."""
    return [(PHARM if spk == pharm_speaker else CLIENT, txt) for spk, txt in turns]


def main() -> None:
    pairs = []
    for gt in sorted(GT_DIR.glob("*.txt")):
        old = OLD_DIR / f"recording_{gt.stem}.txt"
        if old.exists():
            pairs.append((gt, old))
    print(f"ไฟล์ที่มีทั้งผลรุ่นพี่และเฉลย: {len(pairs)}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for gt, old in pairs:
        ref_text = read_gt(gt)                 # plain reference text, labels stripped
        ref_turns = gt_turns(gt)               # (P|C, text) reference turns
        turns = old_turns(old)
        speakers = sorted({s for s, _ in turns})
        hyp_text = " ".join(t for _, t in turns)

        # ---- transcription accuracy (same cer() as every other arm)
        rows.append({
            "file": f"recording_{gt.stem}.wav", "method": "old_isan", "kind": "stt",
            "n_speakers_detected": len(speakers), "turns": len(turns),
            "cer_raw": cer(hyp_text, ref_text),
            "hyp_chars": len(norm(hyp_text)), "ref_chars": len(norm(ref_text)),
            "source": str(old.relative_to(ROOT)), "status": "ok",
        })

        # ---- speaker roles, three ways of turning "ผู้พูด N" into pharmacist/patient
        chars = {s: sum(len(norm(t)) for sp, t in turns if sp == s) for s in speakers}
        first = turns[0][0] if turns else None
        most = max(chars, key=lambda s: chars[s]) if chars else None

        variants = {
            "old_first": [first] if first else [],
            "old_most": [most] if most else [],
            "old_oracle": list(speakers),      # best achievable assignment = upper bound
        }
        for method, cands in variants.items():
            best, best_pick = None, None
            for pick in cands:
                sc = role_accuracy(map_roles(turns, pick), ref_turns)
                if sc["role_acc"] is not None and (best is None or sc["role_acc"] > best["role_acc"]):
                    best, best_pick = sc, pick
            if best is None:
                rows.append({"file": f"recording_{gt.stem}.wav", "method": method, "kind": "roles",
                             "status": "error", "error": "no speaker turns parsed"})
                continue
            rows.append({"file": f"recording_{gt.stem}.wav", "method": method, "kind": "roles",
                         **best, "pharmacist_speaker": best_pick,
                         "n_speakers_detected": len(speakers), "status": "ok"})

        # ---- baseline on the same files, so the old side has its own reference point
        gold_all = sum(len(norm(t)) for _, t in ref_turns)
        gold_p = sum(len(norm(t)) for r, t in ref_turns if r == PHARM)
        rows.append({"file": f"recording_{gt.stem}.wav", "method": "baseline_all_P", "kind": "roles",
                     "role_acc": round(gold_p / gold_all, 4) if gold_all else None,
                     "coverage": 1.0, "ref_chars": gold_all, "status": "ok"})

    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"เขียน {OUT} แล้ว ({len(rows)} แถว)")

    for method in ("old_isan", "old_first", "old_most", "old_oracle", "baseline_all_P"):
        rs = [r for r in rows if r["method"] == method and r.get("status") == "ok"]
        if not rs:
            continue
        if method == "old_isan":
            v = [r["cer_raw"] for r in rs]
            print(f"  {method:<16} n={len(rs)}  CER เฉลี่ย {sum(v)/len(v):.4f}")
        else:
            v = [r["role_acc"] for r in rs if r.get("role_acc") is not None]
            print(f"  {method:<16} n={len(rs)}  role_acc เฉลี่ย {sum(v)/len(v):.4f}")


if __name__ == "__main__":
    main()
