import assert from "node:assert/strict";
import { test } from "node:test";

import { appendTranscript, closeTranscriptLines } from "../src/audio/useVoiceSession.js";

test("caption pieces from the same speaker join into one line", () => {
  let lines = appendTranscript([], "user", " Hello");
  lines = appendTranscript(lines, "user", " there");
  lines = appendTranscript(lines, "agent", "Hi!");
  assert.deepEqual(
    lines.map((l) => [l.role, l.text]),
    [
      ["user", "Hello there"],
      ["agent", "Hi!"],
    ],
  );
});

test("a finished turn starts a new line even for the same speaker", () => {
  let lines = appendTranscript([], "agent", "One.");
  lines = closeTranscriptLines(lines);
  lines = appendTranscript(lines, "agent", "Two.");
  assert.equal(lines.length, 2);
});
