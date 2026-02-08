import logging
from difflib import SequenceMatcher

from sources.base import Article
from config.settings import TITLE_SIMILARITY_THRESHOLD
from storage.database import is_url_seen, get_seen_titles, mark_article_seen

logger = logging.getLogger(__name__)


def _title_is_duplicate(title: str, seen_titles: list[str]) -> bool:
    """Check if title is too similar to any previously seen title."""
    title_lower = title.lower().strip()
    for seen in seen_titles:
        ratio = SequenceMatcher(None, title_lower, seen.lower().strip()).ratio()
        if ratio >= TITLE_SIMILARITY_THRESHOLD:
            return True
    return False


async def deduplicate(articles: list[Article]) -> list[Article]:
    """Remove articles we've already seen (by URL or similar title)."""
    seen_titles = await get_seen_titles()
    new_articles = []

    for article in articles:
        # Exact URL match
        if await is_url_seen(article.url):
            continue
        # Title similarity check
        if _title_is_duplicate(article.title, seen_titles):
            continue
        new_articles.append(article)
        # Add to seen_titles for intra-batch dedup
        seen_titles.append(article.title)

    # Mark all new articles as seen
    for article in new_articles:
        await mark_article_seen(
            article.url, article.title, article.source, article.published_at
        )

    logger.info("Dedup: %d articles in → %d new", len(articles), len(new_articles))
    return new_articles
