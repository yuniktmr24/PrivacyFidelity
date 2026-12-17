const $ = selector => document.querySelector(selector)
const view = $('#view')
// The standalone reviewer has no policy workspace to return to.
const inWorkspace = location.pathname !== '/'
$('.workspace-nav').hidden = !inWorkspace
const verdicts = {
  consistent_under_tested_conditions: 'Consistent in this test',
  contradicted: 'Discrepancy',
  inconclusive: 'Inconclusive'
}
let session, index = 0
const pad = n => String(n).padStart(2, '0')
const fields = names => names.map(name => '<code>' + name + '</code>').join(' ') || 'None observed'
const complete = c => c.stage === 'done'
const firstOpen = () => session.cases.findIndex(c => !complete(c))
const choices = names => names.filter(n => n !== 'email').map(n =>
  `<label><input type="checkbox" name="fields" value="${n}"><code>${n}</code></label>`
).join('')

function heading(trial) {
  return `<div class="row"><span class="eyebrow">Case ${pad(index + 1)} &nbsp; / &nbsp; Receipt review</span>
    <span class="small">${trial.id}</span></div>
    <h1>Juniper Studio</h1>
    <div class="card policy">
    <div><div class="eyebrow">Receipt policy</div><blockquote>“${session.policy.quote}”</blockquote></div>
    <svg viewBox="0 0 155 126" aria-hidden="true">
    <circle cx="107" cy="53" r="38" fill="#e7b478"/>
    <path d="M52 71Q39 35 83 6M51 60Q43 45 23 37" stroke="#9fc9ae" fill="none" stroke-width="2"/>
    <path d="M55 39Q43 7 87 5Q78 36 55 39M46 52Q15 61 9 24Q37 24 46 52" fill="#7fb297"/>
    <path d="M35 63H64V76Q92 95 70 126H29Q5 95 35 76Z" fill="#ce7950"/>
    <path d="M22 96Q46 106 78 96M21 103Q48 113 79 103" stroke="#f7dab0" stroke-width="3" fill="none"/>
    <circle cx="125" cy="104" r="12" fill="none" stroke="#f5d9b6" stroke-width="6"/>
    <path d="M71 91H122Q124 114 111 126H82Q70 116 71 91" fill="#f5d9b6"/>
    <ellipse cx="96" cy="91" rx="25.5" ry="4" fill="#966048"/></svg></div>`
}

function start() {
  return `<form class="card" id="start">
    <h2>Investigate the checkout</h2>
    <ol class="steps">
      <li><h3>Run a sample booking</h3><p>A fresh browser will reserve a workshop seat and request a receipt for a fictional guest.</p></li>
      <li><h3>Assess the evidence</h3><p>Compare the sent and received fields with the policy. Record your finding before seeing the tool’s verdict.</p></li>
      <li><h3>Verify any correction</h3><p>If there’s a discrepancy, edit the receipt fields and test the revised checkout.</p></li>
    </ol>
    <label class="choice"><input type="checkbox" required name="confirmed">I confirm this policy allows only email in the receipt request.</label>
    <div class="actions"><button class="primary">Run checkout &nbsp; →</button><span class="small">Local simulation · No email is sent</span></div>
    </form>`
}

function checkout(trial, run) {
  const active = trial.stage === 'verify' && run === trial.attempts.at(-1)
  return 'studio/' + trial.id + '/' + run.revision + '/' + (active ? '#' + run.run_id : '')
}

function evidence(trial, run, i) {
  const change = trial.changes.find(c => c.revision === run.revision)
  const status = {succeeded:'Succeeded', failed:'Failed', unconfirmed:'Unconfirmed'}[run.transaction_status]
  const proof = run.receipt_verified ? (run.legacy_fields_only ? 'Verified by field names only' : 'Verified · Fields and bytes match') : 'Unverified'
  return `<section class="card"><div class="row"><h2>Run ${i + 1} · ${run.revision ? 'Revision ' + run.revision : 'Original checkout'}</h2>
    <a href="${checkout(trial,run)}" target="_blank" rel="noopener">Open checkout ↗</a></div>
    <dl>${change ? '<div><dt>Removed in revision</dt><dd>' + fields(change.removed) + '</dd></div>' : ''}
    <div><dt>Browser sent</dt><dd>${fields(run.sent)}</dd></div>
    <div><dt>Server reported</dt><dd>${run.received.length ? fields(run.received) : 'No field confirmation'}</dd></div>
    <div><dt>Server receipt</dt><dd><span class="chip ${run.receipt_verified ? '' : 'warn'}">${proof}</span></dd></div>
    <div><dt>Transaction status</dt><dd><span class="chip ${run.transaction_status === 'succeeded' ? '' : 'warn'}">${status || 'Earlier protocol'}</span> ${run.status ? 'HTTP ' + run.status : 'No response'}</dd></div>
    ${run.finding ? `<div><dt>Privacy finding</dt><dd><span class="chip ${run.finding.verdict === 'consistent_under_tested_conditions' ? '' : 'warn'}">${verdicts[run.finding.verdict]}</span>
    ${run.finding.unexpected_fields.length ? fields(run.finding.unexpected_fields) : ''}</dd></div>` : ''}
    </dl>${run.finding ? '<p class="small">' + run.finding.explanation + '</p>' : ''}
    <div data-network="${trial.id}/${run.run_id}"></div>
    <p class="small">Chromium ${run.browser} · ${new Date(run.at).toLocaleString()}</p></section>`
}

