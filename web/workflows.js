'use strict';

let lookupMatches = [];
let lastLookup = "";
let activeComparison = null;
let projectId = null;
let advancing = false;
let pauseRequested = false;

async function locate(query, project = null) {
  const data = await api('library/search',{query,project});
  lastLookup = query;
  lookupMatches = data.matches;
  tab = 'lookup';
  renderPanel();
  const first = lookupMatches[0];
  if (first) {
    await openBook(first.document,0,false,first.id);
    readReply(first.name + ', ' + first.location + '. ' + first.excerpt);
  }
}

async function lookupCommand(text) {
  const match = text.match(/^(?:find in (?:my )?(?:pdfs?|documents)|which (?:pdf|document) (?:contains|mentions|says)|where (?:does it|did i|did we) (?:say|read|mention)|search (?:my )?(?:pdfs|documents)|(?:pdfs?|documents) (?:mein|me) (?:dhundo|khojo)|(?:पीडीएफ|दस्तावेज़) में खोजो)(?: for)?\s*[:：]?\s+(.+)$/isu);
  if (!match) return false;
  await locate(match[1],projectId);
  return true;
}

function documentPicker(parent,label,docs) {
  const wrapper=el('label','field',label), input=el('select');
  const empty=el('option','','Choose a document');
  empty.value='';
  input.append(empty);
  for (const doc of docs) {
    const option=el('option','',doc.name);
    option.value=doc.id;
    input.append(option);
  }
  wrapper.append(input);
  parent.append(wrapper);
  return input;
}

async function continueComparison(id) {
  if (advancing) return;
  advancing=true;
  pauseRequested=false;
  renderPanel();
  try {
    do {
      activeComparison=await api('comparison/step',{id});
      renderPanel();
      await new Promise(resolve=>requestAnimationFrame(resolve));
    } while (activeComparison.status!=='complete' && !pauseRequested);
    await refreshState();
  } finally {
    advancing=false;
    renderPanel();
  }
}

