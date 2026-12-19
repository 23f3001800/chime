import assert from "node:assert/strict";
import { test } from "node:test";

import { createPlayer } from "../src/audio/player.js";

function fakeAudioContext() {
  const started = [];
  return {
    currentTime: 10,
    destination: {},
    started,
    createBuffer(channels, length, sampleRate) {
      return { duration: length / sampleRate, copyToChannel() {} };
    },
    createBufferSource() {
      const source = {
        connect() {},
        start: (when) => started.push(when),
        stop() {},
      };
      return source;
    },
  };
}

test("schedules chunks back to back with no gaps", () => {
  const ctx = fakeAudioContext();
  const player = createPlayer(ctx);
  const chunk = new Int16Array(1600).buffer; // 100 ms at 16 kHz

  player.play(chunk, 16000);
  player.play(chunk, 16000);
  player.play(chunk, 24000); // Gemini-rate chunk is shorter in time

  const [a, b, c] = ctx.started;
  assert.ok(Math.abs(a - 10.05) < 1e-9);
  assert.ok(Math.abs(b - (a + 0.1)) < 1e-9);
  assert.ok(Math.abs(c - (b + 0.1)) < 1e-9);
});

test("restarts just ahead of now after falling behind, and after clear()", () => {
  const ctx = fakeAudioContext();
  const player = createPlayer(ctx);
  const chunk = new Int16Array(1600).buffer;

  player.play(chunk, 16000);
  ctx.currentTime = 20; // long network stall
  player.play(chunk, 16000);
  assert.ok(Math.abs(ctx.started[1] - 20.05) < 1e-9);

  player.clear();
  player.play(chunk, 16000);
  assert.ok(Math.abs(ctx.started[2] - 20.05) < 1e-9);
});
