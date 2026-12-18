<script setup lang="ts">
import {ref} from 'vue'
import StorageEvidence from './StorageEvidence.vue'

type Comparison = {button:string|null; checked:boolean; compare_to:number}
export type Experiment = {
  trial:number; first_step:number; button:string|null; checked:boolean; compare_to:number|null
  status:string; question:string; why:string; chosen_by:string; finding?:string
  discovery?:string[]; replay?:string[]
  next?:{remaining:string[]; best:Comparison[]; scores:{
    test:Comparison; separated_pairs:number; predicts_marker:string[]; predicts_no_marker:string[]
  }[]}
}
const props=defineProps<{
  tests:Experiment[]; checkbox:string; id:string; origin:string; total:number
  steps:{phase:string;step:number}[]
}>()
const visible=ref(0)
const inspected=ref(0)
const status:Record<string,string>={
  planned:'Planned',running:'Testing',replaying:'Replaying',reproduced:'Replay matched',inconclusive:'Incomplete'
}
function available(step:number){
  return props.steps.some(s=>s.phase==='Discovery' && s.step===step)
}
function inspect(test:Experiment){
  if(visible.value===test.trial){visible.value=0;return}
  visible.value=test.trial
  inspected.value=test.first_step+[2,1,0].find(n=>available(test.first_step+n))!
}
function outcome(test:Experiment){
  if(test.finding)return test.finding
  if(test.status==='inconclusive')return 'No verified result. Inspect the recorded steps.'
  if(test.discovery)return test.discovery.length?'Marker observed. Checking a fresh session.':'No marker observed. Checking a fresh session.'
  return 'Waiting for the first storage snapshots.'
}
</script>

<template>
  <ol class="timeline">
    <li v-for="test in tests" :key="test.trial">
      <div class="test-head">
        <span class="index">TEST {{test.trial}}</span>
        <strong>{{test.button || 'Wait without clicking'}}</strong>
        <span class="state" :class="{done:test.status==='reproduced'}">{{status[test.status]}}</span>
      </div>
      <p class="question">{{test.question}}</p>
      <p><b>{{test.trial===1?'Why start here':'Why this next test'}}</b> {{test.why}}</p>
      <p class="finding" :class="{flag:!test.checked && test.finding && test.discovery?.length}">
        <b>Finding</b> {{outcome(test)}}
      </p>
      <div class="tools">
        <button type="button" v-if="available(test.first_step)" :aria-expanded="visible===test.trial" @click="inspect(test)">
          {{visible===test.trial?'Hide evidence':'Inspect evidence'}} {{visible===test.trial?'−':'+'}}
        </button>
        <small>{{test.chosen_by}}</small>
      </div>
      <div v-if="visible===test.trial">
        <div class="milestones">
          <button type="button" v-for="(text,i) in ['Checkbox '+(test.checked?'on':'off'),'Type value',test.button || 'Wait']"
                  :key="i" :disabled="!available(test.first_step+i)" :aria-pressed="inspected===test.first_step+i"
                  @click="inspected=test.first_step+i">{{text}}</button>
        </div>
        <StorageEvidence :id="id" :step="inspected" :total="total" :origin="origin"/>
      </div>
      <details v-if="test.next">
        <summary>How the agent compared follow-ups</summary>
        <p>{{test.next.remaining.length}} {{test.next.remaining.length===1?'storage pattern still fits':'storage patterns still fit'}} the final snapshots.
          The agent changes one factor from a prior test and prefers the option that separates the most pairs of predictions.
          Local Qwen breaks ties.</p>
        <p v-if="test.next.remaining.length===1">Remaining prediction · {{test.next.remaining[0]}}</p>
        <div class="option" v-for="(item,i) in test.next.scores" :key="i">
          <span>{{item.test.button || 'Wait'}} · {{checkbox}} {{item.test.checked?'on':'off'}} <b v-if="tests[test.trial]?.button===item.test.button && tests[test.trial]?.checked===item.test.checked">· Chosen</b></span>
          <span>{{item.separated_pairs}} {{item.separated_pairs===1?'pair':'pairs'}}</span>
        </div>
        <p v-if="!test.next.best.length">No further comparison distinguishes those patterns.</p>
      </details>
    </li>
  </ol>
</template>

<style scoped>
.timeline{list-style:none;padding:0;margin:18px 0 0}
li{border-top:1px solid #324951;padding:18px 0 16px}
li:last-child{padding-bottom:0}
.test-head,.tools,.milestones,.option{display:flex;align-items:center;gap:8px 12px;flex-wrap:wrap}
.index{color:#98e2ce;font-size:11px;font-weight:700;letter-spacing:1.2px}
.state{margin-left:auto;color:#f2c892;font-size:12px}
.done{color:#a2ddce}
p{margin-top:8px;color:#afc5ca;font-size:14px;line-height:1.5}
p.question{font-size:15px;color:#e3efef}
b{color:#d2e6e5;font-weight:600;margin-right:5px}
.finding{margin:12px 0 10px;border-left:2px solid #649998;padding:4px 0 4px 11px;color:#c5dbd9}
.flag{border-color:#d6a565;color:#f2d6b0}
.tools{justify-content:space-between}
small{font-size:12px;color:#a4bfc4}
button,summary{cursor:pointer;color:#93dfcf;background:transparent;padding:0;font-size:13px}
details{margin-top:9px}
details p,.option{font-size:13px}
.option{padding:5px 0;border-bottom:1px solid #2a4149;justify-content:space-between}
.milestones{gap:5px;margin-top:14px}
.milestones button{color:#afc9d0;background:#0c1c24;border:1px solid #34515a;border-radius:6px;padding:6px 9px}
.milestones button[aria-pressed=true]{background:#23464b;color:#c2ffef;border-color:#76c6b8}
@media(max-width:490px){.state{margin-left:0}.test-head{gap:5px 9px}p{font-size:13px}}
</style>