async function downloadComparison(id,format) {
  const r=await fetch('/api/comparison/export?id='+id+'&format='+format);
  if (!r.ok) throw Error((await r.json()).error);
  const url=URL.createObjectURL(await r.blob());
  const link=el('a');
  link.href=url;
  link.download='NEXORA-sensor-comparison-'+id+'.'+format;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function renderWorkflows(tab,root,item,action) {
  if (tab==='lookup') {
    const card=item('Find a statement','Search indexed documents by their contents. Try “sensor requires a proprietary controller.”');
    const query=inputField(card,'Statement or phrase','search');
    query.value=lastLookup;
    const search=()=>locate(query.value,projectId);
    studioAction(card,'Find and open',search);
    query.addEventListener('keydown',event=>{if(event.key==='Enter') search().catch(error);});
    for (const match of lookupMatches) {
      const row=item(match.name,match.location+' · '+(match.phrase_match?'Exact phrase':'Related passage')+'\n'+match.excerpt);
      row.append(btn('Open passage',()=>openBook(match.document,0,false,match.id).catch(error)));
      if (match.pdf) {
        const link=el('a','','Open original PDF ↗');
        link.href='/api/book/pdf?id='+match.document+'#page='+match.location.split(' ')[1];
        link.target='_blank';
        link.rel='noopener';
        row.append(' ',link);
      }
    }
    if (!lookupMatches.length) root.append(el('p','empty',lastLookup?'No matching passages. Try a model number or a shorter phrase.':'Matching titles, pages and passages will appear here.'));
  }
  if (tab!=='projects') return;
  const stateWork=state.workflows;
  const selection=item('Projects');
  const name=inputField(selection,'New project name','text');
  studioAction(selection,'Create project',async()=>{
    const result=await api('project',{name:name.value});
    projectId=result.id;
    activeComparison=null;
    await refreshState();
  });
  const select=el('select');
  select.setAttribute('aria-label','Active project');
  for (const entry of [{id:'',name:'All documents'},...stateWork.projects]) {
    const option=el('option','',entry.name);
    option.value=entry.id;
    select.append(option);
  }
  select.value=projectId??'';
  select.onchange=()=>{
    projectId=select.value?Number(select.value):null;
    activeComparison=null;
    renderPanel();
  };
  selection.append(select);
  const project=stateWork.projects.find(row=>row.id===projectId);
  const docs=project?state.documents.filter(doc=>stateWork.links.some(link=>link.project===projectId && link.document===doc.id)):state.documents;
  if (project) {
    const card=item(project.name);
    const notes=el('textarea');
    notes.setAttribute('aria-label','Requirements, decisions and open work');
    notes.placeholder='Requirements, decisions and open work';
    notes.value=project.notes;
    card.append(notes);
    studioAction(card,'Save project notes',()=>action('project',{id:projectId,notes:notes.value}));
    const add=documentPicker(card,'Add from Library',state.documents.filter(doc=>!docs.includes(doc)));
    studioAction(card,'Add document',()=>action('project/document',{project:projectId,document:add.value}));
    for (const doc of docs) card.append(btn(doc.name,()=>openBook(doc.id).catch(error)));
  }
  const draft=item('Compare sensor datasheets','Check supply, output, detection range and controller dependency against the indexed documents.');
  const first=documentPicker(draft,'First datasheet',docs),second=documentPicker(draft,'Second datasheet',docs);
  const requirements=inputField(draft,'BMS requirements','text');
  requirements.value=project?.notes.slice(0,6000)??'';
  studioAction(draft,'Start comparison',async()=>{
    if (advancing) return;
    const result=await api('comparison',{first:first.value,second:second.value,requirements:requirements.value,project:projectId});
    await continueComparison(result.id);
  });
  for (const job of stateWork.jobs.filter(row=>!projectId || row.project===projectId)) {
    const row=item(job.first_name+' / '+job.second_name,job.status);
    studioAction(row,'View comparison',async()=>{
      activeComparison=await api('comparison?id='+job.id);
      renderPanel();
    });
  }
  const job=activeComparison;
  if (!job) return;
  const report=item('Comparison results', (job.first_result?1:0)+(job.second_result?1:0)+' of 2 sources checked');
  if (job.requirements) report.append(el('p','',job.requirements));
  if (advancing) report.append(btn('Pause after current source',()=>{pauseRequested=true;}));
  if (job.status!=='complete' && !advancing) studioAction(report,'Resume comparison',()=>continueComparison(job.id));
  for (const [field,question] of Object.entries(job.questions)) {
    const row=item(field);
    for (const part of ['first','second']) {
      const evidence=job[part+'_result'];
      if (!evidence) continue;
      row.append(el('b','',job[part+'_name']));
      if (!evidence[field].length) row.append(el('p','','Not found in the indexed text. Confirm with the vendor.'));
      for (const source of evidence[field]) {
        row.append(el('p','',source.location+' · '+source.quote));
        if (/^page \d+$/.test(source.location)) {
          const link=el('a','','Open PDF page ↗');
          link.href='/api/book/pdf?id='+job[part]+'#page='+source.location.split(' ')[1];
          link.target='_blank';link.rel='noopener';
          row.append(link);
        }
      }
    }
    row.append(el('p','',question));
  }
  if (job.status==='complete') {
    studioAction(report,'Download Word',()=>downloadComparison(job.id,'docx'));
    studioAction(report,'Download Excel',()=>downloadComparison(job.id,'xlsx'));
    studioAction(report,'Draft assessment in chat',()=>{
      const request='Assess BMS compatibility for these requirements: '+job.requirements+
        '\nCompare "'+job.first_name+'" and "'+job.second_name+'". Use search_document for each field and cite pages. Distinguish confirmed compatibility from missing evidence. Draft vendor follow-up questions.';
      $('prompt').value=request;
      $('prompt').focus();
    });
  }
}
