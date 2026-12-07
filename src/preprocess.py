"""Text cleaning shared by all three detectors."""
import re

URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.I)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{7,}\d")
NUM_RE = re.compile(r"\d+")


def clean_text(text: str) -> str:
    """Lowercase, replace URLs/emails/phones/numbers with tokens, strip noise.

    Replacing with tokens (instead of deleting) keeps the signal that a
    message *contained* a link or phone number, which is a strong spam cue.
    """
    text = str(text).lower()
    text = URL_RE.sub(" urltoken ", text)
    text = EMAIL_RE.sub(" emailtoken ", text)
    text = PHONE_RE.sub(" phonetoken ", text)
    text = NUM_RE.sub(" numtoken ", text)
    text = re.sub(r"[^a-z\s!$]", " ", text)
    return re.sub(r"\s+", " ", text).strip()
