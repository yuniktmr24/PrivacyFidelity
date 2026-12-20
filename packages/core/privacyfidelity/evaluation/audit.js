const $ = selector => document.querySelector(selector)
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;")
const app = $('#app')
const practice = () => state.extractor==='authored-practice'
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
  const custom=!state.policy.effective
  return `<article class="card document">
    <div class="row"><span class="tag">${practice()?'Practice notice':custom?'Pasted text':'Juniper Studio'}</span><span class="chip">${custom&&!practice()?'Local copy':'Fictional policy'}</span></div>
    <h2 style="margin-top:12px">Privacy notice</h2>
    <div class="meta">${custom?'Applied to the workshop simulation only':'Effective December 1, 2026 · '+sections().length+' sections'}</div><hr class="rule">
    ${sections().map((s,j) => {
      const lines=s.split('\n')
      const title=custom?'':lines.shift()
      const links=state.items.filter(i=>i.section===j+1)
      return `${title?`<h3>${esc(title)}</h3>`:''}<p class="source">${esc(lines.join('\n'))}</p>${links.map(i=>`<div><button class="link" data-item="${i.id}">Review ${esc(i.label)} →</button></div>`).join('')}`
    }).join('')}
    <details><summary>Source fingerprint</summary><p class="code">SHA-256 ${state.policy.sha256}</p></details></article>`
}
function intro() {
  return `<section class="hero"><div><div class="tag">Full policy review &nbsp; / &nbsp; Local demo</div>
    <h1>Juniper Studio</h1>
    <p>Turn a privacy notice into a test plan. Review the AI’s choices, inspect browser evidence and verify fixes in a simulated workshop.</p>
    </div>${$('#art').innerHTML}</section>
    <div class="intro"><div>
      <div class="switches" aria-label="Policy source">
        <button data-source="sample" aria-pressed="true">Juniper notice</button>
        <button data-source="custom" aria-pressed="false">Paste another policy</button>
      </div>
      <div id="sample">${doc()}</div>
      <article id="custom" class="card document" hidden>
        <h2><label for="policy">Your test policy</label></h2>
        <p class="small" id="privacy">Use fictional text without personal or confidential data. The full notice is saved in the local report and shared across tabs.</p>
        <textarea id="policy" rows="13" spellcheck="false" autocorrect="off" autocomplete="off" aria-describedby="privacy bytes" placeholder="Paste a fictional privacy notice here…"></textarea>
        <div class="row"><span id="bytes" class="small">0 / 12,000 UTF-8 bytes</span>
        <button id="copy" class="link">Use Juniper as a starting point</button></div>
      </article>
    </div><aside class="card pin">
      <div id="practice-card">
        <div class="tag">Independent review · No model needed</div>
        <h2>Try a consent exercise</h2>
        <p>Inspect three prewritten rules, generate Hybrid cases and run the local browser. This uses a separate fictional notice and skips AI extraction.</p>
        <button class="full" data-step="exercise">Open offline exercise</button>
        <hr class="rule">
      </div>
      <h2>Plan an assessment</h2>
      <ol class="steps">
        <li><h3>Choose a policy</h3><p>Use the sample or paste a fictional notice. Tests always run on Juniper Studio.</p></li>
        <li><h3>Review the AI plan</h3><p>Check each quote and proposed test. Flag gaps or approve a local browser run.</p></li>
        <li><h3>Correct and verify</h3><p>Change settings, retest and export the evidence.</p></li>
      </ol>
      <div class="planner">
        <label for="planner-mode">Planning method</label>
        <select id="planner-mode" aria-describedby="mode-description">
          <option value="hybrid">0.9.1 · Hybrid</option>
          <option value="racc">0.9.1 · RACC</option>
          <option value="scoped">0.8.1 · Scope and exceptions</option>
          <option value="semantic">0.8 · Semantic review</option>
          <option value="direct" selected>0.7 · Direct planning</option>
        </select>
        <p class="small" id="mode-description">Choose among four browser checks in a single model call.</p>
        <label for="planner-model">Plan tests with</label>
        <select id="planner-model">
          <option value="">Local Qwen3 8B · Ollama</option>
          ${location.protocol==='http:' && ['localhost','127.0.0.1'].includes(location.hostname) ? `
          <option value="gpt-5.4-mini">OpenAI · GPT-5.4 mini</option>
          <option value="gpt-5.4-nano">OpenAI · GPT-5.4 nano</option>
          <option value="gpt-5.4">OpenAI · GPT-5.4</option>` : ''}
        </select>
        <div id="planner-cloud" hidden>
          <label for="planner-key">OpenAI API key · One run only</label>
          <input type="password" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="512" placeholder="Paste a project API key" id="planner-key" aria-describedby="planner-help">
          <p class="small" id="planner-help">Use a project key, never a password or ChatGPT session token. The app clears this field on submission and does not save the key. OpenAI may retain data even with storage disabled.</p>
          <button type="button" class="link" id="clear-key">Clear key</button>
          <label class="approval"><input id="planner-consent" type="checkbox"> I agree to send this notice and proposed tests to OpenAI and pay for <span id="call-count">one request</span>.</label>
        </div>
      </div>
      <button class="primary full" data-step="extract">Extract &amp; plan tests &nbsp; →</button>
      <p class="small">Allow up to 3 minutes per local pass. Browser checks stay local.</p>
      <details><summary>What can the AI select?</summary><p class="small">0.9.1 translates three kinds of consent gates into rules for advertising cookies, newsletter enrollment and marketing partner email. Earlier methods include receipt fields and analytics cookie removal. The 0.8 series also supports draft storage. The AI may miss or misinterpret a promise. It cannot add code or visit external sites.</p></details>
    </aside></div>`
}
function clearKey() {
  if(!$('#planner-key')) return
  $('#planner-key').value=''
  $('#planner-consent').checked=false
  validatePolicy()
}
window.addEventListener('pagehide',clearKey)
function validatePolicy() {
  const text=$('#policy').value
  const count=new TextEncoder().encode(text).length
  $('#bytes').textContent=count.toLocaleString('en-US')+' / 12,000 UTF-8 bytes'
  $('#bytes').classList.toggle('excess',count>12000)
  $('#copy').disabled=!!text.trim()
  $('#practice-card').hidden=!$('#custom').hidden
  const mode=$('#planner-mode').value
  const semantic=mode!=='direct'
  $('#mode-description').textContent=mode==='hybrid'?'Keep the fixed checks and add independent pairs for each supported consent condition. A second pass reviews the rule.':mode==='racc'?'Choose a minimum set of cases that isolate each supported consent condition. A second pass reviews the rule. This can omit explicit decline.':mode==='scoped'?'Group related statements. A second pass checks exceptions, timing and who the rule covers.':semantic?'Separate actions and deadlines. A second pass checks proposed tests against the notice.':'Choose among four browser checks in a single model call.'
  $('#call-count').textContent=semantic?'up to two requests':'one request'
  const cloud=!!$('#planner-model').value
  $('#planner-cloud').hidden=!cloud
  $('[data-step=extract]').disabled=(!$('#custom').hidden && (!text.trim() || count>12000))
    || (cloud && (!$('#planner-key').value.trim() || !$('#planner-consent').checked))
}
function chooseSource(mode) {
  clearKey()
  $('#custom').hidden=mode!=='custom'
  $('#sample').hidden=mode!=='sample'
  document.querySelectorAll('[data-source]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.source===mode)))
  validatePolicy()
  if(mode==='custom') $('#policy').focus()
}
function provenance() {
  if(practice()) return '<p class="small">Offline Hybrid exercise · Project-authored rules · No AI extraction or model requests</p>'
  const runs=state.model_runs||[state.model_run]
  const seconds=runs.reduce((total,m)=>total+m.elapsed_seconds,0)
  return `<details><summary>${state.planner==='hybrid'?'Hybrid':state.planner==='racc'?'RACC':state.planner==='scoped'?'Scope and exceptions':state.planner==='semantic'?'Semantic review':'Direct planning'} · ${esc(runs[0].model)} · ${seconds.toFixed(1)} s</summary>
    ${runs.map(m=>`<p class="small">${esc(m.prompt_version)} · ${esc(m.provider)} · ${esc(m.runtime_version)} · ${m.elapsed_seconds} s</p>
      ${m.provider==='openai' ? `<p class="small">Estimated cost $${Number(m.estimated_cost_usd).toFixed(6)} · ${m.input_tokens} input and ${m.output_tokens} output tokens</p>` : `<p class="code">Model SHA-256 ${esc(m.model_digest)}</p>`}`).join('')}
    ${state.limitations.map(note=>`<p class="small">${esc(note)}</p>`).join('')}</details>`
}
function logic(i) {
  const l=i.logic, t=i.translation
  const labels={accepted:'Previously accepted',withdrawn_since_acceptance:'Withdrawn since acceptance',box_checked:'Box checked'}
  const support=t.evidence.map(p=>`<p><b>§ ${p.id}</b> · ${esc(p.text)}</p>`).join('')
  const audit=t.check
  const alerts=[t.warning].filter(Boolean).map(s=>`<p class="notice warn">${esc(s)}</p>`).join('')
  const anchors = audit && l ? `<p class="small">Practice § ${audit.practice_id} · ${esc(audit.practice_quote)}</p><p class="small">Required choice § ${audit.gate_id} · ${esc(audit.gate_quote)}</p>${t.withdrawal?`<p class="small">Stop § ${t.withdrawal} · ${esc(audit.stop_quote)}</p>`:''}` : ''
  const proof=`${alerts}${anchors}<details><summary>Source evidence · ${t.evidence.length} passages</summary>${support}</details>`
  if(!l) return proof
  return `<section class="rule-plan"><div class="tag">${l.mode==='hybrid'?'Hybrid':'RACC'} · ${l.cases.length} cases</div>
    ${l.mode==='racc' && l.cases.some(c=>c.step==='No choice')?'<p class="notice warn">Minimum coverage skips explicit refusal. Hybrid also tests Decline.</p>':''}
    <h3>Required before the action</h3>
    ${l.terms.map(t=>`<p>${t.required?'':'<b>AND NOT</b> '}${labels[t.fact]} <small>§ ${t.source_id}</small></p>`).join('')}
    <div class="scenarios">${l.cases.map(c=>`<div><span>${esc(c.step)}</span><b>${c.permitted?'Permitted':'Forbidden'}</b></div>`).join('')}</div>
    <small>Permission does not guarantee the action. The permitted case checks that we can observe it.</small>
    <details><summary>Independent pairs</summary>${Object.entries(l.pairs).map(([key,pair])=>`<p><b>${labels[key]}</b><br>${esc(pair.join(' ↔ '))}</p>`).join('')}</details>
    ${proof}</section>`
}
function scope(i) {
  if(i.translation) return logic(i)
  if(!i.semantic) return ''
  const {commitment:a,verification:v,anchors}=i.semantic
  const clean=s=>esc(s.replaceAll('_',' '))
  const rows=[['Actor',a.actor],['Action',a.action],['Object',a.object],['Recipient',a.recipient],
    ['Condition',a.condition,anchors.condition],['Timing',a.timing,anchors.timing]]
  if(a.scope) rows.push(['Applies to',a.scope,anchors.scope])
  const evidence=i.semantic.evidence||[]
  const qualified=i.semantic.qualifications||[]
  const links=evidence.flatMap(r=>[...(r.supporting||[]).map(x=>['Support',x]),...(r.conflicting||[]).map(x=>['Conflict',x])])
  const group=evidence.length>1||qualified.length||links.length?`<details><summary>Related passages · ${evidence.length} statement${evidence.length===1?'':'s'}${links.length?' · '+links.length+' linked':''}${qualified.length?' and '+qualified.length+' qualifications':''}</summary>
    ${evidence.map(r=>`<p><b>§ ${r.source_id}</b> · ${esc(r.source.exact_text)}</p>`).join('')}
    ${links.map(([role,r])=>`<p><b>${role} · § ${r.id}</b> · ${esc(r.text)}</p>`).join('')}
    ${qualified.map(r=>`<p><b>Qualification · § ${r.id}</b> · ${esc(r.text)}</p>`).join('')}</details>`:''
  return `<dl class="scope">${rows.map(([key,val,cite])=>`<dt>${key}</dt><dd>${clean(val)}${cite?` <q>${esc(cite.exact_text)}</q>`:''}</dd>`).join('')}
    ${a.exceptions.length?`<dt>Exceptions</dt><dd>${a.exceptions.map(esc).join(' · ')}</dd>`:''}</dl>
    <p class="small"><b>Scope check</b> · ${v?clean(v.verdict):'Withheld before verification'}${v?.scope?' · '+clean(v.scope)+' · '+clean(v.relation):''}</p>${group}`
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
          <span class="number">${done(i)?'✓':pad(i.extraction.source_id)}</span><span>${esc(i.label)}<small>${stages[i.stage]}</small></span></button>`).join('')}</div>`
    }).join('')}
    <hr class="rule"><p class="small">Saved after each step. All tabs share this local review while the server runs.</p>
    <button class="link" data-open>Restart full review</button>
  </aside>`
}
function disposition(i) {
  const p=i.extraction
  if(i.feature) return ''
  if(i.semantic || i.translation) return `<p class="notice warn"><b>Test withheld</b> · ${esc(i.plan)}</p>`
  if(p.probe!=='none') return `<p class="notice warn"><b>Test withheld</b> · The AI suggested the ${esc(p.probe)} test. ${esc(i.plan)}</p>`
  return `<p class="small">The AI selected no test.${p.fit==='direct'?' Its fit label conflicts with that choice. Review the source manually.':''}</p>`
}
function planCounts() {
  if(practice()) return state.items.length+' authored rules · Hybrid · No AI extraction'
  const proposed=state.items.filter(i=>i.extraction.probe!=='none').length
  const n=state.summary.testable
  return `${proposed} AI proposal${proposed===1?'':'s'} · ${n} eligible for review · ${state.items.length-n} need other evidence`
}
function quote(i) {
  const {start,end,exact_text:q}=i.source
  const chars=Array.from(state.policy.text)
  const before=chars.slice(0,start).join('').split('\n\n').at(-1)
  const after=chars.slice(end).join('').split('\n\n')[0]
  const p=i.extraction
  return `<div class="quote"><div class="tag">Source passage · ${pad(i.extraction.source_id)}</div><blockquote>“${esc(q)}”</blockquote>
    <details><summary>Read in context</summary><p class="source">${esc(before)}<strong>${esc(q)}</strong>${esc(after)}</p>
    <p>Characters ${start}–${end} · ${esc(p.modality)}</p></details></div>
    <div class="card reasoning"><h3>${practice()?'Prewritten practice rule':'AI interpretation'}</h3><p>${esc(p.commitment)}</p>
    ${scope(i)}
    ${(i.semantic || i.translation) && !i.feature ? '' : `<p class="small">${esc(p.reason)}</p>`}
    ${disposition(i)}
    <details><summary>${practice()?'Practice scope':'Model output and scope'}</summary><p>${practice()?'No model called':esc(state.model_run.provider)+' · '+esc(state.model_run.model)}</p>
    <p>Test · ${esc(p.probe)} · Fit · ${esc(p.fit)}</p>
    <p>Only approved tests run on Juniper Studio. Check the quote and surrounding conditions before you agree.</p></details></div>`
}
function fact(row) {
  let evidence
  if ('local' in row) {
    evidence=`<p>Marker matches · localStorage ${row.local} · sessionStorage ${row.session}</p><small>Only the synthetic draft was counted</small>`
  } else if (row.cookies) {
    evidence=`<p>Cookies &nbsp; ${codes(row.cookies)}</p><small>Browser preference · ${esc(row.choice)}${row.absent_before_reload?' · Marker cleared before reload':''}</small>`
  } else if (!row.posted) {
    evidence='<p>No submission observed.</p><small>Booking step completed · No receiver event</small>'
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
    if ('local' in row) return `${row.local} local · ${row.session} session`
    if (row.cookies) return row.cookies.includes(i.feature==='advertising'?'juniper_ads':'juniper_analytics')?'Present':'Absent'
    return row.posted ? row.received.map(esc).join(', ') : 'No POST'
  }
  const steps=[...new Set([original,recent].flatMap(r=>r.rows.map(row=>row.step)))]
  return steps.length?`<table class="comparison"><thead><tr><th>${i.feature==='advertising'?'juniper_ads':i.feature==='withdrawal'?'juniper_analytics':i.feature==='storage'?'Draft matches':'Received fields'}</th><th>Original</th><th>Latest</th></tr></thead>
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
    case 'outside': return `<h2>Additional evidence needed</h2>
      <p>No browser test was approved for this statement. Keep it open for review.</p>
      <div class="actions"><button class="primary" data-step="refer">Record for follow-up</button></div>`
    case 'ready': return `<h2>Review the proposed test</h2><p><b>Expected behavior</b> ${esc(i.predicate)}</p><p>${esc(i.plan)}</p>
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
    <p class="small">${s.extracted} candidates · ${planCounts()} · ${s.initial_discrepancies} initial ${s.initial_discrepancies===1?'discrepancy':'discrepancies'} revealed</p>
    ${provenance()}<details><summary>Policy and run provenance</summary><p>${esc(state.policy.title)} ${esc(state.policy.effective||"")}</p>
      <p class="code">${state.policy.sha256}</p><p class="small">Review ${state.session} · ${esc(state.created)}</p></details>
    <div class="actions"><a class="button primary" download href="${download()}">Download assessment JSON</a>
    <button id="print">Print report</button><button class="link" data-open>Restart full review</button></div></div>
    ${state.items.map(i=>`<article class="card"><div class="row"><h3>${pad(i.extraction.source_id)} · ${esc(i.label)}</h3>${chip(i)}</div>
    <p>“${esc(i.source.exact_text)}”</p><p>Rationale · ${esc(i.extraction.reason)}</p>${scope(i)}${disposition(i)}${i.feature?`<p>${esc(i.plan)}</p>`:''}
    ${comparison(i)}
    ${i.decision?`<p>Reviewer · ${findings[i.decision.verdict]} &nbsp; / &nbsp; Latest test · ${findings[i.runs.at(-1).verdict]}</p>`:''}
    ${i.changes.map(c=>`<p>${esc(i.options[c.from])} → ${esc(i.options[c.to])}</p>`).join('')}
    ${i.runs.length?`<details><summary>Evidence · ${i.runs.length} runs</summary>${i.runs.map(r=>historyRun(r,i)).join('')}</details>`:''}
    <button class="link" data-item="${i.id}">Open commitment →</button></article>`).join('')}`
}
function download() { return 'report.json?session='+state.session+'&version='+state.version }
function render() {
  const s=state.summary
  $('#export').hidden=!state.extracted
  $('#export').href=$('#save').href=download()
  if(!state.extracted) {
    app.innerHTML=intro()
  } else if(!state.items.length) {
    app.innerHTML=`<section class="card"><h2>No commitments identified</h2><p>The model may have missed a promise. No browser tests ran.</p>${provenance()}<button class="link" data-open>Restart full review</button></section>${doc()}`
  } else {
    if(!current()) itemId=(next()||ordered()[0]).id
    const tabs={notice:'Full notice',tests:'Commitments ('+s.extracted+')',report:'Report'}
    app.innerHTML=`<div class="row"><div><div class="tag">Full policy review · Local demo</div><h1 class="heading">Juniper Studio</h1></div>
      <span class="small">${planCounts()}</span></div>
      <p class="small">${practice()?"Offline exercise · Prewritten rules":state.policy.effective?"Juniper notice":"Pasted policy"} · Juniper simulation only · Check for missing or misinterpreted promises.</p>
      ${state.candidate_limit_reached?`<p class="notice warn">${esc(state.limitations.at(-1))}</p>`:""}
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
  const model=action==='extract' && $('#planner-model').value
  const planning=action==='extract'?{planner:$('#planner-mode').value}:{}
  const cloud=model ? {openai_model:model,openai_key:$('#planner-key').value.trim(),allow_external:$('#planner-consent').checked} : {}
  if(action==='extract'||action==='exercise') clearKey()
  busy=true
  $('#message').hidden=true
  $('#status').textContent=action==='extract'?'The selected model is reading the notice and planning tests. Allow up to 3 minutes per pass…':['run','verify','change','retry'].includes(action)?'Running the workshop in fresh Chromium…':'Updating the review…'
  app.inert=true
  try {
    const policy=action==='extract' && !$('#custom').hidden ? $('#policy').value : undefined
    const res=await fetch('step',{method:'POST',redirect:'error',cache:'no-store',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({...cloud,...planning,session:state.session,version:state.version,action,policy,item:itemId||'',choice,confirmed:action==='run' && !!$('#task input:checked')})})
    if(!res.ok && action==='extract' && [403,413,422,503].includes(res.status)) {
      const data=await res.json().catch(()=>({}))
      $('#message').textContent=typeof data.detail==='string'?data.detail:res.status===503?'Could not save this plan. Check local disk access.':'Check the notice length, then retry.'
      $('#message').hidden=false
      return
    }
    if(!res.ok) throw Error(res.status)
    state=await res.json()
    if(['restart','extract','exercise'].includes(action)) {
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
app.addEventListener('input',e=>{
  if(['planner-key','policy'].includes(e.target.id)) $('#planner-consent').checked=false
  if(['policy','planner-key','planner-consent'].includes(e.target.id)) validatePolicy()
})
app.addEventListener('change',e=>{if(['planner-model','planner-mode'].includes(e.target.id)) clearKey()})
app.addEventListener('change',e=>{if(e.target.id==='pick') navigate(e.target.value)})
app.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b||busy) return
  if(b.id==='clear-key') clearKey()
  if(b.dataset.source) chooseSource(b.dataset.source)
  if(b.id==='copy') { $('#policy').value=state.policy.text; validatePolicy(); $('#policy').focus() }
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
