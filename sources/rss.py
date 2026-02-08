import logging
import feedparser
import httpx
from bs4 import BeautifulSoup

from sources.base import Article, NewsSource
from config.watchlist import RSS_FEEDS, SECTOR_KEYWORDS, PORTFOLIO

logger = logging.getLogger(__name__)

# Build a quick-lookup set of lowercase filter terms
_FILTER_TERMS = set()
for kw in SECTOR_KEYWORDS:
    _FILTER_TERMS.add(kw.lower())
for ticker in PORTFOLIO:
    _FILTER_TERMS.add(ticker.lower())
for desc in PORTFOLIO.values():
    _FILTER_TERMS.add(desc.lower())


def _is_relevant(title: str, summary: str) -> bool:
    """Check if article matches any watchlist keyword."""
    text = (title + " " + summary).lower()
    return any(term in text for term in _FILTER_TERMS)


def _clean_html(html: str) -> str:
    if not html:
        return ""
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


class RSSSource(NewsSource):
    name = "rss"

    def __init__(self, feeds: list[str] | None = None):
        self.feeds = feeds or RSS_FEEDS

    async def fetch(self) -> list[Article]:
        articles = []
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            for feed_url in self.feeds:
                try:
                    resp = await client.get(feed_url)
                    resp.raise_for_status()
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries:
                        title = entry.get("title", "").strip()
                        link = entry.get("link", "").strip()
                        if not title or not link:
                            continue
                        raw_summary = entry.get("summary", "") or entry.get("description", "")
                        summary = _clean_html(raw_summary)[:500]
                        if not _is_relevant(title, summary):
                            continue
                        published = entry.get("published") or entry.get("updated")
                        articles.append(Article(
                            url=link,
                            title=title,
                            source=f"rss:{parsed.feed.get('title', feed_url)[:40]}",
                            summary=summary,
                            published_at=published,
                        ))
                except Exception as e:
                    logger.warning("RSS feed %s failed: %s", feed_url, e)
        logger.info("RSS: fetched %d relevant articles from %d feeds", len(articles), len(self.feeds))
        return articles
