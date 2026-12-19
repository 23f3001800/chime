import { useEffect, useState } from "react";

import { useVoiceSession } from "./audio/useVoiceSession.js";

const MAX_PARTICIPANTS = 4;

// Session states, driven by the mic + WebSocket lifecycle in useVoiceSession.
const STATUS_LABELS = {
  idle: "Not started",
  connecting: "Connecting…",
  live: "Live",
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
  const { status, error, stats, transcript, start, stop } = useVoiceSession();

  const isLive = status === "live" || status === "connecting";

  return (
    <main className="page">
      <header className="header">
        <h1>Chime</h1>
        <p className="tagline">A voice agent for small-group conversations.</p>
      </header>

      <section className="card">
        <div className="status-row">
          <span className={`pill pill-${status}`}>{STATUS_LABELS[status]}</span>
          <span className={`backend backend-${health}`}>
            Backend: {health === "checking" ? "checking…" : health}
          </span>
        </div>

        <div className="actions">
          <button className="btn btn-primary" onClick={start} disabled={isLive}>
            Start conversation
          </button>
          <button className="btn" onClick={stop} disabled={!isLive}>
            Stop
          </button>
        </div>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <div className="meter" aria-label="Microphone level">
          <div
            className="meter-fill"
            style={{ width: `${Math.min(100, Math.round(stats.level * 400))}%` }}
          />
        </div>

        <dl className="stats">
          <div>
            <dt>Sent</dt>
            <dd>{stats.framesSent}</dd>
          </div>
          <div>
            <dt>Agent audio</dt>
            <dd>{stats.framesReceived}</dd>
          </div>
          <div>
            <dt>Dropped</dt>
            <dd>{stats.framesDropped}</dd>
          </div>
        </dl>

        <p className="hint">
          Say hello and Chime will answer. You can talk over it to interrupt. Use
          headphones, so it doesn’t hear itself.
        </p>
      </section>

      <section className="card">
        <h2>Live captions</h2>
        {transcript.length === 0 ? (
          <p className="hint">Captions appear here once the conversation starts.</p>
        ) : (
          <ol className="transcript">
            {transcript.map((line, i) => (
              <li key={i} className={`line line-${line.role}`}>
                <span className="speaker">{line.role === "agent" ? "Chime" : "You"}</span>
                {line.text}
              </li>
            ))}
          </ol>
        )}
      </section>

      <section className="card">
        <h2>Participants</h2>
        <ul className="participants">
          {Array.from({ length: MAX_PARTICIPANTS }, (_, i) => (
            <li key={i} className="seat seat-empty">
              Seat {i + 1} — open
            </li>
          ))}
        </ul>
        <p className="hint">Up to {MAX_PARTICIPANTS} people, English only.</p>
      </section>
    </main>
  );
}
