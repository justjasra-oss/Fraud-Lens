# Fake News, Email & SMS Spam Detector

One project, three detectors (all text classifiers: TF-IDF + Logistic Regression):

| Detector | Detects | Real dataset (optional, recommended) |
|---|---|---|
| SMS   | spam / scam SMS            | UCI SMS Spam Collection (`spam.csv`) |
| Email | spam / phishing emails     | any CSV with `text` (or `subject`,`body`) + `label` |
| News  | fake vs real news articles | ISOT / Kaggle "Fake and Real News" (`Fake.csv`, `True.csv`) |

The app also **explains** each verdict (words that raised suspicion) and shows
rule-based red flags (links, urgency, OTP requests, clickbait style).

## Run in VS Code

1. Open this folder in VS Code (File > Open Folder).
2. Open the terminal (Ctrl + `) and create an environment:
   ```
   python -m venv venv
   venv\Scripts\activate        (Windows)
   source venv/bin/activate     (Mac/Linux)
   pip install -r requirements.txt
   ```
3. Train: `python train.py`
4. Start the web app: `python app.py` and open http://127.0.0.1:5000

Command line: `python predict.py sms "You won Rs 5000! Click http://bit.ly/x"`
or `python predict.py auto "any text"`.

## IMPORTANT: use real datasets for real accuracy

Out of the box the project trains on a **tiny demo set** (`data/sample/`, about
30-60 rows each) so it runs immediately. That is only for testing the pipeline.
For your report / viva, download real data and put it here, then run
`python train.py` again:

- `data/sms/spam.csv`   <- Kaggle "SMS Spam Collection Dataset"
- `data/news/Fake.csv` and `data/news/True.csv` <- Kaggle "Fake and Real News Dataset" (ISOT)
- `data/email/*.csv`    <- Kaggle "Spam Email Dataset" / "Phishing Email Dataset"
  (needs a text column such as `text`, `subject`, `body` or `message`, and a
  label column `label`/`class`/`category` with values like spam/ham)

Expected accuracy with real data: SMS about 97-98%, news about 98-99%,
email about 95-98% (depends on dataset).


## Free online checks (APIs)

The text model only judges *writing style*. These free APIs check the *actual claim and links*.
All are optional: with no keys the app still runs and shows "Key needed".

| Check | API | Cost / limit | Key |
|---|---|---|---|
| Has a fact-checker rated this claim? | Google Fact Check Tools (`claims:search`) | free | Google API key |
| Are links phishing/malware? | Google Safe Browsing v4 (`threatMatches:find`) | free, **non-commercial use only** | same Google key |
| Do news outlets report this? | GNews `search` | free: 100 requests/day, 12 h delay, 30 days history | GNews key |
| Source excerpts about the claim (optional) | Parallel Search API (`POST /v1/search`) | **usage-billed** beyond any signup credit; check your dashboard | Parallel key |
| (fallback) same, no key | Google News RSS | free, unofficial feed | none |

### Get the keys (5 minutes)
1. **Google key (one key, two APIs):** console.cloud.google.com > create a project >
   APIs & Services > Library > enable **Fact Check Tools API** and **Safe Browsing API** >
   Credentials > Create credentials > API key.
2. **GNews key:** sign up at gnews.io (no card) and copy the key. Skip it to use the keyless RSS fallback.
3. Copy `.env.example` to `.env` (Mac: `cp .env.example .env`) and paste the keys. Restart `python app.py`.
   The terminal prints which keys were detected.

### How the final verdict is decided
- Fact-checker rated the claim false/misleading -> **Debunked**
- Safe Browsing flags a link -> **Unsafe link / phishing**
- News text with normal style but no outlet reporting it -> **Unverified**
- News is only called "real" when a fact-checker or a news headline supports it
- Otherwise the text model's result stands

### Honest limits (mention in your report)
- "No fact-check found" does not mean true. Brand-new rumours are not in the database.
- Related headlines do not prove a claim. The app shows them so *you* can read them.
- Safe Browsing misses brand-new phishing sites. It is for non-commercial use only.
- Google News RSS is unofficial and can change. GNews free has a 100/day cap (results are cached).
- Results are cached in memory, so re-checking the same text does not use quota.

## Project structure
```
app.py            Flask web app + /api/check endpoint
train.py          trains and saves models to ./models
predict.py        command line predictions
src/preprocess.py text cleaning (URLs, numbers, phones -> tokens)
src/data.py       dataset loaders (real data, else demo sample)
src/apis.py       fact-check, Safe Browsing, GNews / Google News RSS, verdict logic
src/models.py     pipeline, training, explanation, heuristics, auto-detect
templates/ static/  web interface
data/             put real datasets here
.env.example      copy to .env and add free API keys
```

## Ideas to extend (for marks)
- Swap Logistic Regression for Naive Bayes / SVM / Random Forest and compare in a table
- Fine-tune DistilBERT for the news detector
- Add URL features (domain age, shortened links) for phishing
- Add a confusion-matrix plot and ROC curve to the report
- Add the browser extension or WhatsApp bot as a front end

Limitations: a text classifier cannot fact-check. Fake-news results reflect
writing style of the training data, not whether a claim is actually true.
