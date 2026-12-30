"""Score Level 5: Haiku writes the answer from the graph's results, code checks it (#42). Paid run.

    uv run python scripts/run_answers.py --count   # free: real token count and a quote
    uv run python scripts/run_answers.py --run     # paid: once, hard stop at $1
    uv run python scripts/run_answers.py --recheck # free: re-check the saved answers with the current check()

Tests the writing step alone: each question's graph result comes from the right reading (the
sealed target and intent), so a miss here is the writer's, not the reader's. Questions: the
exam (40) and the three held-out sets as written (30). Writes results/answers.md/jsonl/_run.json.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
import run_heldout2  # noqa: E402
import run_heldout3  # noqa: E402
from run_reader import CAP_USD, PRICE, QUOTE_LIMIT_USD, cost, load_env, question_sets, true_intent  # noqa: E402

from cmdb_graph_rag.answer import MAX_TOKENS, build_request, check, evidence, write  # noqa: E402
from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl  # noqa: E402
from cmdb_graph_rag.graph_search import answer  # noqa: E402

ROOT = DATA_DIR.parent
ASSUMED_OUTPUT_TOKENS = 800


def questions():
    sets = question_sets(corrected=True)
    return ([("exam", q) for q in sets["exam"]] + [("set1", q) for q in sets["heldout_as_written"]]
            + [("set2", q) for q in run_heldout2.question_sets()[0]["as_written"]]
            + [("set3", q) for q in run_heldout3.questions()[0]])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--count", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    if args.recheck:
        return recheck()
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("No ANTHROPIC_API_KEY in the environment or .env.")
    client = anthropic.Anthropic()
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    items = []
    for name, q in questions():
        r = answer(q["question"], graph, groups, intent=true_intent(q), linked_ids=[q["target"]] if q.get("target") else [])
        items.append((name, q, evidence(q["question"], r, graph)))

    if args.count:
        tokens = [client.messages.count_tokens(**{k: v for k, v in build_request(ev).items()
                                                  if k in ("model", "system", "messages", "output_config")}).input_tokens
                  for _, _, ev in items]
        worst = (sum(tokens) * PRICE["input"] + len(tokens) * ASSUMED_OUTPUT_TOKENS * PRICE["output"]) / 1e6
        print(f"{len(tokens)} calls, {sum(tokens):,} input tokens ({max(tokens):,} per call at most)")
        print(f"quote (no caching; {ASSUMED_OUTPUT_TOKENS} output tokens a call assumed): ${worst:.4f}; "
              f"cap ${CAP_USD:.2f}; re-quote above ${QUOTE_LIMIT_USD:.2f}")
        return

    log_path = ROOT / "results" / "answers_run.json"
    if log_path.exists():
        raise SystemExit("Already run once (results/answers_run.json exists).")
    spent, calls, rows, stopped = 0.0, [], [], None
    for name, q, ev in items:
        if spent + (30_000 * PRICE["input"] + MAX_TOKENS * PRICE["output"]) / 1e6 > CAP_USD:
            stopped = f"stopped before {name} {q['id']}: ${spent:.4f} spent"
            break
        reply, response = write(ev, client)
        spent += cost(response.usage)  # counted even when Haiku stops early: that call is billed too
        calls.append({"set": name, "id": q["id"], "request_id": response._request_id, "model": response.model,
                      "stop_reason": response.stop_reason, "input": response.usage.input_tokens,
                      "output": response.usage.output_tokens, "usd": round(cost(response.usage), 6)})
        if reply is None:
            rows.append({"set": name, "id": q["id"], "faithful": False, "problems": [f"Haiku stopped early: {response.stop_reason}"]})
            continue
        rows.append({"set": name, "id": q["id"], "type": q["type"], "question": q["question"], "answer": reply["answer"],
                     "claims": reply["claims"], **check(reply, ev, graph)})

    log_path.write_text(json.dumps({"models_served": sorted({c["model"] for c in calls}), "calls": len(calls),
                                    "usd_spent": round(spent, 4), "cap_usd": CAP_USD, "stopped": stopped,
                                    "per_call": calls}, indent=2), encoding="utf-8", newline="\n")
    with (ROOT / "results" / "answers.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    out = ["# Level 5: plain-English answers, checked against the graph\n",
           f"{len(calls)} calls, ${spent:.4f} (cap ${CAP_USD:.2f}).{(' ' + stopped) if stopped else ''} The writer is given "
           "the right graph result for each question, so this tests the writing alone.\n",
           "| Set | Questions | Faithful | Mentions warnings when there are some |", "|---|---:|---:|---:|"]
    for s in ("exam", "set1", "set2", "set3"):
        g = [r for r in rows if r["set"] == s]
        out.append(f"| {s} | {len(g)} | {sum(r['faithful'] for r in g)} | {sum(r.get('mentions_warning', False) for r in g)} |")
    out += ["", "Failures:", ""] + [f"- {r['set']} {r['id']}: {'; '.join(r['problems'])}" for r in rows if not r["faithful"]]
    out += ["", "Samples:", ""] + [f"- {r['set']} {r['id']} ({r['question']}): {r['answer']}" for r in rows[::10] if "answer" in r]
    (ROOT / "results" / "answers.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


def recheck() -> None:
    """Free: re-grade the saved answers. Used after fixing checker bugs found in the paid run (#42)."""
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    evs = {}
    for name, q in questions():
        r = answer(q["question"], graph, groups, intent=true_intent(q), linked_ids=[q["target"]] if q.get("target") else [])
        evs[(name, q["id"])] = evidence(q["question"], r, graph)
    saved = read_jsonl(ROOT / "results" / "answers.jsonl")
    rows = [{**r, **check({"answer": r["answer"], "claims": r["claims"]}, evs[(r["set"], r["id"])], graph)} if "claims" in r else r
            for r in saved]
    with (ROOT / "results" / "answers_rechecked.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    out = ["# Level 5, re-checked after fixing three checker bugs\n",
           "Same saved answers as [answers.md](answers.md), no new calls. Fixed in check(): a longer name "
           "(\"Quill Routes v2\") was also read as its prefix (\"Quill Routes\"); a duplicate's twin was read as a "
           "different CI; a count in words (\"Four\") wasn't accepted. Warning mentions now count only answers that "
           "had a warning.\n",
           "| Set | Questions | Faithful (original check) | Faithful (fixed check) | Warnings mentioned |", "|---|---:|---:|---:|---:|"]
    for s_ in ("exam", "set1", "set2", "set3"):
        g = [r for r in rows if r["set"] == s_]
        o = [r for r in saved if r["set"] == s_]
        w = [r for r in g if r.get("mentions_warning") is not None]
        out.append(f"| {s_} | {len(g)} | {sum(r['faithful'] for r in o)} | {sum(r['faithful'] for r in g)} | "
                   f"{sum(r['mentions_warning'] for r in w)} of {len(w)} |")
    out.append(f"| **All** | {len(rows)} | {sum(r['faithful'] for r in saved)} | {sum(r['faithful'] for r in rows)} | |")
    changed = [(o, r) for o, r in zip(saved, rows) if o["faithful"] != r["faithful"]]
    out += ["", f"Re-graded by the checker fix ({len(changed)}, all failed only on the checker's own bug):", ""]
    out += [f"- {r['set']} {r['id']}: was \"{'; '.join(o['problems'])}\"" for o, r in changed]
    out += ["", "Still failing:", ""] + [f"- {r['set']} {r['id']}: {'; '.join(r['problems'])}" for r in rows if not r["faithful"]]
    (ROOT / "results" / "answers_rechecked.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
