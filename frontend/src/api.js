import axios from "axios";

const client = axios.create({
  baseURL: "/api",
  timeout: 60000,
});

export const api = {
  universe: () => client.get("/stocks/universe").then((r) => r.data),
  quote: (sym) => client.get(`/stocks/${sym}/quote`).then((r) => r.data),
  history: (sym, period = "1y") =>
    client.get(`/stocks/${sym}/history?period=${period}`).then((r) => r.data),
  batchQuotes: (symbols) =>
    client
      .get(`/stocks/quotes/batch?symbols=${encodeURIComponent(symbols)}`)
      .then((r) => r.data),
  predict: (sym, horizon = 5, forecastDays = 30) =>
    client
      .get(`/predict/${sym}?horizon=${horizon}&forecastDays=${forecastDays}`)
      .then((r) => r.data),
  topRecommendations: (limit = 12) =>
    client.get(`/recommend/top?limit=${limit}`).then((r) => r.data),
  recommend: (sym, horizon = 5, forecastDays = 30) =>
    client
      .get(`/recommend/${sym}?horizon=${horizon}&forecastDays=${forecastDays}`)
      .then((r) => r.data),
  insiders: (sym) =>
    client.get(`/insiders/${sym}`).then((r) => r.data),
  recentInsiderBuys: (limit = 30) =>
    client.get(`/insiders/buys?limit=${limit}`).then((r) => r.data),
  senators: (sym) =>
    client.get(`/senators/${sym}`).then((r) => r.data),
  recentSenatorTrades: (limit = 30) =>
    client.get(`/senators/recent?limit=${limit}`).then((r) => r.data),

  // Portfolio (server-persisted via SQLite)
  portfolio: {
    list: () => client.get("/portfolio").then((r) => r.data),
    add: ({ symbol, shares, costBasis }) =>
      client
        .post("/portfolio", { symbol, shares, costBasis })
        .then((r) => r.data),
    update: (symbol, patch) =>
      client.patch(`/portfolio/${symbol}`, patch).then((r) => r.data),
    remove: (symbol) =>
      client.delete(`/portfolio/${symbol}`).then((r) => r.data),
    clear: () => client.delete("/portfolio").then((r) => r.data),
    bulkImport: (holdings, replace = false) =>
      client
        .post("/portfolio/bulk-import", { holdings, replace })
        .then((r) => r.data),
  },

  // Watchlist (server-persisted)
  watchlist: {
    list: () => client.get("/watchlist").then((r) => r.data),
    add: (symbol) =>
      client.post(`/watchlist/${symbol}`).then((r) => r.data),
    remove: (symbol) =>
      client.delete(`/watchlist/${symbol}`).then((r) => r.data),
    bulkImport: (symbols, replace = false) =>
      client
        .post("/watchlist/bulk-import", { symbols, replace })
        .then((r) => r.data),
  },

  // Chatbot
  chat: {
    send: ({ message, sessionId, contextHint }) =>
      client
        .post("/chat", { message, sessionId, contextHint })
        .then((r) => r.data),
    health: () => client.get("/chat/health").then((r) => r.data),
    session: (id) => client.get(`/chat/sessions/${id}`).then((r) => r.data),
    listSessions: () => client.get("/chat/sessions").then((r) => r.data),
  },
};
