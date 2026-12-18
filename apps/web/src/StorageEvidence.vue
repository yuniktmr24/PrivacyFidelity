<script setup lang="ts">
import {computed,ref,watch} from 'vue'

interface Change {
  storage:string; key:string; key_id:string; change:string; inputs:number[]
  before:string|null; after:string|null
}
interface Frame {
  phase:string; step:number; input:string|null; rows:Change[]; omitted:number
  counts:Record<string,[number,number]>
}
const props=defineProps<{id:string; step:number; total:number; origin:string}>()
const frames=ref<Frame[]>([])
const replay=ref(false), failed=ref(false)
const phase=computed(()=>replay.value?'Replay':'Discovery')
const current=computed(()=>frames.value.find(x=>x.step===props.step && x.phase===phase.value))
const replayExists=computed(()=>frames.value.some(x=>x.step===props.step && x.phase==='Replay'))
const inputs=computed(()=>frames.value.filter(x=>x.phase===phase.value && x.input && (x.step===props.step ||
  current.value?.rows.some(r=>r.inputs.includes(x.step)))))
// For long JSON values, compare the same matching leaf on both sides first.
function focus(item:Change){
  const value=item.after
  if(!value||value.length<150||!item.inputs.length)return null
  const needles=inputs.value.map(x=>x.input?.match(/pf[a-f0-9]{16}/)?.[0]).filter(Boolean) as string[]
  function find(tree:unknown,path:string[]):string[]|null {
    if(typeof tree==='string' && needles.some(n=>tree.includes(n)))return path
    if(tree && typeof tree==='object'){
      for(const [key,child] of Object.entries(tree)){
        const match=find(child,[...path,key])
        if(match)return match
      }
    }
    return null
  }
  try {
    const after=JSON.parse(value), path=find(after,[])
    if(!path?.length)return null
    const keys=path
    function leaf(tree:unknown):string{
      let node=tree
      for(const key of keys){
        if(!node||typeof node!=='object'||!Object.hasOwn(node,key))return 'Field absent'
        node=(node as Record<string,unknown>)[key]
      }
      return typeof node==='string'?node:'‹hidden›'
    }
    return {path:path.map(k=>/^\d+$/.test(k)?'['+k+']':'.'+k).join('').replace(/^\./,''),
      before:item.before===null?'Key absent':leaf(JSON.parse(item.before)),after:leaf(after)}
  }catch{return null}
}
const entries=computed(()=>current.value?.rows.map(item=>({...item,focus:focus(item)}))||[])
function parts(value:string){
  return value.split(/(pf[a-f0-9]{16}(?:@example\.invalid)?)/g)
}
const sides=['before','after'] as const
watch(()=>props.step,()=>{if(!replayExists.value)replay.value=false})
watch(()=>[props.id,props.total], async (_,__,cleanup)=>{
  const controller=new AbortController()
  cleanup(()=>controller.abort())
  failed.value=false
  try{
    const result=await fetch('/v1/browser-agent/'+props.id+'/evidence',{signal:controller.signal})
    if(!result.ok)throw new Error()
    frames.value=await result.json()
  }catch{if(!controller.signal.aborted)failed.value=true}
},{immediate:true})
</script>

