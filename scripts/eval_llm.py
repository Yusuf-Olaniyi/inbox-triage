"""LLM triage on the dev split (default) or, once, on the test split (--test).

Groq's free tier allows 100 requests per rolling 24 hours per model, so every run has a hard
--max-requests cap (retries included). Emails go in batches (default 5 per request); a batch
whose answer is unusable is retried once as two halves. Every answer is cached in
data/llm_cache/, so reruns cost nothing for emails already answered.

Usage (about 22 requests for the whole plan):
    uv run python scripts/eval_llm.py --model gpt-oss --sample 30 --max-requests 15   # dev sample
    uv run python scripts/eval_llm.py --model gpt-oss --test --max-requests 30        # test, once
"""

import argparse
import random
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from sklearn.metrics import f1_score

from ai_sprint_core.errors import PermanentLLMError, TransientLLMError
from ai_sprint_core.providers import GroqChat
from inbox_triage.data import load_emails, load_split
from inbox_triage.llm_classify import TriageError, batch_response_format, classify_batch
from inbox_triage.llm_tools import CachedLLM, RequestBudget, RequestBudgetExceeded, ThrottledLLM
from inbox_triage.rules import predict_urgent

# Model id and the pause between requests. Each model has its own quota of 100 requests per
# rolling 24 hours. The free tier also allows 8,000 tokens per minute; gpt-oss is a reasoning
# model that writes more before answering, so it gets a longer pause.
MODELS = {
    "qwen": ("qwen/qwen3.8-27b", 12),
    "gpt-oss": ("openai/gpt-oss-20b", 20),
}
SHUFFLE_SEED = 0
SAMPLE_SEED = 1

parser = argparse.ArgumentParser()
parser.add_argument("--model", choices=MODELS, required=True)
parser.add_argument("--test", action="store_true", help="score the test split (once, after freezing the prompt)")
parser.add_argument("--batch-size", type=int, default=5)
parser.add_argument("--sample", type=int, default=0,
                    help="dev only: use every hand-written email plus this many Bitext emails (0 = all of dev)")
parser.add_argument("--max-requests", type=int, required=True,
                    help="hard cap on requests sent to Groq in this run, retries included")
args = parser.parse_args()
which = "test" if args.test else "dev"
if args.test and args.sample:
    sys.exit("--sample is for dev only: the test result must cover every test email.")
MODEL, pause = MODELS[args.model]

load_dotenv()
budget = RequestBudget(GroqChat(model=MODEL, response_format=batch_response_format()), limit=args.max_requests)
llm = CachedLLM(ThrottledLLM(budget, min_interval=pause), MODEL, Path("data/llm_cache"))
split = load_split()
emails = [e for e in load_emails() if split[e.id] == which]
if args.sample:
    written = [e for e in emails if e.source == "written"]
    bitext = [e for e in emails if e.source != "written"]
    emails = written + random.Random(SAMPLE_SEED).sample(bitext, min(args.sample, len(bitext)))
random.Random(SHUFFLE_SEED).shuffle(emails)  # mix sources inside each batch

batches = -(-len(emails) // args.batch_size)
print(f"{MODEL}, {which}{' sample' if args.sample else ''}: {len(emails)} emails in {batches} batches "
      f"of up to {args.batch_size}; request cap {args.max_requests}")


def run_batch(batch):
    """Classify a batch; if the model's answer is unusable, retry once as two halves."""
    try:
        return list(zip(batch, classify_batch([e.text for e in batch], llm)))
    except (TriageError, PermanentLLMError) as err:
        if len(batch) == 1:
            raise
        half = len(batch) // 2
        print(f"    batch failed ({type(err).__name__}); retrying as two halves")
        out = []
        for part in (batch[:half], batch[half:]):
            out.extend(zip(part, classify_batch([e.text for e in part], llm)))
        return out


results, failed = [], []
start = time.monotonic()
for b in range(0, len(emails), args.batch_size):
    batch = emails[b:b + args.batch_size]
    try:
        results.extend(run_batch(batch))
    except RequestBudgetExceeded:
        print(f"\nRequest cap of {args.max_requests} reached after {b} emails. Cached answers are kept.")
        break
    except TransientLLMError as err:
        if "per day" in str(err):
            print(f"\nDaily request quota reached after {b} emails: {err}")
            break
        failed.extend((e, f"{type(err).__name__}: {err}") for e in batch)
    except (TriageError, PermanentLLMError) as err:
        failed.extend((e, f"{type(err).__name__}: {str(err)[:160]}") for e in batch)
    print(f"  {min(b + args.batch_size, len(emails))}/{len(emails)} done ({time.monotonic() - start:.0f}s)")

print(f"\nRequests sent to Groq this run (retries included): {budget.used}")

incomplete = len(results) < len(emails)
if incomplete:
    print(f"\nINCOMPLETE: {len(results)} of {len(emails)} emails classified. The numbers below cover only those,")
    print("and they are not comparable with the other methods until every email has an answer.")

if not results:
    sys.exit("No emails were classified, so there is nothing to report.")


def urgent_scores(pairs, predict):
    tp = sum(predict(e, r) and e.urgency == "urgent" for e, r in pairs)
    fp = sum(predict(e, r) and e.urgency != "urgent" for e, r in pairs)
    fn = sum((not predict(e, r)) and e.urgency == "urgent" for e, r in pairs)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return f"caught {tp}, missed {fn}, false alarms {fp}  (precision {precision:.0%}, recall {recall:.0%})"


three_level = sum(r.urgency == e.urgency for e, r in results) / len(results)
macro_f1 = f1_score([e.category for e, _ in results], [r.category for _, r in results], average="macro")

print(f"\n{which}: {len(results)} classified, {len(failed)} failed, cache hits {llm.hits}")
print(f"Urgency, LLM:            {urgent_scores(results, lambda e, r: r.urgency == 'urgent')}")
print(f"Urgency, rules OR LLM:   {urgent_scores(results, lambda e, r: r.urgency == 'urgent' or predict_urgent(e.text))}")
print(f"Urgency, all three levels correct (LLM): {three_level:.0%}")
print(f"Category macro F1 (LLM): {macro_f1:.2f}")

if which == "dev":
    print("\nUrgency mistakes (gold -> predicted, checklist question):")
    for e, r in results:
        if (r.urgency == "urgent") != (e.urgency == "urgent"):
            print(f"  {e.id}: {e.urgency} -> {r.urgency} (q{r.checklist_question}) | {e.text}")
    print("\nCategory mistakes (gold -> predicted):")
    for e, r in results:
        if r.category != e.category:
            print(f"  {e.id}: {e.category} -> {r.category} | {e.text}")
    for e, err in failed:
        print(f"  FAILED {e.id}: {err}")

if which == "test" and incomplete:
    print("\nDo not record these test numbers: rerun until every email is classified.")
