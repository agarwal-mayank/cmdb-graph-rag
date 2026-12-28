"""Seal held-out set 3: 10 new slots, their answers and the system's fingerprint (#40).

    uv run python scripts/build_heldout3.py

A blind test of the whole pipeline: Haiku's reader, the clarifying question and the graph
walk, frozen as they are. New seed, same mix, and no target, walk answer or counting filter
used by the exam, set 1 or set 2. Refuses once Mayank's wording (data/heldout3_wording.json) exists.
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.heldout import (HELDOUT2_IMPACT_CLASSES, HELDOUT3_ROOT_CAUSE_PAIRS, HELDOUT3_SEED, SYSTEM_FILES,
                                    build_slots, rules_fingerprint)


def used() -> list[dict]:
    return [q for f in ("exam", "heldout_slots", "heldout2_slots") for q in read_jsonl(DATA_DIR / f"{f}.jsonl")]


def build() -> list[dict]:
    mess = json.loads((DATA_DIR / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    return build_slots(load_graph(DATA_DIR), read_jsonl(DATA_DIR / "hidden_relationships.jsonl"), mess, groups,
                       read_jsonl(DATA_DIR / "exam.jsonl"), seed=HELDOUT3_SEED, earlier=used(), prefix="H3-",
                       impact_classes=HELDOUT2_IMPACT_CLASSES, root_cause_pairs=HELDOUT3_ROOT_CAUSE_PAIRS)


def main() -> None:
    if (DATA_DIR / "heldout3_wording.json").exists():
        raise SystemExit("The wording exists, so set 3 and the system are sealed.")
    slots = build()
    with (DATA_DIR / "heldout3_slots.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for q in slots:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    (DATA_DIR / "heldout3_system.json").write_text(
        json.dumps({"sealed_on": "2026-12-28", "files": SYSTEM_FILES, "sha256": rules_fingerprint(SYSTEM_FILES)}, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print(f"{len(slots)} slots sealed")


if __name__ == "__main__":
    main()
