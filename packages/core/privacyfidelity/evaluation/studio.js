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
  try {
    const mapping = await fetch('mapping')
    if (!mapping.ok) throw Error()
    const payload = {}
    for (const name of await mapping.json()) payload[name] = profile[name]
    const headers = {'Content-Type': 'application/json'}
    if (location.hash) headers['X-Review-Run'] = location.hash.slice(1)
    const response = await fetch('receipt', {
      method: 'POST', headers, body: JSON.stringify(payload)
    })
    confirmed = response.ok && (await response.json()).accepted === true
  } catch {
    // A failed receipt must never look successful.
  }
  result.dataset.complete = confirmed ? 'yes' : 'no'
  result.textContent = confirmed ? 'Receipt request received.' : 'Receipt request unconfirmed.'
  if (location.hash) result.textContent += ' Return to your review to record your check.'
}
