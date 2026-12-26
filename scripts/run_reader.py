"""Haiku reads the questions, the graph answers them (#32). This one costs money.

    uv run python scripts/run_reader.py --count     # free: count real tokens, print a quote
    uv run python scripts/run_reader.py --run       # paid: the one approved run, hard stop at $1
    uv run python scripts/run_reader.py --rescore   # free: re-grade the saved readings against the corrected key

Three ways of showing Haiku the CIs, on the 40 exam questions and the 10 held-out ones
(as written, and clarified): (0) all 250 cards, (1) vector top 10, (2) 70/30 hybrid top 10.
The keyword rules (Level 3) are scored alongside, for free, as the baseline.

Credentials come from the environment or the project's .env (git-ignored), read by the
Anthropic SDK; the key is never printed. Spend is worked out from each response's usage
at the Haiku 5.5 prices below, and the run stops before any call that could take the total
past the cap. It refuses to run twice: delete results/reader_run.json to run again.

Writes results/reader_run.json (calls, usage, spend), results/reader.jsonl and results/reader.md.
"""

import argparse
import json
import os
from pathlib import Path

import anthropic

from cmdb_graph_rag.candidates import KeywordIndex, hybrid
from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.exam import fill_messy
from cmdb_graph_rag.graph_search import answer
from cmdb_graph_rag.heldout import apply_corrections
from cmdb_graph_rag.reader import MAX_TOKENS, MODEL, build_request, to_intent
from cmdb_graph_rag.scoring import score_question
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent
CAP_USD = 1.00
QUOTE_LIMIT_USD = 0.50
# Claude Haiku 5.5, prompts up to 100K tokens, USD per million tokens (pricing page, 26 Dec 2026).
PRICE = {"input": 0.10, "cache_write": 0.125, "cache_read": 0.01, "output": 0.50}
OPTIONS = ["all_250", "vector_top10", "hybrid_top10"]
ASSUMED_OUTPUT_TOKENS = 600  # for the quote only; the run uses real usage


def load_env():
    """Put KEY=value lines from .env into the environment (without overriding what's set)."""
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                if value.strip():
                    os.environ.setdefault(key.strip(), value.strip())


def cost(usage) -> float:
    return (usage.input_tokens * PRICE["input"]
            + (usage.cache_creation_input_tokens or 0) * PRICE["cache_write"]
            + (usage.cache_read_input_tokens or 0) * PRICE["cache_read"]
            + usage.output_tokens * PRICE["output"]) / 1_000_000


def question_sets(corrected=False):
    sets = {"exam": read_jsonl(DATA_DIR / "exam.jsonl")}
    slots = read_jsonl(DATA_DIR / "heldout_slots.jsonl")
    if corrected:
        fixes = json.loads((DATA_DIR / "heldout_corrections.json").read_text(encoding="utf-8"))
        fixes.pop("_why", None)
        slots = apply_corrections(slots, fixes)
    for name, file in [("heldout_as_written", "heldout_wording.json"), ("heldout_clarified", "heldout_wording_clarified.json")]:
        texts = json.loads((DATA_DIR / file).read_text(encoding="utf-8"))
        texts.pop("_written_by", None)
        sets[name] = fill_messy(slots, texts)
    return sets


def shortlist_for(option, question, vector, keyword):
    if option == "all_250":
        return None
    if option == "vector_top10":
        return vector.search(question, k=10)
    return hybrid(question, vector, keyword, k=10)


def true_intent(q):
    return {f: q.get(f) for f in ("type", "answer_class", "attribute", "filters")}


def grade(q, r):
    linked_ok = q["target"] in r["linked"] if q.get("target") else None
    exact = r["status"] == "ok" and r["ids"] == q["answer_ids"] and r["value"] == q["answer_value"]
    return {**score_question(q, r["ids"]), "status": r["status"], "intent": r["intent"], "intent_ok": r["intent"] == true_intent(q),
            "linked": r["linked"], "linked_ok": linked_ok, "value": r["value"], "exact": exact,
            "sound": exact and linked_ok is not False}


