// The panel receives only the synthetic receipt body and two selected response headers.
// Keep it separate from the saved review and never insert a traffic value as HTML.
window.NetworkEvidence = (() => {
  // This script lives in the same assets directory for both dashboard and checkout.
  const rootPath = new URL('../', document.currentScript.src).pathname
  const allowed = new Map([
    ['email', 'guest@example.test'],
    ['member_id', 'simulated-membership'],
    ['device_id', 'simulated-browser'],
  ])
  const validDigest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
  function message(root, text) {
    root.hidden = false
    root.className = 'net-note'
    root.textContent = text
  }

  async function render(root, data, source) {
    const payload = JSON.parse(data.body)
    const names = Object.keys(payload).sort()
    if (!names.includes('email') || !names.every(k => allowed.has(k) && allowed.get(k) === payload[k])
      || JSON.stringify(payload) !== data.body || !data.path.startsWith(rootPath)
      || !/^studio\/[0-9a-f]{12}\/\d+\/receipt$/.test(data.path.slice(rootPath.length))) {
      throw Error('Unrecognized sample')
    }

    const bytes = new TextEncoder().encode(data.body)
    const responseNames = data.received
    const hasFields = Array.isArray(responseNames) && responseNames.length > 0
      && responseNames.every(k => allowed.has(k)) && new Set(responseNames).size === responseNames.length
    const fieldMatch = hasFields && responseNames.slice().sort().join(',') === names.join(',')
    const serverHash = validDigest(data.receiverDigest) ? data.receiverDigest : null
    let hash
    if (window.crypto?.subtle) {
      const digest = await crypto.subtle.digest('SHA-256', bytes)
      hash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2,'0')).join('')
    }
    const compared = hash && serverHash
    const same = compared && hash === serverHash
    const verified = same && fieldMatch
    const success = data.status >= 200 && data.status < 300

    root.hidden = false
    root.className = 'network'
    root.innerHTML = `<details open class="net-panel">
      <summary><span>Network evidence</span><span class="net-source"></span></summary>
      <div class="net-content">
        <div class="net-route"><b>POST</b><span class="net-path"></span></div>
        <div class="net-columns">
          <div class="net-request">
            <div class="net-top"><b>Request body</b><button class="net-mode" type="button">As sent</button></div>
            <pre class="net-json"></pre>
            <div class="net-size"></div>
          </div>
          <div class="net-response">
            <div class="net-top"><b>Server response</b><span class="net-status"></span></div>
            <div class="net-label">X-Receipt-Fields</div>
            <div class="net-names"></div>
            <div class="net-match"></div>
          </div>
        </div>
        <div class="net-issue" hidden></div>
        <details class="net-verification"><summary>Compare SHA-256 checksums</summary>
          <div>Browser request</div><div class="net-hash net-client"></div>
          <div>Server · X-Receipt-SHA256</div><div class="net-hash net-server"></div>
          <div>Matching checksums show the same request body reached the local server. They cannot establish policy consistency or a successful response.</div>
        </details>
        <div class="net-scope">Synthetic receipt body only. Values stay out of the review export.</div>
      </div>
    </details>`
    const get = selector => root.querySelector(selector)
    get('.net-source').textContent = source
    get('.net-path').textContent = data.path
    get('.net-size').textContent = 'application/json · ' + bytes.length + ' bytes'
    const button = get('.net-mode')
    const pre = get('.net-json')
    const formatted = JSON.stringify(payload, null, 2)
    pre.textContent = formatted
    button.onclick = () => {
      const raw = button.textContent === 'As sent'
      pre.textContent = raw ? data.body : formatted
      button.textContent = raw ? 'Format JSON' : 'As sent'
    }
    const status = get('.net-status')
    status.textContent = data.status ? 'HTTP ' + data.status : 'No response'
    status.classList.toggle('net-warn', !success)
    get('.net-names').textContent = hasFields ? responseNames.join(', ') : 'Unavailable'
    const label = get('.net-match')
    label.textContent = !compared ? 'Body match unverified' : same ? 'Request bytes match' : 'Request bytes differ'
    label.classList.toggle('net-warn', !same)
    get('.net-client').textContent = hash || 'Unavailable'
    get('.net-server').textContent = serverHash || 'Unavailable'
    if (!verified || !success) {
      const issue = get('.net-issue')
      issue.hidden = false
      issue.textContent = verified
        ? 'The server received the fields shown here. The transaction failed after the data reached the server.'
        : 'The server’s field list or checksum is missing or inconsistent. The browser payload alone cannot establish what the server received.'
    }
  }

  async function load(root, run, active) {
    try {
      const response = await fetch(rootPath + 'network/' + run, {cache: 'no-store'})
      if (!response.ok) throw Error()
      const data = await response.json()
      if (!data.available) {
        message(root, active
          ? 'No request body is available for this run. Choose Repeat checkout to capture fresh network evidence.'
          : 'No request body was retained for this run. Open the checkout to inspect a new submission.')
        return
      }
      await render(root, data, 'Browser capture')
    } catch {
      message(root, 'Network evidence unavailable. No request values can be shown for this run.')
    }
  }
  return {render, load, message}
})()
