import assert from "node:assert/strict";
import { test } from "node:test";

// Fake the AudioWorkletGlobalScope, then load the real worklet file.
let Processor;
globalThis.AudioWorkletProcessor = class {
  constructor() {
    this.posted = [];
    this.port = { postMessage: (msg) => this.posted.push(msg) };
  }
};
globalThis.registerProcessor = (_name, cls) => {
  Processor = cls;
};
await import("../src/audio/capture-worklet.js");

const QUANTUM = 128; // samples per process() call in Web Audio

function feed(processor, samples) {
  for (let i = 0; i < samples.length; i += QUANTUM) {
    assert.equal(processor.process([[samples.subarray(i, i + QUANTUM)]]), true);
  }
}

test("emits one Int16 frame per frameSamples, carrying leftovers over", () => {
  const p = new Processor({ processorOptions: { frameSamples: 1600 } });
  feed(p, new Float32Array(QUANTUM * 13).fill(0.5)); // 1664 samples
  assert.equal(p.posted.length, 1);
  const frame = new Int16Array(p.posted[0].pcm);
  assert.equal(frame.length, 1600);
  assert.equal(frame[0], Math.trunc(0.5 * 0x7fff));
  assert.ok(Math.abs(p.posted[0].rms - 0.5) < 1e-6);
  assert.equal(p.filled, 64); // remainder waits for the next frame
});

test("clamps out-of-range samples instead of wrapping", () => {
  const p = new Processor({ processorOptions: { frameSamples: QUANTUM } });
  feed(p, new Float32Array(QUANTUM).fill(2));
  feed(p, new Float32Array(QUANTUM).fill(-2));
  assert.equal(new Int16Array(p.posted[0].pcm)[0], 32767);
  assert.equal(new Int16Array(p.posted[1].pcm)[0], -32768);
});

test("stays alive when there is no input", () => {
  const p = new Processor({});
  assert.equal(p.process([[]]), true);
  assert.equal(p.process([]), true);
});
