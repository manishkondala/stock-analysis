import { useEffect, useState, useCallback, useRef } from "react";
import { api } from "../api.js";

/**
 * Backend-backed portfolio hook. Persists to SQLite via FastAPI.
 *
 * On first mount, if the backend is empty AND localStorage has any old
 * holdings (from the pre-DB version of the app), we migrate them into the
 * backend once and clear localStorage. This prevents data loss for users
 * who already had things saved.
 */
export function usePortfolio() {
  const [holdings, setHoldings] = useState([]);
  const [loading, setLoading] = useState(true);
  const migratedRef = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const data = await api.portfolio.list();
      const normalized = (data.holdings || []).map((h) => ({
        symbol: h.symbol,
        shares: h.shares,
        costBasis: h.cost_basis ?? null,
        addedAt: h.added_at,
      }));
      setHoldings(normalized);
      return normalized;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      const fromServer = await refresh();
      if (!alive || migratedRef.current) return;

      // One-time migration: if backend empty + localStorage has data, push it up.
      if (fromServer.length === 0) {
        try {
          const raw = localStorage.getItem("stocklab.portfolio");
          if (raw) {
            const local = JSON.parse(raw);
            if (Array.isArray(local) && local.length > 0) {
              const payload = local
                .filter((h) => h?.symbol && Number.isFinite(h.shares))
                .map((h) => ({
                  symbol: h.symbol,
                  shares: h.shares,
                  costBasis: h.costBasis ?? null,
                }));
              if (payload.length) {
                await api.portfolio.bulkImport(payload, false);
                localStorage.removeItem("stocklab.portfolio");
                await refresh();
              }
            }
          }
        } catch (e) {
          console.warn("portfolio localStorage migration failed", e);
        }
      }
      migratedRef.current = true;
    })();
    return () => {
      alive = false;
    };
  }, [refresh]);

  const upsert = useCallback(
    async (entry) => {
      await api.portfolio.add({
        symbol: entry.symbol,
        shares: entry.shares,
        costBasis: entry.costBasis ?? null,
      });
      await refresh();
    },
    [refresh]
  );

  const update = useCallback(
    async (sym, patch) => {
      await api.portfolio.update(sym, {
        shares: patch.shares,
        costBasis: patch.costBasis,
      });
      await refresh();
    },
    [refresh]
  );

  const remove = useCallback(
    async (sym) => {
      await api.portfolio.remove(sym);
      await refresh();
    },
    [refresh]
  );

  const clear = useCallback(async () => {
    await api.portfolio.clear();
    await refresh();
  }, [refresh]);

  return { holdings, upsert, update, remove, clear, loading, refresh };
}

/**
 * Backend-backed watchlist hook. Same migration pattern as portfolio.
 */
export function useWatchlist() {
  const [list, setList] = useState([]);
  const migratedRef = useRef(false);

  const refresh = useCallback(async () => {
    const data = await api.watchlist.list();
    setList(data.symbols || []);
    return data.symbols || [];
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      const fromServer = await refresh();
      if (!alive || migratedRef.current) return;
      if (fromServer.length === 0) {
        try {
          const raw = localStorage.getItem("stocklab.watchlist");
          if (raw) {
            const local = JSON.parse(raw);
            if (Array.isArray(local) && local.length > 0) {
              await api.watchlist.bulkImport(local, false);
              localStorage.removeItem("stocklab.watchlist");
              await refresh();
            }
          }
        } catch (e) {
          console.warn("watchlist localStorage migration failed", e);
        }
      }
      migratedRef.current = true;
    })();
    return () => {
      alive = false;
    };
  }, [refresh]);

  const add = useCallback(
    async (sym) => {
      await api.watchlist.add(sym);
      await refresh();
    },
    [refresh]
  );

  const remove = useCallback(
    async (sym) => {
      await api.watchlist.remove(sym);
      await refresh();
    },
    [refresh]
  );

  const has = useCallback(
    (sym) => list.includes((sym || "").toUpperCase()),
    [list]
  );

  return { list, add, remove, has, refresh };
}
