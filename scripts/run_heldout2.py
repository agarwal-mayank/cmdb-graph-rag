"""Score held-out set 2, the blind test for the Haiku reader (#34). The run costs money.

    uv run python scripts/run_heldout2.py --count   # free: real token count and a quote
    uv run python scripts/run_heldout2.py --run     # paid: once, all 250 CIs, hard stop at $1

Only option 0 (all 250 CI cards, the choice from #32), on both versions of Mayank's wording.
The keyword rules are scored alongside for free. Before anything, the reader's fingerprint is
checked against the one sealed before the wording existed. Same price table, spend guard and
grading as scripts/run_reader.py.

Writes results/heldout2_run.json, results/heldout2.jsonl and results/heldout2.md.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from run_reader import CAP_USD, PRICE, QUOTE_LIMIT_USD, cost, grade, load_env  # noqa: E402

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl  # noqa: E402
from cmdb_graph_rag.exam import fill_messy  # noqa: E402
from cmdb_graph_rag.graph_search import answer  # noqa: E402
from cmdb_graph_rag.heldout import READER_FILES, rules_fingerprint  # noqa: E402
from cmdb_graph_rag.reader import MAX_TOKENS, MODEL, build_request, to_intent  # noqa: E402
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors  # noqa: E402

ROOT = DATA_DIR.parent
VERSIONS = [("as_written", "heldout2_wording.json"), ("clarified", "heldout2_wording_clarified.json")]
ASSUMED_OUTPUT_TOKENS = 600


def question_sets():
    slots = read_jsonl(DATA_DIR / "heldout2_slots.jsonl")
    sets, credits = {}, {}
    for name, file in VERSIONS:
        texts = json.loads((DATA_DIR / file).read_text(encoding="utf-8"))
        credits[name] = texts.pop("_written_by")
        sets[name] = fill_messy(slots, texts)
    return sets, credits


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--count", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = parser.parse_args()

    sealed = json.loads((DATA_DIR / "heldout2_reader.json").read_text(encoding="utf-8"))
    if rules_fingerprint(READER_FILES) != sealed["sha256"]:
        raise SystemExit("reader.py changed after set 2 was sealed, so this would not be a blind test.")
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("No ANTHROPIC_API_KEY in the environment or .env.")
    client = anthropic.Anthropic()
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    sets, credits = question_sets()

    if args.count:
        tokens = [client.messages.count_tokens(**{k: v for k, v in build_request(q["question"], documents).items()
                                                  if k in ("model", "system", "messages", "output_config")}).input_tokens
                  for qs in sets.values() for q in qs]
        worst = (sum(tokens) * PRICE["cache_write"] + len(tokens) * ASSUMED_OUTPUT_TOKENS * PRICE["output"]) / 1e6
        print(f"{len(tokens)} calls, {sum(tokens):,} input tokens ({max(tokens):,} per call at most)")
        print(f"quote, worst case (no cache hits): ${worst:.4f}; cap ${CAP_USD:.2f}; re-quote above ${QUOTE_LIMIT_USD:.2f}")
        return

    log_path = ROOT / "results" / "heldout2_run.json"
    if log_path.exists():
        raise SystemExit("Already run once (results/heldout2_run.json exists).")
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    embedder = OllamaEmbedder()
    vector = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))

    spent, calls, models, rows, stopped, prompt_tokens = 0.0, [], set(), [], None, 30_000
    for name, questions in sets.items():
        for q in questions:
            rows.append({"set": name, "id": q["id"], "type": q["type"], "question": q["question"], "option": "keyword_rules",
                         **grade(q, answer(q["question"], graph, groups, vector))})
            worst_next = (prompt_tokens * PRICE["cache_write"] + MAX_TOKENS * PRICE["output"]) / 1e6
            if spent + worst_next > CAP_USD:
                stopped = f"stopped before {name} {q['id']}: ${spent:.4f} spent"
                break
            response = client.messages.create(**build_request(q["question"], documents))
            u = response.usage
            spent += cost(u)
            models.add(response.model)
            prompt_tokens = u.input_tokens + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
            calls.append({"set": name, "id": q["id"], "request_id": response._request_id, "model": response.model,
                          "stop_reason": response.stop_reason, "input": u.input_tokens,
                          "cache_write": u.cache_creation_input_tokens or 0, "cache_read": u.cache_read_input_tokens or 0,
                          "output": u.output_tokens, "usd": round(cost(u), 6)})
            row = {"set": name, "id": q["id"], "type": q["type"], "question": q["question"], "option": "all_250"}
            if response.stop_reason != "end_turn":
                rows.append({**row, "status": f"reader_failed: {response.stop_reason}", "exact": False, "sound": False,
                             "intent_ok": False, "linked_ok": False if q.get("target") else None, "recall@n": 0.0})
                continue
            reading = to_intent(json.loads(next(b.text for b in reversed(response.content) if b.type == "text")), graph)
            r = answer(q["question"], graph, groups, intent=reading["intent"], linked_ids=reading["ids"])
            rows.append({**row, **grade(q, r), "unsure": reading["unsure"], "reason": reading["reason"],
                         "reader_warnings": reading["warnings"]})
        if stopped:
            break

    log = {"model_requested": MODEL, "models_served": sorted(models), "sdk": anthropic.__version__,
           "reader_sha256": sealed["sha256"], "calls": len(calls), "usd_spent": round(spent, 4), "cap_usd": CAP_USD,
           "stopped": stopped, "prices_per_mtok": PRICE, "per_call": calls}
    log_path.write_text(json.dumps(log, indent=2), encoding="utf-8", newline="\n")
    with (ROOT / "results" / "heldout2.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    lines = ["| Question | Type | Rules: exactly right | Haiku: exactly right | Haiku: read right | Haiku: right CI | Haiku unsure |",
             "|---|---|---|---|---|---|---|"]
    yes = {True: "yes", False: "no", None: "n/a"}
    out = []
    for name, _ in VERSIONS:
        out.append(f"\n**{name.replace('_', ' ').capitalize()}** ({credits[name]})\n")
        out.append("\n".join(lines))
        for q in sets[name]:
            rule = next(r for r in rows if r["set"] == name and r["id"] == q["id"] and r["option"] == "keyword_rules")
            h = next((r for r in rows if r["set"] == name and r["id"] == q["id"] and r["option"] == "all_250"), None)
            if h:
                out.append(f"| {q['id']} | {q['type']} | {yes[rule['exact']]} | {yes[h['exact']]} | {yes[h['intent_ok']]} | "
                           f"{yes[h['linked_ok']]} | {yes[h.get('unsure')]} |")
        g = [r for r in rows if r["set"] == name]
        out.append(f"| **All** | | {sum(r['exact'] for r in g if r['option'] == 'keyword_rules')} of 10 | "
                   f"{sum(r['exact'] for r in g if r['option'] == 'all_250')} of 10 | | | |")
    head = (f"# Held-out set 2: the blind test for the Haiku reader\n\nModel {', '.join(sorted(models))}; reader sealed "
            f"{sealed['sealed_on']} (sha256 {sealed['sha256'][:12]}), before the wording existed. {len(calls)} calls, "
            f"${spent:.4f} spent (cap ${CAP_USD:.2f}).{(' ' + stopped) if stopped else ''}\n")
    (ROOT / "results" / "heldout2.md").write_text(head + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(head + "\n".join(out))


if __name__ == "__main__":
    main()
