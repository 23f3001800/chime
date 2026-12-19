// Runs on the audio rendering thread, not the page's main thread.
// Collects mic samples (Float32, at the AudioContext's sample rate) into
// fixed-size frames, converts them to 16-bit PCM and posts each frame to the
// page. The page sets the AudioContext to 16 kHz, so one 1600-sample frame is
// 100 ms of audio = 3200 bytes.
//
// Kept self-contained (no imports): Vite does not bundle worklet files; it
// inlines or copies them as-is in builds.

const DEFAULT_FRAME_SAMPLES = 1600;

class CaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.frameSamples = options?.processorOptions?.frameSamples ?? DEFAULT_FRAME_SAMPLES;
    this.frame = new Int16Array(this.frameSamples);
    this.filled = 0;
    this.sumSquares = 0;
  }

  process(inputs) {
    const channel = inputs[0]?.[0]; // first input, first (mono) channel
    if (!channel) return true; // no mic data this quantum; stay alive

    for (let i = 0; i < channel.length; i++) {
      // Clamp first: values outside [-1, 1] would wrap around as Int16.
      const s = Math.max(-1, Math.min(1, channel[i]));
      this.frame[this.filled++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      this.sumSquares += s * s;

      if (this.filled === this.frameSamples) {
        const rms = Math.sqrt(this.sumSquares / this.frameSamples);
        const pcm = this.frame.buffer;
        // Transfer (not copy) the buffer to the page, then start a fresh one.
        this.port.postMessage({ pcm, rms }, [pcm]);
        this.frame = new Int16Array(this.frameSamples);
        this.filled = 0;
        this.sumSquares = 0;
      }
    }
    return true; // keep the processor running
  }
}

registerProcessor("capture-processor", CaptureProcessor);
