import json
from unittest.mock import Mock

import pytest

from inbox_triage.llm_classify import TriageError, batch_response_format, classify, classify_batch, response_format


def llm_returning(**fields):
    answer = {"category": "billing", "urgency": "urgent", "checklist_question": 2}
    answer.update(fields)
    return Mock(return_value=json.dumps(answer))


def test_valid_answer_is_parsed():
    result = classify("I was charged twice", llm_returning())
    assert (result.category, result.urgency, result.checklist_question) == ("billing", "urgent", 2)


def test_email_is_inside_the_tags():
    llm = llm_returning()
    classify("Refund me now", llm)
    assert "<email>\nRefund me now\n</email>" in llm.call_args.args[0]


@pytest.mark.parametrize(
    "bad",
    [
        {"category": "shipping"},            # not one of the 7 categories
        {"urgency": "critical"},             # not one of the 3 levels
        {"checklist_question": 9},           # outside 1..8
        {"extra_field": "x"},                # unexpected key
    ],
)
def test_invalid_answers_raise(bad):
    with pytest.raises(TriageError):
        classify("text", llm_returning(**bad))


def test_schema_is_strict_and_complete():
    schema = response_format()["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"category", "urgency", "checklist_question"}


def batch_llm(ids, **override):
    items = [{"id": i, "category": "billing", "urgency": "normal", "checklist_question": 8} for i in ids]
    for item in items:
        item.update(override.get(item["id"], {}))
    return Mock(return_value=json.dumps({"results": items}))


def test_batch_returns_results_in_input_order_even_if_shuffled():
    llm = batch_llm(["e2", "e1"], e1={"urgency": "urgent", "checklist_question": 2})
    results = classify_batch(["charged twice", "send invoice"], llm)
    assert [r.urgency for r in results] == ["urgent", "normal"]


def test_batch_uses_neutral_ids_only():
    llm = batch_llm(["e1", "e2"])
    classify_batch(["a", "b"], llm)
    prompt = llm.call_args.args[0]
    assert '<email id="e1">\na\n</email>' in prompt and '<email id="e2">\nb\n</email>' in prompt


@pytest.mark.parametrize("returned", [["e1"], ["e1", "e2", "e3"], ["e1", "e1"]])
def test_batch_with_missing_extra_or_duplicate_ids_raises(returned):
    with pytest.raises(TriageError, match="mismatch"):
        classify_batch(["a", "b"], batch_llm(returned))


def test_batch_schema_is_strict():
    schema = batch_response_format()["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    item = schema["$defs"]["BatchItem"]
    assert item["additionalProperties"] is False
    assert set(item["required"]) == {"id", "category", "urgency", "checklist_question"}
