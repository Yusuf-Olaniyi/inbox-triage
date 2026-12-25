# inbox-triage

Sorts a small online store's support email by category and urgency, so urgent emails (double charges, safety problems, hacked accounts, a broken checkout) are seen first.
**▶ [Watch the demo video](https://youtu.be/3lA2WnwlpmE)** · **[Try it live](https://inbox-triage-frbl.onrender.com)** · Part of my AI automation portfolio: [niyi-yusuf-auto.github.io](https://niyi-yusuf-auto.github.io)

## How it decides

- **Urgency:** an email is urgent if keyword rules **or** the LLM (gpt-oss-20b on Groq) says so. This is the combination that scored best on held-out data.
- **Category:** one of seven (order, delivery, billing, refund, account, contact, feedback), from the LLM.
- **If the LLM is unavailable** (no key, daily budget used up, unusable answer), the service still answers: rules decide urgency and a TF-IDF + logistic regression model decides category. The response says `"llm_used": false` and why, so a degraded answer is never passed off as a full one.

## Connected to a real inbox

```
Email arrives in a dedicated Gmail inbox
  → every 10 min, a scheduled GitHub Actions job reads new emails over IMAP (left unread)
  → sends each one to the live /triage API
  → adds Gmail labels: Triage/Urgent, Triage/Billing, ... plus `triaged` so it is never done twice
  → posts urgent ones to a Slack channel, with the reason and a link to the email
```

- The poller ([src/inbox_triage/poller.py](src/inbox_triage/poller.py)) uses only the standard library, so the job starts in seconds.
- An email gets the `triaged` label only after the API answers, so if the service is asleep or down, the email is simply retried next run.
- Actions logs are public, so the poller prints only counts, never email text or addresses.
- Why polling: it is free. In production this would use Gmail push notifications (Pub/Sub) and a database of processed messages, so alerts arrive in seconds rather than minutes.

## Evaluation data
299 labelled emails: 259 from the Bitext customer support dataset and 40 hand-written cases (28 urgent). Labelling rules: [docs/labelling_guidelines.md](docs/labelling_guidelines.md). Split once into dev (200) and test (99), stratified by source and urgency.

## Results: urgent-email detection (test split: 99 emails, 9 urgent)

| Method | Caught | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|
| Keyword rules | 7 | 2 | 0 | 100% | 78% |
| TF-IDF + logistic regression (common words removed) | 3 | 6 | 0 | 100% | 33% |
| gpt-oss-20b, 5 emails per request | 8 | 1 | 0 | 100% | 89% |
| **Rules OR gpt-oss-20b** | **9** | **0** | **0** | **100%** | **100%** |

- The LLM prompt was revised once, on dev mistakes, then frozen; the test split was scored once.
- With only 9 urgent test emails, 9/9 is consistent with a true recall of roughly 66–100% (95% interval). Each miss moves recall by 11 points.
- The rules and the LLM missed different emails, which is why flagging an email when either says so works better than either alone.
- The rules reached 100% recall on the dev split they were tuned on but 78% on test: keyword rules miss urgent emails phrased in ways no pattern anticipated. The rule patterns and the 40 hand-written emails were drafted by the same author, so the rules' result is likely optimistic.
- Classical ML was also tried without removing common English words: it caught 6 of 9 on test, but its strongest "urgent" features were grammar words (it, on, my, and), and in dev cross-validation it flagged 4 of 8 hand-written non-urgent emails. It had learned that hand-written emails tend to be urgent (shortcut learning), so that version is not used.

## Results: category (test split, 99 emails)

| Method | Macro F1 |
|---|---|
| TF-IDF + logistic regression | 0.82 |
| gpt-oss-20b | 0.96 |

The classical model's weakest categories were `order` (0.60) and `delivery` (0.70), which share vocabulary because order-status questions are labelled `delivery`.

## Working within a free API tier
Groq's free tier allows 100 requests per model per rolling 24 hours. Sending 5 emails per request, caching every answer on disk, and a hard `--max-requests` cap in the evaluation script kept the whole evaluation (dev sample + test) to 32 requests. Batches of 10 failed often (the model ran out of output length or broke the JSON shape), so 5 is the batch size; a broken batch is retried once as two halves. The live service sends the same batch prompt with a batch of one, so it serves exactly the prompt that was evaluated, and it stops calling the LLM after `DAILY_LLM_LIMIT` requests a day (default 40), falling back as described above.

## Run it

```bash
uv sync
uv run pytest
echo GROQ_API_KEY=gsk_... > .env          # optional: without it, the fallback is used
uv run uvicorn inbox_triage.api:app --reload
```

Open http://127.0.0.1:8000, or call the API:

```bash
curl -X POST http://127.0.0.1:8000/triage -H "Content-Type: application/json" \
     -d '{"text": "I was charged twice for order 4471"}'
```

```json
{"category": "billing", "urgency": "urgent", "rule_reasons": ["money"], "llm_urgency": "urgent",
 "checklist_question": 2, "llm_used": true, "note": null}
```

Reproduce the evaluation: `scripts/eval_rules.py`, `scripts/eval_classical.py`, and `scripts/eval_llm.py --model gpt-oss --sample 30 --max-requests 15` (dev), then `--test --max-requests 30`.

## Limitations
- The 259 Bitext emails were labelled by an AI annotator (disclosed in [labels/README.md](labels/README.md)); the 40 hand-written emails were labelled by two annotators and adjudicated. Agreement on urgency was only moderate (Cohen's κ 0.40; category κ 0.85), so urgency labels themselves are uncertain.
- The test set has only 9 urgent emails, so every result above has wide error bars.
- The public demo has no authentication; the daily LLM budget is the only protection for the API quota.
