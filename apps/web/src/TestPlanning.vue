<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ConsentDemo from './ConsentDemo.vue'
import CollectionDemo from './CollectionDemo.vue'
import type { ReviewEvent } from './contracts'
const props = defineProps<{ reportId: string; candidateId: string; review?: ReviewEvent }>()
const emit = defineEmits<{ running: [active: boolean] }>()
interface Capability {
  family: string; behavior_to_check: string; evidence_needed: string[]; observability_limits: string[]
  status: string; executable_adapter: string | null; prerequisites: string[]
}
interface Plan {
  status: string; review: ReviewEvent | null; capabilities: Capability[]; conditions: string[]; exceptions: string[]
  timing: string[]; unresolved_references: string[]; notes: string[]
}
const plan = ref<Plan | null>(null)
const loading = ref(false)
const error = ref('')
const endpoint = computed(() => `/v1/reports/${props.reportId}/candidates/${props.candidateId}/test-plan`)
const canCollect = computed(() => plan.value?.capabilities.some(c => c.executable_adapter === 'synthetic-collection-v1'))
const canRun = computed(() => plan.value?.capabilities.some(c => c.executable_adapter === 'synthetic-consent-v1'))
let generation = 0
async function load() {
  const current = ++generation
  plan.value = null; error.value = ''; loading.value = true
  try {
    const response = await fetch(endpoint.value, { credentials: 'same-origin' })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Unable to load test plan.')
    if (current === generation) plan.value = data
  } catch (e) { if (current === generation) error.value = (e as Error).message }
  finally { if (current === generation) loading.value = false }
}
watch(() => [props.reportId, props.candidateId, props.review?.revision], load, { immediate: true })
function label(value: string) {
  return ({ synthetic_adapter_available: 'Synthetic demo available', adapter_not_implemented: 'Adapter not implemented',
    additional_evidence_required: 'Additional evidence required', unsupported: 'Unsupported',
    needs_interpretation_review: 'Interpretation needs clarification', planning_only: 'Planning only',
    synthetic_demo_available: 'Synthetic demo available', awaiting_review: 'Awaiting human review', excluded: 'Excluded' } as Record<string, string>)[value] || value
}
</script>
<template>
  <section class="test-planning" aria-label="Commitment test planning">
    <header><p class="eyebrow">FROM STATEMENT TO EVIDENCE</p><h4>Test planning</h4><span class="planning-status" v-if="plan">{{ label(plan.status) }}</span></header>
    <p class="help">Identify what could be checked and what evidence it needs. Suggestions do not establish a finding or authorize a test.</p>
    <p v-if="loading" role="status">Preparing capability plan…</p>
    <p v-if="error" role="alert">{{ error }} <button class="secondary" @click="load">Retry planning</button></p>
    <template v-if="plan">
      <p v-if="plan.status === 'awaiting_review'">Confirm or correct the interpretation to plan its assessment.</p>
      <p v-else-if="plan.status === 'excluded'">This statement is excluded from test consideration by its latest review.</p>
      <template v-else>
        <p class="help">Based on review revision {{ plan.review?.revision }} · deterministic planning suggestions</p>
        <dl class="plan-scope"><dt>Reviewed modality</dt><dd>{{ plan.review?.interpretation.modality }}</dd><dt>Conditions</dt><dd>{{ plan.conditions.join('; ') || 'Not resolved in the interpretation' }}</dd><dt>Exceptions</dt><dd>{{ plan.exceptions.join('; ') || 'None extracted; check the source' }}</dd><dt>Timing</dt><dd>{{ plan.timing.join('; ') || 'Not resolved in the interpretation' }}</dd></dl>
        <p v-if="plan.unresolved_references.length">Unresolved context: {{ plan.unresolved_references.join('; ') }}</p>
        <article v-for="capability in plan.capabilities" :key="capability.family" class="capability">
          <div class="capability-heading"><h4>{{ capability.family === 'other' ? 'Unmapped behavior' : capability.family }}</h4><span class="planning-status">{{ label(capability.status) }}</span></div>
          <p><strong>Behavior to check:</strong> {{ capability.behavior_to_check }}</p>
          <h5>Evidence needed</h5><ul><li v-for="item in capability.evidence_needed" :key="item">{{ item }}</li></ul>
          <h5>What this cannot establish</h5><ul><li v-for="item in capability.observability_limits" :key="item">{{ item }}</li></ul>
          <details><summary>Prerequisites</summary><ul><li v-for="item in capability.prerequisites" :key="item">{{ item }}</li></ul></details>
        </article>
        <a :href="`${endpoint}?download=true`" download>Download test plan JSON</a>
      </template>
      <details><summary>Planning limits</summary><ul><li v-for="note in plan.notes" :key="note">{{ note }}</li></ul></details>
    </template>
  </section>
  <CollectionDemo v-if="canCollect" :report-id="reportId" :candidate-id="candidateId" :review="review" @running="emit('running', $event)" />
  <ConsentDemo v-if="canRun" :report-id="reportId" :candidate-id="candidateId" :review="review" @running="emit('running', $event)" />
</template>
<style scoped>
.test-planning { margin-top: 1.5rem; padding: 1.25rem; border: 1px solid #726b92; border-left: 4px solid #c1b3ee; border-radius: 10px; background: #25253b; overflow-wrap: anywhere; }
header h4 { font-size: 19px; margin: .5rem 0; color: #eee8ff; }
header .eyebrow { color: #cfc2ef; font-size: 10px; }
.planning-status { display: inline-block; font-size: 11px; border: 1px solid #7a709c; border-radius: 20px; padding: .2rem .6rem; color: #e0d6f5; }
.test-planning > p { font-size: 13px; line-height: 1.65; margin-top: .8rem; color: #ccc7dc; }
.capability { padding: 1rem; margin: 1rem 0; background: #1b1d30; border: 1px solid #575276; border-radius: 8px; }
.capability-heading { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; margin-bottom: 1rem; }
.capability-heading h4 { text-transform: capitalize; margin: 0; }
h5 { font-size: 13px; margin: 1rem 0 .5rem; color: #e0d6f5; }
ul { padding-left: 1.2rem; font-size: 13px; color: #ccc7dc; }
li + li { margin-top: .5rem; }
summary { cursor: pointer; margin: .8rem 0; font-size: 13px; }
.plan-scope { font-size: 12px; }
.plan-scope dt { color: #b4a9ce; margin-top: .5rem; }
.plan-scope dd { margin-left: 0; }
@media (max-width: 480px) { .test-planning { padding: 1rem; } }
</style>
