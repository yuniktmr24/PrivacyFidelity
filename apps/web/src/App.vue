<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import TestLab from './TestLab.vue'
import BrowserAgent from './BrowserAgent.vue'
import CandidateReview from './CandidateReview.vue'
import TestPlanning from './TestPlanning.vue'
import type { Analysis, Candidate, Job, Modality, Observability, Providers } from './contracts'

const labMode = new URLSearchParams(location.search).get('mode') === 'lab'
if (labMode) document.title = 'Test lab · PrivacyFidelity'
const agentMode = new URLSearchParams(location.search).get('mode') === 'agent'
if (agentMode) document.title = 'Browser agent · PrivacyFidelity'
const provider = ref<'rules' | 'ollama' | 'openai'>('rules')
const openaiModel = ref('gpt-5.4-mini')
const allowExternal = ref(false)
const providers = ref<Providers | null>(null)
const localKeys = location.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(location.hostname)
const keyField = ref<HTMLInputElement | null>(null)
const keyPresent = ref(false)
const overrideKey = ref(false)
const useOneRun = computed(() => localKeys && (!providers.value?.openai?.available || overrideKey.value))
const openaiReady = computed(() => {
  const info = providers.value?.openai
  return info && info.budget_reserved_usd < info.budget_limit_usd && allowExternal.value
    && (useOneRun.value ? keyPresent.value : info.available)
})
function clearKey() {
  if (keyField.value) keyField.value.value = ''
  keyPresent.value = false
  allowExternal.value = false
}
function checkKey() {
  keyPresent.value = !!keyField.value?.value.trim()
  allowExternal.value = false
}
watch([provider, openaiModel, useOneRun], clearKey)
const checkingProviders = ref(false)
const providerError = ref('')
const textLength = computed(() => Array.from(policy.value).length)
const inputLimit = computed(() => provider.value === 'ollama' ? 12000 : 100000)
const modelOverLimit = computed(() => provider.value !== 'rules' && mode.value === 'text' && (textLength.value > inputLimit.value || new TextEncoder().encode(policy.value).length > inputLimit.value))
const reportProvider = computed(() => report.value?.provenance === 'openai-extraction-v1' ? 'OpenAI model' : report.value?.provenance === 'ollama-extraction-v1' ? 'Local Ollama model' : 'Rules baseline')
const mode = ref<'url' | 'text'>('url')
const url = ref('')
const policy = ref('')
const directPolicy = ref(false)
const busy = ref(false)
const deleting = ref(false)
const error = ref('')
const job = ref<Job | null>(null)
const report = ref<Analysis | null>(null)
const selected = ref<Candidate | null>(null)
const activeEditors = ref(new Set<string>())
const activeDemoRuns = ref(new Set<string>())
function trackDemo(id: string, active: boolean) { if (active) activeDemoRuns.value.add(id); else activeDemoRuns.value.delete(id) }
const hasDraft = computed(() => activeEditors.value.size > 0 || activeDemoRuns.value.size > 0)
// Keep unfinished policy work in its tab. Vite serves the UI separately in development.
const keepPolicyOpen = computed(() => !!(policy.value || url.value || report.value || busy.value || hasDraft.value))
const sampleUrl = import.meta.env.DEV ? 'http://127.0.0.1:8766/samples/evaluation/' : '/samples/evaluation/'
function trackEditor(id: string, active: boolean) { if (active) activeEditors.value.add(id); else activeEditors.value.delete(id) }
const modality = ref<Modality | ''>('')
const observability = ref<Observability | ''>('')
const csrf = ref('')
const sourceHighlight = ref<HTMLElement | null>(null)
const resultsHeading = ref<HTMLElement | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined
let disposed = false
const sample = 'Synthetic demonstration policy\n\nWe use advertising cookies only after you consent.\nWe do not sell your personal information.\nWe may share analytics data with service providers.\nWe retain account information for 30 days after account deletion.\nYou can withdraw consent at any time.'
const filtered = computed(() => report.value?.commitments.map(c => latestReview(c.id)?.interpretation ?? c).filter(c => (!modality.value || c.modality === modality.value) && (!observability.value || c.observability === observability.value)) ?? [])
// Source offsets are Unicode code points in Python, not JavaScript UTF-16 units.
const source = computed(() => Array.from(report.value?.document.normalized_text ?? ''))
const sourceBefore = computed(() => source.value.slice(0, selected.value?.source_span.start ?? source.value.length).join(''))
const sourceAfter = computed(() => selected.value ? source.value.slice(selected.value.source_span.end).join('') : '')
const sourceLink = computed(() => safeLink(report.value?.document.final_url ?? report.value?.document.url ?? ''))
const phase = computed(() => job.value?.phase.replace(/[_-]+/g, ' ') || 'Preparing your assessment')