<template>
  <details class="evidence" open>
    <summary>Storage evidence <small>Step {{step}}</small></summary>
    <div class="toolbar">
      <div class="switch">
        <button type="button" :aria-pressed="!replay" @click="replay=false">Discovery</button>
        <button type="button" :disabled="!replayExists" :aria-pressed="replay" @click="replay=true">Replay</button>
      </div>
      <code>{{origin}}</code>
    </div>
    <p v-if="failed" role="alert">Storage details unavailable. Check the local session and refresh.</p>
    <template v-else-if="current">
      <div v-for="input in inputs" :key="input.step" class="value">
        Test value from step {{input.step}} <code>{{input.input}}</code>
      </div>
      <article v-for="item in entries" :key="item.storage+item.key_id">
        <div class="key"><small>{{item.storage}}</small><b>{{item.key}}</b>
          <span>{{item.change}}</span>
        </div>
        <p v-if="item.focus" class="path">Matching field <code>{{item.focus.path}}</code></p>
        <div class="pair">
          <div v-for="side in sides" :key="side">
            <b>{{side}}</b>
            <span v-if="item[side]===null">Key absent</span>
            <code v-else><template v-for="(part,i) in parts(item.focus?.[side]??item[side]??'')" :key="i"><mark v-if="i%2">{{part}}</mark><template v-else>{{part}}</template></template></code>
          </div>
        </div>
        <details v-if="item.focus" class="raw"><summary>Full masked values</summary>
          <div v-for="side in sides" :key="side"><b>{{side}}</b><pre>{{item[side]??'Key absent'}}</pre></div>
        </details>
      </article>
      <p v-if="!current.rows.length">No storage changes or marker matches in these snapshots.</p>
      <p v-if="current.omitted">{{current.omitted}} additional entries omitted.</p>
      <div class="counts"><span v-for="(pair,store) in current.counts" :key="store">{{store}} · {{pair[0]}} → {{pair[1]}} keys</span></div>
      <p>Captured in a separate Chromium session. Only generated test values are revealed. Other values are masked. This view stays out of the JSON export.</p>
    </template>
    <p v-else>Loading browser snapshots…</p>
  </details>
</template>

<style scoped>
.evidence{font-size:13px;background:#0b1c24;border-radius:10px;padding:16px;margin-top:16px;min-width:0;overflow-wrap:anywhere;border:1px solid #305057}
summary{font-size:15px;font-weight:650;color:#c8f4ec;cursor:pointer}
summary small{float:right;color:#97b9be;font-weight:500;padding-top:2px}
.toolbar,.key,.counts{display:flex;align-items:center;flex-wrap:wrap;gap:9px}
.toolbar{justify-content:space-between;margin:14px 0;color:#abc9c9;font-size:12px}
.switch{display:flex;gap:3px;padding:3px;border:1px solid #28434b;border-radius:7px}
.switch button{font-size:12px;padding:7px 12px;border-radius:5px;background:none;color:#bad0d0}
.switch button[aria-pressed=true]{background:#20504e;color:#b8fbe6}
.switch button:disabled{cursor:default}
article{border:1px solid #294650;background:#10272f;border-radius:7px;margin-top:13px}
.key{padding:11px 13px;border-bottom:1px solid #294650}
.key small{color:#9ebec0;font-size:11px}
.key b{font:600 13px ui-monospace,monospace}
.key span{font-size:11px;color:#9ae4cd;margin-left:auto;text-transform:capitalize}
.path,.raw{padding:9px 13px;border-top:1px solid #294650;margin:0}
.path code{color:#b4e9df;margin-left:4px}
.raw summary{font-size:12px;color:#9ccecc}
.raw b{text-transform:capitalize}
.raw div{margin-top:12px}
pre{font-size:12px;white-space:pre-wrap}
mark{border-radius:3px;background:#9ae7cf;color:#112d2d;font-weight:650}
.pair{display:grid;grid-template-columns:1fr 1fr}
.pair>div{min-width:0;padding:13px}
.pair>div+div{border-left:1px solid #294650}
.pair b{display:block;text-transform:uppercase;color:#95b9bb;font-size:10px;letter-spacing:1px;margin-bottom:6px}
.pair span,.counts,.value{color:#9dbebf;font-size:12px}
.value code,.pair code{display:block;color:#aaf1d8;margin-top:4px;font-size:13px;white-space:pre-wrap;user-select:all}
.counts{gap:8px 18px;margin-top:12px}
p{font-size:12px;margin-top:10px;line-height:1.55}
@media(max-width:600px){.pair{grid-template-columns:1fr}.pair>div+div{border-top:1px solid #294650;border-left:0}.evidence{padding:12px}}
</style>
