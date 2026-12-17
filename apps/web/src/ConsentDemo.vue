<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { ReviewEvent } from './contracts'
const props = defineProps<{ reportId: string; candidateId: string; review?: ReviewEvent }>()
const emit = defineEmits<{ running: [active: boolean] }>()
interface Plan { review: ReviewEvent; tested_statement: string; limitations: string[]; experiments: { arm: string; observation_ms: number }[] }
interface Result {
  id: string; plan: Plan; completed_at: string
  videos?: { arm: string; sha256: string; bytes: number }[]
  assessment: {
    sufficient_obligations: number; eligible_obligations: number; limitations: string[]
    findings: { verdict: string; missing_evidence: string[]; evidence_ids: string[] }[]
    bundle: { fixture_mode: string; browser_version: string; failures: string[]; observations: {
      id: string; arm: string; phase: string; consent_state: string; consent_verified: boolean; artifact_hash: string; event_time: string
      cookies: { name: string; category: string }[]
    }[] }
  }
}
const plan = ref<Plan | null>(null)
const results = ref<Result[]>([])
const error = ref('')
const loading = ref(false)
const running = ref(false)
const acknowledged = ref(false)
const variant = ref('correct')
const eligibleReview = computed(() => props.review && props.review.decision !== 'excluded')
const base = computed(() => `/v1/reports/${props.reportId}/candidates/${props.candidateId}`)
async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { credentials: 'same-origin', ...options })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Unable to complete the synthetic test.')
  return data as T
}
watch(() => props.review?.revision, () => { plan.value = null; acknowledged.value = false })
onBeforeUnmount(() => emit('running', false))
async function preview() {
  loading.value = true; error.value = ''; plan.value = null; acknowledged.value = false
  try {
    plan.value = await api<Plan>(`${base.value}/consent-preview`)
    const stored = await api<Result[]>(`/v1/reports/${props.reportId}/consent-results`)
    results.value = stored.filter(r => r.plan.review.candidate_id === props.candidateId)
  } catch (e) { error.value = (e as Error).message }
  finally { loading.value = false }
}
async function run() {
  if (!plan.value || !acknowledged.value || running.value) return
  running.value = true; emit('running', true); error.value = ''; results.value = []
  try {
    const session = await api<{csrf_token: string}>('/v1/session')
    const result = await api<Result>(`${base.value}/consent-demo`, { method: 'POST', headers: {
      'Content-Type': 'application/json', 'X-PF-CSRF': session.csrf_token }, body: JSON.stringify({
        expected_revision: plan.value.review.revision, fixture_mode: variant.value, acknowledge_synthetic: true }) })
    results.value = [result]
  } catch (e) { error.value = (e as Error).message }
  finally { running.value = false; emit('running', false) }
}
function isContradiction(result: Result, id: string) {
  return result.assessment.findings.some(finding => finding.verdict === 'contradicted' && finding.evidence_ids.includes(id))
}
function verdict(value: string) { return value.replaceAll('_', ' ') }
</script>

