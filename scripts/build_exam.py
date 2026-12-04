"""Build the exam from the CMDB: 30 drafted questions plus 10 messy slots for Mayank.

    uv run python scripts/build_exam.py

Writes:
    data/exam.jsonl              the 30 drafted questions with computed answers
    data/exam_messy_slots.jsonl  10 slots: the answer is fixed, the wording is Mayank's
    data/exam_messy_slots.md     the same slots as a fill-in sheet
"""

import json
from pathlib import Path

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.exam import CLASS_LABEL, build_exam, type_counts

TYPE_LABEL = {"lookup": "Lookup", "impact": "Impact (downstream)", "root_cause": "Root cause (upstream)",
              "counting": "Counting"}
SHORT_SITE = {"North DC": "north", "South DC": "south", "Cloud Region A": "the cloud"}


def nickname(name: str) -> str:
    """How someone might say it in a hurry: 'qf-san-n-02' -> 'san 02', 'Quill Bridge' -> 'bridge'."""
    if " " in name:
        return name.split()[-1].lower()
    parts = [p for p in name.replace("_", "-").split("-") if p != "qf" and len(p) > 1]
    return f"{parts[0]} {parts[-1]}"


def examples(slot: dict, graph) -> list[str]:
    kind = slot["type"]
    if kind == "counting":
        f = slot["filters"]
        label, site = CLASS_LABEL[f["class"]], SHORT_SITE[f["location"]]
        return [f"how many {label} we got in {site}", f"count of {label.split()[0]} {site}??"]
    name = graph.nodes[slot["target"]]["name"]
    nick = nickname(name)
    if kind == "impact":
        return [f"{nick} just went down, what services are hit", f"whats broken if the {nick} thing dies?"]
    if kind == "root_cause":
        label = CLASS_LABEL[slot["answer_class"]]
        return [f"{nick} keeps falling over, which {label} is it sitting on", f"what {label} does {nick} need"]
    if slot["attribute"] == "location":
        return [f"where does {nick} live", f"{nick} - which dc?"]
    return [f"who do i call about {nick}", f"{nick} support team?"]


def answer_summary(slot: dict, graph) -> str:
    if slot["type"] in ("lookup", "counting"):
        return str(slot["answer_value"])
    names = [graph.nodes[i]["name"] for i in slot["answer_ids"]]
    return f"{len(names)}: " + ", ".join(names)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def slots_markdown(slots: list[dict], graph) -> str:
    lines = [
        "# Exam: your 10 messy questions",
        "",
        "Each slot already has its target and its answer, computed from the graph. Your job is only the wording:",
        "write the question the way a stressed colleague would type it into a chat (typos, nicknames, vague",
        "words like \"the booking thing\", half a name). Keep the meaning, so the answer below stays right.",
        "",
        "Reply in the thread with `M01: ...` to `M10: ...`, or edit this file. Examples are only ideas.",
        "",
    ]
    for s in slots:
        target = graph.nodes[s["target"]]["name"] if s.get("target") else "-"
        lines += [
            f"## {s['id']}: {TYPE_LABEL[s['type']]}",
            "",
            f"- **Plain version:** {s['template']}",
            f"- **Target:** {target}",
            f"- **Answer:** {answer_summary(s, graph)}",
            f"- **Example messy wording:** \"{examples(s, graph)[0]}\" / \"{examples(s, graph)[1]}\"",
            "- **Your question:** ",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    graph = load_graph(DATA_DIR)
    hidden = read_jsonl(DATA_DIR / "hidden_relationships.jsonl")
    mess = json.loads((DATA_DIR / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}

    questions, slots = build_exam(graph, hidden, mess, groups)
    write_jsonl(DATA_DIR / "exam.jsonl", questions)
    write_jsonl(DATA_DIR / "exam_messy_slots.jsonl", slots)
    (DATA_DIR / "exam_messy_slots.md").write_text(slots_markdown(slots, graph), encoding="utf-8", newline="\n")

    print(f"{len(questions)} drafted questions: {dict(type_counts(questions))}")
    print(f"{len(slots)} messy slots: {dict(type_counts(slots))}")


if __name__ == "__main__":
    main()
