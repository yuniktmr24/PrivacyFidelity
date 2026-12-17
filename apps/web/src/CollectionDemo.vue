<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import type { ReviewEvent } from './contracts'
const props = defineProps<{ reportId: string; candidateId: string; review?: ReviewEvent }>()
const emit = defineEmits<{ running: [active: boolean] }>()
interface Plan { review: ReviewEvent; tested_statement: string; allowed_fields: string[]; steps: string[]; limitations: string[] }
interface Result {
  id: string; fixture_mode: string; plan: Plan
  finding: { verdict: string; explanation: string; unexpected_fields: string[]; evidence_ids: string[] }
  evidence: { workflow_complete: boolean; response_status: number | null; failures: string[]; observations: {
    id: string; fields: string[]; method: string; destination: string; event_time: string; artifact_hash: string
  }[] }
  videos: { name: string; sha256: string }[]
}
const plan = ref<Plan | null>(null)
const result = ref<Result | null>(null)
const error = ref('')
const loading = ref(false)
const running = ref(false)
const acknowledged = ref(false)
const mode = ref('correct')
const base = () => `/v1/reports/${props.reportId}/candidates/${props.candidateId}`
async function api<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(url, { credentials: 'same-origin', ...options })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Collection demo request failed.')
  return data as T
}
watch(() => props.review?.revision, () => { plan.value = null; acknowledged.value = false })
onBeforeUnmount(() => emit('running', false))
async function preview() {
  loading.value = true; error.value = ''; acknowledged.value = false
  try {
    plan.value = await api<Plan>(base()+'/collection-preview')
    const stored = await api<Result[]>(`/v1/reports/${props.reportId}/collection-results`)
    result.value = stored.find(r => r.plan.review.candidate_id === props.candidateId) || null
  } catch (e) { error.value = (e as Error).message }
  finally { loading.value = false }
}
async function run() {
  if (!plan.value || !acknowledged.value || running.value) return
  running.value = true; emit('running', true); result.value = null; error.value = ''
  try {
    const session = await api<{csrf_token: string}>('/v1/session')
    result.value = await api<Result>(base()+'/collection-demo', { method: 'POST', headers: {
      'Content-Type': 'application/json', 'X-PF-CSRF': session.csrf_token }, body: JSON.stringify({
        expected_revision: plan.value.review.revision, fixture_mode: mode.value, acknowledge_synthetic: true }) })
  } catch (e) { error.value = (e as Error).message }
  finally { running.value = false; emit('running', false) }
}
</script>
<template>
  <section class="collection-demo" aria-label="Synthetic collection test">
    <p class="eyebrow">BROWSER EXPERIMENT · DEMO APP ONLY</p><h4>Synthetic collection test</h4>
    <p>Submit a fictional receipt form and inspect which JSON fields leave the browser. The source website remains untested.</p>
    <button class="secondary" :disabled="loading || running" @click="preview">{{ loading ? 'Preparing preview…' : 'Preview collection test' }}</button>
    <p v-if="error" class="error-box" role="alert">{{ error }}</p>
    <div v-if="plan" class="collection-plan">
      <h4>Proposed test · review revision {{ plan.review.revision }}</h4>
      <blockquote>{{ plan.tested_statement }}</blockquote>
      <p><strong>Allowed JSON fields:</strong> {{ plan.allowed_fields.join(', ') }}. The word “only” establishes the exclusive scope for this synthetic test.</p>
      <ol><li v-for="step in plan.steps" :key="step">{{ step }}</li></ol>
      <p>Uses a fixed fictional email address. No field values or request headers are included in the evidence JSON. The video shows the fictional form input.</p>
      <label>Collection app variant<select v-model="mode" :disabled="running"><option value="correct">Expected behavior: email only</option><option value="fault">Intentional fault: extra device_id field</option></select></label>
      <label class="ack"><input v-model="acknowledged" type="checkbox" :disabled="running"> I understand this collection test runs only against the synthetic receipt app.</label>
      <p class="help">Running again replaces this statement’s previous collection result and video. Download first to keep them.</p>
      <button class="primary" :disabled="!acknowledged || running" @click="run">{{ running ? 'Running synthetic collection test…' : 'Run synthetic collection test' }}</button>
    </div>
    <article v-if="result" class="collection-result">
      <h4>Synthetic result: {{ result.finding.verdict.replaceAll('_', ' ') }}</h4>
      <p>{{ result.finding.explanation }}</p>
      <p>Review revision {{ result.plan.review.revision }} · {{ result.fixture_mode === 'fault' ? 'Intentional fault' : 'Expected behavior' }}</p>
      <p><strong>Only the synthetic receipt submission was tested.</strong></p>
      <p v-if="result.plan.review.revision !== review?.revision">This run uses an earlier review revision.</p>
      <p>Workflow {{ result.evidence.workflow_complete ? 'completed' : 'incomplete' }} · response {{ result.evidence.response_status ?? 'not verified' }}</p>
      <ul v-if="result.evidence.failures.length"><li v-for="failure in result.evidence.failures" :key="failure">{{ failure }}</li></ul>
      <h5>Submitted field evidence</h5>
      <div v-for="observation in result.evidence.observations" :key="observation.id" class="field-evidence">
        <p>{{ observation.method }} → {{ observation.destination }}</p>
        <ul><li v-for="field in observation.fields" :key="field" :class="{ unexpected: result.finding.unexpected_fields.includes(field) }"><strong>{{ field }}</strong> · {{ result.finding.unexpected_fields.includes(field) ? 'Contradiction evidence: outside email-only scope' : 'Observed field; within the allowed scope' }}</li></ul>
        <p class="help">{{ observation.event_time }} · Evidence ID: {{ observation.id }}</p>
      </div>
      <p v-if="!result.evidence.observations.length">No submission captured. This does not establish that no collection occurred.</p>
      <details v-if="result.videos.length"><summary>Watch the receipt submission</summary><video controls preload="none" playsinline aria-label="Synthetic collection browser recording" :src="`/v1/reports/${reportId}/collection-results/${result.id}/videos/submission`"></video><a :href="`/v1/reports/${reportId}/collection-results/${result.id}/videos/submission`" download="synthetic-collection.webm">Download collection recording</a></details>
      <details><summary>Scope and limitations</summary><ul><li v-for="note in result.plan.limitations" :key="note">{{ note }}</li></ul></details>
      <a :href="`/v1/reports/${reportId}/collection-results/${result.id}/export`" download>Download collection evidence JSON</a>
      <p class="help">Export before rerunning, deleting the analysis, session expiry or server restart. Download video separately.</p>
    </article>
  </section>
