"""Train all detectors:  python train.py            (all three)
                         python train.py sms news   (only some)"""
import sys
from src.models import train

if __name__ == "__main__":
    kinds = sys.argv[1:] or ["sms", "email", "news"]
    for k in kinds:
        train(k)
    print("\nDone. Models saved in ./models  -> now run:  python app.py")