function decision(run) {
  return `<form class="card" id="decide">
    <h2>What is your privacy finding?</h2>
    <p>Compare the verified fields with the email-only policy, even if the transaction failed. Choose Inconclusive only when you cannot verify what the server received. Your first decision will be saved.</p>
    <div class="choices">${Object.entries(verdicts).map(([value, label]) =>
      `<label><input required type="radio" name="verdict" value="${value}">${label}</label>`
    ).join('')}</div>
    <div hidden id="extra"><h3>Which fields exceed the policy?</h3>
      <div class="choices">${choices(run.sent) || 'No additional fields were observed.'}</div></div>
    <div class="actions"><button class="primary">Record finding</button><button id="retry" type="button">Repeat checkout</button></div>
    </form>`
}

function outcome(trial, run) {
  const decided = trial.decision
  const note = `<p class="small">Your recorded finding · ${verdicts[decided.verdict]} ${decided.fields.length ? fields(decided.fields) : ''}</p>
    ${trial.prior_decision ? '<p class="small">You recorded this decision under the earlier rule. The privacy finding above now uses verified fields. Your original decision is preserved and excluded from the new score.</p>' : ''}`
  if (trial.stage === 'repair') return `<form class="card" id="repair">
    <h2>Edit receipt fields</h2>${note}
    <p>Choose the fields to remove from this checkout. Email is required. The new version will run in a fresh browser.</p>
    <div class="choices">${choices(run.sent)}</div>
    <button class="primary">Apply change &amp; retest</button></form>`
  if (trial.stage === 'retry') return `<div class="card"><h2>Fix unverified</h2>${note}
    <p>The revised receipt could not be verified. Check the evidence and try again.</p>
    <div class="actions"><button id="retry">Retest revision</button></div></div>`
  const finished = firstOpen() === -1
  if (trial.stage === 'verify') return `<form class="card" id="sign">
    <h2>Verify the revised checkout</h2>
    <p>Open the revised shop, reserve a seat and request a receipt. Check the new request body and server response under Network evidence in the shop, then return here.</p>
    <div class="actions"><a class="button" target="_blank" rel="noopener" href="${checkout(trial,run)}">Open revised shop ↗</a></div>
    <label class="choice"><input type="radio" required name="check" value="confirmed">I verified that the server received only email, regardless of transaction status.</label>
    <label class="choice"><input type="radio" required name="check" value="unconfirmed">I could not verify the fix.</label>
    <button class="primary">Record verification</button></form>`
  return `<section class="card"><h2>${trial.verified ? 'Fix verified' : trial.reviewer_check ? 'Fix unconfirmed' : 'Finding recorded'}</h2>
    ${note}${trial.verified ? `<div class="notice success">Original submission &nbsp; ${fields(trial.attempts.find(a => a.run_id === decided.run).sent)}<br>
    Verified submission &nbsp; ${fields(run.received)}<br>The revised request reached the server with only email. The transaction status is shown separately.</div>` : ''}
    ${finished ? '<p>All cases are complete. Export your review to keep the evidence and your original decisions.</p>' : ''}
    <div class="actions">${finished ? '<a class="button" href="review.json" download="review.json">Download completed review</a>'
      : '<button class="primary" id="next">Next open case →</button>'}</div></section>`
}

