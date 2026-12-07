"""Model building, training, loading and prediction."""
import re
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .data import LABELS, LOADERS
from .preprocess import clean_text

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
MAX_FEATURES = {"sms": 20000, "email": 50000, "news": 80000}


def build_pipeline(kind: str) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(preprocessor=clean_text, ngram_range=(1, 2),
                                  max_features=MAX_FEATURES[kind], sublinear_tf=True,
                                  stop_words="english")),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", C=5.0)),
    ])


def train(kind: str):
    df, source = LOADERS[kind]()
    df = df.dropna().drop_duplicates(subset="text")
    df["label"] = df["label"].astype(int)
    print(f"\n=== {kind.upper()} detector ===\nData source : {source}\n"
          f"Samples     : {len(df)} (bad={int(df.label.sum())}, good={int((df.label == 0).sum())})")
    X_tr, X_te, y_tr, y_te = train_test_split(
        df.text, df.label, test_size=0.2, stratify=df.label, random_state=42)
    pipe = build_pipeline(kind).fit(X_tr, y_tr)
    pred = pipe.predict(X_te)
    print(classification_report(y_te, pred, target_names=["good", "bad"], digits=3, zero_division=0))
    print("Confusion matrix [[TN FP],[FN TP]]:\n", confusion_matrix(y_te, pred))
    MODEL_DIR.mkdir(exist_ok=True)
    # final model is refit on ALL data so the app benefits from every sample
    pipe = build_pipeline(kind).fit(df.text, df.label)
    joblib.dump({"pipeline": pipe, "source": source, "n": len(df)}, MODEL_DIR / f"{kind}.joblib")
    return pipe


_cache = {}


def load(kind: str):
    if kind not in _cache:
        p = MODEL_DIR / f"{kind}.joblib"
        if not p.exists():
            print(f"[auto-train] no saved model for '{kind}', training now...")
            train(kind)
        _cache[kind] = joblib.load(p)
    return _cache[kind]


def predict(kind: str, text: str, top_k: int = 6) -> dict:
    bundle = load(kind)
    pipe = bundle["pipeline"]
    prob_bad = float(pipe.predict_proba([text])[0][1])
    label = int(prob_bad >= 0.5)

    # Explainability: words that pushed the score toward "bad" / "good"
    tfidf, clf = pipe.named_steps["tfidf"], pipe.named_steps["clf"]
    contrib = tfidf.transform([text]).multiply(clf.coef_[0]).tocoo()
    names = tfidf.get_feature_names_out()
    items = sorted(((names[j], float(v)) for j, v in zip(contrib.col, contrib.data)),
                   key=lambda t: t[1])
    return {
        "kind": kind,
        "label": label,
        "verdict": LABELS[kind][label],
        "confidence": round(max(prob_bad, 1 - prob_bad) * 100, 1),
        "prob_bad": round(prob_bad * 100, 1),
        "red_flag_words": [w for w, v in reversed(items) if v > 0][:top_k],
        "reassuring_words": [w for w, v in items if v < 0][:top_k],
        "trained_on": bundle["source"],
        "demo_model": bundle["source"].startswith("BUNDLED DEMO"),
        "warnings": heuristics(kind, text),
    }


def heuristics(kind: str, text: str) -> list:
    """Rule-based hints shown next to the ML verdict."""
    t = text.lower()
    w = []
    if re.search(r"https?://\S+|www\.", t):
        w.append("Contains a link - check the domain before clicking.")
    if re.search(r"bit\.ly|tinyurl|t\.co/|goo\.gl|cutt\.ly", t):
        w.append("Uses a shortened URL that hides the real destination.")
    if re.search(r"urgent|immediately|act now|within 24|final notice|suspend|verify your|limited time", t):
        w.append("Uses urgency or threat language.")
    if re.search(r"\botp\b|password|\bpin\b|cvv|bank account|card number|aadhaar|\bkyc\b", t):
        w.append("Mentions sensitive credentials (OTP / PIN / bank / KYC).")
    if re.search(r"\bwon\b|winner|lottery|prize|reward|free gift|claim", t):
        w.append("Promises a prize or reward.")
    if kind == "news":
        if len(re.findall(r"\b[A-Z]{4,}\b", text)) >= 3:
            w.append("Heavy use of ALL-CAPS words (sensational style).")
        if text.count("!") >= 3:
            w.append("Many exclamation marks (sensational style).")
        if re.search(r"share (this )?before|they don.t want you to know|wake up|shocking|bombshell", t):
            w.append("Clickbait / viral-sharing phrasing.")
    return w


def detect_type(text: str) -> str:
    """Guess whether pasted text is an SMS, an email or a news article."""
    t = text.strip()
    if re.search(r"^(subject|from|to|dear)\b", t, re.I | re.M):
        return "email"
    if len(t) <= 300:
        return "sms"
    if re.search(r"regards|sincerely|unsubscribe", t, re.I):
        return "email"
    return "news"
