"""Seal held-out set 2: 10 new slots, their answers and the reader's fingerprint (#34).

    uv run python scripts/build_heldout2.py

A blind test for the Haiku reader (#32), whose instructions were written with the exam and
held-out set 1 in view. New seed, same mix as set 1, and no target, answer set or counting
filter the exam or set 1 used. Writes data/heldout2_slots.jsonl and data/heldout2_reader.json.
It refuses to run once Mayank's wording (data/heldout2_wording.json) exists.
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.heldout import HELDOUT2_IMPACT_CLASSES as IMPACT_CLASSES
from cmdb_graph_rag.heldout import HELDOUT2_SEED, READER_FILES, build_slots, rules_fingerprint


def main() -> None:
    if (DATA_DIR / "heldout2_wording.json").exists():
        raise SystemExit("The wording exists, so set 2 and the reader are sealed.")
    mess = json.loads((DATA_DIR / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    slots = build_slots(load_graph(DATA_DIR), read_jsonl(DATA_DIR / "hidden_relationships.jsonl"), mess, groups,
                        read_jsonl(DATA_DIR / "exam.jsonl"), seed=HELDOUT2_SEED,
                        earlier=read_jsonl(DATA_DIR / "heldout_slots.jsonl") + read_jsonl(DATA_DIR / "exam.jsonl"), prefix="H2-",
                        impact_classes=IMPACT_CLASSES)
    with (DATA_DIR / "heldout2_slots.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for q in slots:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    (DATA_DIR / "heldout2_reader.json").write_text(
        json.dumps({"sealed_on": "2026-12-26", "files": READER_FILES, "sha256": rules_fingerprint(READER_FILES)}, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print(f"{len(slots)} slots sealed")


if __name__ == "__main__":
    main()