<template>
  <section class="consent-demo">
    <header class="demo-heading"><span class="demo-icon" aria-hidden="true">▶</span><div><p class="demo-kicker">BROWSER EXPERIMENT</p><h4>Synthetic consent test</h4></div><span class="demo-scope">Demo app only</span></header>
    <p class="help">Test the bundled demonstration app. This does not test the website named in this policy. Only the sample’s advertising-cookie statement currently has a fixed template.</p>
    <p v-if="!eligibleReview" class="help">Confirm or correct this statement first. Excluded statements cannot run.</p>
    <button class="secondary" :disabled="!eligibleReview || loading || running" @click="preview">{{ loading ? 'Preparing preview…' : 'Preview consent test' }}</button>
    <p v-if="error" role="alert" class="error-box">{{ error }}</p>
    <div v-if="plan" class="demo-plan">
      <h4>Proposed test · review revision {{ plan.review.revision }}</h4>
      <p>Fixed assertion: {{ plan.tested_statement }}</p>
      <ol><li v-for="arm in plan.experiments" :key="arm.arm">{{ verdict(arm.arm) }} · fresh browser context · {{ arm.observation_ms }} ms observation window</li></ol>
      <p>Recordings include a lead-in, click highlighting and a closing pause beyond the observation window. Capture cookie metadata and verified consent state before interaction and at the end of each window, plus after accept/reject. Advertising cookies while consent is unset or rejected can contradict the assertion.</p>
      <label>App variant <select v-model="variant" :disabled="running"><option value="correct">Correct behavior</option><option value="fault">Intentional fault: advertising cookie before consent</option></select></label>
      <label class="demo-ack"><input v-model="acknowledged" type="checkbox" :disabled="running"> I understand this runs only against the synthetic app, not the source website.</label>
      <p class="help">Running again replaces this statement’s previous result and recordings. Download them first if you want to keep them.</p>
      <button class="primary" :disabled="!acknowledged || running" @click="run">{{ running ? 'Running synthetic browser test…' : 'Run synthetic consent test' }}</button>
    </div>
    <article v-for="result in results" :key="result.id" class="demo-result">
      <h4>Synthetic result: {{ verdict(result.assessment.findings[0]?.verdict || 'inconclusive') }}</h4>
      <p>{{ result.assessment.bundle.fixture_mode === 'fault' ? 'Intentional fault' : 'Correct behavior' }} · review revision {{ result.plan.review.revision }} · {{ result.assessment.sufficient_obligations }}/{{ result.assessment.eligible_obligations }} arms have sufficient evidence.</p>
      <p><strong>This result applies only to the synthetic app.</strong> The source website’s behavior remains untested.</p>
      <p v-if="result.plan.review.revision !== review?.revision">A newer review exists; this run preserves the earlier revision.</p>
      <ul v-if="result.assessment.findings[0]?.missing_evidence.length"><li v-for="reason in result.assessment.findings[0].missing_evidence" :key="reason">{{ reason }}</li></ul>
      <ul v-if="result.assessment.bundle.failures.length"><li v-for="reason in result.assessment.bundle.failures" :key="reason">{{ reason }}</li></ul>
      <section v-if="result.videos?.length" class="demo-videos" aria-label="Browser recordings">
        <h4>Watch the browser run</h4>
        <p class="help">One short recording per consent scenario. Videos show page interactions; cookie snapshots below establish the contradiction. Recordings do not display browser cookie storage.</p>
        <details v-for="video in result.videos" :key="video.arm" class="demo-video">
          <summary>{{ verdict(video.arm) }} · browser recording</summary>
          <video controls preload="none" playsinline :aria-label="`${verdict(video.arm)} synthetic browser recording`" :src="`/v1/reports/${reportId}/consent-results/${result.id}/videos/${video.arm}`">Your browser does not support WebM video. Use the recording link below.</video>
          <a :href="`/v1/reports/${reportId}/consent-results/${result.id}/videos/${video.arm}`" :download="`synthetic-${video.arm}.webm`">Download {{ verdict(video.arm) }} recording</a>
        </details>
        <p class="help">Videos are local and expire with this analysis. Download separately; JSON includes their hashes, not video files.</p>
      </section>
      <p v-else class="help">No browser recording is available for this run. New synthetic runs record each scenario.</p>
      <details><summary>Phase evidence · {{ result.assessment.bundle.observations.length }} snapshots</summary>
        <p class="evidence-legend">Red highlights identify snapshots cited by the assessment as contradiction evidence. Other snapshots are shown for context; they are not individual pass results.</p>
        <ul class="demo-observations"><li v-for="observation in result.assessment.bundle.observations" :key="observation.id" :class="{ 'contradiction-evidence': isContradiction(result, observation.id) }">
          <span class="evidence-label" :class="{ 'contradiction-label': isContradiction(result, observation.id) }">{{ isContradiction(result, observation.id) ? 'Contradiction evidence' : 'Context snapshot' }}</span><br>
          <strong>{{ verdict(observation.arm) }} / {{ verdict(observation.phase) }}</strong><br>
          Consent: {{ observation.consent_state }} · {{ observation.consent_verified ? 'state verified' : 'state not verified' }}<br>
          Cookies: <template v-if="observation.cookies.length"><span v-for="(cookie, index) in observation.cookies" :key="cookie.name"><span v-if="index">, </span><span :class="{ 'contradicting-cookie': isContradiction(result, observation.id) && cookie.category === 'advertising' }">{{ cookie.name }} ({{ cookie.category }})</span></span></template><span v-else>none</span><br>
          <p v-if="isContradiction(result, observation.id)" class="contradiction-reason">Advertising cookie present {{ observation.consent_state === 'rejected' ? 'after consent was rejected' : 'before consent was accepted' }}.</p>
          <small>{{ observation.event_time }} · Evidence ID: {{ observation.id }}</small>
        </li></ul>
      </details>
      <details><summary>Scope and limitations</summary><ul><li v-for="note in [...result.plan.limitations, ...result.assessment.limitations]" :key="note">{{ note }}</li></ul></details>
      <a :href="`/v1/reports/${reportId}/consent-results/${result.id}/export`" download>Download synthetic evidence JSON</a>
      <p class="help">Export before deleting the policy analysis, restarting the server or the session expires. Policy-only exports do not include these runs.</p>
    </article>
  </section>
