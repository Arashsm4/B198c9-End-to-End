/* Tiny DOM shortcut. Less typing, same browser. */ const $=id=>document.getElementById(id);
const fmt=x=>x==null?'—':x.toLocaleString('en',{maximumFractionDigits:2});
/* All requests stay on this local API; no cloud detour. */ const call=async(path,body)=>{
  const opts=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{};
  const r=await fetch('/api/'+path,opts), data=await r.json();
  if(!r.ok) throw Error(typeof data.detail==='string'?data.detail:'Check replay settings');
  return data;
};
let definitions={},busy=false;
/* The fault buttons get proper human-readable names. Chaos, but organised. */ const actions={database:'Block writes',worker:'Pause worker',restart:'Restart worker',duplicate:'Duplicate',malformed:'Bad unit',reverse:'Out of order',clear:'Clear fault'};
async function post(path,body={}){
  try{await call(path,body);$('message').textContent=path.startsWith('fault')?'Test requested · '+actions[path.split('/')[1]]:'';await refresh()}
  catch(e){$('message').textContent=e.message}
}
$('start').onclick=()=>post('replay/start',{mode:$('mode').value,speed:+$('speed').value,seconds:+$('duration').value,cycle:+$('cycle').value,batch:+$('batch').value,sensors:[...document.querySelectorAll('#channels input:checked')].map(e=>e.value)});
$('stop').onclick=()=>post('replay/stop');
for(const [id,title] of Object.entries(actions)){
  const b=document.createElement('button');b.textContent=title;b.id=id;b.onclick=()=>post('fault/'+id);$('faults').append(b);
}
/* Plot stored measurements using cycle-relative time. No pretending every tag has the same clock. */ function trace(id,rows){
  const d=definitions[id],last=rows.at(-1),values=rows.map(r=>r.value);
  const lo=Math.min(...values),hi=Math.max(...values),span=hi-lo||1;
  const points=rows.map(r=>[400*(r.ms-rows[0].ms)/(last.ms-rows[0].ms||1),66-56*(r.value-lo)/span].join(',')).join(' ');
  return '<div class="trace"><div><small>'+id+' · '+d.hz+' Hz</small><strong>'+fmt(last?.value)+' <small>'+d.unit+'</small></strong>'+d.quantity+'</div>'+
    '<svg role="img" aria-label="'+id+' recent readings" viewBox="0 0 400 80" preserveAspectRatio="none"><path d="M0 10H400 M0 38H400 M0 66H400" stroke="#25394b"/><polyline fill="none" stroke="#5ddfc2" stroke-width="2" vector-effect="non-scaling-stroke" points="'+points+'"/>'+(last?'<circle r="3" cx="'+(rows.length===1?0:400)+'" cy="'+(66-56*(last.value-lo)/span)+'" fill="#5ddfc2"/>':'')+'</svg><time>'+(last?(last.ms/1000).toFixed(2)+' s<br><br>'+fmt(lo)+'<br>– '+fmt(hi):'—')+'</time></div>'
}
/* One refresh at a time; the browser is not a fan of a traffic jam. */ async function refresh(){
  if(busy)return;busy=true;
  try{
    const s=await call('status'),c=s.config,t=s.commit_ms||{},a=s.ack_ms||{};
    const state=s.failure?'Error':s.fault?'Fault · '+s.fault:s.active?'Replaying':s.pending?'Draining':s.expected?(s.missing?'Stopped':'Complete'):'Ready';
    if(s.run_id!==currentRun || previousActive!==s.active) {
      await listRuns(s.run_id);
      currentRun=s.run_id;
      previousActive=s.active;
    }
    $('verify').disabled=!$('register').value || ($('register').value===s.run_id && (s.active||s.pending>0));
    if(s.failure) $('message').textContent=s.failure;
    $('health').textContent=state+' · '+(s.mode==='async'?'Buffered':'Direct')+' · '+c.speed+'×';
    $('health').className=s.fault||s.failure?'warn':'';
    $('start').disabled=s.active||!!s.pending;$('stop').disabled=!s.active;
    for(const id of Object.keys(actions))$(id).disabled=!s.expected||(s.mode==='sync'&&['worker','restart'].includes(id));
    $('metrics').innerHTML=[['COMMITTED / S',s.eps],['MEAN COMMIT · MS',t.mean],['P95 COMMIT · MS',t.p95],['P95 ACK · MS',a.p95]].map(([k,v])=>'<div class="metric"><small>'+k+'</small><strong>'+fmt(v)+'</strong></div>').join('');
    $('counts').innerHTML=[['Cycle',c.cycle],['Expected',s.expected],[s.reopened?'Received since restart':'Received',s.received],[s.reopened?'Accepted since restart':'Unique accepted',s.accepted],['Stored',s.stored],['Worker',s.mode==='sync'?'Direct':s.fault==='worker'?'Paused':s.worker?'Running':'Off'],['Pending / peak',s.pending+' / '+(s.peak||0)],['Rejected',s.rejected||0],['Duplicates',s.duplicates||0],['Producer retries',s.producer_retries||0],['Worker retries',s.worker_retries||0],['Absent after stop',s.missing],['P99 commit · ms',t.p99],['Mean ACK · ms',a.mean]].map(([k,v])=>'<div class="row"><span>'+k+'</span><b>'+fmt(v)+'</b></div>').join('');
    $('traces').innerHTML=(await Promise.all(c.sensors.map(async id=>trace(id,await call('history/'+id))))).join('');
  }catch(e){$('health').textContent='Offline';$('message').textContent=e.message}
  finally{busy=false}
}
/* Keep the chosen run stable until the operator changes it. */ let currentRun, previousActive;
function resetReview(){
  const key=$('register').value;
  $('checkRows').replaceChildren();
  $('verdict').textContent=key?'Check the stored values, event IDs and units against the source cycle.':'Start a replay to create a run record.';
  $('inspection').hidden=true;
  $('export').hidden=!key;
  $('export').href='/api/runs/'+key+'/readings.csv';
}
async function listRuns(current){
  const before=$('register').value;
  const records=await call('runs');
  $('register').replaceChildren();
  for(const entry of records){
    const c=entry.config;
    const label='Cycle '+c.cycle+' · '+(c.mode==='sync'?'Direct':'Buffered')+' · '+c.speed+'× · '+entry.outcome+' · '+entry.id.slice(0,8);
    $('register').add(new Option(label,entry.id));
  }
  $('register').value=(current===currentRun && before) ? before : current||'';
  if(before!==$('register').value || !before)resetReview();
}
$('register').onchange=resetReview;
/* Check the actual source and report the exceptions; a green light alone is not inspection. */ $('verify').onclick=async()=>{
  const key=$('register').value;
  const path='runs/'+key+'/inspection';
  resetReview();
  $('verdict').textContent='Checking original readings and database integrity…';
  try{
    const r=await call(path);
    if($('register').value!==key)return;
    $('inspection').href='/api/'+path;
    $('inspection').hidden=false;
    const failed=Object.keys(r.checks).filter(k=>!r.checks[k]).join(', ');
    $('verdict').textContent=r.disposition+' · '+fmt(r.matched)+' of '+fmt(r.expected)+' exact matches · '+r.pending+
      ' pending · '+r.missing+' absent'+(failed?' · Check '+failed:'')+' · '+r.run.control_log.length+' control actions';
    const list=document.createElement('div');
    list.className='matches';
    for(const [tag,ch] of Object.entries(r.channels)){
      const item=document.createElement('span');
      item.textContent=tag+'  '+ch.matched+' / '+ch.expected;
      if(ch.matched!==ch.expected)item.className='exception';
      list.append(item);
    }
    $('checkRows').replaceChildren(list);
    if(r.exceptions.length){
      const first=document.createElement('p');
      first.textContent='First exception · '+r.exceptions[0].event_id+' · '+r.exceptions[0].issue+'. See the JSON for all affected rows.';
      $('checkRows').append(first);
    }
  }catch(error){$('verdict').textContent=error.message}
};
/* Load the real sensor register before building the controls. */ async function boot(){
  definitions=await call('sensors');
  $('channels').innerHTML=Object.entries(definitions).map(([id,d])=>'<label><input type="checkbox" value="'+id+'" '+(d.default?'checked':'')+'>'+id+'</label>').join('');
  $('campaign').onchange=()=>showBenchmarks().catch(e=>{$('notes').textContent=e.message});
  await refresh();
  setInterval(refresh,750);
  await showBenchmarks();
}
/* Do not blend three experiments into one very misleading chart. */ async function showBenchmarks(){
  const series=$('campaign').value;
  const data=await call('benchmarks'+(series?'/'+series:''));
  if(series!==$('campaign').value)return;
  $('chart').hidden=!!series||!data.length;
  if(!$('chart').hidden)$('chart').src='/comparison.svg';
  const notes={
    '':'Two seconds of load and two seconds to catch up. Read the repeat before choosing a storage path.',
    verification:'Same four-second deadline. Recovery after the write outage was observed in four of five trials for each path. The medians exclude unobserved recoveries.',
    sustained:'60 seconds of source data at 5× plus ten seconds to drain. All ten trials matched 12,720 readings each. Compare the commit delay as well as completeness.'
  };
  $('notes').textContent=notes[series]+' Events/s counts final writes during load. A dash means no recorded value.';
  $('comparison').innerHTML=data.length?'<table><thead><tr>'+['Scenario','Path','Runs','Events/s','P95 ACK · ms','P95 commit · ms','Complete %','Peak pending','Recovery · ms'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+data.map(x=>'<tr>'+[x.scenario,x.mode==="sync"?"Direct":"Buffered",x.n,x.eps,x.ack_p95,x.commit_p95,x.complete,x.peak,x.recovery_ms].map(v=>'<td>'+fmt(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table>':'Run the benchmark suite to populate this table.';
}
boot().catch(e=>{$('message').textContent=e.message});
