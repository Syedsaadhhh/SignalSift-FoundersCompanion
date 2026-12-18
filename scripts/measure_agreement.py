"""Measure T1 (LLM label agreement) and T2 (degraded/heuristic agreement) on 40 hand-labelled questions.

Usage:
    .venv\\Scripts\\python.exe scripts\\measure_agreement.py            # uses cached_run.json for demo labels; live LLM for HF sample
    .venv\\Scripts\\python.exe scripts\\measure_agreement.py --no-live   # offline only (heuristic on all 40 + cached LLM on demo)
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from dotenv import load_dotenv  # noqa: E402

from signalsift.heuristics import classify_question  # noqa: E402
from signalsift.pipeline import build_interview  # noqa: E402
from signalsift.prompts import extraction_prompt  # noqa: E402
from signalsift.router import LLMRouter  # noqa: E402
from signalsift.schemas import ExtractionOut  # noqa: E402


def summarize(items: list[dict], pred_key: str) -> dict:
    n = len(items)
    ok = sum(1 for x in items if x.get(pred_key) == x["label"])
    per_label: dict[str, dict] = {}
    for lab in sorted({x["label"] for x in items}):
        sub = [x for x in items if x["label"] == lab]
        hit = sum(1 for x in sub if x.get(pred_key) == lab)
        per_label[lab] = {"n": len(sub), "agree": hit, "rate": round(hit / len(sub), 3)}
    confusion = Counter(f"{x['label']}->{x.get(pred_key)}" for x in items)
    return {
        "n": n, "agree": ok, "agreement": round(ok / n, 3) if n else 0.0,
        "per_label": per_label, "confusion": dict(confusion.most_common()),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-live", action="store_true")
    ap.add_argument("--mode", default="auto")
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")

    labels = json.loads((ROOT / "demo_data" / "eval" / "hand_labels.json").read_text(encoding="utf-8"))
    items = labels["items"]
    corpus = json.loads((ROOT / "demo_data" / "demo_corpus.json").read_text(encoding="utf-8"))
    cached = json.loads((ROOT / "demo_data" / "cached_run.json").read_text(encoding="utf-8"))

    # ---------- Heuristic (degraded mode) on all 40
    for it in items:
        res = classify_question(it["text"])
        it["heuristic"] = res["label"]
        it["heuristic_rewrite_ok"] = bool(res["rewrite"].strip()) if res["label"] != "OK" else True

    # ---------- Cached LLM labels on the 20 demo questions
    audits = {}
    for iv in cached["interviews"]:
        for a in iv.get("audits", []):
            audits[(iv["id"], a["turn_id"])] = a
    for it in items:
        if it["source"] == "demo":
            a = audits.get((it["interview_id"], it["turn_id"]))
            it["llm"] = a["label"] if a else "MISSING"
            it["llm_rewrite_ok"] = bool((a or {}).get("rewrite", "").strip()) if (a or {}).get("label", "OK") != "OK" else True
            it["llm_source"] = (a or {}).get("source", "missing")

    # ---------- LLM on the 20 HF questions (one batched question-audit call; same prompt as production)
    hf_items = [x for x in items if x["source"] == "hf"]
    run_info: dict = {"hf_live": False}
    if not args.no_live:
        turns = [{"turn_id": i + 1, "speaker": "interviewer", "text": x["text"]} for i, x in enumerate(hf_items)]
        iv = {"id": "HF-EVAL", "title": "Hand-labelled HF question audit set", "segment": "evaluation"}
        router = LLMRouter(mode=args.mode, use_env_keys=True)
        out, rec = router.call_json("extract", extraction_prompt(iv, turns), ExtractionOut, interview_id="HF-EVAL")
        run_info["hf_live"] = out is not None
        run_info["hf_call"] = {k: rec.get(k) for k in ("provider", "model", "ok", "latency_ms", "prompt_tokens", "completion_tokens", "error")}
        got = {}
        if out:
            for q in out.get("questions", []):
                tid = int(q.get("turn_id", -1))
                if 1 <= tid <= len(hf_items) and tid not in got:
                    got[tid] = q
        # retry individually for any missing question (max 1 attempt each, batched into one call)
        missing = [i for i in range(1, len(hf_items) + 1) if i not in got]
        if missing:
            turns2 = [{"turn_id": i, "speaker": "interviewer", "text": hf_items[i - 1]["text"]} for i in missing]
            out2, rec2 = router.call_json("extract", extraction_prompt(iv, turns2), ExtractionOut, interview_id="HF-EVAL-RETRY")
            run_info["hf_retry_call"] = {k: rec2.get(k) for k in ("provider", "model", "ok", "latency_ms", "prompt_tokens", "completion_tokens", "error")}
            if out2:
                for q in out2.get("questions", []):
                    tid = int(q.get("turn_id", -1))
                    if tid in missing and tid not in got:
                        got[tid] = q
        for i, x in enumerate(hf_items, start=1):
            q = got.get(i)
            x["llm"] = q["label"] if q else "MISSING"
            x["llm_rewrite_ok"] = bool((q or {}).get("rewrite", "").strip()) if (q or {}).get("label", "OK") != "OK" else True
            x["llm_reason"] = (q or {}).get("reason", "")
        run_info["router_calls"] = router.run_log.get("calls", [])

    # ---------- Summaries
    out: dict = {"run_info": {k: v for k, v in run_info.items() if k != "router_calls"}, "calls": run_info.get("router_calls", [])}
    out["heuristic_all_40"] = summarize(items, "heuristic")
    out["heuristic_hf_20"] = summarize(hf_items, "heuristic")
    out["heuristic_demo_20"] = summarize([x for x in items if x["source"] == "demo"], "heuristic")
    if all("llm" in x for x in items):
        out["llm_all_40"] = summarize(items, "llm")
        out["llm_hf_20"] = summarize(hf_items, "llm")
        out["llm_demo_20"] = summarize([x for x in items if x["source"] == "demo"], "llm")
        # rewrite coverage for flagged questions
        flagged = [x for x in items if x["label"] != "OK"]
        out["llm_rewrite_coverage"] = {
            "flagged_total": len(flagged),
            "with_rewrite": sum(1 for x in flagged if x.get("llm_rewrite_ok")),
            "heuristic_with_rewrite": sum(1 for x in flagged if x.get("heuristic_rewrite_ok")),
            "missing_rewrite_ids": [x["id"] for x in flagged if not x.get("llm_rewrite_ok")],
        }
    out["heuristic_rewrite_coverage"] = {
        "flagged_total": sum(1 for x in items if x["label"] != "OK"),
        "with_rewrite": sum(1 for x in items if x["label"] != "OK" and x.get("heuristic_rewrite_ok")),
    }
    out["items"] = items

    res_path = ROOT / "demo_data" / "eval" / "agreement_results.json"
    res_path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

    # ---------- Print report
    print("=== T1 / T2 QUESTION-AUDIT AGREEMENT ===")
    print("HF live call:", run_info.get("hf_call"))
    if run_info.get("hf_retry_call"):
        print("HF retry call:", run_info.get("hf_retry_call"))
    for k in ("llm_all_40", "llm_hf_20", "llm_demo_20", "heuristic_all_40", "heuristic_hf_20", "heuristic_demo_20"):
        if k in out:
            s = out[k]
            print(f"\n{k}: {s['agree']}/{s['n']} = {s['agreement']*100:.1f}%  | per-label: " + ", ".join(f"{lab} {v['agree']}/{v['n']}" for lab, v in s["per_label"].items()))
    if "llm_all_40" in out:
        print("\nRewrite coverage (LLM):", out["llm_rewrite_coverage"])
        print("\nLLM confusion (gold->pred):", out["llm_all_40"]["confusion"])
        print("\nDisagreements (LLM):")
        for x in items:
            if x.get("llm") != x["label"]:
                print(f"  {x['id']} [{x['source']}] gold={x['label']} llm={x.get('llm')} :: {x['text'][:110]}")
        print("\nDisagreements (heuristic):")
        for x in items:
            if x.get("heuristic") != x["label"]:
                print(f"  {x['id']} [{x['source']}] gold={x['label']} heur={x.get('heuristic')} :: {x['text'][:110]}")
    print(f"\nwrote {res_path}")


if __name__ == "__main__":
    main()
