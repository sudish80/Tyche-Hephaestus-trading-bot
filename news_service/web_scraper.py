
import threading
import requests
from bs4 import BeautifulSoup
import time

RATE_LIMIT_SECONDS = 2  # Example: 1 request every 2 seconds
_last_request_time = 0
_rate_limit_lock = threading.Lock()

# Simple source health check
def is_source_healthy(url, timeout=5):
    try:
        resp = requests.head(url, timeout=timeout)
        return resp.status_code == 200
    except Exception:
        return False

def scrape_article(url):
    global _last_request_time
    # Source health check
    if not is_source_healthy(url):
        raise Exception(f"Source {url} is not healthy or reachable.")
    # Thread-safe rate limiting
    with _rate_limit_lock:
        now = time.time()
        wait = RATE_LIMIT_SECONDS - (now - _last_request_time)
        if wait > 0:
            time.sleep(wait)
        _last_request_time = time.time()
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        paragraphs = soup.find_all("p")
        return " ".join([p.text for p in paragraphs])
    except Exception as e:
        raise Exception(f"Failed to scrape {url}: {e}")
