"""Build demo_data/cached_run.json by running the real pipeline on the demo corpus.

Usage:
    .venv\\Scripts\\python.exe scripts\\build_demo_run.py            # live free models (keys from .env)
    .venv\\Scripts\\python.exe scripts\\build_demo_run.py --offline  # heuristic only (no API calls)

The cached run stores the pipeline output BEFORE the human checkpoint. The app
replays it with zero API calls; the checkpoint, overrides, memo and next-round
review stay live and interactive.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from dotenv import load_dotenv  # noqa: E402

from signalsift.pipeline import build_interview, finalize_next_round, run_pipeline  # noqa: E402
from signalsift.router import LLMRouter  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="heuristic only, no API calls")
    ap.add_argument("--mode", default="auto", help="auto | gemini | groq | offline")
    ap.add_argument("--out", default=str(ROOT / "demo_data" / "cached_run.json"))
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    corpus = json.loads((ROOT / "demo_data" / "demo_corpus.json").read_text(encoding="utf-8"))
    hypotheses = corpus["hypotheses"]
    interviews = [
        build_interview(
            it["id"], it["title"], it["text"], segment=it["segment"], person=it["person"],
            provenance=it["provenance"], source_urls=it["source_urls"],
        )
        for it in corpus["interviews"]
    ]

    mode = "offline" if args.offline else args.mode
    router = LLMRouter(mode=mode, use_env_keys=True)
    print(f"mode={mode} providers={router.providers}", flush=True)
    t0 = time.time()

    def progress(kind: str, idx: int, total: int, info: dict) -> None:
        calls = router.run_log.get("calls", [])
        last = calls[-1] if calls else None
        extra = ""
        if last:
            extra = f" | last call: {last['provider']}/{last['model']} ok={last['ok']} att={last['attempts']} {last['latency_ms']}ms tok={last['prompt_tokens']}+{last['completion_tokens']}"
            if not last["ok"]:
                extra += f" err={last['error'][:120]}"
        print(f"[{time.time()-t0:6.1f}s] {kind} {idx}/{total} {info}{extra}", flush=True)

    state = run_pipeline(hypotheses, interviews, router, progress_cb=progress)
    state["corpus_label"] = corpus["corpus_label"]
    state["cached_build"] = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "requested_mode": mode,
        "providers_configured": list(router.providers),
        "elapsed_s": round(time.time() - t0, 1),
        "totals": state["run_log"].get("totals", {}),
    }
    print(f"pipeline done in {time.time()-t0:.1f}s; totals={state['run_log'].get('totals')}", flush=True)

    # Next-round plan (1 more call) for the weakest hypothesis
    nr_t0 = time.time()
    plan = finalize_next_round(state, router)
    state["cached_build"]["next_round_source"] = plan.get("source")
    state["cached_build"]["next_round_s"] = round(time.time() - nr_t0, 1)
    state["cached_build"]["totals"] = state["run_log"].get("totals", {})
    state["cached_build"]["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    state["mode"] = "live"  # recorded as produced live; the app relabels it as a cached replay

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size/1024:.0f} KB) in {time.time()-t0:.1f}s", flush=True)

    # ---- Human-readable summary
    print("\n== QUALITY ==", state["quality_overview"])
    print("\n== QUESTION AUDIT (source) ==")
    for iv in state["interviews"]:
        for a in iv["audits"]:
            print(f"  {iv['id']} T{a['turn_id']:02d} {a['label']:<12} [{a['source']}] {a['text'][:70]}")
    print("\n== UNITS ==")
    for iv in state["interviews"]:
        print(f"  {iv['id']} ({iv['extract_source']}, degraded={iv['degraded']}, units={len(iv['units'])}, dropped={len(iv['dropped_quotes'])})")
        for u in iv["units"]:
            print(f"    T{u['turn_id']:02d} L{u['ladder']} {'CONTAM' if u['contaminated'] else 'clean ':5} {str(u['hypothesis_id']):4} {u['relation'][:10]:10} | {u['quote'][:95]}")
        for d in iv["dropped_quotes"]:
            print(f"    DROPPED T{d.get('turn_id')}: {d['reason']} (score {d['best_score']}) :: {d['quote'][:80]}")
    print("\n== EVIDENCE ==")
    for h in hypotheses:
        e = state["evidence"][h["id"]]
        print(f"  {h['id']} lean={e['lean']!r} | sup={e['support_people']} L2+={e['support_people_l2plus']} L3+={e['support_people_l3plus']} | contra={e['contradict_people']} L2+={e['contradict_people_l2plus']} | contam_share={e['contaminated_share']}")
        print(f"      reason: {e['lean_reason']}")
        print(f"      counter [{e.get('counter_source')}]: {e.get('counter_case','')[:220]} cited={e.get('counter_case_cited_ids')}")
    print("\n== NEXT ROUND ==")
    nr = state.get("next_round") or {}
    print(f"  {nr.get('hypothesis_id')} -> {nr.get('target_segment')} | {nr.get('why')} | source={nr.get('source')}")
    for q in nr.get("questions", []):
        print("   -", q)
    print("\n== RUN LOG ==")
    for c in state["run_log"]["calls"]:
        print(f"  {c['step']:<15} {c['interview_id'] or '-':4} {c['provider']:<8} {c['model']:<24} ok={c['ok']} att={c['attempts']} {c['latency_ms']}ms tok={c['prompt_tokens']}+{c['completion_tokens']} fallback_from={c['fallback_from']!r} err={c['error'][:80]!r}")


if __name__ == "__main__":
    main()
