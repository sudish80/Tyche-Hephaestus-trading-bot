import time
import schedule
import requests
import os
import json
import logging
import concurrent.futures
from news_service.web_scraper import is_source_healthy, scrape_article
from news_service.youtube_collector import is_youtube_healthy, get_transcript
from news_service.llm_filter import filter_news_with_llm

RATE_LIMIT_SECONDS = 2
NEWS_SOURCES_PATH = os.getenv("NEWS_SOURCES_PATH", "news_service/listofwebsitetogetnews.json")
YT_CHANNELS_PATH = os.getenv("YT_CHANNELS_PATH", "news_service/listofytchanneltogetnews.json")

logger = logging.getLogger("scheduler")
logging.basicConfig(level=logging.INFO)


def _filter_news_batch(news_items: list, company: str) -> list:
    """Helper function to filter news items using LLM in batches."""
    if not news_items:
        return []
    
    filtered = []
    
    def llm_task(batch):
        try:
            return filter_news_with_llm(batch, query=f"{company} company news")
        except Exception as e:
            logger.warning(f"LLM filter failed for batch: {e}")
            return []
    
    batches = [news_items[i:i+8] for i in range(0, len(news_items), 8)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(llm_task, batches))
    for res in results:
        filtered.extend(res)
    return filtered


# Helper to fetch and filter news for a company

def fetch_and_filter_news(company):
    if not isinstance(company, str) or not company.strip():
        raise ValueError("company must be a non-empty string.")
    try:
        with open(NEWS_SOURCES_PATH, "r") as f:
            sources = json.load(f)
    except Exception as e:
        logger.error(f"Failed to load news sources: {e}")
        return []
    news_list = []
    for entry in sources:
        url = entry.get("url")
        if not url or not is_source_healthy(url):
            continue
        try:
            text = scrape_article(url)
            clean_text = text.replace("\n", " ").strip()[:2000]
            news_list.append({"title": entry.get("name", "Unknown"), "text": clean_text})
        except Exception as e:
            logger.warning(f"News source failed: {url} ({e})")
    return _filter_news_batch(news_list, company)

def fetch_and_filter_yt(company):
    try:
        with open(YT_CHANNELS_PATH, "r") as f:
            channels = json.load(f)
    except Exception as e:
        logger.error(f"Failed to load YouTube channels: {e}")
        return []
    transcripts = []
    YT_API_KEY = os.getenv("YOUTUBE_API_KEY")
    for entry in channels:
        channel_id = entry.get("channel_id")
        if not channel_id:
            continue
        video_ids = []
        if YT_API_KEY:
            try:
                url = f"https://www.googleapis.com/youtube/v3/search?key={YT_API_KEY}&channelId={channel_id}&part=id&order=date&maxResults=3&type=video"
                resp = requests.get(url, timeout=10)
                resp.raise_for_status()
                items = resp.json().get("items", [])
                video_ids = [item["id"]["videoId"] for item in items if "videoId" in item.get("id", {})]
            except Exception as e:
                logger.warning(f"YouTube API failed for channel {channel_id}: {e}")
        for vid in video_ids:
            try:
                text = get_transcript(vid)
                clean_text = text.replace("\n", " ").strip()[:2000]
                transcripts.append({"title": entry.get("name", "Unknown"), "text": clean_text})
            except Exception as e:
                logger.warning(f"YouTube transcript failed: {channel_id} ({e})")
    return _filter_news_batch(transcripts, company)


def poll_news():
    company = os.getenv("COMPANY", "AAPL")
    try:
        filtered_news = fetch_and_filter_news(company)
        filtered_yt = fetch_and_filter_yt(company)
        resp = requests.post(
            "http://localhost:8500/news/signal",
            json={"company": company, "filtered_news": filtered_news, "filtered_yt": filtered_yt},
            timeout=10
        )
        logger.info(f"News signal: {resp.json()}")
        time.sleep(RATE_LIMIT_SECONDS)
    except Exception as e:
        logger.error(f"Polling error: {e}")

schedule.every(10).minutes.do(poll_news)


# Use shared scheduler loop utility
def run_scheduler_loop():
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            logger.error(f"Scheduler run_pending error: {e}")
        time.sleep(1)

if __name__ == "__main__":
    run_scheduler_loop()
