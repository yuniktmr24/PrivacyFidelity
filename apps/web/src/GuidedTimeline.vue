<script setup lang="ts">
import {ref} from 'vue'
import StorageEvidence from './StorageEvidence.vue'
type Observation={stores:string[]; cookies:number; marker_in_field:boolean|null}
export type Probe={
  basis?:string; next_clause?:string; prediction:{question:string}
  trial:number;question:string;why:string;source:number;quote:string;signal:string;expect:string
  status:string;assessment?:string;finding?:string;discovery?:Observation[]; replay?:Observation[]
}
type Step={trial?:number;step:number;phase:string;action:{label:string;op:string};cookies?:number}
const props=defineProps<{id:string;origin:string;tests:Probe[];steps:Step[]}>()
const selected=ref(0)
function actions(n:number){return props.steps.filter(s=>s.phase==='Discovery' && s.trial===n)}
function summary(sample?:Observation) {
  if(!sample)return 'Pending'
  if (!sample.stores.length) return sample.marker_in_field===null?'Before input':'No marker'
  return [...new Set(sample.stores)].map(s=>{
    const n=sample.stores.filter(k=>k===s).length
    return n===1?s:s+' × '+n
  }).join(' + ')
}
</script>

<template>
  <article v-for="test in tests" :key="test.trial">
    <header><b>TEST {{test.trial}}</b>
      <span>{{test.status==='reproduced'?'Replay matched':test.status==='inconclusive'?'Incomplete':test.status==='running'?'Observing':'Replaying'}}</span>
    </header>
    <h3>{{test.question}}</h3>
    <p class="quote">Clause {{test.source}} · {{test.quote}}</p>
    <p v-if="test.next_clause" class="quote">Clause {{test.source+1}} · {{test.next_clause}}</p>
    <p v-if="test.trial>1 && test.basis"><strong>Why these options</strong> {{test.basis}}</p>
    <details>
      <summary>Qwen’s proposal and reasoning</summary>
      <p>{{test.prediction.question}}</p>
      <p>{{test.why}}</p>
      <p>Only the steps recorded below were tested. The proposal can describe a broader condition.</p>
    </details>
    <p><strong>Model prediction</strong> {{test.signal}} · {{test.expect}}</p>
    <button v-for="(step,i) in actions(test.trial)" :key="step.step"
        type="button" :aria-expanded="selected===step.step" @click="selected=selected===step.step?0:step.step">
      <span>{{i+1}} · {{step.action.op==='test'?'Type in ':''}}{{step.action.label}}</span>
      <small v-if="test.signal==='cookies'">{{step.cookies}} cookies · Replay {{test.replay?.[i]?.cookies ?? 'pending'}}</small>
      <small v-else>{{summary(test.discovery?.[i])}} · Replay {{summary(test.replay?.[i])}}</small>
    </button>
    <StorageEvidence v-if="actions(test.trial).some(s=>s.step===selected)"
      :id="id" :step="selected" :total="steps.length" :origin="origin"/>
    <p v-if="test.finding" class="finding" :class="{alert:test.assessment==='review'||test.assessment==='inconclusive'}">
      <strong>Recorded result</strong> {{test.finding}}
    </p>
  </article>
</template>
<style scoped>
article{border-top:1px solid #334950;margin-top:18px;padding-top:18px;overflow-wrap:anywhere}
header,button{display:flex;gap:6px 12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
header{font-size:12px;color:#9ddcca;letter-spacing:.05em}
h3{font-size:16px;line-height:1.45;margin:10px 0;color:#e7f4f6}
p{font-size:14px;line-height:1.55;color:#b6cdd1;margin:8px 0}
summary{cursor:pointer;font-size:14px;color:#9ddcca}
strong{color:#e0edf0;margin-right:5px}
.quote{padding-left:12px;border-left:2px solid #527b86}
button{width:100%;border:1px solid #3d535c;border-radius:8px;padding:10px;font:inherit;font-size:13px;margin:6px 0;background:#11252d;color:#cbe5eb;cursor:pointer;text-align:left}
button:hover,button[aria-expanded=true]{border-color:#8ddfcb}
small{color:#a4c4cc;font-size:12px}
.finding{color:#9ee6d4}
.alert{color:#ffce87}
</style>
