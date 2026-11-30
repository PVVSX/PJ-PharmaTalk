# -*- coding: utf-8 -*-
"""Whisper vs Realtime ablation (NEW file; does not change the app).
Same audio, same chunks, same normalisation/CER. Only Whisper decoding / chunk filtering differs per arm.
  A  whisper, current app settings (no_repeat_ngram_size=4, repetition_penalty=1.15)
  B  whisper, language/task only (no repetition constraints)
  C  B + drop chunks with almost no speech frames
  D  C + post-filter of hallucinated chunk text (compression ratio / chars-per-second)
  RC realtime + the same chunk filter as C   (fairness control)
Results: logs/compare/ablation/<arm>.jsonl (resumable), summary: logs/compare/ablation/SUMMARY.md
Run (cloud off, real audio stays local):  PHARMALOG_DISABLE_CLOUD=1 python tests/whisper_ablation.py [--arms B C D RC] [--limit N]
Public-clip sanity check: --public-dir DIR (pairs NAME.wav + NAME.txt), results arm names get suffix _pub."""
from __future__ import annotations
import argparse, json, os, re, sys, time, zlib, statistics as st
from pathlib import Path
os.environ.setdefault("PHARMALOG_DISABLE_CLOUD", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
OUT = ROOT / "logs" / "compare" / "ablation"; OUT.mkdir(parents=True, exist_ok=True)
import numpy as np
from stt_compare import norm, read_gt, pairs   # reuse the exact normaliser / ground-truth reader of the main test

def sdi(h, r):
    n, m = len(r), len(h)
    if n == 0: return (0, 0, m)
    if m == 0: return (0, n, 0)
    ra = np.array([ord(c) for c in r], np.int32); ha = np.array([ord(c) for c in h], np.int32)
    M = np.zeros((n + 1, m + 1), np.int32); M[0] = np.arange(m + 1); M[:, 0] = np.arange(n + 1); ar = np.arange(m + 1, dtype=np.int32)
    for i in range(1, n + 1):
        a = np.empty(m + 1, np.int32); a[0] = i
        a[1:] = np.minimum(M[i - 1, :-1] + (ha != ra[i - 1]), M[i - 1, 1:] + 1)
        M[i] = np.minimum.accumulate(a - ar) + ar
    i, j, S, D, I = n, m, 0, 0, 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and M[i, j] == M[i - 1, j - 1] + (r[i - 1] != h[j - 1]): S += r[i - 1] != h[j - 1]; i -= 1; j -= 1
        elif i > 0 and M[i, j] == M[i - 1, j] + 1: D += 1; i -= 1
        else: I += 1; j -= 1
    return (int(S), int(D), int(I))

SPEECH_RATIO_MIN = float(os.environ.get("ABL_SPEECH_RATIO_MIN", "0.10"))
DB_BELOW_PEAK = float(os.environ.get("ABL_DB_BELOW_PEAK", "25"))
MAX_CPS = float(os.environ.get("ABL_MAX_CHARS_PER_S", "14"))
MAX_ZRATIO = float(os.environ.get("ABL_MAX_ZLIB_RATIO", "2.4"))

def speech_ratio(c, sr=16000):
    from unified_app.modules.audio_utils import frame_db
    db = frame_db(c, sr, 0.03)
    if len(db) == 0: return 0.0
    return float((db > (np.percentile(db, 95) - DB_BELOW_PEAK)).mean())

def halluc(text, dur):
    b = text.encode("utf-8")
    z = len(b) / max(1, len(zlib.compress(b)))
    return (len(norm(text)) / max(dur, 0.1)) > MAX_CPS or z > MAX_ZRATIO

ARMS = {"A": dict(engine="whisper", gk={"language": "th", "task": "transcribe", "no_repeat_ngram_size": 4, "repetition_penalty": 1.15}, vad=False, post=False),
        "B": dict(engine="whisper", gk={"language": "th", "task": "transcribe"}, vad=False, post=False),
        "C": dict(engine="whisper", gk={"language": "th", "task": "transcribe"}, vad=True, post=False),
        "D": dict(engine="whisper", gk={"language": "th", "task": "transcribe"}, vad=True, post=True),
        "RC": dict(engine="realtime", gk=None, vad=True, post=False)}

def run_arm(name, files, rec_cache, suffix, log):
    cfg = ARMS[name]; path = OUT / f"{name}{suffix}.jsonl"
    done = {json.loads(l)["file"] for l in path.read_text(encoding="utf-8").splitlines()} if path.exists() else set()
    from unified_app.modules.audio_utils import load_audio, split_on_silence, is_silent
    from unified_app.modules.stt_typhoon import TyphoonASRRecognizer, _clean, CHUNK_MAX_S
    if cfg["engine"] not in rec_cache:
        r = TyphoonASRRecognizer(engine=cfg["engine"]); assert r.load_model(), r.load_error; rec_cache[cfg["engine"]] = r
    rec = rec_cache[cfg["engine"]]
    for gt, wav in files:
        nm = Path(wav).name
        if nm in done: continue
        t0 = time.time(); y = load_audio(wav); dur = len(y) / 16000.0
        spans = [(a, b) for a, b in split_on_silence(y, 16000, max_s=CHUNK_MAX_S) if not is_silent(y[a:b])]
        dropped_vad = 0
        if cfg["vad"]:
            k = [(a, b) for a, b in spans if speech_ratio(y[a:b]) >= SPEECH_RATIO_MIN]; dropped_vad = len(spans) - len(k); spans = k
        chunks = [y[a:b] for a, b in spans]
        if cfg["engine"] == "whisper":
            res = rec.model([{"raw": c, "sampling_rate": 16000} for c in chunks], batch_size=2, generate_kwargs=cfg["gk"])
            texts = [r.get("text", "") if isinstance(r, dict) else str(r) for r in res]
        else:
            texts = rec._run_realtime(chunks)
        dropped_post = 0; kept = []
        for (a, b), t in zip(spans, texts):
            t = _clean(t)
            if cfg["post"] and halluc(t, (b - a) / 16000.0): dropped_post += 1; continue
            if t: kept.append(t)
        hyp = " ".join(kept); ref = norm(read_gt(gt)); h = norm(hyp); S, D, I = sdi(h, ref)
        row = dict(arm=name + suffix, file=nm, dur=round(dur, 2), elapsed=round(time.time() - t0, 1), ref_len=len(ref), hyp_len=len(h), S=S, D=D, I=I,
                   cer=round((S + D + I) / max(1, len(ref)), 4), chunks=len(spans), dropped_vad=dropped_vad, dropped_post=dropped_post, text=hyp)
        with open(path, "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        log(name + suffix, nm, f"CER {row['cer']:.3f} S{S} D{D} I{I} drop_vad={dropped_vad} drop_post={dropped_post}")

def summarize(suffix):
    rows = {}
    for p in sorted(OUT.glob(f"*{suffix}.jsonl")):
        arm = p.stem
        if suffix == "" and arm.endswith("_pub"): continue
        rows[arm] = {json.loads(l)["file"]: json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()}
    try:
        from scipy.stats import wilcoxon
    except Exception: wilcoxon = None
    lines = ["# Whisper ablation summary", "", "| arm | n | CER mean % | CER median % | S % | D % | I % | (S+D)/ref % | chunks dropped (vad/post) |", "|---|---|---|---|---|---|---|---|---|"]
    for arm, d in rows.items():
        v = list(d.values()); T = sum(x["ref_len"] for x in v)
        lines.append(f"| {arm} | {len(v)} | {100*st.mean(x['cer'] for x in v):.1f} | {100*st.median(x['cer'] for x in v):.1f} | {100*sum(x['S'] for x in v)/T:.1f} | {100*sum(x['D'] for x in v)/T:.1f} | {100*sum(x['I'] for x in v)/T:.1f} | {100*sum(x['S']+x['D'] for x in v)/T:.1f} | {sum(x['dropped_vad'] for x in v)}/{sum(x['dropped_post'] for x in v)} |")
    arms = list(rows)
    if len(arms) > 1:
        lines += ["", "## Paired comparison (per-file CER), first arm vs each other arm", ""]
        base = arms[0]
        for o in arms[1:]:
            fs = sorted(set(rows[base]) & set(rows[o])); a = [rows[base][f]["cer"] for f in fs]; b = [rows[o][f]["cer"] for f in fs]
            p = f"{wilcoxon(a, b).pvalue:.3g}" if wilcoxon and len(fs) > 5 and a != b else "n/a"
            lines.append(f"- {base} vs {o}: n={len(fs)}, {base} better in {sum(x<y for x,y in zip(a,b))}, {o} better in {sum(y<x for x,y in zip(a,b))}, Wilcoxon p={p}")
    (OUT / f"SUMMARY{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8"); print("\n".join(lines))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--arms", nargs="+", default=["B", "C", "D", "RC"]); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--public-dir", default=""); ap.add_argument("--tag", default=""); ap.add_argument("--only", nargs="*", default=[]); a = ap.parse_args()
    logf = open(OUT / "progress.txt", "a", encoding="utf-8")
    def log(*x): s = time.strftime("%H:%M:%S ") + " ".join(map(str, x)); print(s, flush=True); logf.write(s + "\n"); logf.flush()
    if a.public_dir:
        d = Path(a.public_dir); files = [(t, t.with_suffix(".wav")) for t in sorted(d.glob("*.txt")) if t.with_suffix(".wav").exists()]
        # public ground truth is plain text: read it directly
        import stt_compare as sc; sc.read_gt = lambda p: Path(p).read_text(encoding="utf-8"); globals()["read_gt"] = sc.read_gt; suffix = "_pub"
    else:
        files = pairs(); suffix = ""
    if a.only: files = [x for x in files if any(o in str(x[1]) for o in a.only)]
    if a.tag: suffix = suffix + a.tag
    if a.limit: files = files[: a.limit]
    log(f"{len(files)} files; arms {a.arms}; suffix '{suffix}'"); cache = {}
    for arm in a.arms: run_arm(arm, files, cache, suffix, log)
    summarize(suffix)

if __name__ == "__main__": main()
