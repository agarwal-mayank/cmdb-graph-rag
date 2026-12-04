"""Generate the synthetic Quillmere Freight CMDB into data/.

    uv run python scripts/generate_cmdb.py            # default seed
    uv run python scripts/generate_cmdb.py --seed 7   # a different CMDB, for experiments
"""

import argparse
from collections import Counter
from pathlib import Path

from cmdb_graph_rag.generate import SEED, generate, write

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    args = parser.parse_args()

    cmdb = generate(args.seed)
    write(cmdb, args.out)

    print(f"Seed {args.seed}: {len(cmdb.cis)} CIs, {len(cmdb.relationships)} relationships -> {args.out}")
    for cls, n in sorted(Counter(ci["class"] for ci in cmdb.cis).items()):
        print(f"  {cls:<18}{n:>4}")
    m = cmdb.manifest
    print(f"Planted mess: {m['mess_ci_count']} CIs ({m['mess_share']:.1%})")
    for kind, ids in m["mess"].items():
        print(f"  {kind:<22}{len(ids):>3}")


if __name__ == "__main__":
    main()
