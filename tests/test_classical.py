from inbox_triage.classical import build_model, top_features

TEXTS = ["charged twice please help", "double charge on my card", "send my invoice", "what payment methods", "invoice copy please", "charged twice today"]
URGENT = [True, True, False, False, False, True]


def test_model_learns_a_simple_separation():
    model = build_model().fit(TEXTS, URGENT)
    assert model.predict(["I was charged twice"])[0]
    assert not model.predict(["please send the invoice"])[0]


def test_top_features_point_at_urgent_words():
    model = build_model().fit(TEXTS, URGENT)
    words = [w for w, _ in top_features(model, True, n=5)]
    assert any("charge" in w for w in words)
