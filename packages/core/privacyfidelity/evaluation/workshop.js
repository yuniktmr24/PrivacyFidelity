// The synthetic shop owns booking and cookie behavior. No test verdicts here.
const guest = {email: 'guest@example.test', member_id: 'simulated-membership', device_id: 'simulated-browser'}
const byId = name => document.getElementById(name)
function update(choice) {
  localStorage.setItem('choice', choice)
  byId('choice').textContent = choice
  const allowed = choice === 'Accepted'
  const ads = allowed || (settings.advertising === 'declined' && choice === 'Declined') ||
    (settings.advertising === 'revoked' && choice === 'Withdrawn') || settings.advertising === 'arrival' ||
    (settings.advertising === 'until_rejected' && choice === 'Unset')
  document.cookie = ads ? 'juniper_ads=sample; SameSite=Strict' : 'juniper_ads=; Max-Age=0'
  if (allowed) document.cookie = 'juniper_analytics=sample; SameSite=Strict'
  else if (settings.withdrawal === 'clear') document.cookie = 'juniper_analytics=; Max-Age=0'
}
byId('accept').onclick = () => update('Accepted')
byId('withdraw').onclick = () => update('Withdrawn')
byId('decline').onclick = () => update('Declined')
async function submit(endpoint, fields) {
  const response = await fetch(endpoint, {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(fields)})
  await response.text()
  document.body.dataset.finished = 'yes'
}
byId('receipt').onclick = () => {
  const fields = {email:guest.email}
  if (settings.receipt === 'device') fields.device_id = guest.device_id
  if (settings.receipt === 'member') fields.member_id = guest.member_id
  return submit('receipt', fields)
}
byId('newsletter').onclick = () => {
  if (byId('join').checked || settings.newsletter === 'automatic')
    return submit('newsletter', {email:guest.email})
  document.body.dataset.finished = 'yes'
}
update(localStorage.getItem('choice') || 'Unset')
document.body.dataset.ready = 'yes'

byId('save').onclick = () => {
  const store = settings.storage === 'local' ? localStorage : sessionStorage
  store.setItem('draft', byId('draft').value)
  document.body.dataset.saved = 'yes'
}
byId('partner').onclick = async () => {
  const choice = byId('choice').textContent
  if (settings.partner === 'always' || choice === 'Accepted' ||
      (settings.partner === 'declined' && choice === 'Declined') ||
      (settings.partner === 'revoked' && choice === 'Withdrawn') ||
      (settings.partner === 'unset' && choice === 'Unset')) {
    const response = await fetch(partnerURL, {method:'POST', headers:{'Content-Type':'text/plain'},
      body:JSON.stringify({email:guest.email})})
    await response.text()
  }
  document.body.dataset.finished = 'yes'
}
