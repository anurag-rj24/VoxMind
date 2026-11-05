import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any
from configs.settings import get_settings


def _http_get(url: str, timeout: int = 8) -> bytes:
    try:
        import requests

        resp = requests.get(url, timeout=timeout, headers={"User-Agent": "VoxMind/1.0"})
        resp.raise_for_status()
        return resp.content
    except ImportError:
        req = urllib.request.Request(url, headers={"User-Agent": "VoxMind/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()


def _fetch_google_news_rss(country: str, query: str | None = None, category: str | None = None, limit: int = 5) -> dict[str, Any]:
    gl = (country or "in").strip().upper()
    if query:
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(query)}&hl=en-{gl}&gl={gl}&ceid={gl}:en"
    elif category:
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(category)}&hl=en-{gl}&gl={gl}&ceid={gl}:en"
    else:
        rss_url = f"https://news.google.com/rss?hl=en-{gl}&gl={gl}&ceid={gl}:en"

    raw_xml = _http_get(rss_url, timeout=8)
    root = ET.fromstring(raw_xml)
    articles: list[dict[str, Any]] = []
    for item in root.findall("./channel/item")[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source_name = source_el.text.strip() if source_el is not None and source_el.text else "Google News"
        if title:
            articles.append({"title": title, "source": source_name, "url": link, "published_at": pub_date})

    msg = f"Fetched {len(articles)} live headlines." if articles else "No headlines found."
    return {"ok": bool(articles), "message": msg, "articles": articles}


def fetch_top_headlines(
    country: str | None = None,
    category: str | None = None,
    query: str | None = None,
    limit: int = 5,
    api_key: str | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    key = api_key if api_key is not None else settings.news_api_key
    has_key = bool(key and key != "your_news_api_key_here") if api_key is not None else settings.has_news_key
    target_country = (country or settings.news_country or "in").strip().lower()

    if not has_key:
        try:
            return _fetch_google_news_rss(target_country, query=query, category=category, limit=limit)
        except Exception as exc:
            return {
                "ok": False,
                "message": f"NewsAPI key is not set and RSS fallback could not reach the network: {exc}",
                "articles": [],
            }

    params: dict[str, Any] = {"apiKey": key, "pageSize": max(1, min(limit, 10))}
    if query:
        params["q"] = query.strip()
    else:
        params["country"] = target_country
    if category:
        params["category"] = category.strip().lower()

    url = f"https://newsapi.org/v2/top-headlines?{urllib.parse.urlencode(params)}"
    try:
        data = json.loads(_http_get(url, timeout=8).decode("utf-8"))
        articles = [
            {
                "title": art.get("title", "Untitled"),
                "source": (art.get("source") or {}).get("name", "Unknown"),
                "url": art.get("url", ""),
                "published_at": art.get("publishedAt", ""),
            }
            for art in data.get("articles", [])[:limit]
            if art.get("title")
        ]
        msg = f"Fetched {len(articles)} top headlines." if articles else "No headlines matched your request."
        return {"ok": True, "message": msg, "articles": articles}
    except Exception as exc:
        return {"ok": False, "message": f"Unable to reach NewsAPI: {exc}", "articles": []}
