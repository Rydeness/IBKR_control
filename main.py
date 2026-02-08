#!/usr/bin/env python3
"""Market News Monitor — scans news sources, analyzes with Claude, alerts via Telegram."""

import argparse
import asyncio
import logging
import sys
from datetime import datetime, time, timedelta

from config.settings import IMPACT_THRESHOLD
from storage.database import init_db, save_analysis, create_scan_log, update_scan_log
from sources.rss import RSSSource
from sources.newsapi import NewsAPISource
from sources.reddit import RedditSource
from sources.sec import SECSource
from sources.presswire import PressWireSource
from sources.policy import PolicySource
from sources.sentiment import SentimentSource
from analysis.dedup import deduplicate
from analysis.claude_analyzer import analyze_articles
from alerts.formatter import format_alert, format_scan_summary
from alerts.telegram import send_message, run_bot_polling

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")


async def scan_cycle() -> dict:
    """Run one full scan cycle. Returns stats dict."""
    scan_id = await create_scan_log()
    stats = {"fetched": 0, "new": 0, "analyzed": 0, "alerts": 0}

    # 1. Fetch from all sources in parallel
    sources = [
        RSSSource(),
        NewsAPISource(),
        RedditSource(),
        SECSource(),        # First-hand SEC filings (8-K, 10-K, 10-Q, Form 4)
        PressWireSource(),  # First-hand press releases (GlobeNewsWire, PR Newswire, Business Wire)
        PolicySource(),     # Policy/central bank announcements
        SentimentSource(),  # Retail sentiment (StockTwits, Xueqiu)
    ]
    results = await asyncio.gather(
        *[s.fetch() for s in sources],
        return_exceptions=True,
    )

    all_articles = []
    for result in results:
        if isinstance(result, Exception):
            logger.error("Source fetch error: %s", result)
            continue
        all_articles.extend(result)

    stats["fetched"] = len(all_articles)
    logger.info("Total fetched: %d articles", stats["fetched"])

    if not all_articles:
        await _save_scan(scan_id, stats)
        return stats

    # 2. Deduplicate
    new_articles = await deduplicate(all_articles)
    stats["new"] = len(new_articles)

    if not new_articles:
        logger.info("No new articles after dedup")
        await _save_scan(scan_id, stats)
        return stats

    # 3. Analyze with Claude
    analyses = await analyze_articles(new_articles)
    stats["analyzed"] = len(analyses)

    # 4. Store results and send alerts for high-impact items
    for result in analyses:
        await save_analysis(
            url=result.url,
            title=result.title,
            source=result.source,
            summary=result.summary,
            sentiment=result.sentiment,
            impact_score=result.impact_score,
            affected_tickers=result.affected_tickers,
            reasoning=result.reasoning,
        )

        if result.impact_score >= IMPACT_THRESHOLD:
            msg = format_alert(result)
            sent = await send_message(msg)
            if sent:
                stats["alerts"] += 1

    # 5. Send summary
    summary = format_scan_summary(**stats)
    await send_message(summary)
    logger.info("Scan complete: %s", stats)

    await _save_scan(scan_id, stats)
    return stats


async def _save_scan(scan_id: int, stats: dict):
    await update_scan_log(
        scan_id,
        articles_fetched=stats["fetched"],
        articles_new=stats["new"],
        articles_analyzed=stats["analyzed"],
        alerts_sent=stats["alerts"],
    )


def _seconds_until(target: time) -> float:
    """Calculate seconds from now until the next occurrence of target time."""
    now = datetime.now()
    today_target = datetime.combine(now.date(), target)
    if now >= today_target:
        today_target += timedelta(days=1)
    return (today_target - now).total_seconds()


async def daemon_loop(scan_time: time):
    """Run scan cycle daily at the specified time."""
    logger.info("Starting daemon mode (daily at %s)", scan_time.strftime("%H:%M"))
    while True:
        wait = _seconds_until(scan_time)
        hours, remainder = divmod(int(wait), 3600)
        mins = remainder // 60
        logger.info("Next scan at %s (%dh %dm from now)", scan_time.strftime("%H:%M"), hours, mins)
        await asyncio.sleep(wait)
        try:
            await scan_cycle()
        except Exception as e:
            logger.error("Scan cycle failed: %s", e, exc_info=True)


async def main():
    parser = argparse.ArgumentParser(description="Market News Monitor")
    parser.add_argument("--daemon", action="store_true", help="Run continuously")
    parser.add_argument("--time", type=str, default="05:00",
                        help="Daily scan time in HH:MM format (default: 05:00)")
    parser.add_argument("--now", action="store_true",
                        help="Run one scan immediately, then start daemon schedule")
    args = parser.parse_args()

    await init_db()

    if args.daemon:
        scan_time = time.fromisoformat(args.time)
        if args.now:
            logger.info("Running immediate scan before starting schedule")
            try:
                await scan_cycle()
            except Exception as e:
                logger.error("Initial scan failed: %s", e, exc_info=True)
        # Run daemon loop and bot polling concurrently
        await asyncio.gather(
            daemon_loop(scan_time),
            run_bot_polling(),
        )
    else:
        await scan_cycle()


if __name__ == "__main__":
    asyncio.run(main())
