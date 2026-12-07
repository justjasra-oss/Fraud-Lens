"""Command-line use:
    python predict.py sms   "Congratulations! You won Rs 5000. Click http://bit.ly/x"
    python predict.py auto  "paste any text here"
"""
import sys, json
from src.models import predict, detect_type
from src import apis

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    kind, text = sys.argv[1], " ".join(sys.argv[2:])
    if kind == "auto":
        kind = detect_type(text)
        print(f"(auto-detected type: {kind})")
    r = predict(kind, text)
    r["evidence"] = apis.gather(kind, text)
    r["final"] = apis.combine(kind, r["label"], r["verdict"], r["evidence"])
    print(json.dumps(r, indent=2, ensure_ascii=False))
