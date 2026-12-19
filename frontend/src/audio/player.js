import { int16ToFloat32 } from "./pcm.js";

// Small safety margin so the first chunk isn't scheduled in the past.
const START_DELAY_SECONDS = 0.05;

/**
 * Gap-free playback of streamed PCM16 chunks.
 *
 * Each chunk becomes an AudioBuffer scheduled to start exactly when the
 * previous one ends (`nextStartTime`). The AudioBuffer carries its own sample
 * rate, so the AudioContext resamples for us: 16 kHz echo now, 24 kHz Gemini
 * audio in Step 5, no code change beyond the `sampleRate` argument.
 */
export function createPlayer(audioContext) {
  let nextStartTime = 0;
  const sources = new Set();

  function play(arrayBuffer, sampleRate) {
    const samples = int16ToFloat32(arrayBuffer);
    if (samples.length === 0) return;

    const buffer = audioContext.createBuffer(1, samples.length, sampleRate);
    buffer.copyToChannel(samples, 0);

    const source = audioContext.createBufferSource();
    source.buffer = buffer;
    source.connect(audioContext.destination);

    const now = audioContext.currentTime;
    // If we fell behind (network hiccup), restart slightly in the future
    // instead of trying to play in the past.
    nextStartTime = Math.max(nextStartTime, now + START_DELAY_SECONDS);
    source.start(nextStartTime);
    nextStartTime += buffer.duration;

    sources.add(source);
    source.onended = () => sources.delete(source);
  }

  /** Stop everything queued — later used for "user interrupted the agent". */
  function clear() {
    for (const source of sources) {
      try {
        source.stop();
      } catch {
        // already stopped
      }
    }
    sources.clear();
    nextStartTime = 0;
  }

  return { play, clear };
}