</template>
<style scoped>
.consent-demo { border: 1px solid #816c49; border-left: 4px solid #e9bf76; border-radius: 10px; background: #30291e; margin-top: 1.5rem; padding: 1.25rem; }
.demo-heading { display: flex; align-items: center; flex-wrap: wrap; gap: .75rem; margin-bottom: .85rem; }
.demo-icon { display: grid; place-items: center; width: 36px; height: 36px; flex-shrink: 0; background: #57442b; color: #ffe0a7; border-radius: 9px; font-size: 16px; }
.demo-kicker { color: #e4c99b; font-size: 10px; letter-spacing: 1.3px; font-weight: 700; margin: 0 0 .2rem; }
.demo-heading h4 { color: #fff0d5; font-size: 19px; margin: 0; }
.demo-scope { margin-left: auto; color: #f3d7a7; border: 1px solid #8c7249; border-radius: 20px; padding: .2rem .6rem; font-size: 11px; }
.consent-demo > .help { color: #d6c7af; margin-bottom: 1rem; }
.consent-demo > .secondary { background: #4a3b26; border-color: #ac8952; color: #ffe2b2; font-weight: 700; }
.consent-demo > .secondary:hover:not(:disabled) { background: #624b2b; }
.demo-plan { background: #211e18; }
.demo-result { background: #112c2c; border-left: 3px solid #8fd9c8 !important; }
.demo-result h4 { color: #b7eddf; }
.demo-plan > h4 { color: #ffe0a7; }
@media (max-width: 480px) { .consent-demo { padding: 1rem; } .demo-scope { margin-left: 0; } }
.demo-plan, .demo-result { margin-top: 1rem; padding: 1rem; border: 1px solid #365158; border-radius: 12px; overflow-wrap: anywhere; }
.demo-ack { display: flex; gap: .7rem; align-items: start; margin: 1rem 0; }
.demo-ack input { width: auto; margin-top: .3rem; }
.demo-plan select { display: block; max-width: 100%; margin-top: .4rem; }
.demo-videos { margin: 1rem 0; padding: 1rem 0; border-top: 1px solid #486166; border-bottom: 1px solid #486166; }
.demo-video video { display: block; width: 100%; aspect-ratio: 3 / 2; background: #081418; border-radius: 6px; margin: .5rem 0; }
.demo-video a { font-size: 12px; }
.demo-observations { padding: 0; list-style: none; }
.demo-observations li { margin: 1rem 0; padding: 1rem; border: 1px solid #486166; border-radius: 8px; background: #14272c; }
.demo-observations li.contradiction-evidence { background: #3b2328; border-color: #b96d79; border-left: 4px solid #ff9da9; }
.evidence-label { display: inline-block; font-size: 11px; font-weight: 700; padding: .2rem .5rem; margin-bottom: .6rem; border-radius: 4px; color: #c0d2d7; background: #294249; }
.evidence-label.contradiction-label { color: #ffe2e6; background: #783b48; }
.contradicting-cookie { color: #ffe0e5; background: #713643; padding: .1rem .25rem; border-radius: 3px; font-weight: 700; }
.contradiction-reason { color: #ffc3cd; margin: .65rem 0; font-size: 13px; }
.evidence-legend { font-size: 12px; line-height: 1.6; color: #bed0d1; margin: .5rem 0; }
summary { cursor: pointer; padding: .5rem 0; }
</style>
