"""Political and policy news sources — central banks, governments, geopolitics."""

import logging
from datetime import datetime

import feedparser
import httpx

from sources.base import Article

logger = logging.getLogger(__name__)


# Policy-focused RSS feeds
POLICY_FEEDS = [
    # Central Banks (first-hand)
    ("https://www.federalreserve.gov/feeds/press_all.xml", "Federal Reserve"),
    ("https://www.ecb.europa.eu/rss/press.html", "ECB"),
    ("https://www.bankofengland.co.uk/rss/news", "Bank of England"),

    # Government (first-hand)
    ("https://www.whitehouse.gov/news/feed/", "White House"),

    # International Organizations
    ("https://mediacenter.imf.org/rss", "IMF"),

    # Geopolitical News
    ("https://www.foreignaffairs.com/rss.xml", "Foreign Affairs"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml", "NYT Politics"),
    ("https://feeds.bbci.co.uk/news/world/rss.xml", "BBC World"),

    # China-specific (important for commodities/trade)
    ("https://www.scmp.com/rss/91/feed", "SCMP China"),

    # Energy Policy (first-hand)
    ("https://www.eia.gov/rss/press_rss.xml", "EIA"),
]

# Keywords that indicate market-relevant policy news
POLICY_KEYWORDS = [
    # Monetary policy
    "rate", "rates", "interest", "inflation", "deflation", "monetary",
    "fed", "fomc", "quantitative", "tightening", "easing", "stimulus",
    "bond", "treasury", "yield",
    
    # Trade & tariffs
    "tariff", "trade", "export", "import", "sanction", "embargo",
    "wto", "trade war", "dumping",
    
    # Geopolitics
    "war", "conflict", "military", "invasion", "troops",
    "nato", "china", "russia", "taiwan", "ukraine", "iran", "opec",
    
    # Commodities policy
    "oil", "gas", "lng", "energy", "mineral", "rare earth",
    "lithium", "cobalt", "copper", "chip", "semiconductor",
    
    # Regulations
    "regulation", "antitrust", "sec", "ftc", "doj",
    "crypto", "bitcoin", "stablecoin",
]


class PolicySource:
    """Fetches policy and geopolitical news from official sources."""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=15, follow_redirects=True)

    async def fetch(self) -> list[Article]:
        """Fetch articles from all policy feeds."""
        all_articles = []

        for feed_url, source_name in POLICY_FEEDS:
            try:
                articles = await self._fetch_feed(feed_url, source_name)
                all_articles.extend(articles)
            except Exception as e:
                logger.warning("Policy feed %s failed: %s", source_name, e)

        # Filter by relevance
        relevant = self._filter_relevant(all_articles)
        logger.info("Policy: fetched %d articles, %d relevant", len(all_articles), len(relevant))
        return relevant

    async def _fetch_feed(self, url: str, source_name: str) -> list[Article]:
        """Fetch and parse a single RSS feed."""
        try:
            resp = await self.client.get(url)
            resp.raise_for_status()
        except Exception as e:
            logger.warning("Policy feed %s failed: %s", url, e)
            return []

        feed = feedparser.parse(resp.text)
        articles = []

        for entry in feed.entries[:15]:  # Limit per feed
            title = entry.get("title", "")
            link = entry.get("link", "")
            summary = entry.get("summary", entry.get("description", ""))
            published = entry.get("published", entry.get("updated", ""))

            if title and link:
                articles.append(Article(
                    title=title,
                    url=link,
                    source=source_name,
                    summary=summary[:500] if summary else "",
                    published_at=published,
                ))

        return articles

    def _filter_relevant(self, articles: list[Article]) -> list[Article]:
        """Filter articles by policy keywords."""
        relevant = []
        for article in articles:
            text = f"{article.title} {article.summary}".lower()
            if any(kw in text for kw in POLICY_KEYWORDS):
                relevant.append(article)
        return relevant

    async def close(self):
        await self.client.aclose()
