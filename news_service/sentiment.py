
from transformers import pipeline
import os

_sentiment_model = None
def get_sentiment_model():
    global _sentiment_model
    if _sentiment_model is None:
        MODEL = os.getenv("FINBERT_MODEL", "yiyanghkust/finbert-tone")
        _sentiment_model = pipeline(
            "sentiment-analysis",
            model=MODEL
        )
    return _sentiment_model

def analyze_sentiment(text):
    model = get_sentiment_model()
    result = model(text[:512])
    return result[0]["label"], result[0]["score"]
