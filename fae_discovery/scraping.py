from __future__ import annotations

import httpx
import logging
from bs4 import BeautifulSoup
from typing import Dict


def fetch_page(url: str, timeout: int = 30) -> Dict:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        )
    }
    logger = logging.getLogger("fae")
    try:
        r = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
        status = r.status_code
        html = r.text
    except Exception as e:
        try:
            logger.error("fetch error: %s (%s)", url, e)
        except Exception:
            pass
        return {"url": url, "status": None, "error": str(e), "title": None, "text": ""}

    title = None
    text = ""
    try:
        soup = BeautifulSoup(html, "html.parser")
        t = soup.find("title")
        if t:
            title = t.text.strip()
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
    except Exception:
        pass

    try:
        logger.info("fetch: %s status=%s chars=%s", url, status, len(text))
    except Exception:
        pass
    return {"url": url, "status": status, "title": title, "text": text}
