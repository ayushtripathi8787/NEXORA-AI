class PcmCapture extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) this.port.postMessage(Int16Array.from(channel, sample => Math.round(Math.max(-1, Math.min(1, sample)) * 32767)));
    return true;
  }
}
registerProcessor('pcm-capture', PcmCapture);
