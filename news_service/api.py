from fastapi import FastAPI
from .youtube_collector import get_transcript
from .web_scraper import scrape_article
from .sentiment import analyze_sentiment
from .scoring import score_sentiment
from .custom_alerts import check_and_alert

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/news/signal")
def news_signal(youtube_id: str = None, url: str = None):
    text = ""
    if youtube_id:
        text += get_transcript(youtube_id)
    if url:
        text += scrape_article(url)
    sentiment, score = analyze_sentiment(text)
    news_score = score_sentiment(sentiment, sentiment, 1)  # Example: use same sentiment for both
    # Custom alert logic
    alert_triggered = check_and_alert(news_score, sentiment, text)
    return {
        "sentiment": sentiment,
        "score": score,
        "news_score": news_score,
        "alert_triggered": alert_triggered,
        "text_sample": text[:200]
    }
