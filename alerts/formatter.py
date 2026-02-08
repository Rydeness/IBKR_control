from analysis.claude_analyzer import AnalysisResult


_SENTIMENT_EMOJI = {
    "bullish": "\U0001f7e2",   # green circle
    "bearish": "\U0001f534",   # red circle
    "neutral": "\u26aa",       # white circle
}


def format_alert(result: AnalysisResult) -> str:
    """Format an AnalysisResult into a Telegram message (HTML parse mode)."""
    sentiment_icon = _SENTIMENT_EMOJI.get(result.sentiment, "\u26aa")
    tickers = ", ".join(result.affected_tickers) if result.affected_tickers else "General"

    impact_bar = "\u2b50" * min(result.impact_score, 10)

    return (
        f"{sentiment_icon} <b>Impact {result.impact_score}/10</b> {impact_bar}\n"
        f"<b>{_escape_html(result.title)}</b>\n\n"
        f"{_escape_html(result.summary)}\n\n"
        f"<b>Sentiment:</b> {result.sentiment.capitalize()}\n"
        f"<b>Tickers:</b> {tickers}\n"
        f"<b>Why it matters:</b> {_escape_html(result.reasoning)}\n\n"
        f"<a href=\"{result.url}\">Read full article</a>\n"
        f"<i>Source: {_escape_html(result.source)}</i>"
    )


def format_scan_summary(
    fetched: int, new: int, analyzed: int, alerts: int
) -> str:
    """Format a scan cycle summary message."""
    return (
        f"\U0001f4ca <b>Scan Complete</b>\n"
        f"Fetched: {fetched} | New: {new} | Analyzed: {analyzed} | Alerts: {alerts}"
    )


def _escape_html(text: str) -> str:
    """Escape HTML special characters for Telegram."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
