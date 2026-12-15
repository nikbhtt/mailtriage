"""Small TF-IDF + logistic regression fallback for emails the rules don't catch."""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


class TextModel:
    def __init__(self, seed: int = 0):
        self.pipe = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True, lowercase=True)),
            ("clf", LogisticRegression(max_iter=2000, random_state=seed)),
        ])
        self.fitted = False

    def fit(self, texts: list[str], labels: list[str]) -> "TextModel":
        self.pipe.fit(texts, labels)
        self.fitted = True
        return self

    def predict(self, text: str) -> tuple[str, float, list[str]]:
        """Return (label, probability, top words that pushed toward the label)."""
        probs = self.pipe.predict_proba([text])[0]
        classes = list(self.pipe.classes_)
        i = int(probs.argmax())
        label = classes[i]
        vec = self.pipe.named_steps["tfidf"]
        clf = self.pipe.named_steps["clf"]
        x = vec.transform([text]).toarray()[0]
        coefs = clf.coef_[i] if clf.coef_.shape[0] > 1 else clf.coef_[0]
        contrib = sorted(((x[j] * coefs[j], j) for j in x.nonzero()[0]), reverse=True)[:3]
        names = vec.get_feature_names_out()
        return label, float(probs[i]), [names[j] for c, j in contrib if c > 0]
