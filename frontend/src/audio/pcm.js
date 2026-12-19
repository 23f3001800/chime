// Shared audio constants and PCM helpers for the main thread.

export const CAPTURE_SAMPLE_RATE = 16_000; // what Gemini Live expects as input
export const FRAME_SAMPLES = 1_600; // 100 ms at 16 kHz -> 3200 bytes per frame
export const ECHO_SAMPLE_RATE = 16_000; // the echo server returns what we sent
export const GEMINI_OUTPUT_SAMPLE_RATE = 24_000; // for Step 5

/** Convert little-endian 16-bit PCM bytes to Float32 samples in [-1, 1]. */
export function int16ToFloat32(arrayBuffer) {
  const int16 = new Int16Array(arrayBuffer);
  const out = new Float32Array(int16.length);
  for (let i = 0; i < int16.length; i++) {
    out[i] = int16[i] / (int16[i] < 0 ? 0x8000 : 0x7fff);
  }
  return out;
}
