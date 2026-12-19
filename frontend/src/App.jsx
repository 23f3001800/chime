import { useEffect, useState } from "react";

import { AGENT_STATE_LABELS, SPECIALIST_LABELS } from "./call/transcript.js";
import { useSupportCall } from "./call/useSupportCall.js";

const STATUS_LABELS = {
  idle: "Not in a call",
  connecting: "Connecting…",
  live: "In call",
  error: "Error",
};

function useBackendHealth() {
  const [health, setHealth] = useState("checking");

  useEffect(() => {
    let cancelled = false;
    fetch("/health")
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((body) => !cancelled && setHealth(body.status === "ok" ? "ok" : "down"))
      .catch(() => !cancelled && setHealth("down"));
    return () => {
      cancelled = true;
    };
  }, []);

  return health;
}

export default function App() {
  const health = useBackendHealth();
  const { status, error, agentState, route, segments, start, stop } = useSupportCall();
  const inCall = status === "live" || status === "connecting";

  return (
    <main className="page">
      <header className="header">
        <h1>Chime</h1>
        <p className="tagline">Voice support for Chime Electronics.</p>
      </header>

      <section className="card">
        <div className="status-row">
          <span className={`pill pill-${status}`}>{STATUS_LABELS[status]}</span>
          <span className={`backend backend-${health}`}>
            Backend: {health === "checking" ? "checking…" : health}
          </span>
        </div>

        <div className="actions">
          <button className="btn btn-primary" onClick={start} disabled={inCall}>
            Call support
          </button>
          <button className="btn" onClick={stop} disabled={!inCall}>
            Hang up
          </button>
        </div>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <dl className="stats">
          <div>
            <dt>Agent</dt>
            <dd>{status === "live" ? AGENT_STATE_LABELS[agentState] || "Joining…" : "—"}</dd>
          </div>
          <div>
            <dt>Specialist</dt>
            <dd>{route ? SPECIALIST_LABELS[route] || route : "—"}</dd>
          </div>
        </dl>

        <p className="hint">
          Try: “Where is my order? It’s A1001, maya@example.com”, or “My smart
          speaker won’t connect to Wi-Fi”. Use headphones.
        </p>
      </section>

      <section className="card">
        <h2>Live captions</h2>
        {segments.length === 0 ? (
          <p className="hint">Captions appear here once the call starts.</p>
        ) : (
          <ol className="transcript">
            {segments.map((line) => (
              <li key={line.id} className={`line line-${line.role}`}>
                <span className="speaker">{line.role === "agent" ? "Chime" : "You"}</span>
                {line.text}
              </li>
            ))}
          </ol>
        )}
      </section>
    </main>
  );
}
