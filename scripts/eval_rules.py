"""Score the rules-only urgency detector. Default: the dev split. Use --test only for the final report."""

import sys

from inbox_triage.data import load_emails, load_split
from inbox_triage.rules import predict_urgent, urgent_reasons

which = "test" if "--test" in sys.argv else "dev"
split = load_split()
emails = [e for e in load_emails() if split[e.id] == which]

tp = fp = fn = tn = 0
misses, false_alarms = [], []
for e in emails:
    actual = e.urgency == "urgent"
    predicted = predict_urgent(e.text)
    if predicted and actual:
        tp += 1
    elif predicted and not actual:
        fp += 1
        false_alarms.append(e)
    elif actual:
        fn += 1
        misses.append(e)
    else:
        tn += 1

precision = tp / (tp + fp) if tp + fp else 0.0
recall = tp / (tp + fn) if tp + fn else 0.0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

print(f"{which} split: {len(emails)} emails, {tp + fn} urgent")
print(f"  caught {tp}, missed {fn}, false alarms {fp}, correctly quiet {tn}")
print(f"  urgent precision {precision:.0%}  recall {recall:.0%}  F1 {f1:.2f}")

if which == "dev":
    print("\nMissed urgent emails (false negatives):")
    for e in misses:
        print(f"  {e.id}: {e.text}")
    print("\nFalse alarms (false positives):")
    for e in false_alarms:
        print(f"  {e.id} [{', '.join(urgent_reasons(e.text))}]: {e.text}")
