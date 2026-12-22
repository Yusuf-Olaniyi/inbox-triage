"""Split the labelled emails into dev (to build and tune on) and test (to report once).

Stratified by source and urgency, so both halves contain urgent emails.
Run once and commit labels/split.csv; never re-split after looking at test results.
"""

import csv
import random
from collections import defaultdict

from inbox_triage.data import LABELS_DIR, load_emails

SEED = 7
TEST_FRACTION = 1 / 3

groups = defaultdict(list)
for email in load_emails():
    groups[(email.source, email.urgency)].append(email.id)

rng = random.Random(SEED)
split = {}
for key in sorted(groups):
    ids = sorted(groups[key])
    rng.shuffle(ids)
    n_test = round(len(ids) * TEST_FRACTION)
    for i, email_id in enumerate(ids):
        split[email_id] = "test" if i < n_test else "dev"

with open(LABELS_DIR / "split.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["id", "split"])
    for email_id in sorted(split):
        writer.writerow([email_id, split[email_id]])

for key in sorted(groups):
    ids = groups[key]
    print(f"{key[0]:12} {key[1]:7} dev {sum(split[i] == 'dev' for i in ids):3}  test {sum(split[i] == 'test' for i in ids):3}")
