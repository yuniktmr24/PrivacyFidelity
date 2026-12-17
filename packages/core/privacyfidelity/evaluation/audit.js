const $ = selector => document.querySelector(selector)
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;")
const app = $('#app')
const pad = n => String(n).padStart(2,'0')
const codes = names => names.map(n => '<code>'+esc(n)+'</code>').join(' ') || 'None observed'
const stages = {ready:'Ready to test', outside:'Needs evidence', inspect:'Review evidence', repair:'Correction needed', verify:'Ready to verify', confirm:'Review verification', verified:'Verified', retry:'Inconclusive', referred:'Follow-up recorded', unconfirmed:'Unconfirmed'}
const findings = {discrepancy:'Discrepancy', consistent:'Consistent in this test', inconclusive:'Inconclusive'}
const phases = {run:'Original test',change:'Retest',retry:'Repeat test',verify:'Verification'}
const done = i => ['verified','referred','unconfirmed'].includes(i.stage)
const ordered = () => [...state.items.filter(i => i.feature), ...state.items.filter(i => !i.feature)]
const next = () => ordered().find(i => !done(i))
const current = () => state.items.find(i => i.id === itemId)
let state, itemId, tab, busy = false
function sections() { return state.policy.text.split('\n\n') }
function chip(i) {
  const label = i.stage === 'verified' && i.changes.length ? 'Fix verified' : stages[i.stage]
  return `<span class="chip ${i.stage}">${label}</span>`
}
function doc() {
  return `<article class="card document">
    <div class="row"><span class="tag">Juniper Studio</span><span class="chip">Fictional policy</span></div>
    <h2 style="margin-top:12px">Privacy notice</h2>
    <div class="meta">Effective December 1, 2026 · ${sections().length} sections</div><hr class="rule">
    ${sections().map((s,j) => {
      const [title,body]=s.split('\n')
      const i=state.items.find(i=>i.section===j+1)
      return `<h3>${esc(title)}</h3><p>${esc(body)}</p>${i?`<button class="link" data-item="${i.id}">Review ${esc(i.label.toLowerCase())} →</button>`:''}`
    }).join('')}
    <details><summary>Source fingerprint</summary><p class="code">SHA-256 ${state.policy.sha256}</p></details></article>`
}
function intro() {
  return `<section class="hero"><div><div class="tag">Full policy review &nbsp; / &nbsp; Local demo</div>
    <h1>Juniper Studio</h1>
    <p>Follow a workshop booking from privacy promise to browser evidence. Find discrepancies, change the studio’s settings and check your fixes.</p>
    </div>${$('#art').innerHTML}</section>
    <div class="intro">${doc()}<aside class="card pin">
      <h2>Start an assessment</h2>
      <ol class="steps">
        <li><h3>Read the notice</h3><p>Look for promises about booking, optional features and data use.</p></li>
        <li><h3>Test the commitments</h3><p>Inspect each quote and run the supported browser checks.</p></li>
        <li><h3>Correct and verify</h3><p>Retest changes and export the evidence for your review.</p></li>
      </ol>
      <button class="primary full" data-step="extract">Extract commitments &nbsp; →</button>
      <p class="small">Offline rules · Synthetic guests only</p>
      <hr class="rule"><p class="small">This review is separate from the six receipt cases. No messages, payments or outside requests are sent.</p>
    </aside></div>`
}
function queue() {
  const s=state.summary
  return `<aside>
    <div class="row"><h3>Review progress</h3><small>${s.extracted-s.pending} of ${s.extracted}</small></div>
    <progress max="${s.extracted}" value="${s.extracted-s.pending}" aria-label="Commitments reviewed"></progress>
    <label class="picker">Choose a commitment
      <select id="pick">${ordered().map(i=>`<option value="${i.id}" ${i.id===itemId?'selected':''}>${esc(i.label)} · ${stages[i.stage]}</option>`).join('')}</select>
    </label>
    ${[true,false].map(active=>{
      const items=state.items.filter(i=>!!i.feature===active)
      return `<div class="tiny">${active?'Browser tests':'Other evidence'} · ${items.length}</div>
        <div class="group">${items.map(i=>`<button data-item="${i.id}" class="queue ${done(i)?'done':''}" ${itemId===i.id?'aria-current="step"':''}>
          <span class="number">${done(i)?'✓':pad(i.section)}</span><span>${esc(i.label)}<small>${stages[i.stage]}</small></span></button>`).join('')}</div>`
    }).join('')}
    <hr class="rule"><p class="small">Saved after each step. All tabs share this local review while the server runs.</p>
    <button class="link" data-open>Restart full review</button>
  </aside>`
}
function quote(i) {
  const [title,body]=sections()[i.section-1].split('\n')
  const q=i.source.exact_text
  return `<div class="quote"><div class="tag">${esc(title)}</div><blockquote>“${esc(q)}”</blockquote>
    <details><summary>Read in context</summary><p>${esc(body).replace(esc(q),'<strong>'+esc(q)+'</strong>')}</p>
    <p>Rules extraction · Characters ${i.source.start}–${i.source.end} · ${esc(i.extraction.modality)}</p></details></div>`
}
function fact(row) {
  let evidence
  if (row.cookies) {
    evidence=`<p>Cookies &nbsp; ${codes(row.cookies)}</p><small>Browser preference · ${esc(row.choice)}</small>`
  } else if (!row.posted) {
    evidence='<p>No enrollment request observed.</p><small>Booking step completed · No receiver event</small>'
  } else {
    evidence=`<div class="meta"><span>POST /${esc(row.endpoint)}</span><span>HTTP ${row.status} · ${row.status>=200&&row.status<300?'Succeeded':'Failed'}</span></div>
      <p>Browser sent &nbsp; ${codes(row.sent)}</p><p>Server received &nbsp; ${codes(row.received)}</p>
      <small>Field names and SHA-256 matched · ${esc(row.received_at)}</small>
      ${row.wire?`<details><summary>Network evidence</summary><p class="small">Exact synthetic request body</p>
      <pre class="code">${esc(row.wire)}</pre><p class="small">Browser and receiver SHA-256</p><p class="code">${esc(row.digest)}</p></details>`:''}`
  }
  return `<div class="fact"><h3>${esc(row.step)}</h3>${evidence}</div>`
}
function historyRun(run, i) {
  const change=i.changes[run.revision-1]
  return `<article><div class="row"><h3>${phases[run.phase]} · ${run.revision?'Revision '+run.revision:'Original settings'}</h3></div>
    ${change?`<p>${esc(i.options[change.from])} → <b>${esc(i.options[change.to])}</b></p>`:''}
    ${run.rows.map(fact).join('')}
    ${!run.rows.length||run.failed?'<p class="notice warn">The capture was incomplete. Check Chromium and repeat the test.</p>':''}
    <small>Chromium ${esc(run.browser)} · ${esc(new Date(run.started).toLocaleString())} · Run ${run.id.slice(0,8)}</small>
    ${run.verdict?`<div class="finding ${run.verdict}"><b>${findings[run.verdict]}</b> · ${esc(run.reason)}</div>`:''}</article>`
}
function comparison(i) {
  if (!i.decision || i.runs.length<2) return ''
  const original=i.runs[0], recent=i.runs.at(-1)
  const value=row=>{
    if (!row) return 'Unavailable'
    if (row.cookies) return row.cookies.includes(i.feature==='advertising'?'juniper_ads':'juniper_analytics')?'Present':'Absent'
    return row.posted ? row.received.map(esc).join(', ') : 'No POST'
  }
  const steps=[...new Set([original,recent].flatMap(r=>r.rows.map(row=>row.step)))]
  return steps.length?`<table class="comparison"><thead><tr><th>${i.feature==='advertising'?'juniper_ads':i.feature==='withdrawal'?'juniper_analytics':'Received fields'}</th><th>Original</th><th>Latest</th></tr></thead>
    <tbody>${steps.map(step=>`<tr><td>${esc(step)}</td>${[original,recent].map(run=>`<td>${value(run.rows.find(r=>r.step===step))}</td>`).join('')}</tr>`).join('')}</tbody></table>`:''
}
function evidence(i) {
  if (!i.runs.length) return ''
  const original=i.runs[0]
  const latest=i.runs.at(-1)
  return `<section class="card"><h2>Browser evidence</h2>
    <p>${esc(i.plan)}</p>${comparison(i)}<hr class="rule">
    ${historyRun(latest,i)}
    ${i.runs.length>1?`<details><summary>Earlier runs (${i.runs.length-1})</summary>${i.runs.slice(0,-1).map(r=>historyRun(r,i)).join('')}</details>`:''}
    ${i.decision?`<hr class="rule"><p class="small">Your first finding · ${findings[i.decision.verdict]} &nbsp; / &nbsp; Original test · ${findings[original.verdict]}</p>`:''}
    </section>`
}
const retry='<button type="button" data-step="retry">Repeat test</button>'
const refer='<button type="button" data-step="refer">Flag for follow-up</button>'
const choices=options=>options.map(([v,label])=>`<label class="choice"><input type="radio" required name="choice" value="${v}">${label}</label>`).join('')
function task(i) {
  switch(i.stage) {
    case 'outside': return `<h2>Additional evidence needed</h2><p>${esc(i.plan)}</p>
      <p>This statement has no browser test in the demo. Keep it open in your report.</p>
      <div class="actions"><button class="primary" data-step="refer">Record for follow-up</button></div>`
    case 'ready': return `<h2>Review the proposed test</h2><p>${esc(i.plan)}</p>
      <form data-action="run"><label class="choice"><input type="checkbox" required>I agree this test addresses the quoted commitment within the stated scope.</label>
      <div class="actions"><button class="primary">Run browser test →</button>${refer}</div></form>
      <p class="small">Local Chromium · Fresh test data · No production traffic</p>`
    case 'inspect': return `<h2>What did you find?</h2><p>Compare the observations with the quote. Your first decision is saved before the automated finding appears.</p>
      <form data-action="decide">${choices([['consistent','Consistent in this test'],['discrepancy','Discrepancy'],['inconclusive','Inconclusive']])}
      <div class="actions"><button class="primary">Record finding</button>${retry}</div></form>`
    case 'repair': return `<h2>Correct the workshop setting</h2><p>Change the simulated site, then run the same workflow again.</p>
      <form data-action="change"><label>${esc(i.setting_label)}
      <select name="choice" required><option value="">Current · ${esc(i.options[i.setting])}</option>
      ${Object.entries(i.options).filter(([k])=>k!==i.setting).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join('')}</select></label>
      <div class="actions"><button class="primary">Apply change and retest</button>${retry}</div></form>`
    case 'retry': return `<h2>Evidence is incomplete</h2><p>Repeat the measurement or keep this commitment open for follow-up.</p><div class="actions">${retry}${refer}</div>`
    case 'verify': return `<h2>Verify ${i.changes.length?'the correction':'the observation'}</h2>
      <p>Use a fresh Chromium process with the same settings. Review the new evidence before confirming.</p>
      <div class="actions"><button class="primary" data-step="verify">Verify in fresh browser</button></div>`
    case 'confirm': return `<h2>Confirm the verification</h2>
      <p>Compare this fresh run with the earlier evidence. Your confirmation applies only to the observed test.</p>
      <form data-action="confirm">${choices([['confirmed','I confirm the latest evidence matches the commitment.'],['unconfirmed','I could not confirm this result.']])}
      <div class="actions"><button class="primary">Record verification</button></div></form>`
    default: return `<h2>${i.stage==='verified'?(i.changes.length?'Fix verified':'Observation verified'):'Follow-up needed'}</h2>
      <p>${i.stage==='verified'?'Your confirmation and the run history are saved in this assessment.':esc(i.plan)}</p>
      <div class="actions"><button class="primary" data-next>${next()?'Next commitment →':'View assessment report →'}</button></div>`
  }
}
function detail(i) {
  return `<div class="detail" id="detail" tabindex="-1"><div class="row"><h2>${esc(i.label)}</h2>${chip(i)}</div>
    ${quote(i)}${evidence(i)}<section class="card" id="task" tabindex="-1">${task(i)}</section></div>`
}
function report() {
  const s=state.summary
  const metrics=[['Browser tests run',s.tested+' / '+s.testable],['Fixes verified',s.verified_fixes],['Verified unchanged',s.verified_unchanged],['Follow-up needed',s.follow_up]]
  return `<div class="card"><div class="row"><h2>Juniper Studio assessment</h2><span class="chip">${s.pending?s.pending+' pending':'Review complete'}</span></div>
    <p>${esc(state.scope)}</p>
    <div class="cols">${metrics.map(([label,value])=>`<div class="fact">${label}<b class="metric">${value}</b></div>`).join('')}</div>
    <p class="small">${s.extracted} candidates · Offline rules · ${s.initial_discrepancies} initial ${s.initial_discrepancies===1?'discrepancy':'discrepancies'} revealed</p>
    <details><summary>Policy and run provenance</summary><p>${esc(state.policy.title)} · ${state.policy.effective}</p>
      <p class="code">${state.policy.sha256}</p><p class="small">Review ${state.session} · ${esc(state.created)}</p></details>
    <div class="actions"><a class="button primary" download href="${download()}">Download assessment JSON</a>
    <button id="print">Print report</button><button class="link" data-open>Restart full review</button></div></div>
    ${state.items.map(i=>`<article class="card"><div class="row"><h3>${pad(i.section)} · ${esc(i.label)}</h3>${chip(i)}</div>
    <p>“${esc(i.source.exact_text)}”</p><p>${esc(i.plan)}</p>
    ${comparison(i)}
    ${i.decision?`<p>Reviewer · ${findings[i.decision.verdict]} &nbsp; / &nbsp; Latest test · ${findings[i.runs.at(-1).verdict]}</p>`:''}
    ${i.changes.map(c=>`<p>${esc(i.options[c.from])} → ${esc(i.options[c.to])}</p>`).join('')}
    ${i.runs.length?`<details><summary>Evidence · ${i.runs.length} runs</summary>${i.runs.map(r=>historyRun(r,i)).join('')}</details>`:''}
    <button class="link" data-item="${i.id}">Open commitment →</button></article>`).join('')}`
}
function download() { return 'report.json?session='+state.session+'&version='+state.version }
function render() {
  const s=state.summary
  $('#export').hidden=!state.items.length
  $('#export').href=$('#save').href=download()
  if(!state.items.length) {
    app.innerHTML=intro()
  } else {
    if(!current()) itemId=(next()||ordered()[0]).id
    const tabs={notice:'Full notice',tests:'Commitments ('+s.extracted+')',report:'Report'}
    app.innerHTML=`<div class="row"><div><div class="tag">Full policy review · Local demo</div><h1 class="heading">Juniper Studio</h1></div>
      <span class="small">${s.testable} browser tests · ${s.extracted-s.testable} require other evidence</span></div>
      <nav class="switches" aria-label="Review pages">${Object.entries(tabs).map(([k,v])=>`<button data-tab="${k}" ${tab===k?'aria-current="page"':''}>${v}</button>`).join('')}</nav>
      ${tab==='notice'?doc():tab==='report'?report():`<div class="work">${queue()}${detail(current())}</div>`}`
  }
  history.replaceState({session:state.session,tab,itemId},'')
  document.querySelector('.queue[aria-current]')?.scrollIntoView({block:'nearest',inline:'nearest'})
}
function navigate(id,view='tests') {
  tab=view
  if(id) itemId=id
  render()
  window.scrollTo(0,0)
  if(id && innerWidth<=760) $('#detail')?.scrollIntoView()
}
async function send(action,choice='') {
  if(busy) return
  busy=true
  $('#message').hidden=true
  $('#status').textContent=['run','verify','change','retry'].includes(action)?'Running the workshop in fresh Chromium…':'Updating the review…'
  app.inert=true
  try {
    const res=await fetch('step',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({session:state.session,version:state.version,action,item:itemId||'',choice,confirmed:action==='run' && !!$('#task input:checked')})})
    if(!res.ok) throw Error(res.status)
    state=await res.json()
    if(action==='restart'||action==='extract') {
      itemId=null
      navigate(null)
    } else {
      render()
      const target=['decide','confirm','refer'].includes(action)?$('#task'):$('#detail')
      target?.scrollIntoView({block:'start'})
    }
  } catch(e) {
    $('#message').textContent=e.message==='429'?'This commitment has reached 50 runs. Export your review before starting a new one.':'Could not save this step. Another tab may have updated the review. Reload to see the latest saved state.'
    $('#message').hidden=false
  } finally {
    busy=false
    app.inert=false
    $('#status').textContent=''
  }
}
app.addEventListener('change',e=>{if(e.target.id==='pick') navigate(e.target.value)})
app.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b||busy) return
  if(b.dataset.step) send(b.dataset.step)
  if(b.dataset.item) navigate(b.dataset.item)
  if(b.dataset.tab) navigate(null,b.dataset.tab)
  if(b.hasAttribute('data-next')) next()?navigate(next().id):navigate(null,'report')
  if(b.hasAttribute('data-open')) $('#restart').showModal()
  if(b.id==='print') window.print()
})
app.addEventListener('submit',e=>{
  e.preventDefault()
  send(e.target.dataset.action,new FormData(e.target).get('choice')||'')
})
$('#cancel').onclick=()=>$('#restart').close()
$('#reset').onclick=()=>{$('#restart').close();send('restart','restart')}
fetch('state').then(r=>{if(!r.ok) throw Error();return r.json()}).then(data=>{
  state=data
  const saved=history.state?.session===state.session?history.state:{}
  tab=saved.tab||'tests'
  itemId=saved.itemId
  render()
}).catch(()=>{app.textContent='Cannot open the review. Check the local server and reload.'})