function latestReview(id: string) { return report.value?.reviews?.filter(event => event.candidate_id === id).at(-1) }
function originalCandidate(id: string) { return report.value!.commitments.find(candidate => candidate.id === id)! }
function modalityLabel(value: Modality) { return ({ declare: 'Declared practice', require: 'Obligation', permit: 'Permission', prohibit: 'Prohibition', unknown: 'Uncertain interpretation' })[value] }
function safeLink(value: string): string | undefined {
  try { const u = new URL(value); return ['http:', 'https:'].includes(u.protocol) ? u.href : undefined } catch { return undefined }
}
async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { credentials: 'same-origin', ...options })
  if (!response.ok) {
    let detail = ''
    try { const data = await response.json(); detail = typeof data.detail === 'string' ? data.detail : '' } catch { /* use safe fallback */ }
    throw new Error(detail || (response.status === 429 ? 'The local scanner is busy. Wait a moment and try again.' : `Request failed (${response.status}). Please try again.`))
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
async function refreshProviders() {
  checkingProviders.value = true; providerError.value = ''
  try { providers.value = await api<Providers>('/v1/providers') }
  catch { providers.value = null; providerError.value = 'Model status is unavailable. Check that the local PrivacyFidelity server is running, then refresh.' }
  finally { checkingProviders.value = false }
}
async function session() {
  const data = await api<{ csrf_token: string }>('/v1/session')
  csrf.value = data.csrf_token
}
async function switchTab(tab: 'url' | 'text') { mode.value = tab; await nextTick(); document.getElementById(`${tab}-tab`)?.focus() }
function loadCollectionSample() { mode.value = 'text'; policy.value = 'We collect only your email address to send a receipt.'; error.value = '' }
function loadSample() { mode.value = 'text'; policy.value = sample; error.value = '' }
async function run() {
  if (hasDraft.value || busy.value || modelOverLimit.value || (provider.value === 'openai' && !openaiReady.value)) return
  error.value = ''; busy.value = true; report.value = null; selected.value = null
  modality.value = ''; observability.value = ''
  const external = provider.value === 'openai' ? {
    openai_model: openaiModel.value, allow_external: allowExternal.value,
    ...(useOneRun.value ? { openai_key: keyField.value?.value.trim() || '' } : {}),
  } : {}
  clearKey()
  const source = mode.value === 'url' ? { url: url.value.trim(), direct_policy: directPolicy.value }
    : { text: policy.value, direct_policy: false }
  try {
    await session()
    if (job.value) { await deleteJob(); job.value = null }
    const created = await api<{ id: string; status: 'queued' }>('/v1/policy-scans', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-PF-CSRF': csrf.value },
      redirect: 'error', cache: 'no-store',
      body: JSON.stringify({ ...source, provider: provider.value, ...external }),
    })
    job.value = { ...created, phase: 'queued', error: null, report_id: null }
    await poll()
  } catch (e) { fail(e) }
}
function fail(e: unknown) { error.value = e instanceof Error ? e.message : 'Unable to complete the scan.'; busy.value = false }
async function poll() {
  if (!job.value || disposed) return
  try {
    job.value = await api<Job>(`/v1/jobs/${encodeURIComponent(job.value.id)}`)
    if (job.value.status === 'completed' && job.value.report_id) {
      report.value = await api<Analysis>(`/v1/reports/${encodeURIComponent(job.value.report_id)}`)
      busy.value = false
      void refreshProviders()
      await nextTick(); resultsHeading.value?.focus()
    } else if (job.value.status === 'failed') {
      fail(new Error(job.value.error || 'The policy could not be processed. Try pasting the policy text.'))
      void refreshProviders()
    } else { timer = setTimeout(poll, 600) }
  } catch (e) { fail(e) }
}
async function selectSource(candidate: Candidate) {
  selected.value = candidate
  await nextTick()
  sourceHighlight.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  sourceHighlight.value?.focus({ preventScroll: true })
}
async function deleteJob() {
  if (!job.value) return
  const response = await fetch(`/v1/jobs/${encodeURIComponent(job.value.id)}`, { method: 'DELETE', credentials: 'same-origin', headers: { 'X-PF-CSRF': csrf.value } })
  if (!response.ok && response.status !== 404) throw new Error('Unable to delete this run. Please retry.')
}
async function reset() {
  if (hasDraft.value) return
  error.value = ''; deleting.value = true
  try {
    if (job.value) {
      await session()
      await deleteJob()
    }
    job.value = null; report.value = null; selected.value = null; url.value = ''; policy.value = ''; allowExternal.value = false
  } catch (e) { fail(e) } finally { deleting.value = false }
}
async function download(format: 'json' | 'html') {
  if (!job.value?.report_id) return
  error.value = ''
  try {
    const response = await fetch(`/v1/reports/${encodeURIComponent(job.value.report_id)}/export?format=${format}`, { credentials: 'same-origin' })
    if (!response.ok) throw new Error('The report could not be downloaded. It may have expired; run the analysis again.')
    const blobUrl = URL.createObjectURL(await response.blob())
    const link = document.createElement('a'); link.href = blobUrl; link.download = `privacyfidelity-policy.${format}`; link.click()
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
  } catch (e) { fail(e) }
}
function warnUnsaved(event: BeforeUnloadEvent) { if (hasDraft.value) { event.preventDefault(); event.returnValue = '' } }
onMounted(() => { window.addEventListener('pagehide', clearKey); if (!labMode) void refreshProviders(); window.addEventListener('beforeunload', warnUnsaved) })
onBeforeUnmount(() => { clearKey(); window.removeEventListener('pagehide', clearKey); window.removeEventListener('beforeunload', warnUnsaved); disposed = true; clearTimeout(timer) })
</script>

