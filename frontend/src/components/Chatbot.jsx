import React, { useEffect, useRef, useState, useCallback } from "react";
import { api } from "../api.js";

const STORAGE_KEY = "stocklab.chat.session";

const SUGGESTIONS = [
  "Review my portfolio and tell me what to do",
  "What should I buy today?",
  "Should I sell any of my stocks?",
  "Is NVDA overvalued right now?",
  "Which of my stocks have insiders selling?",
];

export default function Chatbot({ contextHint }) {
  const [open, setOpen] = useState(false);
  const [available, setAvailable] = useState(null);
  const [sessionId, setSessionId] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) || null;
    } catch {
      return null;
    }
  });
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);

  // Probe availability once on mount.
  useEffect(() => {
    api.chat
      .health()
      .then((d) => setAvailable(!!d.available))
      .catch(() => setAvailable(false));
  }, []);

  // Load existing session if we have one.
  useEffect(() => {
    if (!sessionId || !open) return;
    api.chat
      .session(sessionId)
      .then((d) => {
        const flat = (d.messages || [])
          .map((m) => {
            const text = Array.isArray(m.content)
              ? m.content
                  .filter((b) => b.type === "text")
                  .map((b) => b.text)
                  .join("\n\n")
              : String(m.content || "");
            return { role: m.role, text };
          })
          .filter((m) => m.text.trim().length > 0);
        setMessages(flat);
      })
      .catch(() => {
        // Session was reset / db wiped — clear stale id.
        try {
          localStorage.removeItem(STORAGE_KEY);
        } catch {}
        setSessionId(null);
        setMessages([]);
      });
  }, [sessionId, open]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, busy]);

  const send = useCallback(
    async (text) => {
      const trimmed = (text ?? input).trim();
      if (!trimmed || busy) return;
      setInput("");
      setMessages((m) => [...m, { role: "user", text: trimmed }]);
      setBusy(true);
      try {
        const res = await api.chat.send({
          message: trimmed,
          sessionId,
          contextHint,
        });
        if (res.sessionId && res.sessionId !== sessionId) {
          setSessionId(res.sessionId);
          try {
            localStorage.setItem(STORAGE_KEY, res.sessionId);
          } catch {}
        }
        setMessages((m) => [
          ...m,
          {
            role: "assistant",
            text: res.reply || "(no response)",
            toolCalls: res.toolCalls || [],
            usage: res.usage,
          },
        ]);
      } catch (e) {
        const detail =
          e?.response?.data?.detail ||
          e?.response?.data?.error ||
          e?.message ||
          "Chat failed";
        setMessages((m) => [
          ...m,
          { role: "assistant", text: `⚠️ ${detail}`, error: true },
        ]);
      } finally {
        setBusy(false);
      }
    },
    [input, busy, sessionId, contextHint]
  );

  const newChat = () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {}
    setSessionId(null);
    setMessages([]);
  };

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-5 right-5 z-30 flex items-center gap-2 px-4 py-2.5 bg-accent-cyan text-ink-950 rounded-full shadow-lg shadow-accent-cyan/30 hover:scale-105 transition font-semibold text-sm"
        title="Ask the AI advisor"
      >
        <span className="text-base">💬</span>
        Ask AI
      </button>
    );
  }

  return (
    <div className="fixed bottom-5 right-5 z-30 w-[400px] max-w-[calc(100vw-2.5rem)] h-[640px] max-h-[calc(100vh-2.5rem)] flex flex-col bg-ink-900 border border-ink-700 rounded-xl shadow-2xl shadow-black/50">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-ink-700 bg-ink-800 rounded-t-xl">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-accent-green animate-pulse" />
          <div>
            <div className="text-sm font-semibold text-white">AI Advisor</div>
            <div className="text-[10px] text-gray-500 -mt-0.5">
              powered by Claude · access to your portfolio + ML
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={newChat}
            className="text-[11px] text-gray-400 hover:text-white px-2 py-1 rounded border border-ink-700 hover:border-ink-600"
            title="New chat"
          >
            new
          </button>
          <button
            onClick={() => setOpen(false)}
            className="text-gray-400 hover:text-white text-lg leading-none w-7 h-7 flex items-center justify-center"
          >
            ×
          </button>
        </div>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-3 space-y-3">
        {available === false && (
          <div className="bg-accent-amber/10 border border-accent-amber/40 text-accent-amber text-xs rounded-md p-3">
            Chatbot unavailable — backend can&apos;t see{" "}
            <code className="bg-ink-900 px-1 rounded">ANTHROPIC_API_KEY</code>.
            Drop your key in{" "}
            <code className="bg-ink-900 px-1 rounded">backend/.env</code> (copy
            from <code className="bg-ink-900 px-1 rounded">.env.example</code>),
            then restart with <code className="bg-ink-900 px-1 rounded">./start.sh</code>.
          </div>
        )}

        {available && messages.length === 0 && (
          <div className="space-y-3">
            <div className="text-xs text-gray-400 leading-relaxed">
              Hi Manish — I&apos;ve got live access to your portfolio, the ML model,
              and recent insider/senator trades. Ask me anything.
            </div>
            <div className="space-y-1.5">
              <div className="text-[10px] uppercase tracking-wider text-gray-600">
                try
              </div>
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="block w-full text-left text-xs text-gray-300 hover:text-white bg-ink-800 hover:bg-ink-700 border border-ink-700 hover:border-accent-cyan/40 rounded-md px-3 py-2 transition"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => (
          <Message key={i} message={m} />
        ))}

        {busy && (
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <Spinner />
            <span>Analyzing… (calling tools, running models)</span>
          </div>
        )}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
        className="border-t border-ink-700 p-3 flex items-center gap-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={available === false ? "(disabled)" : "Ask about a ticker, your portfolio…"}
          disabled={available === false || busy}
          className="flex-1 bg-ink-800 border border-ink-700 rounded-md px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-accent-cyan disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={available === false || busy || !input.trim()}
          className="px-3 py-2 bg-accent-cyan text-ink-950 rounded-md text-sm font-semibold hover:bg-accent-cyan/90 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          Send
        </button>
      </form>
    </div>
  );
}

