"""Score held-out set 3, the blind test of the whole pipeline (#40). The run costs money.

    uv run python scripts/run_heldout3.py --count   # free: real token count and a quote
    uv run python scripts/run_heldout3.py --run     # paid: once, all 250 CIs, hard stop at $1

Haiku reads each question once (all 250 CI cards). Then the frozen clarifying rules decide:
answer, or ask one follow-up on one screen, which a scripted user answers from the sealed key.
Clicks are applied in code, so there are exactly 10 calls. Before anything, the fingerprint of
reader, clarifying rules and graph walk is checked against the one sealed before the wording.

Writes results/heldout3_run.json, results/heldout3.jsonl and results/heldout3.md.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from run_clarify import scripted_user  # noqa: E402
from run_reader import CAP_USD, PRICE, QUOTE_LIMIT_USD, cost, grade, load_env  # noqa: E402

from cmdb_graph_rag.clarify import apply_click, candidates_agree, ci_labels, one_screen, question_text  # noqa: E402
from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl  # noqa: E402
from cmdb_graph_rag.exam import fill_messy  # noqa: E402
from cmdb_graph_rag.graph_search import answer  # noqa: E402
from cmdb_graph_rag.heldout import SYSTEM_FILES, rules_fingerprint  # noqa: E402
from cmdb_graph_rag.reader import MAX_TOKENS, MODEL, build_request, to_intent  # noqa: E402

ROOT = DATA_DIR.parent
ASSUMED_OUTPUT_TOKENS = 600


def questions():
    texts = json.loads((DATA_DIR / "heldout3_wording.json").read_text(encoding="utf-8"))
    credit = texts.pop("_written_by")
    return fill_messy(read_jsonl(DATA_DIR / "heldout3_slots.jsonl"), texts), credit


def score(q, reading, graph, groups):
    """First answer, then the frozen follow-up step. Returns the row's scores."""
    def right(r):
        g = grade(q, answer(q["question"], graph, groups, intent=r["intent"], linked_ids=r["ids"]))
        return g["exact"] and g["sound"]

    before = right(reading)
    screen = [] if candidates_agree(reading, graph) else one_screen(reading)
    row = {"right_as_written": before, "asked": bool(screen), "warnings": ci_labels(reading["ids"], graph)[1]}
    if not screen:
        return {**row, "right_after": before, "target_offered": None}
    new, prompts, clicks, offered = reading, [], [], None
    for kind, options in screen:
        prompt, buttons = question_text(kind, options, reading, graph)
        if kind == "which_ci" and q.get("target"):
            offered = q["target"] in options
        choice = scripted_user(q, kind, buttons, graph, [o for o in options if o in graph])
        prompts.append(f"{prompt} [{', '.join(buttons)}]")
        clicks.append(choice)
        new = apply_click(new, kind, choice, graph) if new is not None else None
    return {**row, "prompt": " / ".join(prompts), "click": " + ".join(clicks),
            "right_after": new is not None and right(new), "target_offered": offered}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # the report has arrows; the Windows console defaults to cp1252
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--count", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = parser.parse_args()

    sealed = json.loads((DATA_DIR / "heldout3_system.json").read_text(encoding="utf-8"))
    if rules_fingerprint(SYSTEM_FILES) != sealed["sha256"]:
        raise SystemExit("The system changed after set 3 was sealed, so this would not be a blind test.")
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("No ANTHROPIC_API_KEY in the environment or .env.")
    client = anthropic.Anthropic()
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    qs, credit = questions()

    if args.count:
        tokens = [client.messages.count_tokens(**{k: v for k, v in build_request(q["question"], documents).items()
                                                  if k in ("model", "system", "messages", "output_config")}).input_tokens
                  for q in qs]
        worst = (sum(tokens) * PRICE["cache_write"] + len(tokens) * ASSUMED_OUTPUT_TOKENS * PRICE["output"]) / 1e6
        print(f"{len(tokens)} calls, {sum(tokens):,} input tokens ({max(tokens):,} per call at most)")
        print(f"quote, worst case (no cache hits): ${worst:.4f}; cap ${CAP_USD:.2f}; re-quote above ${QUOTE_LIMIT_USD:.2f}")
        return

    log_path = ROOT / "results" / "heldout3_run.json"
    if log_path.exists():
        raise SystemExit("Already run once (results/heldout3_run.json exists).")
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}

    spent, calls, models, rows, stopped, prompt_tokens = 0.0, [], set(), [], None, 30_000
    for q in qs:
        if spent + (prompt_tokens * PRICE["cache_write"] + MAX_TOKENS * PRICE["output"]) / 1e6 > CAP_USD:
            stopped = f"stopped before {q['id']}: ${spent:.4f} spent"
            break
        response = client.messages.create(**build_request(q["question"], documents))
        u = response.usage
        spent += cost(u)
        models.add(response.model)
        prompt_tokens = u.input_tokens + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
        calls.append({"id": q["id"], "request_id": response._request_id, "model": response.model,
                      "stop_reason": response.stop_reason, "input": u.input_tokens,
                      "cache_write": u.cache_creation_input_tokens or 0, "cache_read": u.cache_read_input_tokens or 0,
                      "output": u.output_tokens, "usd": round(cost(u), 6)})
        row = {"id": q["id"], "type": q["type"], "question": q["question"]}
        if response.stop_reason != "end_turn":
            rows.append({**row, "status": f"reader_failed: {response.stop_reason}", "right_as_written": False,
                         "asked": False, "right_after": False, "target_offered": None})
            continue
        reading = to_intent(json.loads(next(b.text for b in reversed(response.content) if b.type == "text")), graph)
        rows.append({**row, "linked": reading["ids"], "intent": reading["intent"], "unsure": reading["unsure"],
                     "reason": reading["reason"], **score(q, reading, graph, groups)})

    log_path.write_text(json.dumps({"model_requested": MODEL, "models_served": sorted(models), "sdk": anthropic.__version__,
                                    "system_sha256": sealed["sha256"], "calls": len(calls), "usd_spent": round(spent, 4),
                                    "cap_usd": CAP_USD, "stopped": stopped, "prices_per_mtok": PRICE, "per_call": calls},
                                   indent=2), encoding="utf-8", newline="\n")
    with (ROOT / "results" / "heldout3.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    yes = {True: "yes", False: "no", None: "n/a"}
    out = [f"# Held-out set 3: the blind test of the whole pipeline\n",
           f"Wording: {credit}. Model {', '.join(sorted(models))}; system sealed {sealed['sealed_on']} "
           f"(sha256 {sealed['sha256'][:12]}) before the wording existed. {len(calls)} calls, ${spent:.4f} "
           f"(cap ${CAP_USD:.2f}).{(' ' + stopped) if stopped else ''} The scripted user always clicks the button the "
           "answer key points to, which flatters \"right after\".\n",
           "| Question | Type | Right as written | Asked | Right after one follow-up | Right CI among the buttons |",
           "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['id']} | {r['type']} | {yes[r['right_as_written']]} | {yes[r['asked']]} | "
                   f"{yes[r['right_after']]} | {yes[r['target_offered']]} |")
    out.append(f"| **All** | | {sum(r['right_as_written'] for r in rows)} of {len(rows)} | {sum(r['asked'] for r in rows)} | "
               f"{sum(r['right_after'] for r in rows)} of {len(rows)} | |")
    out.append(f"\nNeedless questions (asked when already right): {sum(r['asked'] and r['right_as_written'] for r in rows)}. "
               f"Right CI missing from the buttons: {sum(r['target_offered'] is False for r in rows)}.\n")
    out += [f"- {r['id']} asked: {r['prompt']} → {r['click']}" for r in rows if r.get("prompt")]
    out += [f"- {r['id']} warning: {w}" for r in rows for w in r.get("warnings", [])]
    (ROOT / "results" / "heldout3.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
