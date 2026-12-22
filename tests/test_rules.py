import pytest

from inbox_triage.rules import predict_urgent, urgent_reasons


@pytest.mark.parametrize(
    "text, reason",
    [
        ("The kettle sparked and burned my hand", "safety"),
        ("I think I was charged twice for order 48213", "money"),
        ("I'm filing a chargeback with my bank", "dispute"),
        ("Someone changed the email on my account", "security"),
        ("It hasn't shipped yet, please change the address", "preventable"),
        ("Your checkout page keeps giving an error", "shop_broken"),
    ],
)
def test_each_urgent_reason_is_detected(text, reason):
    assert reason in urgent_reasons(text)


@pytest.mark.parametrize(
    "text",
    [
        "THIS IS RIDICULOUS!!! I've been waiting THREE DAYS for my invoice.",
        "Do you deliver to Kigali? I need to decide by tonight.",
        "URGENT: please update my newsletter preferences",
    ],
)
def test_tone_and_the_word_urgent_do_not_trigger(text):
    assert not predict_urgent(text)
