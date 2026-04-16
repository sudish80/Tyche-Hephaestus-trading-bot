from youtube_transcript_api import YouTubeTranscriptApi

import threading
import time
import requests

RATE_LIMIT_SECONDS = 2  # Example: 1 request every 2 seconds
_last_request_time = 0
_rate_limit_lock = threading.Lock()

# Simple health check for YouTube

def is_youtube_healthy(timeout=5):
    try:
        resp = requests.get("https://www.youtube.com", timeout=timeout)
        return resp.status_code == 200
    except Exception:
        return False

def get_transcript(video_id):
    global _last_request_time
    if not is_youtube_healthy():
        raise Exception("YouTube is not reachable.")
    # Thread-safe rate limiting
    with _rate_limit_lock:
        now = time.time()
        wait = RATE_LIMIT_SECONDS - (now - _last_request_time)
        if wait > 0:
            time.sleep(wait)
        _last_request_time = time.time()
    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id)
        text = " ".join([t["text"] for t in transcript])
        return text
    except Exception as e:
        raise Exception(f"Failed to fetch transcript for {video_id}: {e}")
