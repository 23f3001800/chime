import assert from "node:assert/strict";
import { test } from "node:test";

import { FRAME_SAMPLES, int16ToFloat32 } from "../src/audio/pcm.js";

test("int16ToFloat32 maps the full Int16 range to [-1, 1]", () => {
  const pcm = new Int16Array([0, 32767, -32768, 16384]).buffer;
  assert.deepEqual(Array.from(int16ToFloat32(pcm)), [0, 1, -1, Math.fround(16384 / 32767)]);
});

test("a frame is 100 ms of 16 kHz PCM16 = 3200 bytes", () => {
  assert.equal(FRAME_SAMPLES * Int16Array.BYTES_PER_ELEMENT, 3200);
});
