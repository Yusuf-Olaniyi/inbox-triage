import json
from unittest.mock import Mock

import pytest
from ai_sprint_core.errors import PermanentLLMError

from inbox_triage.llm_tools import DailyRequestBudget, RequestBudgetExceeded
from inbox_triage.triage import Triager


def llm_answering(category="billing", urgency="normal", q=8):
    """Fake LLM that answers a batch of one, whatever id it was sent."""
    def answer(prompt):
        return json.dumps({"results": [{"id": "e1", "category": category, "urgency": urgency, "checklist_question": q}]})
    return Mock(side_effect=answer)


@pytest.fixture
def fallback():
    model = Mock()
    model.predict.return_value = ["refund"]
    return model


def test_llm_decides_category_and_urgency(fallback):
    result = Triager(llm_answering("delivery", "normal"), fallback)("When will my package arrive?")
    assert (result.category, result.urgency, result.llm_used) == ("delivery", "normal", True)
    fallback.predict.assert_not_called()


def test_rules_upgrade_llm_to_urgent(fallback):
    result = Triager(llm_answering("billing", "normal"), fallback)("I was charged twice")
    assert result.urgency == "urgent" and result.llm_urgency == "normal" and result.rule_reasons == ["money"]


def test_llm_alone_can_flag_urgent(fallback):
    result = Triager(llm_answering("account", "urgent", 4), fallback)("Something odd with my login")
    assert result.urgency == "urgent" and result.rule_reasons == []


def test_sends_the_evaluated_batch_prompt(fallback):
    llm = llm_answering()
    Triager(llm, fallback)("Hello")
    assert '<email id="e1">\nHello\n</email>' in llm.call_args.args[0]


@pytest.mark.parametrize("error", [PermanentLLMError("bad key"), RequestBudgetExceeded("used up")])
def test_falls_back_when_llm_unavailable(fallback, error):
    result = Triager(Mock(side_effect=error), fallback)("I was charged twice")
    assert (result.category, result.urgency, result.llm_used) == ("refund", "urgent", False)
    assert result.note


def test_falls_back_on_unusable_answer(fallback):
    result = Triager(Mock(return_value="not json"), fallback)("Thanks!")
    assert (result.urgency, result.llm_used) == ("normal", False)


def test_no_llm_configured(fallback):
    result = Triager(None, fallback)("Thanks!")
    assert result.note == "no LLM configured"


def test_daily_budget_resets_each_day():
    day = ["2026-12-24"]
    budget = DailyRequestBudget(Mock(return_value="ok"), limit=1, today=lambda: day[0])
    budget("a")
    with pytest.raises(RequestBudgetExceeded):
        budget("b")
    day[0] = "2026-12-25"
    assert budget("c") == "ok"
