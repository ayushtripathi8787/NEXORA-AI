'use strict';

let activeBook = null;
let speakingId = 0;

function stopSpeech() {
  speakingId++;
  window.speechSynthesis?.cancel();
}

function availableVoices() {
  return (window.speechSynthesis?.getVoices() || []).filter(v => v.localService);
}

function updateVoices() {
  const list = $('voiceChoice'), saved = localStorage.getItem('nexora.voice');
  list.replaceChildren();
  for (const voice of availableVoices()) {
    const option = el('option','',voice.name+' · '+voice.lang);
    option.value = voice.voiceURI;
    list.append(option);
  }
  if (!list.length) list.append(el('option','','Install a device voice'));
  if (Array.from(list.options).some(o => o.value===saved)) list.value = saved;
}

function speakLocal(text) {
  const voices = availableVoices();
  const voice = voices.find(v => v.voiceURI === $('voiceChoice').value) || voices[0];
  if (!voice) return error(Error('Install a local speech voice on this device to hear replies.'));
  stopSpeech();
  const generation = speakingId;
  const chunks = text.match(/.{1,180}(?:\s+|$)|.{1,180}/gs) || [];
  function play(i) {
    if (generation !== speakingId || i >= chunks.length) return;
    const sentence = new SpeechSynthesisUtterance(chunks[i]);
    sentence.voice = voice;
    sentence.lang = voice.lang;
    sentence.onend = () => play(i+1);
    window.speechSynthesis.speak(sentence);
  }
  play(0);
}

function readReply(text) {
  if ($('speak').checked) speakLocal(text);
}

async function openBook(id, move=0, aloud=false) {
  const book = await api('book/open',{document:id,move});
  stopSpeech();
  activeBook = book;
  if (chat !== book.chat) {
    await refreshState();
    await switchChat(book.chat);
  }
  const reader = $('reader');
  reader.hidden = false;
  reader.replaceChildren();
  reader.append(el('h2','',book.name),el('small','',book.location+' · Passage '+(book.position+1)+' of '+book.count),el('p','passage',book.body));
  const controls = el('div','actions');
  const nav = (label,delta) => btn(label,()=>openBook(book.document,delta).catch(error));
  const prev=nav('Previous',-1), next=nav('Next',1);
  prev.disabled = !book.position;
  next.disabled = book.position+1 >= book.count;
  controls.append(prev,next,btn('Read aloud',()=>speakLocal(book.body)),btn('Stop audio',stopSpeech));
  if(book.pdf) {
    const link = el('a','','Original PDF ↗');
    link.href = '/api/book/pdf?id='+book.document+'#page='+(book.location.split(' ')[1] || 1);
    link.target='_blank'; link.rel='noopener';
    controls.append(link);
  }
  reader.append(controls);
  $('messages').querySelector('.welcome')?.remove();
  if(aloud) speakLocal(book.body);
}

async function bookCommand(text) {
  const command = text.toLowerCase().replace(/[.!?]+$/,'').trim();
  if (/^(stop reading|stop audio|pause reading)$/.test(command)) { stopSpeech(); return true; }
  if (/^(resume( my)? (book|reading)|where (did (i|we)|we) (leave off|left off)|continue reading)$/.test(command)) {
    await openBook(null,0,$('speak').checked); return true;
  }
  if (activeBook && /^(next|previous|back)( page| passage| section)?$/.test(command)) {
    await openBook(activeBook.document,command.startsWith('next')?1:-1,$('speak').checked); return true;
  }
  if (activeBook && /^(read aloud|read this( page| passage)?|read to me)$/.test(command)) { speakLocal(activeBook.body); return true; }
  if (!state.documents?.length) return false;
  const explicit = /^(?:please )?(open|read|resume)\b/.test(command);
  const {matches} = await api('book/match',{text});
  if (matches.length>1) throw Error('Which title? '+matches.map(b=>b.name).join(' · '));
  if (!matches.length) {
    if (explicit && /\b(book|pdf)\b/.test(command)) throw Error('Book not found. Choose its title under Library.');
    return false;
  }
  const book = matches[0];
  await openBook(book.id,0,false);
  const title = book.name.replace(/\.[^.]+$/,'').replace(/[_-]/g,' ').toLowerCase();
  // Requests that include a question continue into the book's own chat.
  const ask = /\b(explain|summari[sz]e|compare|why|what|how|tell me|analy[sz]e)\b/.test(command);
  if ((explicit || command===title || command===book.name.toLowerCase()) && !ask) {
    if (command.startsWith('read') || $('speak').checked) speakLocal(activeBook.body);
    return true;
  }
  return false;
}

document.addEventListener('DOMContentLoaded', () => {
  updateVoices();
  window.speechSynthesis?.addEventListener('voiceschanged',updateVoices);
  $('voiceChoice').onchange = () => localStorage.setItem('nexora.voice',$('voiceChoice').value);
  $('previewVoice').onclick = () => speakLocal('This is your NEXORA reading voice.');
  $('stopVoice').onclick = stopSpeech;
  for (const id of ['speak','voiceChat']) {
    const saved = localStorage.getItem('nexora.'+id);
    if (saved !== null) $(id).checked = saved==='true';
    $(id).onchange = () => localStorage.setItem('nexora.'+id,$(id).checked);
  }
});
