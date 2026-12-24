import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, Any


def search_web(query: str, timeout: int = 6) -> Dict[str, Any]:
    """
    Safe read-only web search using DuckDuckGo Instant Answer JSON API.
    Returns structured summary + source URL without executing any external content.
    """
    clean_query = (query or "").strip()
    if not clean_query:
        return {"ok": False, "error": "Empty search query."}

    url = (
        "https://api.duckduckgo.com/?q="
        + urllib.parse.quote_plus(clean_query)
        + "&format=json&no_html=1&skip_disambig=1"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "EDITH-Assistant/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.URLError:
        return {
            "ok": False,
            "error": "Internet or search service is currently unavailable.",
            "google_url": f"https://www.google.com/search?q={urllib.parse.quote_plus(clean_query)}",
        }
    except Exception as exc:
        return {"ok": False, "error": f"Search failed: {exc}"}

    abstract = (data.get("AbstractText") or "").strip()
    abstract_url = (data.get("AbstractURL") or "").strip()
    heading = (data.get("Heading") or clean_query).strip()

    related = []
    for item in data.get("RelatedTopics", [])[:3]:
        if isinstance(item, dict) and item.get("Text"):
            related.append({"text": item["Text"], "url": item.get("FirstURL", "")})

    return {
        "ok": True,
        "query": clean_query,
        "heading": heading,
        "abstract": abstract,
        "url": abstract_url,
        "related": related,
        "google_url": f"https://www.google.com/search?q={urllib.parse.quote_plus(clean_query)}",
    }
