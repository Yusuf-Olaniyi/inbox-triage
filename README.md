# inbox-triage

Sorts a small online store's support email by category and urgency, alerts on urgent emails, and drafts replies for human approval. Work in progress.

## Evaluation data
299 labelled emails: 259 from the Bitext customer support dataset and 40 hand-written cases (28 urgent). Labelling rules: [docs/labelling_guidelines.md](docs/labelling_guidelines.md).

## Results: urgent-email detection (test split: 99 emails, 9 urgent)

| Method | Caught | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|
| Keyword rules | 7 | 2 | 0 | 100% | 78% |

The rules reached 100% recall on the dev split they were tuned on, but 78% on unseen test emails: keyword rules miss urgent emails phrased in ways no pattern anticipated. With 9 urgent test emails, each miss moves recall by 11 points.

The rule patterns and the 40 hand-written emails were drafted by the same author, so this result is likely optimistic.