</template>
<style scoped>
.collection-demo { margin-top: 1.5rem; padding: 1.25rem; background: #30291e; border: 1px solid #816c49; border-left: 4px solid #e9bf76; border-radius: 10px; overflow-wrap: anywhere; }
h4 { color: #fff0d5; font-size: 18px; margin: .7rem 0; } h5 { font-size: 14px; margin: 1rem 0; }
p,li { font-size: 13px; line-height: 1.65; } p { margin: .7rem 0; }
.eyebrow { color: #e4c99b; font-size: 10px; }
.collection-plan,.collection-result { padding: 1rem; border: 1px solid #76654d; border-radius: 8px; margin-top: 1rem; background: #211e18; }
.collection-result { background: #112c2c; border-color: #486166; }
blockquote { margin: .8rem 0; border-left: 3px solid #e4c99b; padding-left: .7rem; }
label { display: block; margin: 1rem 0; font-size: 13px; } select { max-width: 100%; width: 100%; }
.ack { display: flex; gap: .6rem; align-items: start; } .ack input { width: auto; }
.field-evidence { padding: .8rem; border: 1px solid #486166; border-radius: 8px; margin: 1rem 0; }
.field-evidence ul { list-style: none; padding: 0; } .field-evidence li { padding: .5rem; margin: .5rem 0; }
.field-evidence li.unexpected { background: #3b2328; border-left: 4px solid #ff9da9; color: #ffe0e5; }
video { display: block; width: 100%; aspect-ratio: 3/2; margin: .6rem 0; background: #081418; }
summary { cursor: pointer; margin: 1rem 0; font-size: 13px; }
@media(max-width:480px) { .collection-demo { padding: 1rem; } }
</style>
