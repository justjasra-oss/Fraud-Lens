"""Dataset loaders.

Each detector looks for a REAL dataset in data/<kind>/ first. If none is
found it falls back to the small bundled demo set in data/sample/<kind>.csv
so the project always runs out of the box (but see README: the demo set is
tiny, so download the real datasets for meaningful accuracy).
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Label convention everywhere: 1 = bad (spam / phishing / fake), 0 = good
LABELS = {
    "sms": {0: "Legitimate message", 1: "Spam / scam SMS"},
    "email": {0: "Legitimate email", 1: "Spam / phishing email"},
    "news": {0: "Likely real news", 1: "Likely fake news"},
}

LABEL_MAP = {"spam": 1, "phishing": 1, "fake": 1, "1": 1, "phishing email": 1,
             "ham": 0, "legit": 0, "legitimate": 0, "real": 0, "true": 0,
             "safe email": 0, "0": 0}


def _norm_label(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower().map(LABEL_MAP)


def _find_label(path):
    head = pd.read_csv(path, nrows=1, encoding="latin-1")
    for c in head.columns:
        if c.lower() in ("label", "class", "category", "email type", "spam", "target"):
            return c
    raise ValueError("no label column")


def _generic_csv(path: Path, text_cols):
    df = pd.read_csv(path, encoding="latin-1")
    label_col = _find_label(path)
    lower = {c.lower(): c for c in df.columns}
    cols = [lower[c] for c in text_cols if c in lower]
    if not cols:
        raise ValueError("no text column")
    text = df[cols].fillna("").astype(str).agg(" ".join, axis=1)
    return pd.DataFrame({"text": text, "label": _norm_label(df[label_col])}).dropna()


def _custom(kind):
    """Any data/<kind>/*.csv with text + label columns, else the demo sample."""
    for f in sorted((DATA / kind).glob("*.csv")):
        try:
            df = _generic_csv(f, ["subject", "text", "body", "message", "email text"])
            if len(df) > 50:
                return df, f"{kind} dataset ({f.name})"
        except Exception as e:                      # noqa: BLE001
            print(f"  skipped {f.name}: {e}")
    df = pd.read_csv(DATA / "sample" / f"{kind}.csv")
    df["label"] = _norm_label(df["label"])
    return df, f"BUNDLED DEMO SAMPLE ({kind}) - tiny, add a real dataset!"


def load_sms():
    uci = DATA / "sms" / "spam.csv"                 # UCI SMS Spam Collection
    if uci.exists():
        df = pd.read_csv(uci, encoding="latin-1")
        df = df.rename(columns={"v1": "label", "v2": "text"})[["text", "label"]]
        df["label"] = _norm_label(df["label"])
        return df.dropna(), "UCI SMS Spam Collection"
    return _custom("sms")


def load_email():
    return _custom("email")


def load_news():
    fake, true = DATA / "news" / "Fake.csv", DATA / "news" / "True.csv"
    if fake.exists() and true.exists():             # ISOT / Kaggle Fake & Real News
        f, t = pd.read_csv(fake), pd.read_csv(true)
        f["label"], t["label"] = 1, 0
        df = pd.concat([f, t])
        df["text"] = df["title"].fillna("") + " " + df["text"].fillna("")
        # Real ISOT articles begin "CITY (Reuters) -": strip that giveaway so the
        # model learns content/style rather than the source tag.
        df["text"] = df["text"].str.replace(r"^.{0,60}\(Reuters\)\s*-\s*", "", regex=True)
        return df[["text", "label"]].sample(frac=1, random_state=42), "ISOT Fake & Real News"
    return _custom("news")


LOADERS = {"sms": load_sms, "email": load_email, "news": load_news}
