import assert from "node:assert/strict";
import { test } from "node:test";

import { upsertSegment } from "../src/call/transcript.js";

test("agent pieces build up one segment", () => {
  let s = upsertSegment([], { id: "a1", role: "agent", text: "Hi, ", final: false });
  s = upsertSegment(s, { id: "a1", role: "agent", text: "Hi, how can I help?", final: true });
  assert.deepEqual(s, [{ id: "a1", role: "agent", text: "Hi, how can I help?", final: true }]);
});

test("caller updates replace the segment text and keep order", () => {
  let s = upsertSegment([], { id: "u1", role: "user", text: "where is", final: false });
  s = upsertSegment(s, { id: "a1", role: "agent", text: "Sure.", final: true });
  s = upsertSegment(s, { id: "u1", role: "user", text: "Where is my order?", final: true });
  assert.deepEqual(
    s.map((x) => [x.id, x.text]),
    [
      ["u1", "Where is my order?"],
      ["a1", "Sure."],
    ],
  );
});

test("empty new segments are ignored", () => {
  assert.deepEqual(upsertSegment([], { id: "x", role: "user", text: "  ", final: false }), []);
});
