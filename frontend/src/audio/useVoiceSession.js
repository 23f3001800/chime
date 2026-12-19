import { useCallback, useEffect, useRef, useState } from "react";

import { startMic } from "./mic.js";
import { CAPTURE_SAMPLE_RATE, ECHO_SAMPLE_RATE } from "./pcm.js";
import { createPlayer } from "./player.js";

// Drop mic frames instead of queueing if the socket backs up (~10 s of audio).
// Late audio is useless in a live conversation.
const MAX_BUFFERED_BYTES = 32_000 * 10;

function voiceSocketUrl() {
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  return `${scheme}://${window.location.host}/ws/voice`;
}

function openSocket(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    ws.binaryType = "arraybuffer"; // otherwise binary frames arrive as Blobs
    ws.onopen = () => resolve(ws);
    ws.onerror = () => reject(new Error("Could not connect to the voice server."));
  });
}

function describeError(error) {
  switch (error?.name) {
    case "NotAllowedError":
      return "Microphone permission was denied.";
    case "NotFoundError":
      return "No microphone was found.";
    case "NotSupportedError":
      return "This browser can't capture audio at 16 kHz. Use Chrome or Edge.";
    default:
      return error?.message || "Something went wrong.";
  }
}

/** Release everything a session holds. Safe to call more than once. */
function teardown(session) {
  if (!session || session.closed) return;
  session.closed = true;
  session.stopMic?.();
  session.player.clear();
  if (session.ws) {
    session.ws.onclose = null;
    session.ws.onmessage = null;
    session.ws.close();
  }
  session.audioContext.close();
}

const EMPTY_STATS = { framesSent: 0, framesReceived: 0, framesDropped: 0, level: 0 };

/**
 * Step 4 voice session: mic -> /ws/voice -> speakers.
 *
 * status: "idle" | "connecting" | "live" | "error"
 */
export function useVoiceSession() {
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState(null);
  const [stats, setStats] = useState(EMPTY_STATS);
  // Audio objects are not UI state: keep them in a ref so they survive
  // re-renders without being recreated or causing extra renders.
  const sessionRef = useRef(null);

  const fail = useCallback((session, err) => {
    teardown(session);
    if (sessionRef.current === session) sessionRef.current = null;
    setError(describeError(err));
    setStatus("error");
  }, []);

  const start = useCallback(async () => {
    if (sessionRef.current) return;

    // Create the AudioContext synchronously inside the click handler:
    // browsers only allow audio to start from a user gesture.
    const audioContext = new AudioContext({ sampleRate: CAPTURE_SAMPLE_RATE });
    const session = {
      audioContext,
      player: createPlayer(audioContext),
      ws: null,
      stopMic: null,
      closed: false,
    };
    sessionRef.current = session;
    setError(null);
    setStats(EMPTY_STATS);
    setStatus("connecting");

    try {
      await audioContext.resume();

      const ws = await openSocket(voiceSocketUrl());
      session.ws = ws;
      if (session.closed) return teardown(session); // Stop pressed meanwhile

      ws.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          session.player.play(event.data, ECHO_SAMPLE_RATE);
          setStats((s) => ({ ...s, framesReceived: s.framesReceived + 1 }));
        } else {
          console.warn("Voice server:", event.data);
        }
      };
      ws.onclose = () => fail(session, new Error("The voice server closed the connection."));

      const stopMic = await startMic(audioContext, ({ pcm, rms }) => {
        const open = ws.readyState === WebSocket.OPEN;
        if (open && ws.bufferedAmount < MAX_BUFFERED_BYTES) {
          ws.send(pcm);
          setStats((s) => ({ ...s, framesSent: s.framesSent + 1, level: rms }));
        } else {
          setStats((s) => ({ ...s, framesDropped: s.framesDropped + 1, level: rms }));
        }
      });
      session.stopMic = stopMic;
      if (session.closed) return stopMic(); // Stop pressed during the mic prompt

      setStatus("live");
    } catch (err) {
      if (!session.closed) fail(session, err);
    }
  }, [fail]);

  const stop = useCallback(() => {
    teardown(sessionRef.current);
    sessionRef.current = null;
    setStats((s) => ({ ...s, level: 0 }));
    setStatus("idle");
  }, []);

  // Release the mic if the component unmounts mid-session.
  useEffect(() => () => teardown(sessionRef.current), []);

  return { status, error, stats, start, stop };
}
