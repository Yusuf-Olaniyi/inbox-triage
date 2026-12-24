from unittest.mock import Mock

import pytest

from ai_sprint_core.errors import PermanentLLMError, TransientLLMError
from inbox_triage.llm_tools import CachedLLM, RequestBudget, RequestBudgetExceeded, ThrottledLLM


def test_cache_reuses_answers_and_keys_on_prompt_and_model(tmp_path):
    inner = Mock(side_effect=["a", "b", "c"])
    cached = CachedLLM(inner, "model-1", tmp_path)
    assert cached("p1") == "a"
    assert cached("p1") == "a"                      # served from disk
    assert cached("p2") == "b"                      # different prompt, new call
    assert CachedLLM(inner, "model-2", tmp_path)("p1") == "c"   # different model, new call
    assert inner.call_count == 3


def test_throttle_spaces_calls_and_retries_transient_only():
    now = [0.0]
    sleeps = []
    def sleep(s):
        sleeps.append(s)
        now[0] += s
    inner = Mock(side_effect=["ok", TransientLLMError("429"), "ok", PermanentLLMError("401")])
    llm = ThrottledLLM(inner, min_interval=6.5, base_delay=5.0, sleep=sleep, clock=lambda: now[0])
    assert llm("a") == "ok"
    assert llm("b") == "ok"            # one transient error, retried
    with pytest.raises(PermanentLLMError):
        llm("c")                        # permanent: not retried
    assert inner.call_count == 4


def test_budget_counts_requests_and_stops_before_exceeding():
    inner = Mock(return_value="ok")
    llm = RequestBudget(inner, limit=2)
    llm("a")
    llm("b")
    with pytest.raises(RequestBudgetExceeded):
        llm("c")
    assert inner.call_count == 2 and llm.used == 2