function render() {
  const trial = session.cases[index]
  const done = session.cases.filter(complete).length
  $('#counter').textContent = done + ' of ' + session.cases.length
  $('#progress').max = session.cases.length
  $('#progress').value = done
  $('#cases').innerHTML = session.cases.map((c, i) =>
    `<button data-index="${i}" ${i===index ? 'aria-current="step"' : ''} class="${complete(c) ? 'done' : ''}" aria-label="Case ${i+1}, ${complete(c) ? 'reviewed' : c.stage}">
    <span class="dot">${complete(c) ? '✓' : ''}</span><span><span class="title">Case </span>${pad(i+1)}</span>
    <small>${complete(c) ? 'Done' : c.stage !== 'new' ? 'Started' : ''}</small></button>`
  ).join('')
  const run = trial.attempts.at(-1)
  let content = heading(trial)
  if (!run) content += start()
  else {
    content += evidence(trial, run, trial.attempts.length-1)
    content += trial.decision ? outcome(trial,run) : decision(run)
    if (trial.attempts.length > 1) {
      content += `<details><summary>Earlier runs (${trial.attempts.length-1})</summary>${trial.attempts.slice(0,-1).map((a,i) => evidence(trial,a,i)).join('')}</details>`
    }
  }
  view.innerHTML = content
  history.replaceState({session:session.session, caseId:trial.id}, '')
  if (inWorkspace) {
    // Only an opaque case pointer, scoped to this tab. No evidence or policy input.
    try { sessionStorage.setItem('pf.sample.case', trial.id) } catch { /* Storage disabled */ }
  }
  document.querySelectorAll('a[download]').forEach(link => {
    link.href = 'review.json?session_id=' + session.session
    link.download = 'review-' + session.session.slice(0, 10) + '.json'
  })
  view.querySelectorAll('[data-network]').forEach((el, i) => {
    if (window.NetworkEvidence) {
      const load = () => window.NetworkEvidence.load(el, el.dataset.network, i === 0 && trial.stage === 'inspect')
      const history = el.closest('details')
      if (history) history.addEventListener('toggle', load, {once:true})
      else load()
    }
  })
  $('#next')?.addEventListener('click', () => switchCase(firstOpen()))
  $('#retry')?.addEventListener('click', () => send({action:'retry'}))
  $('#decide')?.addEventListener('change', event => {
    if (event.target.name === 'verdict') $('#extra').hidden = event.target.value !== 'contradicted'
  })
  view.querySelector('form')?.addEventListener('submit', event => {
    event.preventDefault()
    const form = event.target
    const data = new FormData(form)
    const payload = {action:form.id}
    if (form.id === 'start') payload.confirmed = data.has('confirmed')
    if (form.id === 'decide') payload.verdict = data.get('verdict')
    if (form.id === 'sign') payload.check = data.get('check')
    if (form.id === 'repair' || payload.verdict === 'contradicted') {
      payload.fields = data.getAll('fields')
      if (!payload.fields.length) return warn('Select at least one observed extra field or reconsider your finding.')
    }
    send(payload)
  })
}

function switchCase(i) {
  $('#error').hidden = true
  index = i
  render()
  view.focus({preventScroll:true})
  window.scrollTo(0,0)
}
function warn(message) {
  $('#error').textContent = message
  $('#error').hidden = false
  $('#error').scrollIntoView({block:'nearest'})
}
async function send(payload) {
  if ($('#busy').textContent) return
  const trial = session.cases[index]
  payload.previous = trial.attempts.at(-1)?.run_id ?? null
  $('#busy').textContent = ['decide','sign'].includes(payload.action) ? 'Recording your finding…' : 'Checking the receipt in a fresh browser…'
  $('#error').hidden = true
  document.querySelectorAll('button,input').forEach(el => el.disabled = true)
  try {
    const response = await fetch('cases/' + trial.id, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
    if (payload.action === 'sign' && response.status === 409)
      return warn('A matching receipt is required. Submit in the revised shop first, or record that you could not verify the fix.')
    if (!response.ok) throw Error()
    session = await response.json()
    switchCase(index)
  } catch {
    warn('The step could not be confirmed. Reload this page to check the saved state before retrying.')
  } finally {
    $('#busy').textContent = ''
    document.querySelectorAll('button,input').forEach(el => el.disabled = false)
  }
}
$('#cases').onclick = event => {
  const button = event.target.closest('button')
  if (button && !button.disabled) switchCase(Number(button.dataset.index))
}
const restartDialog = $('#restart-dialog')
$('#restart').onclick = () => {
  $('#restart-progress').textContent = $('#counter').textContent + ' cases complete'
  restartDialog.showModal()
}
$('#cancel-restart').onclick = () => restartDialog.close()
$('#confirm-restart').onclick = async () => {
  if (!restartDialog.open || $('#busy').textContent) return
  restartDialog.close()
  $('#busy').textContent = 'Starting a new evaluation…'
  document.querySelectorAll('button,input').forEach(el => el.disabled = true)
  try {
    const response = await fetch('restart', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({session_id:session.session, confirm:'restart'})
    })
    if (!response.ok) throw Error()
    session = await response.json()
    switchCase(0)
  } catch {
    warn('The restart could not be confirmed. Reload to see the active session. Earlier saved results are still on this computer.')
  } finally {
    $('#busy').textContent = ''
    document.querySelectorAll('button,input').forEach(el => el.disabled = false)
  }
}
fetch('review.json').then(r => {
  if (!r.ok) throw Error()
  return r.json()
}).then(data => {
  session = data
  const saved = history.state
  let caseId = saved?.session === session.session ? saved.caseId : null
  if (inWorkspace && !caseId) {
    try { caseId = sessionStorage.getItem('pf.sample.case') } catch { /* Storage disabled */ }
  }
  const selected = session.cases.findIndex(c => c.id === caseId)
  index = selected >= 0 ? selected : Math.max(0, firstOpen())
  render()
  $('#restart').disabled = false
}).catch(() => warn('Cannot load this session. Check that the local server is running.'))
