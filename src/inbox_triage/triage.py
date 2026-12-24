"""The triage decision the service makes, exactly as evaluated: rules OR LLM for urgency.

Category comes from the LLM. If the LLM is unavailable (no key, quota used up, bad answer),
the service still answers: rules decide urgency and the classical model decides category,
and the result says so (`llm_used: false`), so a degraded answer is never passed off as a full one.
"""

from dataclasses import asdict, dataclass

from ai_sprint_core.errors import LLMError
from sklearn.pipeline import Pipeline

from inbox_triage.classical import build_model
from inbox_triage.data import load_emails
from inbox_triage.llm_classify import TriageError, classify_batch
from inbox_triage.llm_tools import LLMFn, RequestBudgetExceeded
from inbox_triage.rules import urgent_reasons


@dataclass(frozen=True)
class TriageResult:
    category: str
    urgency: str                     # "urgent", "normal" or "low"
    rule_reasons: list[str]          # which keyword rules fired, e.g. ["money"]
    llm_urgency: str | None          # what the LLM said on its own, if it answered
    checklist_question: int | None   # the LLM's checklist question (1-8)
    llm_used: bool
    note: str | None = None          # why the LLM was not used, if it was not

    def to_dict(self) -> dict:
        return asdict(self)


def train_category_fallback() -> Pipeline:
    """Classical category model, trained on every labelled email.

    Evaluation is finished, so the deployed fallback may learn from test emails too.
    """
    emails = load_emails()
    model = build_model()
    model.fit([e.text for e in emails], [e.category for e in emails])
    return model


class Triager:
    def __init__(self, llm: LLMFn | None, category_fallback: Pipeline) -> None:
        self.llm, self.category_fallback = llm, category_fallback

    def __call__(self, text: str) -> TriageResult:
        reasons = urgent_reasons(text)
        note = "no LLM configured"
        if self.llm is not None:
            try:
                # Same batch prompt as the evaluation, with a batch of one: serving the
                # single-email prompt would mean shipping a prompt that was never tested.
                (answer,) = classify_batch([text], self.llm)
            except RequestBudgetExceeded:
                note = "daily LLM budget used up"
            except (LLMError, TriageError) as err:
                note = f"LLM failed: {type(err).__name__}"
            else:
                return TriageResult(
                    category=answer.category,
                    urgency="urgent" if reasons else answer.urgency,
                    rule_reasons=reasons,
                    llm_urgency=answer.urgency,
                    checklist_question=answer.checklist_question,
                    llm_used=True,
                )
        return TriageResult(
            category=str(self.category_fallback.predict([text])[0]),
            urgency="urgent" if reasons else "normal",
            rule_reasons=reasons,
            llm_urgency=None,
            checklist_question=None,
            llm_used=False,
            note=note,
        )
