(() => {
  const el = id => document.getElementById(id);
  const esc = s => String(s ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = n => Number(n).toLocaleString();
  const pct = n => n == null ? '—' : (Number(n)*100).toFixed(2)+'%';
  async function request(url, data) {
    const r = await fetch(url, data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    const value = await r.json();
    if (!r.ok) throw Error(value.error || 'Request failed.');
    return value;
  }
  function fail(id, e) { el(id).textContent = e.message; }
  async function loadHealth() {
    const params = new URLSearchParams({start:el('healthStart').value,end:el('healthEnd').value});
    el('healthChart').textContent = 'Loading daily metrics…';
    try {
      const h = await request('/api/workspace/health?'+params);
      el('healthStats').innerHTML = [['Records',num(h.events)],['Drop-labelled',num(h.drops)],['Share in selection',pct(h.share)]]
        .map(([k,v])=>'<div class="tw-metric"><small>'+k+'</small><strong>'+v+'</strong></div>').join('');
      if (!h.days.length) { el('healthChart').textContent='No days in this range.'; return; }
      const width=900, height=210, pad=34;
      const max=Math.max(.01,...h.days.map(d=>Number(d.drop_labeled_share_within_release)));
      const points=h.days.map((d,i)=>[pad+i*(width-2*pad)/Math.max(1,h.days.length-1),height-pad-Number(d.drop_labeled_share_within_release)/max*(height-2*pad)]);
      const line=points.map(p=>p.join(',')).join(' ');
      const area=pad+','+(height-pad)+' '+line+' '+(width-pad)+','+(height-pad);
      el('healthChart').innerHTML='<svg viewBox="0 0 '+width+' '+height+'" role="img" aria-label="Daily drop-labelled share trend">'+
        [0,.5,1].map(t=>{const y=height-pad-t*(height-2*pad);return '<line x1="'+pad+'" x2="'+(width-pad)+'" y1="'+y+'" y2="'+y+'" stroke="#dce2d5" stroke-dasharray="4 5"/><text x="0" y="'+(y-4)+'" font-size="10" fill="#687386">'+pct(t*max)+'</text>';}).join('')+
        '<polygon points="'+area+'" fill="#dce8ad" opacity=".65"/><polyline points="'+line+'" fill="none" stroke="#516e26" stroke-width="3" stroke-linejoin="round"/></svg>';
      el('healthDays').innerHTML=h.days.slice().reverse().map(d=>'<tr><td>'+esc(d.date)+'</td><td>'+num(d.total_events)+'</td><td>'+pct(d.drop_labeled_share_within_release)+'</td><td><button class="tw-link" data-day="'+esc(d.date)+'">Inspect day</button></td></tr>').join('');
      el('healthDays').querySelectorAll('button').forEach(b=>b.onclick=()=>{el('inspectDate').value=b.dataset.day;showView('investigate');inspect(true);});
      if (!el('inspectDate').value) el('inspectDate').value=h.days[h.days.length-1].date;
    } catch(e) { fail('healthChart',e); }
  }
  let next = null, filters = null;
  async function inspect(reset) {
    if(reset) {
      filters={date:el('inspectDate').value,outcome:el('inspectOutcome').value,rat:el('inspectRat').value,handover:el('inspectHandover').value};
      next=0;
    }
    if (!filters?.date || next===null) return;
    el('inspectResult').textContent='Reading local Parquet records…';
    el('inspectNext').disabled=true;
    try {
      const r=await request('/api/workspace/investigate?'+new URLSearchParams({...filters,offset:next}));
      next=r.next_offset;
      el('inspectMeta').textContent='Scanned '+num(r.scanned)+' rows from offset '+num(r.offset)+' of '+num(r.total_rows_in_day)+' for '+r.date+'.';
      el('inspectResult').innerHTML=r.rows.length ? '<div class="tw-scroll"><table><thead><tr><th>Hour</th><th>Outcome</th><th>RAT</th><th>RSRP</th><th>RSRQ</th><th>Handover</th></tr></thead><tbody>'+
        r.rows.map(d=>'<tr>'+[d.hour_of_day,d.is_drop?'Drop-labelled':'Non-drop',d.disconnectRAT,d.rsrp,d.rsrq,d.rat_handover?'Yes':'No'].map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>' : 'No matching rows in this scanned portion.';
      el('inspectNext').disabled=next===null;
    } catch(e) {fail('inspectResult',e);}
  }
  el('healthApply').onclick=loadHealth;
  async function folderStatus() {
    try {
      const r=await request('/api/workspace/dataset');
      el('inspectFolder').value=r.path;
      el('folderStatus').textContent=r.available?'Current folder is available.':'Current folder was not found. Select a local dataset folder.';
      if (!el('inspectDate').value) {
        const h=await request('/api/workspace/health');
        if(h.days.length) el('inspectDate').value=h.days[h.days.length-1].date;
      }
    } catch(e){fail('folderStatus',e);}
  }
  el('useFolder').onclick=async()=>{
    try {await request('/api/workspace/dataset',{path:el('inspectFolder').value});el('folderStatus').textContent='Folder selected for this session.';}
    catch(e){fail('folderStatus',e);}
  };
  el('inspectSearch').onclick=()=>inspect(true);
  el('inspectNext').onclick=()=>inspect(false);
  el('askForm').onsubmit=async e=>{
    e.preventDefault(); const button=el('askSubmit');button.disabled=true;el('askResult').textContent='Preparing answer…';
    try {
      const r=await request('/api/workspace/answer',{question:el('askQuestion').value,use_ai:el('askAI').checked});
      el('askResult').replaceChildren();
      const tag=document.createElement('small');tag.textContent=r.source;
      const p=document.createElement('p');p.textContent=r.answer;
      el('askResult').append(tag,p);
      if(r.warning){const w=document.createElement('p');w.textContent='AI unavailable: '+r.warning;el('askResult').append(w);}
      if(r.evidence){const pre=document.createElement('pre');pre.textContent=JSON.stringify(r.evidence,null,2);el('askResult').append(pre);}
    } catch(err){fail('askResult',err);} finally{button.disabled=false;}
  };
  async function loadHistory() {
    try {
      const h=await request('/api/workspace/history');
      el('historyList').innerHTML=h.items.length ? h.items.map(x=>'<div class="tw-history-row"><span>'+esc(new Date(x.created_at).toLocaleString())+'</span>'+
        x.reports.map(k=>'<button class="tw-link" data-id="'+esc(x.id)+'" data-kind="'+esc(k)+'">'+esc(k)+'</button>').join(' ')+'</div>').join('') : 'No snapshots saved yet.';
      el('historyList').querySelectorAll('button').forEach(b=>b.onclick=async()=>{
        try {const r=await fetch('/api/workspace/snapshot?'+new URLSearchParams({id:b.dataset.id,kind:b.dataset.kind}));if(!r.ok)throw Error('Could not open snapshot.');renderMarkdown(el('historyPreview'),await r.text());}
        catch(e){fail('historyPreview',e);}
      });
    } catch(e){fail('historyList',e);}
  }
  el('saveSnapshot').onclick=async()=>{try{await request('/api/workspace/snapshot',{});await loadHistory();}catch(e){fail('historyList',e);}};
  el('historyPrint').onclick=()=>window.print();
  const original=showView;
  showView=function(view){
    original(view);
    document.body.classList.toggle('tw-focused',['health','investigate','ask','studio'].includes(view));
    window.scrollTo(0,0);
    if(view==='health')loadHealth();
    if(view==='investigate')folderStatus();
    if(view==='studio')loadHistory();
  };
})();
