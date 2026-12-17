<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Analysis, Candidate, ReviewEvent } from './contracts'
const props = defineProps<{ original: Candidate; events: ReviewEvent[]; reportId: string }>()
const emit = defineEmits<{ saved: [report: Analysis]; editing: [active: boolean] }>()
const reloadedEvents = ref<ReviewEvent[] | null>(null)
const history = computed(() => (reloadedEvents.value ?? props.events).filter(event => event.candidate_id === props.original.id))
const current = computed(() => history.value.at(-1)?.interpretation ?? props.original)
const editing = ref(false)
const draft = ref<Candidate>(clone(props.original))
const openedInterpretation = ref<Candidate>(clone(props.original))
const reviewer = ref('')
const note = ref('')
const decision = ref<ReviewEvent['decision']>('confirmed')
const expectedRevision = ref(0)
const saving = ref(false)
const message = ref('')
const conflict = ref(false)
const expired = ref(false)
const scalarFields = ['actor', 'action', 'recipient', 'purpose', 'condition'] as const
const listFields = ['data_categories', 'exceptions', 'temporal_constraints', 'unresolved_references'] as const
const lists = ref<Record<typeof listFields[number], string>>({ data_categories: '', exceptions: '', temporal_constraints: '', unresolved_references: '' })
function clone(candidate: Candidate): Candidate { return JSON.parse(JSON.stringify(candidate)) as Candidate }
function label(field: string) { return field.replaceAll('_', ' ') }
function openEditor() {
  reloadedEvents.value = null
  draft.value = clone(current.value)
  openedInterpretation.value = clone(current.value)
  for (const field of listFields) lists.value[field] = draft.value[field].join('\n')
  expectedRevision.value = history.value.at(-1)?.revision ?? 0
  decision.value = 'confirmed'; note.value = ''; message.value = ''; conflict.value = false; expired.value = false; editing.value = true; emit('editing', true)
}
async function refreshAfterConflict() {
  saving.value = true
  try {
    const response = await fetch(`/v1/reports/${encodeURIComponent(props.reportId)}`, { credentials: 'same-origin' })
    if (!response.ok) { expired.value = response.status === 404 || response.status === 401; throw new Error('Unable to reload this report. It may have expired. Your draft is still visible; copy it before starting a new scan.') }
    const report = await response.json() as Analysis
    // Do not replace the draft. Explicitly acknowledge the new revision before retrying.
    expectedRevision.value = report.reviews.filter(event => event.candidate_id === props.original.id).at(-1)?.revision ?? 0
    reloadedEvents.value = report.reviews
    openedInterpretation.value = clone(current.value)
    decision.value = 'corrected'
    conflict.value = false
    message.value = 'Latest review loaded below; your draft is unchanged and the decision is set to Correct. Compare it with the current interpretation and history below before saving again.'
  } catch (error) { message.value = error instanceof Error ? error.message : 'Unable to reload review history.' }
  finally { saving.value = false }
}
function cancel() { editing.value = false; emit('editing', false) }
async function save() {
  if (saving.value || conflict.value || expired.value) return
  saving.value = true; message.value = ''
  try {
    const session = await fetch('/v1/session', { credentials: 'same-origin' })
    if (!session.ok) throw new Error('Unable to refresh the local session. Your draft has been preserved.')
    const { csrf_token } = await session.json() as { csrf_token: string }
    const interpretation = clone(decision.value === 'corrected' ? draft.value : openedInterpretation.value)
    if (decision.value === 'corrected') {
    for (const field of scalarFields) interpretation[field] = interpretation[field]?.trim() || null
    for (const field of listFields) interpretation[field] = lists.value[field].split('\n').map(value => value.trim()).filter(Boolean)
    }
    // A confirmation or exclusion records the version originally opened, not a concurrent update.
    const response = await fetch(`/v1/reports/${encodeURIComponent(props.reportId)}/reviews`, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-PF-CSRF': csrf_token },
      body: JSON.stringify({ candidate_id: props.original.id, expected_revision: expectedRevision.value, reviewer: reviewer.value.trim(), note: note.value.trim(), decision: decision.value, interpretation }),
    })
    if (!response.ok) {
      conflict.value = response.status === 409
      expired.value = response.status === 404 || response.status === 401
      if (conflict.value) throw new Error('Another review changed this statement. Your draft is preserved. Reload the latest review, compare the changes, and choose your decision again.')
      if (expired.value) throw new Error('This report is unavailable or has expired. Your draft is preserved; copy it before starting a new scan.')
      let detail = ''
      try { const body = await response.json(); detail = typeof body.detail === 'string' ? body.detail : '' } catch { /* safe fallback */ }
      throw new Error(detail || 'The review could not be saved. Check that corrected interpretations differ from the current version and all required fields are complete. Your draft is preserved.')
    }
    const updated = await response.json() as Analysis
    reloadedEvents.value = updated.reviews
    emit('editing', false)
    emit('saved', updated)
    editing.value = false; message.value = 'Review saved. Behavior remains untested.'
  } catch (error) { message.value = error instanceof Error ? error.message : 'Unable to save this review. Your draft is preserved.' }
  finally { saving.value = false }
}
</script>

