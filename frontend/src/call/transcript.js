// Live captions from LiveKit's "lk.transcription" text streams.
//
// Each caption segment has an id (`lk.segment_id`). The agent's speech arrives
// as one stream per segment, in pieces; the caller's speech arrives as a new
// stream per update, each carrying the latest full text. Storing "latest text
// per segment id" handles both.

export const TRANSCRIPTION_TOPIC = "lk.transcription";
export const SEGMENT_ID = "lk.segment_id";
export const FINAL = "lk.transcription_final";

/** Insert or replace one segment, keeping first-seen order. */
export function upsertSegment(segments, { id, role, text, final }) {
  const index = segments.findIndex((s) => s.id === id);
  const next = { id, role, text: text.trim(), final: Boolean(final) };
  if (index === -1) return next.text ? [...segments, next] : segments;
  const copy = segments.slice();
  copy[index] = next;
  return copy;
}

export const SPECIALIST_LABELS = {
  front_desk: "Front desk",
  orders: "Orders",
  billing: "Billing",
  tech_support: "Tech support",
};

export const AGENT_STATE_LABELS = {
  initializing: "Connecting…",
  listening: "Listening",
  thinking: "Thinking…",
  speaking: "Speaking",
};
