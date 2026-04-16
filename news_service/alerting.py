import os
import smtplib
from email.mime.text import MIMEText
import redis
import time
import requests
import logging
from ratelimit import limits, sleep_and_retry
from tenacity import retry, stop_after_attempt, wait_fixed
import hashlib

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("alerting")

def get_env_var(name, required=True, default=None):
    value = os.getenv(name, default)
    if required and not value:
        logger.error(f"Missing required environment variable: {name}")
        raise EnvironmentError(f"Missing required environment variable: {name}")
    return value

ALERT_EMAIL = get_env_var("ALERT_EMAIL")
EMAIL_PASSWORD = get_env_var("EMAIL_PASSWORD")
REDIS_URL = get_env_var("REDIS_URL", required=False, default="redis://redis:6379/0")
SLACK_WEBHOOK = get_env_var("SLACK_WEBHOOK", required=False)
TELEGRAM_TOKEN = get_env_var("TELEGRAM_TOKEN", required=False)
TELEGRAM_CHAT_ID = get_env_var("TELEGRAM_CHAT_ID", required=False)
r = redis.Redis.from_url(REDIS_URL)

ALERT_KEY = "news_alerts"
DEDUP_TTL = 300  # seconds

def is_duplicate(msg):
    msg_hash = hashlib.sha256(msg.encode()).hexdigest()
    if r.get(f"dedup:{msg_hash}"):
        return True
    r.setex(f"dedup:{msg_hash}", DEDUP_TTL, 1)
    return False

def validate_msg(msg):
    if not isinstance(msg, str) or not msg.strip():
        raise ValueError("Alert message must be a non-empty string.")
    if len(msg) > 2000:
        raise ValueError("Alert message too long.")
    return msg


@sleep_and_retry
@limits(calls=10, period=60)
def send_slack(msg):
    if not SLACK_WEBHOOK:
        logger.warning("SLACK_WEBHOOK not set; skipping Slack alert.")
        return
    try:
        resp = requests.post(SLACK_WEBHOOK, json={"text": msg}, timeout=5)
        resp.raise_for_status()
        logger.info("Alert sent to Slack.")
    except Exception as e:
        logger.error(f"Slack alert failed: {e}")

@sleep_and_retry
@limits(calls=10, period=60)
def send_telegram(msg):
    if not (TELEGRAM_TOKEN and TELEGRAM_CHAT_ID):
        logger.warning("TELEGRAM_TOKEN or TELEGRAM_CHAT_ID not set; skipping Telegram alert.")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        resp = requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": msg}, timeout=5)
        resp.raise_for_status()
        logger.info("Alert sent to Telegram.")
    except Exception as e:
        logger.error(f"Telegram alert failed: {e}")

@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def send_email(msg):
    if not ALERT_EMAIL or not EMAIL_PASSWORD:
        logger.warning("ALERT_EMAIL or EMAIL_PASSWORD not set; skipping email alert.")
        return
    try:
        mime = MIMEText(msg)
        mime["Subject"] = "Trading System Alert"
        mime["From"] = ALERT_EMAIL
        mime["To"] = ALERT_EMAIL
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as server:
            server.starttls()
            server.login(ALERT_EMAIL, EMAIL_PASSWORD)
            server.sendmail(ALERT_EMAIL, [ALERT_EMAIL], mime.as_string())
        logger.info("Alert sent via email.")
    except Exception as e:
        logger.error(f"Email alert failed: {e}")

def alert_circuit_breaker(service_name, error):
    msg = f"[ALERT] {service_name} circuit breaker triggered: {error}"
    try:
        send_email(msg)
        send_telegram(msg)
    except Exception as e:
        logger.error(f"Circuit breaker alert failed: {e}")

if __name__ == "__main__":
    while True:
        alert = r.lpop(ALERT_KEY)
        if alert:
            try:
                msg = alert.decode()
                validate_msg(msg)
                if is_duplicate(msg):
                    logger.info("Duplicate alert detected; skipping.")
                    continue
                send_slack(msg)
                send_telegram(msg)
                send_email(msg)
                logger.info(f"Alert sent to Slack/Telegram/Email: {msg}")
            except Exception as e:
                logger.error(f"Alert processing failed: {e}")
        time.sleep(10)
