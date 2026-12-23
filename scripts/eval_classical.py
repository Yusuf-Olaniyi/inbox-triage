"""Classical ML baseline: TF-IDF + logistic regression, for urgency and for category.

Default: 5-fold cross-validation inside the dev split (an honest estimate without touching test).
--test: train on all of dev, score once on test.
"""

import sys

from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from inbox_triage.classical import build_model, top_features
from inbox_triage.data import load_emails, load_split

final = "--test" in sys.argv
split = load_split()
emails = load_emails()
dev = [e for e in emails if split[e.id] == "dev"]
test = [e for e in emails if split[e.id] == "test"]


def urgent_counts(rows, predicted):
    tp = sum(p and r.urgency == "urgent" for r, p in zip(rows, predicted))
    fp = sum(p and r.urgency != "urgent" for r, p in zip(rows, predicted))
    fn = sum((not p) and r.urgency == "urgent" for r, p in zip(rows, predicted))
    return tp, fp, fn


def report_urgency(title, rows, predicted):
    tp, fp, fn = urgent_counts(rows, predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    print(f"{title}: caught {tp}, missed {fn}, false alarms {fp}  "
          f"(precision {precision:.0%}, recall {recall:.0%})")
    # Shortcut check: every urgent email is hand-written and every Bitext email is not,
    # so a model could learn "hand-written style" instead of urgency.
    written = [(r, p) for r, p in zip(rows, predicted) if r.source == "written" and r.urgency != "urgent"]
    flagged = sum(p for _, p in written)
    print(f"  shortcut check: {flagged} of {len(written)} hand-written NON-urgent emails flagged urgent")


texts = lambda rows: [r.text for r in rows]
is_urgent = lambda rows: [r.urgency == "urgent" for r in rows]
categories = lambda rows: [r.category for r in rows]

if not final:
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=0)
    urgent_pred = cross_val_predict(build_model(), texts(dev), is_urgent(dev), cv=folds)
    report_urgency("Urgency, dev cross-validation", dev, urgent_pred)

    cat_pred = cross_val_predict(build_model(), texts(dev), categories(dev), cv=folds)
    print(f"\nCategory, dev cross-validation: macro F1 {f1_score(categories(dev), cat_pred, average='macro'):.2f}")

    model = build_model().fit(texts(dev), is_urgent(dev))
    print("\nWords pushing hardest towards 'urgent':")
    print("  " + ", ".join(f"{w} ({c})" for w, c in top_features(model, True)))
else:
    urgency_model = build_model().fit(texts(dev), is_urgent(dev))
    report_urgency("Urgency, TEST", test, urgency_model.predict(texts(test)))

    category_model = build_model().fit(texts(dev), categories(dev))
    predicted = category_model.predict(texts(test))
    print(f"\nCategory, TEST: macro F1 {f1_score(categories(test), predicted, average='macro'):.2f}")
    print(classification_report(categories(test), predicted, zero_division=0))
