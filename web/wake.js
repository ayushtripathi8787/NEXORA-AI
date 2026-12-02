'use strict';

let wakeSession = null;

function stopWake(message = 'Wake listening is off.') {
  const session = wakeSession;
  wakeSession = null;
  if (session) {
    clearTimeout(session.timeout);
    session.stream?.getTracks().forEach(track => track.stop());
    if (session.context && session.context.state !== 'closed') session.context.close().catch(()=>{});
  }
  $('wakeToggle').textContent = 'Enable wake phrase';
  $('wakeStatus').textContent = message;
}

async function startWake(test) {
  if (wakeSession) {
    stopWake();
    return;
  }
  if (stopRecording || $('mic').disabled || busy) throw Error('Wait until the current voice or chat request finishes.');
  const session = {pending:false, chunks:[], samples:0};
  wakeSession = session;
  $('wakeToggle').textContent = 'Stop listening';
  $('wakeStatus').textContent = 'Waiting for microphone permission…';
  try {
    session.stream = await navigator.mediaDevices.getUserMedia({audio:true});
    if (wakeSession !== session) {
      session.stream.getTracks().forEach(track => track.stop());
      return;
    }
    const context = new AudioContext({sampleRate:16000});
    session.context = context;
    await context.audioWorklet.addModule('/capture.js');
    if (wakeSession !== session) return;
    const capture = new AudioWorkletNode(context,'pcm-capture');
    const source = context.createMediaStreamSource(session.stream);
    source.connect(capture).connect(context.destination);
    capture.port.onmessage = async event => {
      if (wakeSession !== session) return;
      if (busy || $('mic').disabled || window.speechSynthesis?.speaking) {
        session.chunks=[];
        session.samples=0;
        return;
      }
      session.chunks.push(event.data);
      session.samples+=event.data.length;
      while (session.samples>48000) session.samples-=session.chunks.shift().length;
      if (session.pending || session.samples<44000 || performance.now()<(session.nextCheck||0)) return;
      session.nextCheck=performance.now()+1200;
      session.pending=true;
      const pcm=new Int16Array(session.samples);
      let offset=0;
      let peak=0;
      for (const chunk of session.chunks) {
        pcm.set(chunk,offset);
        offset+=chunk.length;
        for (const sample of chunk) peak=Math.max(peak,Math.abs(sample));
      }
      try {
        if (peak<250) return;
        const result=await api('wake',{pcm:encodeBytes(new Uint8Array(pcm.buffer))});
        if (wakeSession!==session) return;
        if (result.detected) {
          stopWake(test?'Voice test passed. “Hey NEXORA” detected.':'Wake phrase detected. Speak your request now.');
          if (!test) await dictate(true);
        } else if (test && result.heard) {
          $('wakeStatus').textContent='Heard “'+result.heard+'”. Try saying “Hey NEXORA” clearly.';
        }
      } catch (err) {
        if (wakeSession===session) stopWake(err.message);
      } finally {
        session.pending=false;
      }
    };
    await context.resume();
    if (wakeSession !== session) return;
    $('wakeStatus').textContent=test?'Say “Hey NEXORA” to test your microphone.':'Listening for “Hey NEXORA”.';
    session.timeout=setTimeout(()=>stopWake(test?'Phrase wasn’t detected. Try the test again.':'Wake listening timed out. Enable it again to continue.'),test?20000:1800000);
  } catch (err) {
    if (wakeSession===session) stopWake(err.message);
  }
}

document.addEventListener('DOMContentLoaded',()=>{
  $('wakeToggle').onclick=()=>startWake(false).catch(error);
  $('wakeTest').onclick=()=>startWake(true).catch(error);
  window.addEventListener('pagehide',()=>stopWake());
});
