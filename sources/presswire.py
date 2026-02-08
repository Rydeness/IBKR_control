"""Press release wire sources — first-hand company announcements via free RSS feeds."""

import logging

import feedparser
import httpx
from bs4 import BeautifulSoup

from sources.base import Article, NewsSource
from config.watchlist import PORTFOLIO, SECTOR_KEYWORDS

logger = logging.getLogger(__name__)

# Free RSS feeds from major press release wire services
WIRE_FEEDS = [
    # GlobeNewsWire — direct company press releases
    ("https://www.globenewswire.com/RssFeed/subjectcode/01-Ede/feedTitle/GlobeNewswire+-+Earnings+Releases",
     "GlobeNewsWire:Earnings"),
    ("https://www.globenewswire.com/RssFeed/subjectcode/01-MAA/feedTitle/GlobeNewswire+-+Mergers+and+Acquisitions",
     "GlobeNewsWire:M&A"),
    ("https://www.globenewswire.com/RssFeed/subjectcode/01-CFI/feedTitle/GlobeNewswire+-+Corporate+Financial",
     "GlobeNewsWire:Financial"),

    # PR Newswire — company press releases
    ("https://www.prnewswire.com/rss/financial-services-latest-news/financial-services-latest-news-list.rss",
     "PRNewswire:Financial"),
    ("https://www.prnewswire.com/rss/earnings-latest-news/earnings-latest-news-list.rss",
     "PRNewswire:Earnings"),

    # Business Wire — company press releases
    ("https://feed.businesswire.com/rss/home/?rss=G1QFDERJhkZb",
     "BusinessWire:Earnings"),
]

# Build filter terms from portfolio
_FILTER_TERMS: set[str] = set()
for ticker in PORTFOLIO:
    _FILTER_TERMS.add(ticker.lower())
for desc in PORTFOLIO.values():
    for word in desc.lower().split():
        if len(word) > 3:  # skip short words like "oil", "AI"
            _FILTER_TERMS.add(word)
# Also add full sector descriptions
for desc in PORTFOLIO.values():
    _FILTER_TERMS.add(desc.lower())
# Add short but important tickers explicitly
for ticker in PORTFOLIO:
    _FILTER_TERMS.add(f"${ticker.lower()}")
# Add key sector terms
for kw in SECTOR_KEYWORDS:
    _FILTER_TERMS.add(kw.lower())


def _is_relevant(title: str, summary: str) -> bool:
    """Check if a press release mentions a portfolio ticker or sector keyword."""
    text = (title + " " + summary).lower()
    return any(term in text for term in _FILTER_TERMS)


def _clean_html(html: str) -> str:
    if not html:
        return ""
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


class PressWireSource(NewsSource):
    """Fetches first-hand company press releases from wire services."""

    name = "presswire"

    async def fetch(self) -> list[Article]:
        articles = []
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            for feed_url, source_name in WIRE_FEEDS:
                try:
                    resp = await client.get(feed_url)
                    resp.raise_for_status()
                    parsed = feedparser.parse(resp.text)

                    for entry in parsed.entries[:30]:  # wires publish a lot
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
                            source=source_name,
                            summary=summary,
                            published_at=published,
                        ))
                except Exception as e:
                    logger.warning("Wire feed %s failed: %s", source_name, e)

        logger.info("PressWire: %d relevant releases from %d feeds", len(articles), len(WIRE_FEEDS))
        return articles