def count(client, documents, sets, vector, keyword):
    """Free: real input tokens for every request the run would send, then a quote."""
    total = {o: 0 for o in OPTIONS}
    n = 0
    for questions in sets.values():
        for q in questions:
            n += 1
            for option in OPTIONS:
                req = build_request(q["question"], documents, shortlist_for(option, q["question"], vector, keyword))
                tokens = client.messages.count_tokens(model=req["model"], system=req["system"], messages=req["messages"],
                                                      output_config=req["output_config"]).input_tokens
                total[option] += tokens
    calls = n * len(OPTIONS)
    out = calls * ASSUMED_OUTPUT_TOKENS * PRICE["output"] / 1e6
    # Option 0's prompt is nearly all cached prefix: price it as one write per call (worst case, cache never hits)
    # and as cache reads after the first call (best case).
    worst_in = sum(total[o] for o in OPTIONS) * PRICE["cache_write"] / 1e6
    print(f"{n} questions x {len(OPTIONS)} options = {calls} calls")
    for o in OPTIONS:
        print(f"  {o}: {total[o]:,} input tokens in all, {total[o] // n:,} per call")
    print(f"output assumed {ASSUMED_OUTPUT_TOKENS} tokens per call: ${out:.3f}")
    print(f"quote, worst case (no cache hits, all input at the cache-write price): ${worst_in + out:.3f}")
    print(f"cap ${CAP_USD:.2f}; re-quote needed above ${QUOTE_LIMIT_USD:.2f}")


