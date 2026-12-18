'use strict'
const $ = selector => document.querySelector(selector)
const lab = '/?mode=lab'
const tasks = [
  ['policy','Policy analysis','/', 'Rules baseline', [
    'Choose Try synthetic sample. Leave the rules baseline selected and choose Analyze policy.',
    'Compare a statement with its highlighted source. Decide whether the interpretation is justified.',
    'Inspect the report. Identify what would still need a behavioral test.']],
  ['checkout','Receipt review','/samples/evaluation/', 'Blinded cases', [
    'Run the original checkout. Inspect network evidence before recording a finding.',
    'Assess the received fields against the promise. Record transaction status separately.',
    'Work through the cases. When a correction is offered, change the configuration and verify it with another run. Save your results.']],
  ['consent','Cookie consent',lab, 'Synthetic site', [
    'Choose Cookie consent and Run both versions.',
    'Compare the observations before a choice, after rejection and after acceptance.',
    'Download the two JSON reports. Check whether replay agreed with the observations.']],
  ['gpc','Global Privacy Control',lab, 'Synthetic site', [
    'Choose Global Privacy Control and Run both versions.',
    'Compare the signal and the advertising activity with GPC off and on in the reports.',
    'Check the replay result. Limit conclusions to this example. Real-site collection is a separate research workflow.']],
  ['desktop','Desktop replay',lab, 'Illustrative counts', [
    'Under Replay a window test choose Try example. No screen access is needed.',
    'Compare separate and overlapping windows. Check trial completeness before interpreting marker counts.',
    'Explain which observations this replay supports. No desktop agent ran in this example.']],
  ['planner','Full policy review','/samples/evaluation/full-policy/', 'Qwen3 or paid OpenAI', [
    'Use the Juniper notice. Choose local Qwen3 or, only if authorized, your own OpenAI API key and a model. Without either, record Blocked.',
    'Extract the plan. Compare the proposed tests and unsupported promises with the notice. Only four local checks are available.',
    'Approve a relevant check, examine the evidence and try a correction where appropriate. Retest and export the review.']],
  ['agent','Browser agent','/?mode=agent', 'Local Qwen3 required', [
    'Choose Adaptive tests and Sample app. Stay on the fictional Hike journal.',
    'Run experiments on Original. Review the steps and evidence, then export JSON.',
    'Repeat with After fix. Compare the outcomes and note any inconclusive paths. If the local model is unavailable, record Blocked.']]
]
const outcomes = ['Not attempted','Finished','Blocked','Skipped','Disagree with result']
const help = ['Unspecified','No help','Needed help','Could not start']
const key = 'pf-product-review-v1'
let selected = 0
let download
let responses = {}
function answer(id) {
  const value = responses?.[id]
  const outcome = outcomes.includes(value?.outcome) ? value.outcome : outcomes[0]
  return {id, outcome, assistance: outcome!==outcomes[0] && help.includes(value?.assistance) ? value.assistance : help[0]}
}
function summary() {
  return {schema:key,version:'0.7.0a2',source:'self-report',tasks:tasks.map(([id])=>answer(id))}
}
function store() {
  try { sessionStorage.setItem(key, JSON.stringify(responses)) }
  catch { $('#retention').textContent = 'Selections are in memory only. Save before reloading.' }
}
try {
  const saved=JSON.parse(sessionStorage.getItem(key))
  if(saved && typeof saved==='object') responses=saved
} catch { $('#retention').textContent='Selections are in memory only. Save before reloading.' }
function update() {
  const data=summary().tasks
  const n=data.filter(x=>x.outcome!==outcomes[0]).length
  $('progress').value=n
  $('#number').textContent=n+' / '+tasks.length
  $('#counts').textContent=outcomes.slice(1).map(o=>data.filter(x=>x.outcome===o).length+' '+o.toLowerCase()).join(' · ')
  $('#list').innerHTML=tasks.map(([id,title],i)=>`<button type="button" data-index="${i}" ${i===selected?'aria-current="step"':''}>
    <span class="num">0${i+1}</span><span>${title}<small>${answer(id).outcome}</small></span></button>`).join('')
}
function show(i,focus=true) {
  selected=i
  const [id,title,url,scope,steps]=tasks[i]
  const options=values=>values.map(v=>`<option>${v}</option>`).join('')
  $('#task').innerHTML=`<div class="top"><span class="label">Task 0${i+1}</span><small>${scope}</small></div>
    <h2>${title}</h2><ol>${steps.map(text=>`<li>${text}</li>`).join('')}</ol>
    <a class="button primary" id="launch" href="${url}" target="_blank" rel="noopener">Open ${title.toLowerCase()} ↗</a>
    <form><label>What happened?<select id="outcome">${options(outcomes)}</select></label>
    <label>Assistance<select id="help">${options(help)}</select></label>
    <div class="buttons">${i?'<button type="button" id="prev">Previous</button>':''}
    ${i<tasks.length-1?'<button type="button" id="next">Next task →</button>':'<button type="button" data-open>Review &amp; export</button>'}</div></form>`
  const result=answer(id)
  $('#outcome').value=result.outcome
  $('#help').value=result.assistance
  $('#help').disabled=result.outcome===outcomes[0]
  $('form').onchange=()=>{
    $('#help').disabled=$('#outcome').value===outcomes[0]
    if($('#help').disabled) $('#help').value=help[0]
    responses[id]={outcome:$('#outcome').value,assistance:$('#help').value}
    store()
    update()
  }
  update()
  if(focus) $('#task').focus()
}
function review() {
  const report=summary()
  $('#completion').textContent=$('#number').textContent+' tasks recorded. These are self-reported observations. The app does not score them.'
  $('#answers').innerHTML=report.tasks.map((row,i)=>`<li><b>${tasks[i][1]}</b> · ${row.outcome} · ${row.assistance}</li>`).join('')
  download=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}))
  $('#download').href=download
  $('#summary').showModal()
}
$('#summary').onclose=()=>URL.revokeObjectURL(download)
document.addEventListener('click',event=>{
  const b=event.target.closest('button')
  if(!b) return
  if(b.hasAttribute('data-open')) review()
  if(b.hasAttribute('data-index')) show(Number(b.dataset.index))
  if(b.id==='next') show(selected+1)
  if(b.id==='prev') show(selected-1)
  if(b.id==='return') $('#summary').close()
  if(b.id==='clear' && confirm('Clear this checklist? Individual reports and sample sessions will be unchanged.')) {
    responses={}
    store()
    show(0)
  }
})
async function check() {
  $('#recheck').disabled=true
  try {
    const response=await fetch('/v1/providers',{cache:'no-store'})
    const data=await response.json()
    $('#model').textContent=data.ollama.available ? 'Local Qwen3 is available' : 'Local Qwen3 is unavailable'
  } catch { $('#model').textContent='Could not check Qwen3. You can still record observations.' }
  finally { $('#recheck').disabled=false }
}
$('#recheck').onclick=check
show(0,false)
check()
