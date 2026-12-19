import { FRAME_SAMPLES } from "./pcm.js";

// Vite resolves this URL in dev and copies the file into the build.
const WORKLET_URL = new URL("./capture-worklet.js", import.meta.url);

/**
 * Capture the microphone as PCM16 frames.
 *
 * `audioContext` must already be running at 16 kHz (the browser resamples the
 * mic for us). Calls `onFrame({ pcm: ArrayBuffer, rms: number })` every
 * 100 ms. Returns `stop()`, which releases the mic (turns off the browser's
 * recording indicator).
 */
export async function startMic(audioContext, onFrame) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      // Echo cancellation keeps the agent from hearing (and answering) itself.
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });

  try {
    await audioContext.audioWorklet.addModule(WORKLET_URL);
    const source = audioContext.createMediaStreamSource(stream);
    const worklet = new AudioWorkletNode(audioContext, "capture-processor", {
      numberOfInputs: 1,
      numberOfOutputs: 1,
      channelCount: 1,
      processorOptions: { frameSamples: FRAME_SAMPLES },
    });
    worklet.port.onmessage = (event) => onFrame(event.data);

    source.connect(worklet);
    // The worklet writes nothing to its output (silence), but connecting it
    // to the destination keeps the browser pulling audio through it.
    worklet.connect(audioContext.destination);

    return function stop() {
      worklet.port.onmessage = null;
      source.disconnect();
      worklet.disconnect();
      stream.getTracks().forEach((track) => track.stop());
    };
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop());
    throw error;
  }
}
