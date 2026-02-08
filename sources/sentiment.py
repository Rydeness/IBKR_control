"""Market sentiment sources — CNN Fear & Greed Index + Yahoo Finance trending."""

import logging
from datetime import datetime, timezone

import httpx

from sources.base import Article, NewsSource
from config.watchlist import PORTFOLIO

logger = logging.getLogger(__name__)


class FearGreedSentiment:
    """CNN Fear & Greed Index — composite market sentiment indicator."""

    URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Origin": "https://www.cnn.com",
        "Referer": "https://www.cnn.com/markets/fear-and-greed",
    }

    async def fetch(self) -> list[Article]:
        try:
            async with httpx.AsyncClient(timeout=15, headers=self.HEADERS) as client:
                resp = await client.get(self.URL)
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.warning("CNN Fear & Greed failed: %s", e)
            return []

        fg = data.get("fear_and_greed", {})
        score = fg.get("score", 0)
        rating = fg.get("rating", "unknown")
        prev_close = fg.get("previous_close", 0)
        prev_week = fg.get("previous_1_week", 0)
        timestamp = fg.get("timestamp", "")

        # Direction arrow
        delta = score - prev_close
        direction = "+" if delta >= 0 else ""

        title = f"[Fear & Greed] {score:.0f}/100 — {rating.replace('_', ' ').title()} ({direction}{delta:.1f} from prev close)"

        summary_parts = [
            f"Current: {score:.1f} ({rating})",
            f"Previous close: {prev_close:.1f}",
            f"1 week ago: {prev_week:.1f}",
        ]

        # Sub-indicators
        for key, label in [
            ("market_momentum_sp500", "S&P 500 Momentum"),
            ("stock_price_strength", "Stock Price Strength"),
            ("stock_price_breadth", "Stock Price Breadth"),
            ("put_call_options", "Put/Call Ratio"),
            ("market_volatility_vix", "VIX"),
            ("junk_bond_demand", "Junk Bond Demand"),
            ("safe_haven_demand", "Safe Haven Demand"),
        ]:
            sub = data.get(key, {})
            sub_score = sub.get("score")
            sub_rating = sub.get("rating", "")
            if sub_score is not None:
                summary_parts.append(f"{label}: {sub_score:.0f} ({sub_rating})")

        return [Article(
            url="https://www.cnn.com/markets/fear-and-greed",
            title=title,
            source="CNN Fear & Greed",
            summary=". ".join(summary_parts),
            published_at=timestamp,
        )]


class YahooTrendingSentiment:
    """Yahoo Finance trending tickers — what retail investors are watching."""

    TRENDING_URL = "https://query1.finance.yahoo.com/v1/finance/trending/US?count=25"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }

    async def fetch(self) -> list[Article]:
        try:
            async with httpx.AsyncClient(timeout=15, headers=self.HEADERS) as client:
                resp = await client.get(self.TRENDING_URL)
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.warning("Yahoo trending failed: %s", e)
            return []

        results = data.get("finance", {}).get("result", [])
        if not results:
            return []

        quotes = results[0].get("quotes", [])
        trending_symbols = [q.get("symbol", "") for q in quotes if q.get("symbol")]

        # Check which portfolio tickers are trending
        portfolio_trending = [s for s in trending_symbols if s in PORTFOLIO]
        all_trending_str = ", ".join(trending_symbols[:15])

        articles = []

        if portfolio_trending:
            articles.append(Article(
                url="https://finance.yahoo.com/trending-tickers/",
                title=f"[Yahoo Trending] Portfolio tickers trending: {', '.join(portfolio_trending)}",
                source="Yahoo Trending",
                summary=f"Portfolio tickers {', '.join(portfolio_trending)} are trending on Yahoo Finance. "
                        f"Full trending list: {all_trending_str}",
                published_at=datetime.now(timezone.utc).isoformat(),
            ))

        # Always report the full trending list as a market pulse
        articles.append(Article(
            url="https://finance.yahoo.com/trending-tickers/",
            title=f"[Yahoo Trending] Top trending: {all_trending_str}",
            source="Yahoo Trending",
            summary=f"Yahoo Finance trending tickers: {', '.join(trending_symbols)}",
            published_at=datetime.now(timezone.utc).isoformat(),
        ))

        return articles


class SentimentSource(NewsSource):
    """Combined sentiment source aggregator."""

    name = "sentiment"

    def __init__(self):
        self.fear_greed = FearGreedSentiment()
        self.yahoo_trending = YahooTrendingSentiment()

    async def fetch(self) -> list[Article]:
        articles = []

        for name, source in [("CNN Fear & Greed", self.fear_greed), ("Yahoo Trending", self.yahoo_trending)]:
            try:
                items = await source.fetch()
                articles.extend(items)
            except Exception as e:
                logger.warning("%s source failed: %s", name, e)

        return articles
