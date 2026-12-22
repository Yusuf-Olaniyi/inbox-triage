"""Compare two people's labels for the same emails: agreement and Cohen's kappa.

Usage: uv run python scripts/agreement.py labels/handwritten.csv labels/handwritten_key.csv
"""

import csv
import sys
from collections import Counter


def read(path: str) -> dict[str, dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {row["id"]: row for row in csv.DictReader(f)}


def cohens_kappa(a: list[str], b: list[str]) -> float:
    """Agreement corrected for the agreement you'd expect by chance alone."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    count_a, count_b = Counter(a), Counter(b)
    expected = sum(count_a[k] * count_b[k] for k in set(a) | set(b)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def main(mine_path: str, other_path: str) -> None:
    mine, other = read(mine_path), read(other_path)
    ids = sorted(set(mine) & set(other))
    blank = [i for i in ids if not mine[i]["category"] or not mine[i]["urgency"]]
    if blank:
        sys.exit(f"Unlabelled rows in {mine_path}: {blank}")

    for field in ("category", "urgency"):
        a = [mine[i][field].strip().lower() for i in ids]
        b = [other[i][field].strip().lower() for i in ids]
        agree = sum(x == y for x, y in zip(a, b))
        print(f"{field:9} agreement {agree}/{len(ids)} ({agree / len(ids):.0%}), kappa {cohens_kappa(a, b):.2f}")

    print("\nDisagreements:")
    for i in ids:
        m, o = mine[i], other[i]
        if (m["category"].strip().lower(), m["urgency"].strip().lower()) != (o["category"], o["urgency"]):
            print(f"  {i}: you {m['category']}/{m['urgency']}, other {o['category']}/{o['urgency']}  | {m['text']}")
            if o.get("notes"):
                print(f"        other's note: {o['notes']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])