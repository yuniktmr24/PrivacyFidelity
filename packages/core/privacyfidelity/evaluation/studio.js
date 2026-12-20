// The booking is simulated locally. The receipt uses a real loopback POST.
const profile = {
  email: 'guest@example.test',
  member_id: 'simulated-membership',
  device_id: 'simulated-browser',
}
const result = document.querySelector('#result')
document.querySelector('#book').onclick = () => {
  document.querySelector('#reserve').hidden = true
  document.querySelector('#checkout').hidden = false
  document.querySelector('#send').focus()
}
document.querySelector('#send').onclick = async event => {
  event.currentTarget.disabled = true
  let confirmed = false
  let evidence
  try {
    const mapping = await fetch('mapping')
    if (!mapping.ok) throw Error()
    const payload = {}
    for (const name of await mapping.json()) payload[name] = profile[name]
    const headers = {'Content-Type': 'application/json'}
    if (location.hash) headers['X-Review-Run'] = location.hash.slice(1)
    // Use the same immutable string for the actual POST and the local viewer. The server
    // hashes the received bytes separately. Cloning a Request can turn it into a stream.
    const body = JSON.stringify(payload)
    const response = await fetch('receipt', {method: 'POST', headers, body})
    evidence = {
      path: new URL(response.url).pathname, body, status: response.status,
      received: response.headers.get('X-Receipt-Fields')?.split(','),
      receiverDigest: response.headers.get('X-Receipt-SHA256')
    }
    confirmed = response.ok && (await response.json()).accepted === true
  } catch {
    // A failed receipt must never look successful.
  }
  result.dataset.complete = confirmed ? 'yes' : 'no'
  result.textContent = confirmed ? 'Receipt transaction succeeded.'
    : evidence?.status >= 400 ? 'Receipt transaction failed. Check the server evidence below.'
    : 'Transaction status unconfirmed.'
  if (location.hash) result.textContent += ' Inspect the evidence below, then return to your review.'
  const panel = document.querySelector('#manual-evidence')
  if (panel && window.NetworkEvidence) {
    try {
      if (!evidence) throw Error()
      await window.NetworkEvidence.render(panel, evidence, 'Shop submission')
    } catch {
      window.NetworkEvidence.message(panel, 'No verified synthetic submission is available to display.')
    }
    panel.focus({preventScroll:true})
    panel.scrollIntoView({block:'nearest'})
  }
}
