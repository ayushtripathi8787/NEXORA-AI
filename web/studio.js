'use strict';

function inputField(parent, label, type) {
  const wrapper = el('label', 'field', label);
  const input = el('input');
  input.type = type;
  wrapper.append(input);
  parent.append(wrapper);
  return input;
}

function studioAction(parent, title, callback) {
  const feedback = el('small', 'feedback');
  feedback.setAttribute('role', 'status');
  const button = btn(title, async () => {
    button.disabled = true;
    try {
      await callback();
    } catch (err) {
      feedback.textContent = err.message;
    } finally {
      button.disabled = false;
    }
  });
  parent.append(button, feedback);
}

async function recognizeVoice(engine) {
  return api('voice',{engine,pcm:encodeBytes(new Uint8Array(lastVoiceAudio.buffer,lastVoiceAudio.byteOffset,lastVoiceAudio.byteLength))});
}
function showVoiceAlternatives() {
  $('voiceRetry').hidden=false;
  $('voiceRetry').replaceChildren(
    btn('Try Hindi transcription',async()=>retryVoice('hi')),
    btn('Try auto language',async()=>retryVoice('auto'))
  );
}
async function retryVoice(engine) {
  if(!lastVoiceAudio) return;
  $('notice').textContent='Trying another speech recognition setting…';
  try{
    const result=await recognizeVoice(engine);
    if(!result.text) throw Error('No speech recognized. Record again in a quieter place.');
    $('prompt').value=result.text;
    $('recognizer').value=engine;
    $('notice').textContent='Transcript updated. Check names and technical terms before sending.';
    $('prompt').focus();
  }catch(err){error(err);}
}
function encodeBytes(bytes) {
  let binary = '';
  for (let i = 0; i < bytes.length; i += 8192)
    binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(binary);
}

function renderStudio(tab, root, item, action) {
  if (tab === 'learning') {
    const profile = state.learning;
    const settings = item('Learn from my activity', 'Use the last 30 completed chat requests on this device to suggest next steps and learn answer formats.');
    const update = (actionName,key) => action('learning',{action:actionName,key});
    settings.append(btn(profile.enabled ? 'Pause learning' : 'Enable learning',()=>update(profile.enabled ? 'pause':'enable')));
    settings.append(btn('Reset learning',()=>{if(confirm('Clear learned patterns and hidden suggestions?'))update('reset');}));
    if (!profile.enabled) return;
    if (!profile.style && !profile.suggestions.length) root.append(el('p','empty','Suggestions appear after a pattern occurs twice.'));
    if (profile.style) {
      const s=profile.style;
      item('Answer style', 'You asked for '+s.label+' in '+s.count+' recent requests.')
        .append(btn('Stop using this style',()=>update('dismiss',s.key)));
    }
    for (const rec of profile.suggestions) {
      const row=item(rec.title,'Based on '+rec.count+' recent '+rec.key+' requests.');
      row.append(btn('Use suggestion',async()=>{
        try {
          if (busy) return;
          if (rec.key==='reading') await openBook(null);
          mode = rec.key==='reading'?'personal':rec.key;
          renderModes(); $('modeTitle').textContent=modes[mode][1];
          $('prompt').value=rec.prompt; $('prompt').focus();
        } catch(err){error(err);}
      }),btn('Hide suggestion',()=>update('dismiss',rec.key)));
    }
  }
  if (tab === 'documents') {
    const card = item('Index a document', 'PDF, Word, plain text, Markdown or CSV · 40 MiB max.');
    const input = inputField(card, 'Choose document', 'file');
    input.accept = '.pdf,.docx,.txt,.md,.csv';
    studioAction(card, 'Index locally', async () => {
      const file = input.files[0];
      if (!file || file.size > 41943040) throw Error('Select a document up to 40 MiB.');
      await api('document', {name:file.name, base64:encodeBytes(new Uint8Array(await file.arrayBuffer()))});
      await refreshState();
    });
    for (const doc of state.documents) {
      const row = item(doc.name);
      row.append(btn('Open book', () => openBook(doc.id).catch(error)));
      const query = inputField(row, 'Passage keywords', 'search');
      studioAction(row, 'Find passages', async () => {
        const data = await api('passages', {name:doc.name, query:query.value});
        row.querySelector('pre')?.remove();
        row.append(el('pre', '', data.passages.map(p => p.location+' · '+p.body).join('\n\n') || 'No matching passages.'));
      });
      row.append(btn('Ask about document', () => {
        $('prompt').value = 'Analyze "'+doc.name+'" using search_document. Cite locations for the main findings.';
        $('prompt').focus();
      }));
    }
  }
  if (tab === 'schedule') {
    const card = item('Schedule a task', 'Create a task or generate a briefing from approved memories and tasks. Times use your device timezone.');
    const kind = el('select');
    kind.setAttribute('aria-label','Scheduled action');
    for (const [value,label] of [['task','Create task'],['brief','Generate local AI briefing']]) {
      const option = el('option','',label);
      option.value = value;
      kind.append(option);
    }
    card.append(kind);
    const title = inputField(card, 'Task title or briefing prompt', 'text');
    const due = inputField(card, 'First occurrence', 'datetime-local');
    const repeat = el('select');
    repeat.setAttribute('aria-label','Frequency');
    for (const text of ['once','daily','weekly']) repeat.append(el('option','',text));
    card.append(repeat);
    studioAction(card, 'Request approval', async () => {
      if (!due.value || !title.value.trim()) throw Error('Enter a title and time.');
      if (kind.value === 'brief' && !$('model').value) throw Error('Select an installed local model first.');
      await api('schedule',{mode:kind.value,model:$('model').value,title:title.value,due:new Date(due.value).toISOString(),frequency:repeat.value});
      document.querySelector('[data-tab=approvals]').click();
      await refreshState();
    });
    for (const brief of state.briefs) {
      const row = item(brief.title, 'Brief · '+brief.status+' '+brief.detail);
      if (brief.chat) row.append(btn('Read brief', () => switchChat(brief.chat)));
      if (brief.status === 'failed') row.append(btn('Retry', () => action('brief/retry',{id:brief.id})));
    }
    for (const job of state.schedules) {
      const row = item(job.title, job.status+' · '+job.frequency+' · '+new Date(job.due).toLocaleString());
      if (job.status === 'active') row.append(btn('Cancel schedule', () => action('schedule/cancel',{id:job.id})));
    }
  }
  if (tab === 'connections') {
    const github = item('GitHub', 'Import a public repository summary into your document library.');
    const slug = inputField(github,'Repository owner/name','text');
    studioAction(github,'Fetch from GitHub',async () => {
      await api('github',{repository:slug.value.trim()});
      document.querySelector('[data-tab=documents]').click();
      await refreshState();
    });
    const desktop = item('Desktop', 'Open the workspace folder on the computer running NEXORA.');
    studioAction(desktop,'Request calculator launch',async () => {
      await api('calculator',{});
      document.querySelector('[data-tab=approvals]').click();
      await refreshState();
    });
    studioAction(desktop,'Request folder access',async () => {
      await api('desktop',{});
      document.querySelector('[data-tab=approvals]').click();
      await refreshState();
    });
  }
}