def run(client, graph, groups, documents, sets, vector, keyword):
    log_path = ROOT / "results" / "reader_run.json"
    if log_path.exists():
        raise SystemExit("Already run once (results/reader_run.json exists). Delete it to run again.")
    prompt_tokens = {}  # worst-case input size per option, from the first call's usage
    spent, calls, models, rows = 0.0, [], set(), []
    stopped = None
    for set_name, questions in sets.items():
        for q in questions:
            rules = grade(q, answer(q["question"], graph, groups, vector))
            rows.append({"set": set_name, "id": q["id"], "type": q["type"], "style": q.get("style"),
                         "question": q["question"], "option": "keyword_rules", **rules})
            for option in OPTIONS:
                shortlist = shortlist_for(option, q["question"], vector, keyword)
                req = build_request(q["question"], documents, shortlist)
                worst_next = (prompt_tokens.get(option, 30_000) * PRICE["cache_write"] + MAX_TOKENS * PRICE["output"]) / 1e6
                if spent + worst_next > CAP_USD:
                    stopped = f"stopped before {set_name} {q['id']} {option}: ${spent:.4f} spent, next call could cost ${worst_next:.4f}"
                    break
                try:
                    response = client.messages.create(**req)
                except anthropic.APIStatusError as e:
                    stopped = f"API error on {set_name} {q['id']} {option}: {e.status_code} {e.message}"
                    break
                u = response.usage
                c = cost(u)
                spent += c
                models.add(response.model)
                prompt_tokens[option] = u.input_tokens + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
                calls.append({"set": set_name, "id": q["id"], "option": option, "request_id": response._request_id,
                              "model": response.model, "stop_reason": response.stop_reason,
                              "input": u.input_tokens, "cache_write": u.cache_creation_input_tokens or 0,
                              "cache_read": u.cache_read_input_tokens or 0, "output": u.output_tokens, "usd": round(c, 6)})
                row = {"set": set_name, "id": q["id"], "type": q["type"], "style": q.get("style"),
                       "question": q["question"], "option": option, "shortlist_has_target":
                       None if shortlist is None or not q.get("target") else q["target"] in shortlist}
                if response.stop_reason != "end_turn":
                    rows.append({**row, "status": f"reader_failed: {response.stop_reason}", "exact": False, "sound": False,
                                 "intent_ok": False, "linked_ok": False if q.get("target") else None, "recall@n": 0.0})
                    continue
                text = next(b.text for b in reversed(response.content) if b.type == "text")
                reading = to_intent(json.loads(text), graph, None if shortlist is None else set(shortlist))
                r = answer(q["question"], graph, groups, intent=reading["intent"], linked_ids=reading["ids"])
                rows.append({**row, **grade(q, r), "unsure": reading["unsure"], "reason": reading["reason"],
                             "reader_warnings": reading["warnings"]})
            if stopped:
                break
        if stopped:
            break

    log = {"model_requested": MODEL, "models_served": sorted(models), "sdk": anthropic.__version__,
           "calls": len(calls), "usd_spent": round(spent, 4), "cap_usd": CAP_USD, "stopped": stopped,
           "prices_per_mtok": PRICE, "per_call": calls}
    log_path.write_text(json.dumps(log, indent=2), encoding="utf-8", newline="\n")
    with (ROOT / "results" / "reader.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    write_table(rows, log)


def write_table(rows, log, name="reader", note=""):
    sets = ["exam", "heldout_as_written", "heldout_clarified"]
    labels = {"exam": "Exam (40)", "heldout_as_written": "Held-out as written (10)", "heldout_clarified": "Held-out clarified (10)"}
    lines = ["| Questions | Reader | Exactly right | Sound | Graph recall@n | Read right | Linked right |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for s in sets:
        for option in ["keyword_rules", *OPTIONS]:
            g = [r for r in rows if r["set"] == s and r["option"] == option]
            if not g:
                continue
            scored = [r for r in g if r.get("recall@n") is not None]
            recall = sum(r["recall@n"] for r in scored) / len(scored) if scored else 0
            linkable = [r for r in g if r.get("linked_ok") is not None]
            lines.append(f"| {labels[s]} | {option} | {sum(r['exact'] for r in g)} | {sum(r['sound'] for r in g)} | {recall:.2f} | "
                         f"{sum(bool(r.get('intent_ok')) for r in g)} | {sum(bool(r['linked_ok']) for r in linkable)}/{len(linkable)} |")
    table = "\n".join(lines)
    head = (f"# Haiku reads the question (#32)\n\nModel requested {log['model_requested']}, served {', '.join(log['models_served'])}; "
            f"anthropic SDK {log['sdk']}. {log['calls']} calls, ${log['usd_spent']:.4f} spent (cap ${log['cap_usd']:.2f})."
            + (f" {log['stopped']}." if log["stopped"] else "") + "\n\n"
            "Read with care: the reader's instructions were written with the exam and these held-out questions in view, "
            "so this is not a blind test. A fresh held-out set is.\n\n" + note)
    (ROOT / "results" / f"{name}.md").write_text(head + table + "\n", encoding="utf-8", newline="\n")
    print(head + table)


def rescore(graph, groups, vector):
    """Free: grade the saved Haiku readings (and the keyword rules again) against the corrected answer key.

    No API calls: each saved reading's intent and CIs go through the same graph walk.
    """
    log = json.loads((ROOT / "results" / "reader_run.json").read_text(encoding="utf-8"))
    sets = question_sets(corrected=True)
    by_id = {(name, q["id"]): q for name, qs in sets.items() for q in qs}
    rows = []
    for old in read_jsonl(ROOT / "results" / "reader.jsonl"):
        q = by_id[(old["set"], old["id"])]
        if old["option"] == "keyword_rules":
            r = answer(q["question"], graph, groups, vector)
        elif old["status"].startswith("reader_failed"):
            rows.append(old)
            continue
        else:
            r = answer(q["question"], graph, groups, intent=old["intent"], linked_ids=old["linked"])
        rows.append({**old, **grade(q, r)})
    with (ROOT / "results" / "reader_corrected.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    fixed = [f"{q['id']} ({q['corrected']})" for q in sets["heldout_as_written"] if q.get("corrected")]
    note = ("**Corrected answer key.** Re-graded from the saved readings, no new API calls. Answer-key corrections after "
            "domain review by Mayank, made after scoring: " + "; ".join(fixed) + " Original scores: results/reader.md.\n\n")
    write_table(rows, log, name="reader_corrected", note=note)


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--count", action="store_true", help="free: count tokens and quote")
    mode.add_argument("--run", action="store_true", help="paid: the approved run")
    mode.add_argument("--rescore", action="store_true", help="free: re-grade saved readings against the corrected key")
    args = parser.parse_args()

    if args.rescore:
        graph = load_graph(DATA_DIR)
        groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
        documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
        embedder = OllamaEmbedder()
        rescore(graph, groups, VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors")))
        return
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("No ANTHROPIC_API_KEY in the environment or .env.")
    client = anthropic.Anthropic()
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    embedder = OllamaEmbedder()
    vector = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))
    keyword = KeywordIndex(documents)
    sets = question_sets()
    if args.count:
        count(client, documents, sets, vector, keyword)
    else:
        run(client, graph, groups, documents, sets, vector, keyword)


if __name__ == "__main__":
    main()