function Message({ message }) {
  const [showTools, setShowTools] = useState(false);
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[88%] rounded-lg px-3 py-2 text-sm leading-relaxed whitespace-pre-wrap ${
          isUser
            ? "bg-accent-cyan/15 border border-accent-cyan/30 text-white"
            : message.error
            ? "bg-accent-red/10 border border-accent-red/40 text-accent-red"
            : "bg-ink-800 border border-ink-700 text-gray-100"
        }`}
      >
        <SimpleMarkdown text={message.text} />
        {message.toolCalls?.length > 0 && (
          <div className="mt-2 pt-2 border-t border-ink-700">
            <button
              onClick={() => setShowTools((v) => !v)}
              className="text-[10px] text-gray-500 hover:text-gray-300 uppercase tracking-wider"
            >
              {showTools ? "▾" : "▸"} {message.toolCalls.length} tool call
              {message.toolCalls.length > 1 ? "s" : ""}
            </button>
            {showTools && (
              <div className="mt-1 space-y-1">
                {message.toolCalls.map((tc, i) => (
                  <div
                    key={i}
                    className="text-[10px] font-mono text-gray-400 bg-ink-900 rounded px-2 py-1 border border-ink-700"
                  >
                    <span className="text-accent-cyan">{tc.tool}</span>
                    {tc.input && Object.keys(tc.input).length > 0 && (
                      <span className="text-gray-500">
                        {" "}
                        ({Object.entries(tc.input).map(([k, v]) => `${k}=${v}`).join(", ")})
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * Tiny markdown subset: **bold**, *italic*, `code`, bullet lines (- or •).
 * Avoids pulling in a full markdown library; the chatbot only emits these.
 */
function SimpleMarkdown({ text }) {
  const lines = (text || "").split("\n");
  return (
    <>
      {lines.map((line, idx) => {
        const isBullet = /^\s*[-•]\s+/.test(line);
        const stripped = isBullet ? line.replace(/^\s*[-•]\s+/, "") : line;
        const parts = inline(stripped);
        return (
          <div key={idx} className={isBullet ? "pl-3 relative" : ""}>
            {isBullet && <span className="absolute left-0 text-accent-cyan">•</span>}
            {parts}
          </div>
        );
      })}
    </>
  );
}

function inline(text) {
  // Handle **bold**, *italic*, `code` — order matters.
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0;
  let m;
  let key = 0;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith("**")) {
      out.push(
        <strong key={key++} className="text-white">
          {tok.slice(2, -2)}
        </strong>
      );
    } else if (tok.startsWith("`")) {
      out.push(
        <code
          key={key++}
          className="bg-ink-900 px-1 rounded text-[12px] text-accent-cyan"
        >
          {tok.slice(1, -1)}
        </code>
      );
    } else {
      out.push(
        <em key={key++} className="text-gray-300">
          {tok.slice(1, -1)}
        </em>
      );
    }
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

function Spinner() {
  return (
    <div className="w-3 h-3 border-2 border-accent-cyan border-t-transparent rounded-full animate-spin" />
  );
}