let stopRecording;
let lastVoiceAudio = null;
async function dictate(handsFree = false) {
  if (stopRecording) return stopRecording();
  if (wakeSession) stopWake();
  const mic = $('mic');
  let stream, context, timer;
  mic.disabled = true;
  stopSpeech();
  if (localStorage.getItem('nexora.speak')===null) $('speak').checked=true;
  try {
    if (!navigator.mediaDevices?.getUserMedia) throw Error('Microphone access needs a secure browser context.');
    stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
    context = new AudioContext({sampleRate:16000});
    await context.audioWorklet.addModule('/capture.js');
    const capture = new AudioWorkletNode(context,'pcm-capture');
    const chunks = [];
    let samples = 0;
    const started = performance.now();
    let lastSpeech = null;
    capture.port.onmessage = event => {
      if (samples + event.data.length <= 960000) {
        chunks.push(event.data);
        samples += event.data.length;
      }
      if (handsFree && stopRecording) {
        const current = performance.now();
        let energy = 0;
        for (const sample of event.data) energy+=sample*sample;
        if (Math.sqrt(energy/event.data.length)>350) lastSpeech=current;
        if (lastSpeech && current-lastSpeech>1700) stopRecording();
        else if (!lastSpeech && current-started>10000) stopRecording();
      }
    };
    const source = context.createMediaStreamSource(stream);
    source.connect(capture).connect(context.destination);
    await context.resume();
    stopRecording = async () => {
      stopRecording = null;
      clearTimeout(timer);
      mic.disabled = true;
      mic.textContent = 'Transcribing…';
      stream.getTracks().forEach(track => track.stop());
      try {
        await context.close();
        const pcm = new Int16Array(samples);
        let pos = 0;
        for (const chunk of chunks) { pcm.set(chunk,pos); pos += chunk.length; }
        if (pcm.length < 4000) throw Error('I heard very little audio. Try speaking closer to the microphone.');
        lastVoiceAudio = pcm;
        const result = await recognizeVoice($('recognizer').value);
        if (!result.text) throw Error('No speech recognized. Try again or choose Hindi / Hinglish.');
        $('prompt').value = result.text;
        showVoiceAlternatives();
        if ($('voiceChat').checked && !busy) $('send').requestSubmit();
        else $('notice').textContent = 'Review the transcript above, then press Run agent.';
        $('prompt').focus();
      } catch (err) { error(err); }
      finally { mic.disabled = false; mic.textContent = 'Talk'; }
    };
    mic.textContent = 'Stop recording';
    mic.disabled = false;
    timer = setTimeout(stopRecording,59000);
  } catch (err) {
    stream?.getTracks().forEach(track => track.stop());
    if (context && context.state !== 'closed') await context.close();
    mic.disabled = false;
    error(err);
  }
}
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('mic').addEventListener('click', () => dictate());
  window.speechSynthesis?.getVoices();
});
