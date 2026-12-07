"""Web app:  python app.py   then open http://127.0.0.1:5000"""
from flask import Flask, jsonify, render_template, request
from src.models import predict, detect_type, load
from src import apis

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/status")
def status():
    return jsonify(apis.api_status())


@app.post("/api/check")
def check():
    data = request.get_json(force=True, silent=True) or {}
    text = (data.get("text") or "").strip()
    kind = data.get("kind", "auto")
    if len(text) < 5:
        return jsonify(error="Paste at least a sentence of text to check."), 400
    if kind == "auto":
        kind = detect_type(text)
    if kind not in ("sms", "email", "news"):
        return jsonify(error="Unknown type."), 400
    result = predict(kind, text)
    result["evidence"] = apis.gather(kind, text)
    result["final"] = apis.combine(kind, result["label"], result["verdict"], result["evidence"])
    return jsonify(result)


if __name__ == "__main__":
    for k in ("sms", "email", "news"):   # load (or train) at startup
        load(k)
    s = apis.api_status()
    print(f"API keys -> Google (fact-check + link safety): {'yes' if s['google_key'] else 'NO'} | "
          f"GNews: {'yes' if s['gnews_key'] else 'no (using Google News RSS)'} | "
          f"Parallel: {'yes' if s['parallel_key'] else 'no'}")
    app.run(debug=False, port=5000)
