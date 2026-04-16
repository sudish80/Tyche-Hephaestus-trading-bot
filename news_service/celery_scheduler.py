from celery import Celery
from celery.schedules import crontab
import os
import requests
import logging

celery_app = Celery(
    'news_scheduler',
    broker=os.getenv('REDIS_URL', 'redis://redis:6379/0'),
    backend=os.getenv('REDIS_URL', 'redis://redis:6379/0')
)

celery_app.conf.beat_schedule = {
    'poll-news-every-5-minutes': {
        'task': 'news_service.scheduler.poll_news_task',
        'schedule': crontab(minute='*/5'),
    },
}
celery_app.conf.timezone = 'UTC'

logger = logging.getLogger("celery_scheduler")
logging.basicConfig(level=logging.INFO)

@celery_app.task
def poll_news_task():
    youtube_id = os.getenv("YOUTUBE_VIDEO_ID", "dQw4w9WgXcQ")
    url = os.getenv("NEWS_URL", "https://finance.yahoo.com/news")
    if not youtube_id or not url:
        logger.error("Missing YOUTUBE_VIDEO_ID or NEWS_URL environment variable.")
        return
    try:
        resp = requests.post(
            "http://news_service:8500/news/signal",
            json={"youtube_id": youtube_id, "url": url},
            timeout=10
        )
        logger.info(f"[Celery] News signal: {resp.json()}")
    except Exception as e:
        logger.error(f"[Celery] Polling error: {e}")
