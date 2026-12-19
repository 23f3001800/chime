import { Room, RoomEvent, Track } from "livekit-client";
import { useCallback, useEffect, useRef, useState } from "react";

import { FINAL, SEGMENT_ID, TRANSCRIPTION_TOPIC, upsertSegment } from "./transcript.js";

const AGENT_STATE = "lk.agent.state";
const ROUTE = "chime.route";

function describeError(error) {
  if (error?.name === "NotAllowedError") return "Microphone permission was denied.";
  if (error?.name === "NotFoundError") return "No microphone was found.";
  return error?.message || "Something went wrong.";
}

/**
 * One support call over LiveKit (WebRTC).
 *
 * The backend creates a room and a token (POST /api/call); the voice worker
 * joins that room automatically. WebRTC handles mic capture, echo
 * cancellation, jitter and playback, which our own worklet code did before.
 *
 * status: "idle" | "connecting" | "live" | "error"
 */
export function useSupportCall() {
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState(null);
  const [agentState, setAgentState] = useState(null);
  const [route, setRoute] = useState(null);
  const [segments, setSegments] = useState([]);
  const roomRef = useRef(null);
  const audioElements = useRef([]);

  const cleanup = useCallback(() => {
    audioElements.current.forEach((el) => el.remove());
    audioElements.current = [];
    const room = roomRef.current;
    roomRef.current = null;
    room?.disconnect();
  }, []);

  const start = useCallback(async () => {
    if (roomRef.current) return;
    setError(null);
    setSegments([]);
    setRoute(null);
    setAgentState(null);
    setStatus("connecting");

    const room = new Room({ adaptiveStream: true, dynacast: true });
    roomRef.current = room;

    room.on(RoomEvent.TrackSubscribed, (track) => {
      if (track.kind !== Track.Kind.Audio) return;
      const element = track.attach(); // an <audio> element that plays the agent
      document.body.appendChild(element);
      audioElements.current.push(element);
    });
    room.on(RoomEvent.TrackUnsubscribed, (track) => {
      track.detach().forEach((el) => el.remove());
    });
    room.on(RoomEvent.ParticipantAttributesChanged, (_changed, participant) => {
      if (participant.isLocal) return;
      if (participant.attributes[AGENT_STATE]) setAgentState(participant.attributes[AGENT_STATE]);
      if (participant.attributes[ROUTE]) setRoute(participant.attributes[ROUTE]);
    });
    room.on(RoomEvent.Disconnected, () => {
      if (roomRef.current === room) {
        cleanup();
        setStatus("idle");
      }
    });

    room.registerTextStreamHandler(TRANSCRIPTION_TOPIC, async (reader, participantInfo) => {
      const attributes = reader.info.attributes ?? {};
      const id = attributes[SEGMENT_ID] ?? reader.info.id;
      const role = participantInfo.identity === room.localParticipant.identity ? "user" : "agent";
      let text = "";
      try {
        for await (const chunk of reader) {
          text += chunk;
          setSegments((s) => upsertSegment(s, { id, role, text, final: false }));
        }
      } catch {
        return; // the call ended mid-caption; keep what we have
      }
      setSegments((s) => upsertSegment(s, { id, role, text, final: attributes[FINAL] === "true" }));
    });

    try {
      const response = await fetch("/api/call", { method: "POST" });
      if (!response.ok) throw new Error("Could not start a call (server error).");
      const { url, token } = await response.json();
      await room.connect(url, token);
      // Must follow the click: browsers only start audio from a user gesture.
      await room.startAudio();
      await room.localParticipant.setMicrophoneEnabled(true, {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      });
      if (roomRef.current === room) setStatus("live");
    } catch (err) {
      if (roomRef.current === room) {
        cleanup();
        setError(describeError(err));
        setStatus("error");
      }
    }
  }, [cleanup]);

  const stop = useCallback(() => {
    cleanup();
    setAgentState(null);
    setStatus("idle");
  }, [cleanup]);

  useEffect(() => cleanup, [cleanup]);

  return { status, error, agentState, route, segments, start, stop };
}
