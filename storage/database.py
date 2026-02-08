import aiosqlite
from datetime import datetime
from config.settings import DB_PATH, DATA_DIR, TELEGRAM_CHAT_IDS


async def init_db():
    """Create tables if they don't exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS seen_articles (
                url TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source TEXT NOT NULL,
                published_at TEXT,
                first_seen_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                source TEXT NOT NULL,
                summary TEXT,
                sentiment TEXT,
                impact_score INTEGER,
                affected_tickers TEXT,
                reasoning TEXT,
                analyzed_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (url) REFERENCES seen_articles(url)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS scan_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                articles_fetched INTEGER DEFAULT 0,
                articles_new INTEGER DEFAULT 0,
                articles_analyzed INTEGER DEFAULT 0,
                alerts_sent INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscribers (
                chat_id TEXT PRIMARY KEY,
                name TEXT,
                subscribed_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        await db.commit()

    # Seed existing chat IDs from .env so no one gets dropped
    if TELEGRAM_CHAT_IDS:
        async with aiosqlite.connect(DB_PATH) as db:
            for chat_id in TELEGRAM_CHAT_IDS:
                await db.execute(
                    "INSERT OR IGNORE INTO subscribers (chat_id, name) VALUES (?, ?)",
                    (chat_id, "seed"),
                )
            await db.commit()


async def add_subscriber(chat_id: str, name: str = "") -> bool:
    """Add a subscriber. Returns True if newly added, False if already existed."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT OR IGNORE INTO subscribers (chat_id, name) VALUES (?, ?)",
            (chat_id, name),
        )
        await db.commit()
        return cursor.rowcount > 0


async def remove_subscriber(chat_id: str) -> bool:
    """Remove a subscriber. Returns True if removed, False if not found."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "DELETE FROM subscribers WHERE chat_id = ?", (chat_id,)
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_subscribers() -> list[str]:
    """Return all subscriber chat IDs."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT chat_id FROM subscribers")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


async def is_subscriber(chat_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
        )
        return await cursor.fetchone() is not None


async def is_url_seen(url: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM seen_articles WHERE url = ?", (url,)
        )
        return await cursor.fetchone() is not None


async def get_seen_titles(limit: int = 500) -> list[str]:
    """Return recent titles for similarity dedup."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT title FROM seen_articles ORDER BY first_seen_at DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


async def mark_article_seen(url: str, title: str, source: str, published_at: str | None = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR IGNORE INTO seen_articles (url, title, source, published_at)
               VALUES (?, ?, ?, ?)""",
            (url, title, source, published_at),
        )
        await db.commit()


async def save_analysis(
    url: str,
    title: str,
    source: str,
    summary: str,
    sentiment: str,
    impact_score: int,
    affected_tickers: list[str],
    reasoning: str,
):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO analysis_results
               (url, title, source, summary, sentiment, impact_score, affected_tickers, reasoning)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (url, title, source, summary, sentiment, impact_score,
             ",".join(affected_tickers), reasoning),
        )
        await db.commit()


async def create_scan_log() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO scan_log (started_at) VALUES (?)",
            (datetime.utcnow().isoformat(),),
        )
        await db.commit()
        return cursor.lastrowid


async def update_scan_log(
    scan_id: int,
    articles_fetched: int = 0,
    articles_new: int = 0,
    articles_analyzed: int = 0,
    alerts_sent: int = 0,
):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """UPDATE scan_log
               SET finished_at = ?, articles_fetched = ?,
                   articles_new = ?, articles_analyzed = ?, alerts_sent = ?
               WHERE id = ?""",
            (datetime.utcnow().isoformat(), articles_fetched,
             articles_new, articles_analyzed, alerts_sent, scan_id),
        )
        await db.commit()