<template>
  <div class="app-shell">
    <header class="topbar workspace-bar">
      <a class="brand" href="/?mode=lab" aria-label="PrivacyFidelity home"><span class="brand-mark" aria-hidden="true">pf<span>·</span></span><span>PrivacyFidelity</span></a>
      <nav class="workspace-nav" aria-label="Workspace">
        <span v-if="labMode" aria-current="page">Test lab</span>
        <a v-else href="/?mode=lab" :target="keepPolicyOpen ? '_blank' : undefined" rel="noopener">Test lab</a>
        <a v-if="agentMode || labMode" href="/">Policy analysis</a>
        <span v-else aria-current="page">Policy analysis</span>
        <a :href="sampleUrl" :target="keepPolicyOpen ? '_blank' : undefined" rel="noopener"
           :title="keepPolicyOpen ? 'Opens in a new tab to keep your policy work open' : undefined">Sample evaluation<span v-if="keepPolicyOpen" aria-label="opens in new tab"> ↗</span></a>
        <a :href="sampleUrl + 'full-policy/'" :target="keepPolicyOpen ? '_blank' : undefined" rel="noopener"
           :title="keepPolicyOpen ? 'Opens in a new tab to keep your policy work open' : undefined">Full policy review<span v-if="keepPolicyOpen" aria-label="opens in new tab"> ↗</span></a>
        <span v-if="agentMode" aria-current="page">Browser agent</span>
        <a v-else href="/?mode=agent" :target="keepPolicyOpen ? '_blank' : undefined" rel="noopener"
           :title="keepPolicyOpen ? 'Opens in a new tab to keep your policy work open' : undefined">Browser agent<span v-if="keepPolicyOpen" aria-label="opens in new tab"> ↗</span></a>
      </nav>
      <div class="environment"><span class="status-dot"></span> LOCAL WORKSPACE <span class="version">0.7 preview</span></div>
    </header>
    <TestLab v-if="labMode" :studio="sampleUrl" />
    <BrowserAgent v-else-if="agentMode" :ready="providers?.ollama.available" :refreshing="checkingProviders" @refresh="refreshProviders" />
    <main v-else>
      <section class="intro">
        <p class="eyebrow">POLICY INTELLIGENCE / FIRST LOOK</p>
        <h1>Start with what<br/>your policy promises<span class="mint">.</span></h1>
        <p class="intro-copy">Turn privacy policy text into source-linked candidates for review. See what is stated, what is uncertain, and what needs a closer look.</p>
        <div class="scope-tags"><span>Policy analysis only</span><span>{{ provider === 'openai' ? 'Hosted AI extraction' : provider === 'ollama' ? 'Local AI extraction' : 'Rules baseline · no AI model' }}</span><span>Human review required</span></div>
      </section>

      <div class="workspace-grid" :class="{ 'has-report': report }">
        <section class="panel input-panel" aria-labelledby="input-title">
          <div class="section-top"><span class="step">01</span><h2 id="input-title">Choose your source</h2><span class="small-label">ENGLISH TEXT</span></div>
          <div class="tabs" role="tablist" aria-label="Policy input type">
            <button id="url-tab" role="tab" :aria-selected="mode === 'url'" aria-controls="url-input-panel" :tabindex="mode === 'url' ? 0 : -1" :class="{ active: mode === 'url' }" :disabled="busy" @click="mode = 'url'" @keydown.right="switchTab('text')">Website URL</button>
            <button id="text-tab" role="tab" :aria-selected="mode === 'text'" aria-controls="text-input-panel" :tabindex="mode === 'text' ? 0 : -1" :class="{ active: mode === 'text' }" :disabled="busy" @click="mode = 'text'" @keydown.left="switchTab('url')">Paste policy text</button>
          </div>
          <form @submit.prevent="run">
            <div class="provider-picker">
              <label for="extraction-provider">Interpret policy with</label>
              <select id="extraction-provider" v-model="provider" :disabled="busy" aria-describedby="provider-help model-status">
                <option value="rules">Rules baseline — no model</option>
                <option value="ollama" :disabled="!providers?.ollama.available">Local AI — Ollama{{ providers?.ollama.available ? '' : ' (unavailable)' }}</option>
                <option value="openai" :disabled="!providers?.openai || (!localKeys && !providers.openai.available)">Hosted AI — OpenAI</option>
              </select>
              <div v-if="provider === 'openai'" class="openai-options">
                <label for="openai-model">OpenAI model</label>
                <select id="openai-model" v-model="openaiModel" :disabled="busy"><option v-for="model in providers?.openai?.models || []" :key="model" :value="model">{{ model.replace('gpt-', 'GPT-').replace('-mini', ' mini').replace('-nano', ' nano') }}</option></select>
                <label v-if="localKeys && providers?.openai?.available" class="checkbox"><input id="override-key" v-model="overrideKey" type="checkbox" :disabled="busy"/> Use a different key for this run</label>
                <div v-if="useOneRun" class="key-panel">
                  <label for="openai-key">OpenAI API key · One run only</label>
                  <input id="openai-key" ref="keyField" type="password" required :disabled="busy" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="512" placeholder="Paste a project API key" @input="checkKey" aria-describedby="key-help"/>
                  <p id="key-help" class="help">Use your own API key. Never enter a password or ChatGPT session token. PrivacyFidelity clears this field on submission and does not save the key.</p>
                  <button v-if="keyPresent" type="button" class="text-button" @click="clearKey">Clear key</button>
                </div>
                <p v-else class="help">This run uses the key configured on this computer.</p>
                <label class="checkbox"><input id="allow-external" v-model="allowExternal" type="checkbox" required :disabled="busy"/> I agree to send this policy text to OpenAI and incur API usage charges.</label>
                <p class="help">Responses are requested with storage disabled (store: false). This does not eliminate provider retention. <a href="https://developers.openai.com/api/docs/guides/your-data" target="_blank" rel="noopener noreferrer">OpenAI data handling</a></p>
              </div>
              <p id="provider-help" class="help">{{ provider === 'openai' ? 'Policy text is sent to OpenAI for extraction. AI can misinterpret statements; review every candidate. Up to 100,000 characters and 100,000 UTF-8 bytes per analysis; larger inputs are rejected, not truncated.' : provider === 'ollama' ? 'Policy text is sent only to Ollama on this machine. AI can misinterpret statements; check each candidate against its source. Up to 12,000 characters and 12,000 UTF-8 bytes per analysis; larger inputs are rejected, not truncated.' : 'Repeatable text patterns identify candidate commitments. No AI model is used.' }}</p>
              <p v-show="provider !== 'openai' || providerError" id="model-status" class="help model-status" role="status">{{ checkingProviders ? 'Checking local model…' : providerError || (providers ? `${providers.ollama.available ? 'Ready' : 'Unavailable'} · ${providers.ollama.model}: ${providers.ollama.detail}` : 'Local model status has not been checked.') }}</p>
              <p v-if="providers?.openai && provider === 'openai' && !useOneRun" id="openai-status" class="help model-status" role="status">OpenAI {{ providers.openai.available ? 'configured' : 'setup' }} · {{ providers.openai.detail }} Local configuration does not confirm API connectivity.</p>
              <p v-if="providers?.openai && provider === 'openai'" id="openai-budget" class="help">Local API budget: ${{ providers.openai.budget_reserved_usd.toFixed(4) }} used or reserved of ${{ providers.openai.budget_limit_usd.toFixed(2) }}. Some failed calls keep their reservation because billing is uncertain.</p>
              <button type="button" class="text-button" :disabled="checkingProviders || busy" @click="refreshProviders">Refresh model status</button>
            </div>
            <div v-if="mode === 'url'" id="url-input-panel" role="tabpanel" aria-labelledby="url-tab">
              <label for="website-url">Website or privacy policy URL</label>
              <input id="website-url" v-model="url" type="url" placeholder="https://example.com" required maxlength="2048" :disabled="busy" aria-describedby="url-help"/>
              <p id="url-help" class="help">We look for a same-site privacy policy and retrieve its text. No browser interactions are performed.</p>
              <label class="checkbox"><input v-model="directPolicy" type="checkbox" :disabled="busy"/> This link goes directly to the policy</label>
            </div>
            <div v-else id="text-input-panel" role="tabpanel" aria-labelledby="text-tab">
              <label for="policy-text">Privacy policy text</label>
              <textarea id="policy-text" v-model="policy" placeholder="Paste an English-language privacy policy here…" required maxlength="100000" rows="8" :disabled="busy" aria-describedby="text-help"></textarea>
              <p id="text-help" class="help">Use public or authorized text. {{ textLength.toLocaleString() }} / {{ inputLimit.toLocaleString() }} characters</p>
            </div>
            <p v-if="modelOverLimit" class="limit-note" role="alert">This text exceeds the selected provider’s {{ inputLimit.toLocaleString() }}-character or UTF-8-byte limit. Use the rules baseline or submit a clearly identified excerpt.</p>
            <div class="input-actions"><button class="primary" type="submit" :disabled="hasDraft || busy || deleting || modelOverLimit || (provider === 'ollama' && !providers?.ollama.available) || (provider === 'openai' && !openaiReady)">{{ busy ? 'Analyzing policy…' : 'Analyze policy' }}</button><button type="button" class="text-button" :disabled="busy" @click="loadSample">Try synthetic sample</button><button type="button" class="text-button" :disabled="busy || hasDraft" @click="loadCollectionSample">Try collection sample</button></div>
          </form>
          <div v-if="error" class="error-box" role="alert"><strong>We couldn’t finish this step.</strong><p>{{ error }}</p><button v-if="mode === 'url' && /retriev|fetch|discover|publicly routable/i.test(error)" class="text-button" @click="mode = 'text'">Paste the policy instead</button></div>
          <div v-if="busy" class="progress-box" role="status" aria-live="polite"><span class="spinner" aria-hidden="true"></span><div><strong>{{ phase }}</strong><p>{{ provider === 'openai' ? 'Waiting for OpenAI to interpret the policy and validate source quotations.' : provider === 'ollama' ? 'The local model may take up to three minutes, including its initial load.' : 'Processing your source in the local workspace.' }}</p></div></div>
          <p class="privacy-note">Reports stored by this app are private to this browser session and expire after one hour. A new analysis replaces the previous run. You can also delete a run below.</p>
          <button v-if="job && !busy" class="text-button delete-button" :disabled="deleting || hasDraft" @click="reset">{{ deleting ? 'Deleting…' : 'Delete run & reset' }}</button>
        </section>

        <aside v-if="!report" class="overview" aria-labelledby="overview-title">
          <p class="eyebrow">A CLEARER STARTING POINT</p><h2 id="overview-title">Evidence before conclusions.</h2>
          <ol class="workflow"><li><span>01</span><div><h3>Capture the source</h3><p>A text snapshot, timestamp and hash preserve the basis of the analysis.</p></div></li><li><span>02</span><div><h3>Surface candidate commitments</h3><p>Choose rules, a local model or OpenAI to identify statements linked to exact excerpts.</p></div></li><li><span>03</span><div><h3>Review with context</h3><p>Inspect conditions, uncertainty and what browser evidence could support.</p></div></li></ol>
          <div class="boundary-note"><span aria-hidden="true">↳</span><p>This scan reads the policy. It does not test website behavior or determine legal compliance.</p></div>
        </aside>
      </div>

      <section v-if="report" class="report" aria-labelledby="report-title">
        <div class="report-heading"><div><p class="eyebrow">YOUR POLICY REVIEW</p><h2 id="report-title" ref="resultsHeading" tabindex="-1">From statements to evidence.</h2><p>{{ report.document.title || 'Policy snapshot' }}</p></div><div class="export-actions"><button class="secondary" @click="download('json')">JSON</button><button class="secondary" @click="download('html')">HTML report</button></div></div>
        <div class="report-banner"><strong>{{ report.commitments.length }} candidate{{ report.commitments.length === 1 ? '' : 's' }} identified</strong><span>{{ reportProvider }} · candidates need human review · no behavioral findings</span></div>
        <div v-if="report.review_notes.some(note => note.startsWith('Partial extraction:'))" class="error-box" role="status"><strong>Partial results — some quotations could not be verified</strong><p>{{ report.review_notes.find(note => note.startsWith('Partial extraction:')) }}</p><p>Only source-verified statements appear below. Review notes list the rejected candidates. You can review these results or retry analysis.</p></div>
        <details v-if="report.model_run" class="panel model-provenance">
          <summary>Model provenance · {{ report.model_run.model }}</summary>
          <dl class="metadata"><dt>Provider / runtime</dt><dd>{{ report.model_run.provider }} / {{ report.model_run.runtime_version }}</dd><template v-if="report.model_run.model_digest"><dt>Model digest</dt><dd class="hash">{{ report.model_run.model_digest }}</dd></template><dt>Prompt version / SHA-256</dt><dd>{{ report.model_run.prompt_version }}</dd><dd class="hash">{{ report.model_run.prompt_sha256 }}</dd><template v-if="report.model_run.temperature !== null"><dt>Temperature</dt><dd>{{ report.model_run.temperature }}</dd></template><dt>Input / elapsed</dt><dd>{{ report.model_run.input_characters.toLocaleString() }} characters / {{ report.model_run.elapsed_seconds.toFixed(1) }} seconds</dd><template v-if="report.model_run.provider === 'openai'"><dt>API tokens</dt><dd>{{ report.model_run.input_tokens ?? 'Unknown' }} input / {{ report.model_run.output_tokens ?? 'Unknown' }} output</dd><dt>Estimated API cost</dt><dd>{{ report.model_run.estimated_cost_usd === null ? 'Unavailable' : '$' + report.model_run.estimated_cost_usd.toFixed(6) }} · estimate, not an invoice</dd><dt>Pricing version</dt><dd>{{ report.model_run.pricing_version ?? 'Unknown' }}</dd></template></dl>
        </details>
        <div class="reading-guide panel"><h3>How to read these results</h3><p>Each card is an extracted policy statement, not a detected problem. Its interpretation may need correction. Missing fields mean information was not resolved in this extraction, not necessarily absent from the full policy. Observability describes potential testability, not a test result.</p><p>Review decisions record a person's judgment. They do not certify accuracy, establish compliance or run behavioral tests. Original extractions and review history remain available in exports. Download before the session expires.</p></div>
        <div class="review-grid">
          <div>
            <p v-if="hasDraft" class="help" role="status">Finish or explicitly cancel your open review before changing filters, starting another analysis or deleting this run.</p><div class="filters"><label>Modality<select v-model="modality" id="modality-filter" :disabled="hasDraft"><option value="">All modalities</option><option value="declare">Declared practice</option><option value="require">Obligation</option><option value="permit">Permit</option><option value="prohibit">Prohibit</option><option value="unknown">Unknown</option></select></label><label>Observability<select v-model="observability" id="observability-filter" :disabled="hasDraft"><option value="">All observability</option><option value="partial">Partial</option><option value="none">None</option><option value="unknown">Unknown</option></select></label><span class="filter-count">{{ filtered.length }} shown</span></div>
            <p v-if="!filtered.length" class="empty-state">{{ report.commitments.length ? 'No candidates match these filters. Try another selection.' : 'No candidates were identified by this extraction method. This does not establish the absence of privacy commitments or risks.' }}</p>
            <article v-for="candidate in filtered" :key="candidate.id" class="candidate-card" :class="{ selected: selected?.id === candidate.id }" :data-candidate-id="candidate.id">
              <p class="eyebrow">Extracted policy statement</p><div class="candidate-top"><span class="candidate-number">C{{ String(report.commitments.findIndex(c => c.id === candidate.id) + 1).padStart(2, '0') }}</span><span class="badge">{{ modalityLabel(candidate.modality) }}</span><span class="observability">{{ candidate.observability }} observability</span></div>
              <p class="review-status"><strong>Behavior not tested</strong> · {{ latestReview(candidate.id)?.decision === 'excluded' ? 'Excluded from future test consideration' : latestReview(candidate.id) ? 'Human review recorded · testing eligibility not assessed' : 'Awaiting human review' }}</p>
              <button class="source-quote" @click="selectSource(candidate)" :aria-pressed="selected?.id === candidate.id"><span>“{{ candidate.source_span.exact_text }}”</span><small>View in source</small></button>
              <dl class="candidate-fields"><div><dt>Action</dt><dd>{{ candidate.action || 'Not resolved' }}</dd></div><div><dt>Data</dt><dd>{{ candidate.data_categories.join(', ') || 'Not resolved' }}</dd></div><div><dt>Actor</dt><dd>{{ candidate.actor || 'Not resolved' }}</dd></div><div><dt>Recipient</dt><dd>{{ candidate.recipient || 'Not resolved' }}</dd></div><div><dt>Purpose</dt><dd>{{ candidate.purpose || 'Not resolved in this extraction' }}</dd></div><div><dt>Condition</dt><dd>{{ candidate.condition || 'Not resolved in this extraction' }}</dd></div><div v-if="candidate.temporal_constraints.length"><dt>Timing</dt><dd>{{ candidate.temporal_constraints.join('; ') }}</dd></div><div v-if="candidate.exceptions.length"><dt>Exceptions</dt><dd>{{ candidate.exceptions.join('; ') }}</dd></div></dl>
              <p class="rationale"><strong>Interpretation rationale:</strong> {{ candidate.rationale }}</p><p v-if="candidate.unresolved_references.length" class="unresolved">Unresolved context (not a finding): {{ candidate.unresolved_references.join('; ') }}</p>
              <CandidateReview v-if="job?.report_id" :key="candidate.id" :original="originalCandidate(candidate.id)" :events="report.reviews || []" :report-id="job.report_id" @saved="report = $event" @editing="trackEditor(candidate.id, $event)" />
              <TestPlanning v-if="job?.report_id" :report-id="job.report_id" :candidate-id="candidate.id" :review="latestReview(candidate.id)" @running="trackDemo(candidate.id, $event)" />
            </article>
          </div>
          <aside class="panel source-panel" aria-labelledby="source-title"><div class="section-top"><span class="step">02</span><h3 id="source-title">Source snapshot</h3></div><p class="help">Select an excerpt to locate its exact source span.</p><a v-if="sourceLink" :href="sourceLink" target="_blank" rel="noopener noreferrer" class="source-url">{{ report.document.final_url || report.document.url }}</a><span v-else class="small-label">PASTED TEXT</span><div class="source-text" tabindex="0" aria-label="Full normalized policy source"><span>{{ sourceBefore }}</span><mark v-if="selected" ref="sourceHighlight" tabindex="-1">{{ selected.source_span.exact_text }}</mark><span>{{ sourceAfter }}</span></div><dl class="metadata"><dt>Captured</dt><dd>{{ new Date(report.document.fetched_at).toLocaleString() }}</dd><dt>SHA-256</dt><dd class="hash">{{ report.document.sha256 }}</dd><dt>Extraction</dt><dd>{{ report.document.extraction_version }}</dd></dl></aside>
        </div>
        <div class="notes-grid"><section class="panel"><h3>Review notes</h3><ul v-if="report.review_notes.length"><li v-for="note in report.review_notes" :key="note">{{ note }}</li></ul><p v-else>No additional review notes were generated.</p></section><section class="panel"><h3>Limits of this analysis</h3><ul><li v-for="note in report.limitations" :key="note">{{ note }}</li></ul></section></div>
        <section class="panel mappings"><h3>Candidate framework mappings</h3><p class="help">Partial assessment context only. A mapping does not establish control satisfaction, certification or NIST endorsement.</p><p v-if="!report.mappings.length">No framework mappings were assigned.</p><article v-for="(mapping, index) in report.mappings" :key="index" class="mapping"><dl><div v-for="(value, key) in mapping" :key="key"><dt>{{ String(key).replaceAll('_', ' ') }}</dt><dd><a v-if="safeLink(value)" :href="safeLink(value)" target="_blank" rel="noopener noreferrer">{{ value }}</a><template v-else>{{ value }}</template></dd></div></dl></article></section>
      </section>
      <footer><span>PrivacyFidelity <span class="mint">/</span> Evidence-led privacy assessment</span><span>Local prototype · Rules + optional AI</span></footer>
    </main>
  </div>
</template>