<template>
  <section class="human-review" aria-label="Human interpretation review">
    <header class="review-heading"><span class="review-icon" aria-hidden="true">✓</span><div><p class="review-kicker">YOUR INTERPRETATION</p><h4>Human review</h4></div><span class="review-state">{{ history.length ? 'Review recorded' : 'Needs review' }}</span></header>
    <p class="review-intro">Confirm, correct or exclude this interpretation. Your decisions are saved alongside the original extraction.</p>
    <button v-if="!editing" type="button" class="secondary review-button" @click="openEditor">{{ history.length ? 'Review again' : 'Review interpretation' }}</button>
    <form v-if="editing" class="review-editor" @submit.prevent="save">
      <h4>Review this interpretation</h4>
      <p class="help">The quotation and original extraction are preserved. This records your judgment only; it does not run a test. Reviewer names are self-reported, not authenticated identities.</p>
      <label>Reviewer name or identifier<input v-model="reviewer" required maxlength="120" :disabled="saving" autocomplete="off" /></label>
      <label>Decision<select aria-label="Decision" v-model="decision" :disabled="saving"><option value="confirmed">Confirm current interpretation</option><option value="corrected">Correct interpretation</option><option value="excluded">Exclude from future test consideration</option></select></label>
      <fieldset :disabled="decision !== 'corrected' || saving">
        <legend>Interpretation fields · editable when correcting</legend>
        <div class="review-field-grid">
          <label v-for="field in scalarFields" :key="field">{{ label(field) }}<textarea v-model="draft[field]" rows="2" maxlength="2000" /></label>
          <label>Modality<select aria-label="Modality" v-model="draft.modality"><option value="declare">Declared practice</option><option value="require">Obligation</option><option value="permit">Permission</option><option value="prohibit">Prohibition</option><option value="unknown">Unknown</option></select></label>
          <label>Potential observability<select aria-label="Potential observability" v-model="draft.observability"><option value="partial">Partial</option><option value="none">None</option><option value="unknown">Unknown</option></select></label>
          <label v-for="field in listFields" :key="field">{{ label(field) }} · one item per line<textarea v-model="lists[field]" rows="3" maxlength="12000" /></label>
        </div>
        <label>Interpretation rationale<textarea v-model="draft.rationale" required maxlength="2000" rows="3" /></label>
      </fieldset>
      <label>Reason for this decision<textarea v-model="note" required maxlength="2000" rows="3" :disabled="saving" /></label>
      <p class="help">Include the source context you checked. Changes are appended to the review history; they do not overwrite the original extraction.</p>
      <div class="input-actions"><button type="submit" class="primary" :disabled="saving || conflict || expired">{{ saving ? 'Saving…' : 'Save review' }}</button><button type="button" class="text-button" :disabled="saving" @click="cancel">Cancel and discard draft</button></div>
    </form>
    <p v-if="message" role="status" class="review-message">{{ message }}</p>
    <button v-if="conflict" type="button" class="secondary" :disabled="saving" @click="refreshAfterConflict">Reload latest review, keep my draft</button>
    <details class="review-audit"><summary>Original extraction (unchanged)</summary><dl class="audit-fields"><template v-for="(value, field) in original" :key="field"><dt>{{ label(String(field)) }}</dt><dd>{{ typeof value === 'object' ? JSON.stringify(value, null, 2) : value ?? 'Not resolved' }}</dd></template></dl></details>
    <details v-if="history.length" class="review-audit"><summary>Review history · {{ history.length }} decision{{ history.length === 1 ? '' : 's' }}</summary><p class="help">Append-only snapshots. Latest revision controls the displayed interpretation. Confirmation does not establish accuracy or testing eligibility.</p><article v-for="event in history" :key="event.revision"><h4>Revision {{ event.revision }} · {{ event.decision }}</h4><p>{{ event.reviewer }} · {{ new Date(event.reviewed_at).toLocaleString() }}</p><p>{{ event.note }}</p><details><summary>Full interpretation at this revision</summary><dl class="audit-fields"><template v-for="(value, field) in event.interpretation" :key="field"><dt>{{ label(String(field)) }}</dt><dd>{{ typeof value === 'object' ? JSON.stringify(value, null, 2) : value ?? 'Not resolved' }}</dd></template></dl></details></article></details>
  </section>
</template>

<style scoped>
.human-review { margin-top: 1.75rem; padding: 1.25rem; background: #172c42; border: 1px solid #4a6b91; border-left: 4px solid #92bfff; border-radius: 10px; }
.review-heading { display: flex; align-items: center; gap: .75rem; flex-wrap: wrap; margin-bottom: .85rem; }
.review-icon { display: grid; place-items: center; width: 36px; height: 36px; flex-shrink: 0; background: #29476a; color: #c2dcff; border-radius: 9px; font-size: 20px; }
.review-kicker { color: #b6ccec; font-size: 10px; letter-spacing: 1.3px; font-weight: 700; margin: 0 0 .2rem; }
.review-heading h4 { font-size: 19px; color: #edf4ff; margin: 0; }
.review-state { margin-left: auto; color: #c7dcf9; border: 1px solid #506d91; border-radius: 20px; padding: .2rem .6rem; font-size: 11px; }
.review-intro { color: #bdcee3; font-size: 13px; line-height: 1.65; margin-bottom: 1rem; }
.review-button { background: #b9d6ff; color: #142b47; border-color: #b9d6ff; font-weight: 700; }
.review-button:hover { background: #d0e4ff; }
.review-audit { border-top: 1px solid #385574; padding-top: .85rem; }
.review-audit summary { color: #bdd9ff; }
.review-editor { border-top: 1px solid #385574; padding-top: 1rem; }
@media (max-width: 480px) { .human-review { padding: 1rem; } .review-state { margin-left: 0; } }
</style>
