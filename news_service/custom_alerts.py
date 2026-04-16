import os
import redis
import logging
import hashlib

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
r = redis.Redis.from_url(REDIS_URL)
ALERT_KEY = "news_alerts"
DEDUP_TTL = 300  # seconds

logger = logging.getLogger("custom_alerts")

def is_duplicate(msg):
    msg_hash = hashlib.sha256(msg.encode()).hexdigest()
    if r.get(f"dedup:{msg_hash}"):
        return True
    r.setex(f"dedup:{msg_hash}", DEDUP_TTL, 1)
    return False

def validate_alert_input(news_score, sentiment, text):
    if not isinstance(news_score, (int, float)):
        raise ValueError("news_score must be a number.")
    if not isinstance(sentiment, str):
        raise ValueError("sentiment must be a string.")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string.")
    if len(text) > 2000:
        raise ValueError("text too long.")

def check_and_alert(news_score, sentiment, text, threshold_high=1.0, threshold_low=-1.0, keywords=None):
    validate_alert_input(news_score, sentiment, text)
    if keywords is None:
        keywords = ["crash", "bankruptcy", "scam", "fraud", "exploit"]
    alert = False
    reason = ""
    text_lower = text.lower()
    if news_score >= threshold_high:
        alert = True
        reason = f"High news score: {news_score}"
    elif news_score <= threshold_low:
        alert = True
        reason = f"Low news score: {news_score}"
    elif any(word in text_lower for word in keywords):
        alert = True
        reason = f"Keyword detected in news: {', '.join([w for w in keywords if w in text_lower])}"
    if alert:
        alert_msg = f"[ALERT] {reason}\nSentiment: {sentiment}\nText: {text[:200]}..."
        if is_duplicate(alert_msg):
            logger.info("Duplicate custom alert detected; skipping.")
            return False
        r.rpush(ALERT_KEY, alert_msg)
        logger.info(f"Custom alert triggered: {alert_msg}")
    return alert
