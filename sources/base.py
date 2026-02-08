from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Article:
    url: str
    title: str
    source: str
    summary: str = ""
    published_at: str | None = None
    fetched_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def __hash__(self):
        return hash(self.url)

    def __eq__(self, other):
        if not isinstance(other, Article):
            return False
        return self.url == other.url


class NewsSource(ABC):
    """Base class for all news sources."""

    name: str = "unknown"

    @abstractmethod
    async def fetch(self) -> list[Article]:
        """Fetch articles from this source. Returns list of Article."""
        ...
