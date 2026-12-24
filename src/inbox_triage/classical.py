from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def build_model() -> Pipeline:
    """TF-IDF features (single words and word pairs) into logistic regression.

    class_weight="balanced" makes each urgent example count for more, because
    urgent emails are rare: without it, predicting "not urgent" for everything
    already looks about 90% accurate.
    """
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=1000)),
        ]
    )


def top_features(model: Pipeline, label: str, n: int = 12) -> list[tuple[str, float]]:
    """The words that push the model hardest towards `label`."""
    vocab = model.named_steps["tfidf"].get_feature_names_out()
    clf = model.named_steps["clf"]
    if len(clf.classes_) == 2:
        weights = clf.coef_[0] if clf.classes_[1] == label else -clf.coef_[0]
    else:
        weights = clf.coef_[list(clf.classes_).index(label)]
    order = weights.argsort()[::-1][:n]
    return [(vocab[i], round(float(weights[i]), 2)) for i in order]
