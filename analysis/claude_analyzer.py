"""News analysis via Groq API (free tier — Llama 3.3 70B)."""

import asyncio
import json
import logging
import re
from dataclasses import dataclass

import httpx

from sources.base import Article
from config.settings import GROQ_API_KEY, GROQ_MODEL, LLM_BATCH_SIZE
from config.watchlist import PORTFOLIO

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


@dataclass
class AnalysisResult:
    url: str
    title: str
    source: str
    summary: str
    sentiment: str       # bullish, bearish, neutral
    impact_score: int    # 1-10
    affected_tickers: list[str]
    reasoning: str


SYSTEM_PROMPT = f"""You are a market news analyst monitoring a portfolio. Analyze each article for its potential market impact.

Portfolio tickers and sectors:
{json.dumps(PORTFOLIO, indent=2)}

For each article, return a JSON object with:
- "summary": 1-2 sentence summary of the news
- "sentiment": "bullish", "bearish", or "neutral"
- "impact_score": integer 1-10 (10 = extremely high impact, e.g., surprise rate hike; 1 = routine/low relevance)
- "affected_tickers": list of portfolio tickers affected (from the portfolio above only)
- "reasoning": brief explanation of why this matters to the portfolio

Be strict with impact_score. Most routine news is 3-5. Reserve 7+ for genuinely market-moving events:
- 7: Notable earnings surprise, meaningful policy signal, significant commodity move
- 8: Major central bank action, large geopolitical event, sector-wide disruption
- 9-10: Black swan, emergency rate decision, war/major crisis

Return ONLY a JSON array with one object per article, in the same order as input. No other text."""


def _build_user_prompt(articles: list[Article]) -> str:
    parts = []
    for i, a in enumerate(articles, 1):
        parts.append(f"Article {i}:\nTitle: {a.title}\nSource: {a.source}\nSummary: {a.summary}\nURL: {a.url}")
    return "\n\n".join(parts)


def _extract_json(text: str) -> str:
    """Extract JSON from response, handling markdown code blocks and preamble."""
    text = text.strip()
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("["):
                return part
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1:
        return text[start:end + 1]
    return text


async def analyze_batch(articles: list[Article]) -> list[AnalysisResult]:
    """Send a batch of articles to Groq for analysis."""
    if not articles:
        return []

    if not GROQ_API_KEY:
        logger.error("Groq: no API key set (GROQ_API_KEY)")
        return []

    user_prompt = _build_user_prompt(articles)

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }

    text = ""
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                GROQ_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        text = data["choices"][0]["message"]["content"]
        text = _extract_json(text)
        analyses = json.loads(text)

        # Groq with json_object mode may wrap in a top-level key
        if isinstance(analyses, dict):
            for key in ("articles", "results", "analysis", "data"):
                if key in analyses and isinstance(analyses[key], list):
                    analyses = analyses[key]
                    break

        results = []
        for i, analysis in enumerate(analyses):
            if i >= len(articles):
                break
            article = articles[i]
            results.append(AnalysisResult(
                url=article.url,
                title=article.title,
                source=article.source,
                summary=analysis.get("summary", ""),
                sentiment=analysis.get("sentiment", "neutral"),
                impact_score=int(analysis.get("impact_score", 1)),
                affected_tickers=analysis.get("affected_tickers", []),
                reasoning=analysis.get("reasoning", ""),
            ))
        return results

    except json.JSONDecodeError as e:
        logger.error("Groq returned invalid JSON: %s — raw: %s", e, text[:300])
        return []
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 429:
            # Return sentinel to signal rate limit hit
            return "RATE_LIMITED"
        logger.error("Groq API error %s: %s", e.response.status_code, e.response.text[:300])
        return []
    except Exception as e:
        logger.error("Groq analysis failed: %s", e)
        return []


async def analyze_articles(articles: list[Article]) -> list[AnalysisResult]:
    """Analyze articles in batches via Groq with rate limit handling."""
    all_results = []
    i = 0
    while i < len(articles):
        batch = articles[i:i + LLM_BATCH_SIZE]
        batch_num = i + 1
        batch_end = min(i + LLM_BATCH_SIZE, len(articles))
        logger.info("Groq: analyzing batch %d-%d of %d", batch_num, batch_end, len(articles))

        results = await analyze_batch(batch)

        if results == "RATE_LIMITED":
            wait = 12  # Groq free tier: 12K TPM, wait for window to reset
            logger.info("Groq: rate limited, waiting %ds...", wait)
            await asyncio.sleep(wait)
            continue  # Retry same batch

        all_results.extend(results)
        i += LLM_BATCH_SIZE

    return all_results
