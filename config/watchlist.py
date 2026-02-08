# Portfolio tickers and their sectors
PORTFOLIO = {
    # AI / Tech
    "NVDA": "AI semiconductors",
    "MSFT": "AI cloud / enterprise",
    "GOOGL": "AI cloud / search",
    "AMD": "AI semiconductors",
    "TSM": "semiconductor manufacturing",
    # Minerals / Mining
    "RIO": "mining / minerals",
    "BHP": "mining / minerals",
    "VALE": "mining / iron ore",
    "FCX": "copper mining",
    "ALB": "lithium",
    # Commodities / Energy
    "XOM": "oil & gas",
    "CVX": "oil & gas",
    "COP": "oil & gas",
    "GLD": "gold ETF",
    "SLV": "silver ETF",
    "USO": "oil ETF",
    # Broad market
    "SPY": "S&P 500",
    "QQQ": "Nasdaq 100",
}

# Sector-level search terms (used by NewsAPI and RSS keyword filtering)
SECTOR_KEYWORDS = [
    # AI
    "artificial intelligence", "AI chips", "GPU shortage", "LLM",
    "machine learning", "NVIDIA earnings", "data center",
    # Minerals
    "lithium supply", "rare earth", "cobalt", "copper demand",
    "mining production", "mineral export ban",
    # Commodities
    "crude oil", "OPEC", "natural gas", "gold price",
    "silver price", "commodity supercycle",
    # Central bank / Macro
    "Federal Reserve", "interest rate decision", "Fed minutes",
    "ECB rate", "Bank of Japan", "inflation data", "CPI report",
    "treasury yield", "quantitative tightening",
    # Geopolitical
    "trade war", "sanctions", "tariff", "supply chain disruption",
]

# RSS feeds — free, no API key needed
RSS_FEEDS = [
    # Major financial news
    "https://feeds.bbci.co.uk/news/business/rss.xml",
    "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
    # Market-specific
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10001147",  # CNBC Economy
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069",  # CNBC Commodities
    # Commodities / Energy
    "https://oilprice.com/rss/main",
    # Central banking
    "https://www.federalreserve.gov/feeds/press_all.xml",
]

# Reddit subreddits (fetched via .json, no auth needed)
SUBREDDITS = [
    "wallstreetbets",
    "stocks",
    "investing",
    "commodities",
    "economy",
]
