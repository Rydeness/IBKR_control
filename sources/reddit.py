import asyncio
import logging

import httpx

from sources.base import Article, NewsSource
from config.settings import REDDIT_REQUEST_DELAY
from config.watchlist import SUBREDDITS, SECTOR_KEYWORDS, PORTFOLIO

logger = logging.getLogger(__name__)

_FILTER_TERMS = set()
for kw in SECTOR_KEYWORDS:
    _FILTER_TERMS.add(kw.lower())
for ticker in PORTFOLIO:
    _FILTER_TERMS.add(ticker.lower())

HEADERS = {
    "User-Agent": "MarketNewsMonitor/1.0 (educational project)"
}


def _is_relevant(title: str, selftext: str) -> bool:
    text = (title + " " + selftext).lower()
    return any(term in text for term in _FILTER_TERMS)


class RedditSource(NewsSource):
    name = "reddit"

    def __init__(self, subreddits: list[str] | None = None):
        self.subreddits = subreddits or SUBREDDITS

    async def fetch(self) -> list[Article]:
        articles = []
        async with httpx.AsyncClient(timeout=15, headers=HEADERS, follow_redirects=True) as client:
            for sub in self.subreddits:
                try:
                    url = f"https://www.reddit.com/r/{sub}/hot.json?limit=25"
                    resp = await client.get(url)
                    resp.raise_for_status()
                    data = resp.json()

                    for child in data.get("data", {}).get("children", []):
                        post = child.get("data", {})
                        title = post.get("title", "").strip()
                        selftext = post.get("selftext", "")[:500]
                        permalink = post.get("permalink", "")
                        if not title or not permalink:
                            continue
                        if not _is_relevant(title, selftext):
                            continue
                        # Only include posts with some traction
                        if post.get("score", 0) < 50:
                            continue
                        articles.append(Article(
                            url=f"https://reddit.com{permalink}",
                            title=title,
                            source=f"reddit:r/{sub}",
                            summary=selftext[:300] if selftext else title,
                            published_at=None,
                        ))
                except Exception as e:
                    logger.warning("Reddit r/%s failed: %s", sub, e)

                await asyncio.sleep(REDDIT_REQUEST_DELAY)

        logger.info("Reddit: fetched %d relevant posts from %d subs", len(articles), len(self.subreddits))
        return articles
