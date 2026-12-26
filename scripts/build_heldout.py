"""Seal the held-out exam: save the 10 slots, their answers and the rules' fingerprint (#30).

    uv run python scripts/build_heldout.py

Writes data/heldout_slots.jsonl and data/heldout_rules.json. Run once, before any wording
exists. It refuses to run again once Mayank's wording (data/heldout_wording.json) is there.
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.heldout import build_slots, rules_fingerprint


def main() -> None:
    if (DATA_DIR / "heldout_wording.json").exists():
        raise SystemExit("The wording exists, so the slots and rules are sealed.")
    mess = json.loads((DATA_DIR / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    slots = build_slots(load_graph(DATA_DIR), read_jsonl(DATA_DIR / "hidden_relationships.jsonl"), mess, groups,
                        read_jsonl(DATA_DIR / "exam.jsonl"))
    with (DATA_DIR / "heldout_slots.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for q in slots:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    (DATA_DIR / "heldout_rules.json").write_text(
        json.dumps({"sealed_on": "2026-12-15", "sha256": rules_fingerprint()}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(slots)} slots sealed")


if __name__ == "__main__":
    main()
