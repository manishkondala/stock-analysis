"""App configuration."""
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Default universe — large caps + tech leaders, covers most user interest.
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "AVGO",
    "BRK-B", "JPM", "V", "WMT", "UNH", "XOM", "JNJ", "PG", "MA",
    "HD", "LLY", "ORCL", "COST", "ABBV", "CVX", "NFLX", "CRM",
    "AMD", "PEP", "KO", "BAC", "ADBE", "TMO", "PFE", "DIS", "INTC",
    "CSCO", "MCD", "ABT", "WFC", "QCOM", "IBM", "GE", "BA", "F",
    "GM", "UBER", "PYPL", "SHOP", "SQ", "PLTR", "SOFI", "RIVN",
    "COIN", "SNOW", "CRWD", "PANW",
]

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)
