"""SEC EDGAR filings source — first-hand company filings via modern data.sec.gov API."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

import httpx

from sources.base import Article, NewsSource
from config.watchlist import PORTFOLIO

logger = logging.getLogger(__name__)

# SEC requires a descriptive User-Agent with contact email
SEC_USER_AGENT = "IBKR-NewsMonitor admin@ibkr-monitor.com"
SEC_HEADERS = {"User-Agent": SEC_USER_AGENT, "Accept": "application/json"}

# Form types: 8-K (material events), 10-K (annual), 10-Q (quarterly), 4 (insider trades)
FORM_TYPES = {"8-K", "8-K/A", "10-K", "10-K/A", "10-Q", "10-Q/A", "4", "4/A"}

# Rate limit: SEC allows 10 req/s, we stay conservative
SEC_REQUEST_DELAY = 0.15  # ~6.6 req/s

# Cache ticker→CIK mapping (loaded once per run)
_ticker_cik_cache: dict[str, str] | None = None


async def _load_ticker_cik_map(client: httpx.AsyncClient) -> dict[str, str]:
    """Fetch ticker→CIK mapping from SEC. Cached after first call."""
    global _ticker_cik_cache
    if _ticker_cik_cache is not None:
        return _ticker_cik_cache

    url = "https://www.sec.gov/files/company_tickers.json"
    resp = await client.get(url)
    resp.raise_for_status()
    data = resp.json()

    _ticker_cik_cache = {
        entry["ticker"].upper(): str(entry["cik_str"]).zfill(10)
        for entry in data.values()
    }
    logger.info("SEC: loaded %d ticker→CIK mappings", len(_ticker_cik_cache))
    return _ticker_cik_cache


class SECSource(NewsSource):
    """Fetches first-hand SEC EDGAR filings for portfolio companies."""

    name = "sec_edgar"

    async def fetch(self) -> list[Article]:
        articles = []
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

        async with httpx.AsyncClient(timeout=20, headers=SEC_HEADERS) as client:
            # Load ticker→CIK mapping
            try:
                cik_map = await _load_ticker_cik_map(client)
            except Exception as e:
                logger.error("SEC: failed to load CIK mapping: %s", e)
                return []

            # Fetch filings for each portfolio ticker
            for ticker in PORTFOLIO:
                cik = cik_map.get(ticker.upper())
                if not cik:
                    logger.debug("SEC: no CIK found for %s", ticker)
                    continue

                try:
                    filings = await self._fetch_company_filings(client, ticker, cik, cutoff)
                    articles.extend(filings)
                except Exception as e:
                    logger.warning("SEC: %s (CIK %s) failed: %s", ticker, cik, e)

                await asyncio.sleep(SEC_REQUEST_DELAY)

        logger.info("SEC EDGAR: %d filings from %d tickers", len(articles), len(PORTFOLIO))
        return articles

    async def _fetch_company_filings(
        self, client: httpx.AsyncClient, ticker: str, cik: str, cutoff: datetime
    ) -> list[Article]:
        """Fetch recent filings for one company from data.sec.gov."""
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()

        company_name = data.get("name", ticker)
        recent = data.get("filings", {}).get("recent", {})

        # Columnar format — each field is a parallel array
        acc_numbers = recent.get("accessionNumber", [])
        filing_dates = recent.get("filingDate", [])
        forms = recent.get("form", [])
        primary_docs = recent.get("primaryDocument", [])
        descriptions = recent.get("primaryDocDescription", [])
        acceptance_dts = recent.get("acceptanceDateTime", [])
        items_list = recent.get("items", [])

        articles = []
        cik_bare = cik.lstrip("0") or "0"

        for i in range(len(acc_numbers)):
            form_type = forms[i] if i < len(forms) else ""
            if form_type not in FORM_TYPES:
                continue

            filing_date_str = filing_dates[i] if i < len(filing_dates) else ""
            try:
                filing_date = datetime.strptime(filing_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except (ValueError, IndexError):
                continue

            if filing_date < cutoff:
                break  # Filings are sorted newest-first, so we can stop

            acc = acc_numbers[i]
            acc_nodash = acc.replace("-", "")
            primary_doc = primary_docs[i] if i < len(primary_docs) else ""
            doc_desc = descriptions[i] if i < len(descriptions) else form_type
            acceptance = acceptance_dts[i] if i < len(acceptance_dts) else filing_date_str
            items = items_list[i] if i < len(items_list) else ""

            filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik_bare}/{acc_nodash}/{primary_doc}"

            # Build descriptive title
            item_detail = f" — {items}" if items else ""
            title = f"[SEC {form_type}] {company_name} ({ticker}){item_detail}"

            articles.append(Article(
                url=filing_url,
                title=title,
                source=f"sec:{form_type}",
                summary=f"{company_name} filed {form_type} with SEC. {doc_desc}. {items}".strip(),
                published_at=acceptance,
            ))

        return articles
