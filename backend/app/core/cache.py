"""TTL caches shared across the app."""
from cachetools import TTLCache

# Short cache for live prices, longer cache for daily history.
PRICE_CACHE = TTLCache(maxsize=512, ttl=60)
HISTORY_CACHE = TTLCache(maxsize=256, ttl=60 * 30)
PROFILE_CACHE = TTLCache(maxsize=512, ttl=60 * 60 * 6)
ML_CACHE = TTLCache(maxsize=128, ttl=60 * 30)
SENATOR_CACHE = TTLCache(maxsize=64, ttl=60 * 60 * 2)
INSIDER_CACHE = TTLCache(maxsize=64, ttl=60 * 60 * 2)
