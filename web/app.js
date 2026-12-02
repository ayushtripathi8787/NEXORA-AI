'use strict';
const $=id=>document.getElementById(id);
const modes={auto:['✦','Command center'],team:['◇','Agent team'],personal:['◉','Personal assistant'],research:['⌕','Research lab'],coding:['‹›','Coding studio'],engineering:['⚙','Engineering & R&D'],office:['▤','Office assistant'],tasks:['☷','Task planner']};
let token='',chat=null,mode='auto',tab='approvals',state={},busy=false,online=false;
let modelPoll=null;
const el=(tag,cls,text)=>{let n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n};
function btn(text,fn,cls=''){let b=el('button',cls,text);b.type='button';b.addEventListener('click',fn);return b}
function error(e){$('notice').textContent=e.message||String(e)}
async function api(path,data){const opt=data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Nexora-Token':token},body:JSON.stringify(data)};let res=await fetch('/api/'+path,opt),json=await res.json();if(!res.ok)throw Error(json.error||'Request failed');return json}
function renderModes(){let root=$('modes');root.replaceChildren();for(let [k,[icon,title]] of Object.entries(modes)){let b=btn('',()=>{mode=k;$('modeTitle').textContent=title;renderModes()},'navitem'+(mode===k?' active':''));b.append(el('span','',icon),document.createTextNode(title));root.append(b)}}
function renderChats(){let root=$('chats');root.replaceChildren();for(let c of state.chats||[]){let b=btn(c.title,()=>switchChat(c.id),'navitem'+(chat===c.id?' active':''));b.disabled=busy;b.title=c.title;root.append(b)}}
function welcome(){let w=el('div','welcome');const mascot=el('img','welcome-mascot');
mascot.src='/nexora-mascot.webp';
mascot.alt='';
mascot.width=88;
mascot.height=88;
w.append(mascot,el('h2','','What shall we build today?'),el('p','','Choose a specialist or use Agent team for a plan, specialist handoffs and a reviewed answer.'));let prompts=el('div','suggestions');for(let [title,p,m] of [['◇ Review a datasheet','Use the indexed documents to compare sensor requirements and draft a technical review. Cite the relevant passages.','team'],['⌕ Research a sensor','Research industrial H2S sensors for restroom odour monitoring. List criteria and distinguish verified facts from assumptions.','research'],['⚙ Solve an engineering problem','Calculate the voltage across a 250 ohm resistor at 4 mA and 20 mA using your calculator tool.','engineering'],['‹› Build software','Write a small Python FIFO implementation and propose saving it as fifo.py.','coding'],])prompts.append(btn(title,()=>{mode=m;renderModes();$('modeTitle').textContent=modes[m][1];$('prompt').value=p;$('prompt').focus()}));const quick=el('div','actions');
const show=panel=>{tab=panel;renderPanel();$('panel').scrollIntoView({block:'nearest'});};
quick.append(btn('Add a document',()=>show('documents')),btn('Find a statement',()=>show('lookup')));
if (state.documents?.some(doc=>doc.chat)) quick.append(btn('Resume reading',()=>openBook(null).catch(error)));
w.append(quick,prompts);$('messages').append(w)}
function addMessage(role,content,trace=[]){let m=el('article','msg '+role);m.append(el('span','who',role==='user'?'YOU':'NEXORA'),el('div','bubble',content));if(trace.length){let d=el('details');d.append(el('summary','',`Tool activity · ${trace.length} step(s)`));for(let t of trace){d.append(el('b','',t.tool),el('pre','',JSON.stringify(t.result,null,2)))}m.append(d)}$('messages').append(m);$('messages').scrollTop=$('messages').scrollHeight;return m}
async function switchChat(id){if(busy)return;try{let x=await api('history?id='+id);chat=id;await api('session',{chat:id});if(activeBook?.chat!==id){activeBook=null;stopSpeech();$('reader').hidden=true;const book=state.documents?.find(d=>d.chat===id);if(book)await openBook(book.id);}renderChats();$('messages').replaceChildren();if(!x.messages.length)welcome();for(let m of x.messages)addMessage(m.role,m.content,JSON.parse(m.trace||'[]'))}catch(e){error(e)}}
async function newChat(){if(busy)return;try{let x=await api('chat/new',{});await refreshState();await switchChat(x.id)}catch(e){error(e)}}
function setBusy(v){busy=v;$('submit').disabled=v;$('new').disabled=v;$('model').disabled=v;$('submit').textContent=v?'Agent running…':'Run agent ↗';renderChats()}
async function status(){try{let s=await api('status'),selected=$('model').value;$('model').replaceChildren();for(let m of s.models)$('model').append(el('option','',m));if(s.models.includes(selected))$('model').value=selected;else if(s.models.includes('qwen3:4b'))$('model').value='qwen3:4b';online=s.online&&s.models.length>0;$('status').textContent=online?'● Local model ready':s.online?'No local model installed':'Ollama offline';$('status').classList.toggle('good',online);if(!online)$('notice').textContent=s.online?'Run ollama pull qwen3:4b, then refresh.':'Start Ollama, then press refresh. The dashboard is usable without the model.';else $('notice').textContent='';setBusy(busy)}catch(e){error(e)}}
async function refreshState(){state=await api('state');renderChats();renderPanel()}
async function renderModels(root,item){
  const card=item('Local models','Download a model to this computer. Ollama downloads the files directly. Allow enough disk space.');
  try{
    const data=await api('models');
    for(const model of data.catalog){
      const row=item(model.name,model.size+' · '+model.use);
      row.append(btn(model.installed?'Installed':'Download',async()=>{
        if(model.installed){$('model').value=model.name;return;}
        try{await api('models/download',{name:model.name});renderPanel();}catch(err){error(err);}
      }));
    }
    const job=data.download;
    if(job.state==='downloading'||job.state==='failed'||job.state==='complete'){
      const progress=job.total?Math.floor(100*job.completed/job.total)+'%':job.status;
      const row=item(job.name,job.state==='failed'?job.error:job.status+' · '+progress);
      if(job.total){const bar=el('progress');bar.max=job.total;bar.value=job.completed;row.append(bar);}
      if(job.state==='downloading'){
        modelPoll=setInterval(()=>{if(tab==='models')renderPanel();},1500);
      }else if(job.state==='complete'){
        await status();
      }
    }
  }catch(err){root.append(el('p','empty',err.message));}
}
function renderPanel(){let root=$('panel');root.replaceChildren();for(let b of $('tabs').children)b.classList.toggle('active',b.dataset.tab===tab);const item=(title,body)=>{let x=el('div','item');x.append(el('b','',title));if(body!==undefined)x.append(el('p','',body));root.append(x);return x};const action=async(path,data)=>{try{await api(path,data);await refreshState()}catch(e){error(e)}};
if(modelPoll){clearInterval(modelPoll);modelPoll=null;}
if(tab==='models') renderModels(root,item);
renderWorkflows(tab,root,item,action);
renderStudio(tab,root,item,action);
if(tab==='approvals'){let a=state.approvals||[];if(!a.length)root.append(el('p','empty','No proposed actions. Ask the agent to remember a fact, create a task or save a file.'));for(let r of a){let p=r.payload,x=item(r.kind.toUpperCase()+' · #'+r.id);x.append(el('small',r.status==='pending'?'pending':'',r.status));let details=el('details');details.open=r.status==='pending';details.append(el('summary','','Review exact action'),el('pre','',JSON.stringify(p,null,2)));x.append(details);if(r.status==='pending'){let a=el('div','actions');a.append(btn('Approve',()=>action('approval',{id:r.id,approve:true}),'approve'),btn('Reject',()=>action('approval',{id:r.id,approve:false}),'reject'));x.append(a)}}}
if(tab==='memory'){let a=state.memory||[];if(!a.length)root.append(el('p','empty','No approved memories yet.'));for(let r of a){let x=item(r.key,r.value);x.append(btn('Forget',()=>{if(confirm('Delete this memory? Chat history is not removed.'))action('memory/delete',{id:r.id})},'reject'))}}
if(tab==='tasks'){let a=state.tasks||[];if(!a.length)root.append(el('p','empty','No tasks yet.'));for(let r of a){let x=item(r.title,r.details);if(r.done)x.classList.add('done');x.append(btn(r.done?'Reopen':'Mark complete',()=>action('task',{id:r.id,done:!r.done})))}}
if(tab==='files'){let input=el('input');input.type='file';input.accept='.txt,.md,.csv,.json,.py,.js,.html,.css,.c,.h,.cpp,.v,.sv,.log,.yaml,.yml';input.setAttribute('aria-label','Import a text file');input.addEventListener('change',async()=>{let f=input.files[0];if(!f)return;try{if(f.size>120000)throw Error('File exceeds 120 KB');await api('file/import',{name:f.name,content:await f.text()});await refreshState()}catch(e){error(e)}});root.append(el('p','empty','Import small text or code files. The AI can read these and propose new files.'),input);for(let f of state.files||[]){let x=item(f);x.append(btn('View',async()=>{try{let r=await api('file?name='+encodeURIComponent(f));let old=x.querySelector('pre');if(old){old.remove();return}x.append(el('pre','',r.content+(r.truncated?'\n[Truncated]':'')))}catch(e){error(e)}}),btn('Download',async()=>{try{let r=await api('file?name='+encodeURIComponent(f));if(r.truncated)throw Error('File is too large to download through this view; use data/workspace.');let u=URL.createObjectURL(new Blob([r.content],{type:'text/plain'})),a=el('a');a.href=u;a.download=f;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}catch(e){error(e)}}))}}
}
$('tabs').addEventListener('click',e=>{if(e.target.dataset.tab){tab=e.target.dataset.tab;renderPanel()}});$('new').addEventListener('click',newChat);$('refresh').addEventListener('click',status);$('prompt').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!busy)$('send').requestSubmit()}});
$('send').addEventListener('submit',async e=>{e.preventDefault();let text=$('prompt').value.trim();if(!text||busy)return;
try { if(await lookupCommand(text)||await bookCommand(text)) { $('prompt').value='';return; } } catch(err){error(err);return;}
if(!online){error(Error('Start Ollama for AI questions. Book navigation works offline.'));return;}
let web=$('web').checked;if(web&&!confirm('Public search queries generated by the model may be sent to third-party search services. Continue only with non-sensitive information?'))return;try{if(chat===null){let x=await api('chat/new',{});chat=x.id}setBusy(true);$('notice').textContent='';$('prompt').value='';$('web').checked=false;$('messages').querySelector('.welcome')?.remove();addMessage('user',text);let waiting=addMessage('assistant','Working on your objective…');try{let r=await api('chat',{chat,text,role:mode,model:$('model').value,web});waiting.remove();addMessage('assistant',r.answer,r.trace);readReply(r.answer)}catch(e){waiting.remove();error(e);$('prompt').value=text}await refreshState()}catch(e){error(e)}finally{setBusy(false)}});
(async()=>{try{renderModes();let b=await api('bootstrap');token=b.token;$('wakeControls').hidden=!b.wakeAvailable;await refreshState();if(state.chats.length){
const last=b.last_chat||state.chats[0].id, book=b.books.find(row=>row.chat===last);
if(book) await openBook(book.document); else await switchChat(last);
}else welcome();await status()}catch(e){error(e)}})();
