"""Sample Bitext messages into a labelling sheet for the inbox-triage evaluation set.

Writes labels/to_label.csv. Open it in Excel or Google Sheets, fill in
`category` and `urgency` for every row using docs/labelling_guidelines.md,
and save it as labels/emails.csv.
"""

import csv
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from datasets import load_dataset

SEED = 42            # fixed, so the same rows are sampled every time
PER_CATEGORY = 37    # 7 categories x 37 = 259 rows, plus about 40 hand-written emails

CATEGORY_MAP = {
    "ORDER": "order",
    "DELIVERY": "delivery",
    "SHIPPING": "delivery",
    "INVOICE": "billing",
    "PAYMENT": "billing",
    "CANCEL": "billing",
    "REFUND": "refund",
    "ACCOUNT": "account",
    "SUBSCRIPTION": "account",
    "CONTACT": "contact",
    "FEEDBACK": "feedback",
}

PLACEHOLDER = re.compile(r"\{\{(.+?)\}\}")
NAMES = ["Amina Bello", "Tunde Okafor", "Grace Mensah", "David Mwangi", "Sarah Nkosi", "Yusuf Adeyemi"]
CITIES = ["Lagos", "Kigali", "Nairobi", "Accra", "Cape Town", "Abuja"]
FILLS = {
    "Order Number": lambda rng: str(rng.randint(10000, 99999)),
    "Invoice Number": lambda rng: f"INV-{rng.randint(1000, 9999)}",
    "Person Name": lambda rng: rng.choice(NAMES),
    "Account Type": lambda rng: rng.choice(["premium", "standard", "business", "free"]),
    "Delivery City": lambda rng: rng.choice(CITIES),
    "Account Category": lambda rng: rng.choice(["personal", "business", "enterprise"]),
    "Delivery Country": lambda rng: rng.choice(["Nigeria", "Kenya", "Ghana", "South Africa", "Rwanda"]),
    "Refund Amount": lambda rng: str(rng.randint(10, 500)),
    "Currency Symbol": lambda rng: rng.choice(["$", "₦", "KSh ", "R"]),
 }


def main() -> None:
    rng = random.Random(SEED)
    ds = load_dataset("bitext/Bitext-customer-support-llm-chatbot-training-dataset", split="train")

    unmapped = sorted(set(ds["category"]) - CATEGORY_MAP.keys())
    if unmapped:
        sys.exit(f"Unmapped Bitext categories: {unmapped}. Add them to CATEGORY_MAP and the guidelines first.")

    by_category = defaultdict(list)
    for row in ds:
        by_category[CATEGORY_MAP[row["category"]]].append(row)

    sampled = []
    for category in sorted(by_category):
        sampled.extend(rng.sample(by_category[category], PER_CATEGORY))

    unknown = Counter(
        name for row in sampled for name in PLACEHOLDER.findall(row["instruction"]) if name not in FILLS
    )
    if unknown:
        sys.exit(f"Unknown placeholders (add them to FILLS): {dict(unknown)}")

    rng.shuffle(sampled)  # so the labeller doesn't see all of one category in a row
    out = Path("labels/to_label.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "source", "text", "suggested_category", "category", "urgency", "notes"])
        for i, row in enumerate(sampled, start=1):
            text = PLACEHOLDER.sub(lambda m: FILLS[m.group(1)](rng), row["instruction"])
            writer.writerow([f"b{i:03d}", "bitext", text, CATEGORY_MAP[row["category"]], "", "", ""])

    print(f"Wrote {len(sampled)} rows to {out}")
    print("Per category:", dict(Counter(CATEGORY_MAP[r["category"]] for r in sampled)))


if __name__ == "__main__":
    main()