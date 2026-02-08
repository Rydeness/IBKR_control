import logging
from datetime import datetime, timedelta

import httpx

from sources.base import Article, NewsSource
from config.settings import NEWSAPI_KEY
from config.watchlist import SECTOR_KEYWORDS, PORTFOLIO

logger = logging.getLogger(__name__)

NEWSAPI_URL = "https://newsapi.org/v2/everything"


class NewsAPISource(NewsSource):
    name = "newsapi"

    def __init__(self):
        # Build query: top tickers + key sector terms (NewsAPI OR syntax)
        top_terms = list(PORTFOLIO.keys())[:10] + SECTOR_KEYWORDS[:10]
        self.query = " OR ".join(f'"{t}"' for t in top_terms)

    async def fetch(self) -> list[Article]:
        if not NEWSAPI_KEY:
            logger.info("NewsAPI: skipped (no API key)")
            return []

        articles = []
        from_date = (datetime.utcnow() - timedelta(hours=24)).strftime("%Y-%m-%d")
        params = {
            "q": self.query,
            "from": from_date,
            "sortBy": "publishedAt",
            "language": "en",
            "pageSize": 50,
            "apiKey": NEWSAPI_KEY,
        }

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(NEWSAPI_URL, params=params)
                resp.raise_for_status()
                data = resp.json()

                for item in data.get("articles", []):
                    title = (item.get("title") or "").strip()
                    url = (item.get("url") or "").strip()
                    if not title or not url or title == "[Removed]":
                        continue
                    articles.append(Article(
                        url=url,
                        title=title,
                        source=f"newsapi:{item.get('source', {}).get('name', 'unknown')[:30]}",
                        summary=(item.get("description") or "")[:500],
                        published_at=item.get("publishedAt"),
                    ))
        except Exception as e:
            logger.warning("NewsAPI failed: %s", e)

        logger.info("NewsAPI: fetched %d articles", len(articles))
        return articles
