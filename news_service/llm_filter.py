import requests
import time


import os
import json
import re
from typing import List, Dict, Any

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama2")  # Secure: configurable, not hardcoded
OLLAMA_PROMPT_VERSION = "v2.0-2026-02-27"  # Prompt version for auditability

def sanitize_input(text: str) -> str:
    """
    Sanitizes user-controlled input to mitigate prompt injection risks.
    Escapes curly braces, strips dangerous patterns, and limits length.
    """
    if not isinstance(text, str):
        return ""
    # Remove dangerous prompt tokens and excessive whitespace
    sanitized = re.sub(r"[{}<>`$\\]", "", text)
    sanitized = re.sub(r"(system:|user:|assistant:|\n\s*\n)", " ", sanitized, flags=re.IGNORECASE)
    sanitized = sanitized.strip()
    # Limit input length to prevent prompt overflow
    return sanitized[:1000]

def strict_json_schema_prompt(query: str, news_json: str) -> str:
    """
    Returns a prompt that strictly enforces the output schema and includes versioning.
    """
    return (
        f"""
        [PROMPT_VERSION: {OLLAMA_PROMPT_VERSION}]
        You are a financial news filter. Given a list of news items (each with 'title' and 'text') and a query, return ONLY the news relevant to the query as a JSON array. STRICTLY output only a valid JSON array of objects, each with exactly these fields:
        - title: string
        - text: string
        Do NOT include any explanation, markdown, or extra text. The output MUST be a single valid JSON array, e.g.:
        [{{"title": "...", "text": "..."}}, ...]
        Query: {query}
        News: {news_json}
        Filtered:
        """
    )

def validate_llm_output(data: Any) -> List[Dict[str, str]]:
    """
    Validates the LLM output to ensure it matches the expected schema.
    Returns a safe, empty list on failure.
    """
    if not isinstance(data, list):
        return []
    validated = []
    for item in data:
        if (
            isinstance(item, dict)
            and isinstance(item.get("title"), str)
            and isinstance(item.get("text"), str)
        ):
            validated.append({"title": item["title"], "text": item["text"]})
    return validated

def filter_news_with_llm(
    news_list: List[Dict[str, str]],
    query: str = "AAPL company news",
    retries: int = 2,
    max_tokens: int = 512,
    temperature: float = 0.2,
    top_p: float = 0.95
) -> List[Dict[str, str]]:
    """
    Filters news using an LLM with robust security and output validation.

    Args:
        news_list: List of news items (dicts with 'title' and 'text').
        query: The user query string.
        retries: Number of retry attempts on failure.
        max_tokens: Max tokens for LLM output.
        temperature: LLM sampling temperature.
        top_p: LLM nucleus sampling parameter.
    Returns:
        List of filtered news items matching the query.
    """
    sanitized_query = sanitize_input(query)
    sanitized_news = [
        {"title": sanitize_input(item.get("title", "")), "text": sanitize_input(item.get("text", ""))}
        for item in news_list if isinstance(item, dict)
    ]
    prompt = strict_json_schema_prompt(sanitized_query, json.dumps(sanitized_news, ensure_ascii=False))
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p
        }
    }
    for attempt in range(retries):
        try:
            resp = requests.post(OLLAMA_URL, json=payload, timeout=60)
            resp.raise_for_status()
            result = resp.json()
            text = result.get("response", "")
            # Extract the first valid JSON array from the response
            match = re.search(r"\[.*\]", text, re.DOTALL)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    validated = validate_llm_output(parsed)
                    if validated:
                        return validated
                except Exception:
                    continue
        except Exception as e:
            if attempt == retries - 1:
                import logging
                logger = logging.getLogger("llm_filter")
                logger.error(f"[Ollama LLM filter][{OLLAMA_PROMPT_VERSION}] Error: {type(e).__name__}: {e}")
                return []
            time.sleep(2)
    return []
