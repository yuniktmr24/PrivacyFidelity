<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, ref} from 'vue'
import GuidedTimeline, {type Probe} from './GuidedTimeline.vue'
import StorageEvidence from './StorageEvidence.vue'
import ExperimentTimeline, {type Experiment} from './ExperimentTimeline.vue'
import hike from './hike.html?raw'
import harbor from './harbor.html?raw'

defineProps<{ready?:boolean; refreshing:boolean}>()
defineEmits<{refresh:[]}>()
type Action = {label:string; op:string; kind:string; name?:string}
type Step = {heading:string; step:number; phase:string; action:Action; available:Action[]; choice:number;
  offered:number[]; matches:{input_step:number; storage:string; key_id:string}[]}
type Report = {guided?:boolean;blocked_external_scripts?:number;strategy?:string;experiments?:Experiment[]|Probe[];origin:string;app_url?:string;policy_url?:string;source?:number;paragraph_count?:number;
  claim?:string;cookie_statement?:string;cookie_source?:number;cookie_counts?:{count:number}[];
  deferred?:{source:number;quote:string}[];blocked_presentational_resources?:number;phase:string; steps:Step[]; limit:number; started:string; statement:string;
  app_sha256:string; policy_sha256:string; elapsed_seconds?:number; goal?:{field:string; storage:string; checkbox?:string};
  outcome:string; reason?:string; inference:unknown[]; chromium?:string}
type Job = {id:string; status:string; report:Report}
const defaultPolicy = 'We never save your contact email in localStorage.'
const hikePolicy = `We use an email address to deliver your weekly hiking summary.
We store your trail nickname in localStorage only when Remember this hike is checked.
We retain the membership ledger for 30 days.`
const target=new URLSearchParams(location.search).get('target')
const adaptive=ref(target==='experiments'), fixed=ref(false), runFixed=ref(false)
const samplePolicy=computed(()=>adaptive.value?hikePolicy:defaultPolicy)
const sampleHTML=computed(()=>adaptive.value?hike.replace('CONDITION',fixed.value?'el("remember").checked':'true'):harbor)
type Mode='sample'|'file'|'url'
const mode=ref<Mode>('sample'), url=ref(''), runMode=ref<Mode>('sample')
const config=ref<{origins:string[];example:string;policy:string}>({origins:[],example:'',policy:''})
const sample=computed(()=>mode.value==='sample')
const statement=ref(samplePolicy.value), source=ref(''), consent=ref(false)
const id=ref(''), csrf=ref(''), busy=ref(false), stopping=ref(false), error=ref(''), pending=ref(false)
const job=ref<Job|null>(null)
const report=computed(()=>job.value?.report)
const discovery=computed(()=>report.value?.steps.filter(s=>s.phase==='Discovery')??[])
const replay=computed(()=>report.value?.steps.filter(s=>s.phase==='Replay')??[])
const complete=computed(()=>job.value?.status==='finished')
const candidate=computed(()=>complete.value && report.value?.outcome==='candidate')
const active=computed(()=>busy.value || pending.value)
const storageKey='pf-browser-run'
const experiments=computed(()=>report.value?.strategy==='adaptive')
const guidedTests=computed(()=>report.value?.guided ? report.value.experiments as Probe[] : [])
const sampleTests=computed(()=>report.value?.guided ? [] : (report.value?.experiments??[]) as Experiment[])
const outcomeLabel=computed(()=>({
  candidate:'Potential discrepancy reproduced',only_checked:'Marker observed only with the checkbox on',
  no_match:'No marker observed in these tests',stopped:'Stopped'
} as Record<string,string>)[report.value?.outcome||'']||'Inconclusive')
const appLabel=computed(()=>report.value?.app_url || (runMode.value!=='sample'?'Local HTML':
  experiments.value?'Hike journal · '+(runFixed.value?'After fix':'Original'):'Harbor'))
const firstIssue=computed(()=>sampleTests.value.find(t=>
  t.status==='reproduced' && !t.checked && t.discovery?.length))
const firstOn=computed(()=>sampleTests.value.find(t=>
  t.status==='reproduced' && t.checked && t.discovery?.length))
const observed=computed(()=>complete.value && report.value?.outcome==='observed')
const configured=computed(()=>sample.value||!!(consent.value && (mode.value==='file'?source.value.trim():url.value.trim())))
let restore=false
const label:Record<string,string>={click:'Click',test:'Enter test value',filler:'Enter filler',enter:'Press Enter',select:'Select'}
const marker=computed(()=>discovery.value.flatMap(s=>s.matches).find(m=>report.value?.goal?.storage==='both'||m.storage===report.value?.goal?.storage))
const selected=ref(-1)
const inspected=computed(()=>selected.value<0?discovery.value.at(-1):discovery.value[selected.value])
let timer=0, disposed=false

function strategy(value:boolean){
  if(value===adaptive.value)return
  adaptive.value=value
  if(sample.value)statement.value=samplePolicy.value
  consent.value=false
  error.value=''
}
function choose(next:Mode){
  if(mode.value===next) return
  mode.value=next; consent.value=false; source.value=''
  url.value=next==='url'?config.value.example:''
  statement.value=next==='url'?config.value.policy:next==='sample'?samplePolicy.value:''; error.value=''
}
async function load(event:Event){
  const file=(event.target as HTMLInputElement).files?.[0]
  consent.value=false; source.value=''; error.value=''
  if(!file) return
  if(file.size>100000||!file.name.match(/\.html?$/i)){
    error.value='Choose a self-contained .html file up to 100 KB.'; return
  }
  pending.value=true
  try{source.value=await file.text()}
  catch{error.value='Unable to read the selected file.'}
  finally{pending.value=false}
}
async function request<T>(url:string,body?:object):Promise<T>{
  const response=await fetch(url,body===undefined?{}:{method:'POST',headers:{
    'Content-Type':'application/json','X-PF-CSRF':csrf.value},body:JSON.stringify(body)})
  if(!response.ok){
    const details=await response.json().catch(()=>({}))
    throw new Error(typeof details.detail==='string'?details.detail:'Local request failed. Please retry.')
  }
  return response.json()
}
function explain(e:unknown){error.value=e instanceof Error?e.message:'Could not connect to the local agent.'}
async function poll(){
  try{
    const current=await request<Job>('/v1/browser-agent/'+id.value)
    if(disposed) return
    if(restore && (current.report.statement||current.report.app_url)){
      url.value=current.report.app_url||''
      if(current.report.strategy==='adaptive'){
        statement.value=current.report.policy_url || (runMode.value==='sample'?samplePolicy.value:'')
      }else statement.value=current.report.policy_url || (current.report.app_url?'':current.report.statement)
      restore=false
    }
    job.value=current
    if(current.status==='running'){timer=window.setTimeout(poll,550)}
    else {busy.value=false;stopping.value=false}
  }catch(e){explain(e);busy.value=false}
}
async function start(){
  if(active.value) return
  error.value=''; pending.value=true; selected.value=-1; stopping.value=false
  try{
    csrf.value=(await request<{csrf_token:string}>('/v1/session')).csrf_token
    const response=await request<{id:string}>('/v1/browser-agent',{
      ...(mode.value==='url'?{url:url.value.trim()}:{html:sample.value?sampleHTML.value:source.value}),
      ...(adaptive.value?{adaptive:true}:{}),policy:statement.value,authorized:'owned-synthetic'})
    id.value=response.id; runMode.value=mode.value; runFixed.value=fixed.value; restore=false
    sessionStorage.setItem(storageKey+'-strategy',adaptive.value?'experiments':'explore')
    sessionStorage.setItem(storageKey+'-fixed',String(fixed.value))
    sessionStorage.setItem(storageKey,id.value)
    sessionStorage.setItem(storageKey+'-source',mode.value)
    job.value=null;busy.value=true
    await poll()
  }catch(e){explain(e)}finally{pending.value=false}
}
async function stop(){
  try{stopping.value=true;await request('/v1/browser-agent/'+id.value+'/stop',{})}
  catch(e){explain(e);stopping.value=false}
}
function save(){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(job.value,null,2)],{type:'application/json'}))
  a.download='privacyfidelity-agent-'+id.value.slice(0,8)+'.json';a.click()
  window.setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
onMounted(async()=>{
  try{config.value=await request('/v1/browser-agent-config')}
  catch{error.value='Local URL configuration is unavailable.'}
  const stored=sessionStorage.getItem(storageKey)
  const wasAdaptive=sessionStorage.getItem(storageKey+'-strategy')==='experiments'
  if(!stored||!/^[a-f0-9]{32}$/.test(stored)){
    if(target==='local')choose('url')
    return
  }
  const prior=sessionStorage.getItem(storageKey+'-source')
  runMode.value=prior==='url'||prior==='file'?prior:'sample'
  const reload=(performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming)?.type==='reload'
  if(!reload && ((target==='experiments'&&!wasAdaptive)||(target==='local'&&runMode.value!=='url'))){
    if(target==='local')choose('url')
    return
  }
  strategy(wasAdaptive)
  fixed.value=runFixed.value=sessionStorage.getItem(storageKey+'-fixed')==='true'
  choose(runMode.value);restore=true
  id.value=stored;busy.value=true
  try{
    csrf.value=(await request<{csrf_token:string}>('/v1/session')).csrf_token
    await poll()
  }catch(e){busy.value=false;explain(e)}
})
onBeforeUnmount(()=>{disposed=true;window.clearTimeout(timer)})
</script>

<template>
<main class="agent">
  <div class="headline">
    <div><p class="eyebrow">EXPERIMENTAL MODE</p>
    <h1>Browser agent<span class="mint">.</span></h1>
    <p>Test a privacy statement in a local app. Follow the agent’s decisions and inspect the browser evidence behind each finding.</p></div>
    <div class="model"><span :class="{'status-dot':true,off:!ready}"></span>
      {{refreshing?'Checking model…':ready?'Qwen3 8B · Local':'Local model unavailable'}}
      <button v-if="!ready&&!refreshing" class="text-button" @click="$emit('refresh')">Check again</button></div>
  </div>
  <div class="layout">
    <form class="panel setup" :class="{demo:adaptive && sample}" @submit.prevent="start">
      <div class="section-top"><span class="step">01</span><h2>Test setup</h2></div>
      <fieldset :disabled="active">
        <legend>Test method</legend>
        <div class="tabs modes">
          <button type="button" :class="{active:!adaptive}" :aria-pressed="!adaptive" @click="strategy(false)">Explore one path</button>
          <button type="button" :class="{active:adaptive}" :aria-pressed="adaptive" @click="strategy(true)">Adaptive tests</button>
        </div>
        <label>Application</label>
        <div class="tabs modes">
          <button type="button" :class="{active:sample}" :aria-pressed="sample" @click="choose('sample')">Sample app</button>
          <button type="button" :class="{active:mode==='file'}" :aria-pressed="mode==='file'" @click="choose('file')">Local HTML</button>
          <button type="button" :class="{active:mode==='url'}" :aria-pressed="mode==='url'" @click="choose('url')">Local URL</button>
        </div>
        <div v-if="sample && adaptive" class="hike">
          <div class="app">
            <svg width="42" height="42" viewBox="0 0 44 44" aria-hidden="true">
              <rect width="44" height="44" rx="10" fill="#23454a"/>
              <path d="M6 33 18 11l7 12 5-8 9 18zM14 19l4 2 4-3M25 23l3 5" fill="none" stroke="#97e4d4" stroke-width="1.8" stroke-linejoin="round"/>
            </svg>
            <div><b>Hike journal</b><p>Fictional trail log · Two versions</p></div>
          </div>
          <div class="tabs modes">
            <button type="button" :class="{active:!fixed}" :aria-pressed="!fixed" @click="fixed=false">Original</button>
            <button type="button" :class="{active:fixed}" :aria-pressed="fixed" @click="fixed=true">After fix</button>
          </div>
        </div>
        <div v-else-if="sample" class="app">
          <svg width="42" height="42" viewBox="0 0 44 44" aria-hidden="true"><rect width="44" height="44" rx="10" fill="#23454a"/>
          <g fill="none" stroke="#97e4d4" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M10 26h24l-5 6H15z M14 26V16h16v10M18 16v-5h8v5M18 21h2m4 0h2M10 35h24"/></g></svg>
          <div><b>Harbor</b><p>Fictional lost property service</p></div>
        </div>
        <div v-else-if="mode==='url'">
          <label for="local-target">Application URL</label>
          <input id="local-target" v-model="url" required type="url" placeholder="http://127.0.0.1:PORT/"/>
          <p v-if="config.origins.length" class="help">Approved local servers · {{config.origins.join(', ')}}</p>
          <p v-else class="help">No local servers configured. Set PF_AGENT_ORIGINS when starting the workspace.</p>
          <div v-if="url===config.example && url" class="links">
            <a :href="url" target="_blank" rel="noopener noreferrer">Open app ↗</a>
            <a v-if="statement===config.policy" :href="config.policy" target="_blank" rel="noopener noreferrer">Read policy ↗</a>
          </div>
        </div>
        <div v-else>
          <label for="html">Choose an app you own or may test</label>
          <input id="html" type="file" accept=".html,.htm" @change="load"/>
          <p class="help">One trusted, self-contained HTML file up to 100 KB with inline scripts. Chromium runs it locally with external requests blocked. Reselect the file after a refresh.</p>
        </div>
        <label class="statement" for="promise">{{mode==='url'?'Privacy policy URL or text':adaptive?'Privacy policy':'Privacy promise'}}</label>
        <textarea v-if="mode==='url'" id="promise" v-model="statement" rows="3" maxlength="12000" required placeholder="Same-origin policy URL or full policy text"></textarea>
        <template v-else>
        <textarea id="promise" v-model="statement" maxlength="1000" :rows="adaptive?6:3" required :placeholder="adaptive?'We store your note in localStorage only when Remember is checked.':'We never store your search term in localStorage.'"></textarea>
        <p v-if="!adaptive" class="help">Use a single unconditional promise about a field in <code>localStorage</code> or <code>sessionStorage</code>.</p>
        </template>
        <p v-if="adaptive && mode==='url'" class="help">Qwen reads the notice and reachable controls. Each test uses synthetic input or counts cookies. Select any recorded action to inspect storage. External services remain blocked.</p>
        <p v-else-if="adaptive && !sample" class="help">Use one line like “We store your note in localStorage only when Remember is checked.” Match the text field and checkbox labels on the opening screen.</p>
        <p v-else-if="mode==='url'" class="help">Up to 12,000 UTF-8 bytes. The agent selects one explicit storage practice and can check a no-cookie statement. External services are blocked.</p>
        <label v-if="!sample" class="checkbox"><input type="checkbox" v-model="consent" required>
          I have permission to test this local app with synthetic data only.</label>
      </fieldset>
      <div v-if="error" class="error-box" role="alert">{{error}}</div>
      <p v-if="!ready&&!refreshing" class="help">Start Ollama with qwen3:8b installed, then check again.</p>
      <button v-if="busy" type="button" class="secondary wide" :disabled="stopping" @click="stop">{{stopping?'Stopping after current operation…':'Stop exploration'}}</button>
      <button v-else type="submit" class="primary wide" :disabled="!ready||active||!statement.trim()||!configured">
        {{pending?'Preparing…':adaptive?'Run experiments':complete?'Start new run':'Start exploration'}} <span aria-hidden="true">→</span></button>
      <p class="privacy-note">{{adaptive?'Up to three tests, each repeated in a clean browser session.':'Up to 12 decisions, then a fresh replay for a match in the named store.'}} Only the latest run is shown. Export before starting another.</p>
    </form>
    <section class="panel activity">
      <div class="section-top"><span class="step">02</span><h2>{{(report?.app_sha256?experiments:adaptive)?'Experiment log':'Activity'}}</h2>
        <button v-if="complete" type="button" class="secondary" @click="save">Export JSON</button>
        <span v-else class="small-label">{{busy?'LIVE':ready?'READY':'IDLE'}}</span>
      </div>
      <div v-if="!report" class="placeholder">
        <svg width="216" height="106" viewBox="0 0 216 106" fill="none" aria-hidden="true">
          <g stroke="#46737b" stroke-width="1.6"><rect x="24" y="6" width="133" height="86" rx="9" fill="#142f37"/><path d="M24 26H157M42 43H81M42 55H103M42 67H68"/>
          <rect x="101" y="42" width="91" height="54" rx="7" fill="#0e2029"/></g>
          <g fill="#86d8c6"><circle cx="36" cy="16" r="2"/><circle cx="44" cy="16" r="2"/><circle cx="52" cy="16" r="2"/></g>
          <path d="M115 80L132 66L147 73L173 56" stroke="#8ce6ce" stroke-width="2" stroke-linejoin="round"/>
          <circle cx="173" cy="56" r="5" fill="#8ce6ce"/><circle cx="115" cy="80" r="3" fill="#8ce6ce"/>
        </svg>
        <h3>{{busy?'Opening the experiment':adaptive?'Ready to design the first test':'No actions yet'}}</h3>
        <p v-if="adaptive">Qwen selects a policy statement and matching controls. Each repeated result guides the next comparison. You’ll see what changed and why.</p>
        <p v-else>The agent chooses from visible controls. Each step will appear here with the storage evidence it produced.</p>
      </div>
      <template v-else>
        <p v-if="report.app_sha256" class="help">{{appLabel}} · App {{report.app_sha256.slice(0,12)}}</p>
        <p v-if="complete && runMode==='sample' && (mode!==runMode || experiments!==adaptive || (experiments && runFixed!==fixed))" class="help">Showing the last run. Run the new setup to update these results.</p>
        <p v-if="!report.guided && report.source" class="help">Selected paragraph {{report.source}} of {{report.paragraph_count}} · {{report.goal?.field || 'Interpreting field'}} <span v-if="report.claim">· {{report.claim}}</span></p>
        <blockquote v-if="!report.guided && report.statement">{{report.statement}}</blockquote>
        <div v-if="busy" class="progress-box" role="status"><span class="spinner"></span>{{stopping?'Waiting for the current operation to finish':report.phase}}</div>
        <template v-if="report.guided">
          <div class="counts">
            <span><b>{{report.inference.length}}</b> Qwen decisions</span>
            <span><b>{{guidedTests.filter(t=>t.status==='reproduced').length}}</b> Matching replays</span>
            <span v-if="report.elapsed_seconds!=null"><b>{{report.elapsed_seconds.toFixed(1)}}s</b> Elapsed</span>
          </div>
          <p v-if="report.blocked_external_scripts" class="help">External scripts were blocked. These results describe only the restricted local copy.</p>
          <GuidedTimeline :key="id" :id="id" :origin="report.origin" :tests="guidedTests" :steps="report.steps"/>
          <div v-if="complete" class="result" role="status"><strong>{{report.outcome==='guided'?'Review the observations':report.outcome==='stopped'?'Stopped':'Incomplete investigation'}}</strong><p>{{report.reason}}</p></div>
          <p class="help">Each heading describes the measurement. Expand Qwen’s proposal to compare it with the actual steps. A matching replay only establishes that the samples repeated.</p>
        </template>
        <template v-else-if="experiments">
          <div v-if="complete" class="result" :class="{candidate}" role="status">
            <strong>{{outcomeLabel}}</strong>
            <p v-if="candidate && firstIssue">Test {{firstIssue.trial}} · {{firstIssue.finding}} The same result appeared on replay. Review the storage condition and retest after any change.</p>
            <p v-else-if="report.outcome==='only_checked'">Test {{firstOn?.trial}} · {{firstOn?.finding}} The same result appeared on replay. No off-state test showed the value in this store.</p>
            <p v-else>{{report.reason}}</p>
          </div>
          <ExperimentTimeline :key="id" :id="id" :tests="sampleTests" :checkbox="report.goal?.checkbox || ''"
            :steps="report.steps" :total="report.steps.length" :origin="report.origin"/>
          <p v-if="complete && (candidate || report.outcome==='only_checked')" class="help"><b>Why it stopped</b> {{report.reason}}</p>
        </template>
        <template v-else>
        <div v-if="complete" class="result" :class="{candidate}" role="status">
          <strong>{{candidate?'Potential discrepancy reproduced':observed?'Disclosed storage observed':report.outcome==='stopped'?'Stopped':'Inconclusive'}}</strong>
          <p v-if="(candidate||observed)&&marker">The marker entered in “{{discovery[marker.input_step-1]?.action.label}}” appeared in <code>{{marker.storage}}</code> after step {{discovery.length}} and again on replay. Review the field and cited passage.</p>
          <p v-else>{{report.reason}}</p>
        </div>
        <div class="counts" v-if="report.started">
          <span><b>{{discovery.length}}</b> Discovery steps</span><span><b>{{replay.length}}</b> Replay steps</span>
          <span v-if="report.elapsed_seconds!=null"><b>{{report.elapsed_seconds.toFixed(1)}}s</b> Elapsed</span>
        </div>
        <div v-if="discovery.length" class="steps">
          <button type="button" v-for="(step,i) in discovery" :key="i" @click="selected=i" :aria-pressed="inspected===step">
            <span class="number">{{i+1}}</span><span><strong>{{label[step.action.op]}} · {{step.action.label}}</strong><small>{{step.heading||'App screen'}}</small></span>
            <small class="hit" v-if="step.matches.length">{{step.matches[0].storage}}</small>
          </button>
        </div>
        <StorageEvidence v-if="inspected" :key="id" :id="id" :step="inspected.step" :total="report.steps.length" :origin="report.origin"/>
        <div v-if="inspected" class="inspect">
          <b>Step {{inspected.step}} · {{inspected.offered.length}} available actions</b>
          <details><summary>Actions the model could choose</summary>
            <ul><li v-for="n in inspected.offered" :key="n" :class="{mint:n===inspected.choice}">{{label[inspected.available[n-1].op]}} · {{inspected.available[n-1].label}} {{inspected.available[n-1].name}} {{n===inspected.choice?'✓':''}}</li></ul>
          </details>
        </div>
        <div v-if="report.cookie_statement" class="inspect">
          <b>Cookie snapshots · Paragraph {{report.cookie_source}}</b>
          <p v-if="!report.cookie_counts?.length">No snapshots captured.</p>
          <p v-else>{{report.cookie_counts.some(c=>c.count)?'Cookies observed. Review the run.':'No cookies present in '+report.cookie_counts.length+' snapshots. Transient writes could be missed.'}}</p>
          <details><summary>Policy passage</summary><p>{{report.cookie_statement}}</p></details>
        </div>
        <details v-if="report.deferred?.length"><summary>Other passages left untested</summary>
          <p v-for="d in report.deferred" :key="d.source" class="help">{{d.source}} · {{d.quote}}</p>
        </details>
        </template>
        <p v-if="report.app_url" class="help">Local copy only. External requests and background services were restricted.{{report.blocked_presentational_resources?' Some visual resources were blocked.':''}} No conclusions about servers or backups.</p>
        <details v-if="report.app_sha256" class="provenance"><summary>Run details</summary>
          <p>App SHA-256 · {{report.app_sha256}}</p><p>Policy SHA-256 · {{report.policy_sha256}}</p>
          <p>Model calls · {{report.inference.length}} <span v-if="report.chromium"> / Chromium {{report.chromium}}</span></p>
        </details>
      </template>
      <p class="privacy-note">Exports include the statement, headings and control labels. Snapshot evidence covers this browser path. Transient or transformed values can be missed. An absent marker cannot establish compliance.</p>
    </section>
  </div>
  <footer><span>PrivacyFidelity <span class="mint">/</span> Browser agent</span><span>Local testing · Synthetic data only</span></footer>
</main>
</template>

<style scoped>
.agent{padding-top:40px}
.headline,.model,.app,.counts,.steps button{display:flex;align-items:center;gap:13px}
.headline{justify-content:space-between;align-items:flex-end;margin-bottom:31px;flex-wrap:wrap}
.headline h1{font-size:clamp(38px,4vw,56px);letter-spacing:-2px;font-weight:580;margin:9px 0 10px;line-height:1.15}
.headline p{max-width:660px}
.model{font-size:13px;color:#b9d2ce;gap:9px;flex-wrap:wrap}
.off{background:#d3a17a}
.layout{display:grid;grid-template-columns:minmax(340px, .85fr) minmax(0,1.25fr);gap:24px;align-items:start}
.panel{min-width:0;overflow-wrap:anywhere}
.section-top{margin-bottom:22px;min-height:39px}
.section-top button{margin-left:auto;padding:8px 13px}
fieldset{padding:0;margin:0;border:0;min-width:0}
legend{font-size:14px;margin-bottom:9px;padding:0}
.tabs{margin-bottom:17px}
.modes button{font-size:13px;padding:10px 4px;line-height:1.3}
.links{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px;font-size:13px}
input[type=url]{font-size:14px;min-width:0}
.result:not(.candidate){color:#bbebdc}

.hike .tabs{margin:12px 0 0}
.setup label + .tabs{margin-top:8px}
.app p{font-size:13px}
.statement{margin:24px 0 8px}
textarea{min-height:108px;font-size:15px}
input[type=file]{width:100%;font-size:13px;color:#c0dfdf}
input::file-selector-button{background:#1d3c45;color:#b6e8de;border:1px solid #456871;border-radius:6px;padding:10px;cursor:pointer}
.checkbox input{flex-shrink:0}
.wide{width:100%;margin-top:24px}
.demo{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center}
.demo .section-top{grid-column:1;grid-row:1;margin-bottom:20px;gap:9px}
.demo .wide{grid-column:2;grid-row:1;margin:0 0 20px;font-size:14px;padding:10px 12px}
.demo fieldset,.demo p,.demo .error-box{grid-column:1/-1}
@media(max-width:1100px) and (min-width:871px),(max-width:420px){
.demo{display:block}.demo .wide{margin:18px 0 0}
}
.placeholder{display:flex;align-items:center;justify-content:center;flex-direction:column;min-height:344px;padding:24px;text-align:center;background:#0c1d25;border:1px dashed #36545a;border-radius:10px}
.placeholder h3{margin:20px 0 6px}
.placeholder p{max-width:335px;font-size:14px;line-height:1.6}
blockquote{font-size:15px;border-left:2px solid #6caca4;margin:12px 0 16px;padding:2px 0 2px 13px}
.result,.inspect{border-radius:8px;background:#192f39;padding:14px 17px}
.candidate{background:#322a22;color:#f5cf98;border:1px solid #745a39}
.result p,.inspect p,.provenance p{font-size:13px;margin-top:5px}
.candidate p{color:#e4d3c1}
.counts{margin:19px 0;font-size:12px;flex-wrap:wrap;color:#9bb6bb;gap:8px 24px}
.counts b{color:#e0edec;font-size:16px;margin-right:4px}
.steps button{width:100%;text-align:left;background:none;color:#deebed;font-size:14px;padding:11px;border-top:1px solid #263f49}
.steps button:hover,.steps button[aria-pressed=true]{background:#1a373d;border-radius:6px}
.steps small{display:block;color:#98b6b7;font-size:12px;margin-top:2px}
.steps .hit{color:#ebc48c;margin-left:auto}
.number{min-width:24px;text-align:center;color:#90dcca;font-size:12px}
.inspect{font-size:13px;margin-top:12px;background:#0b1c24}
details{font-size:13px;margin-top:12px}
summary{cursor:pointer;color:#91e4ce}
ul{padding-left:17px;color:#b7cacc}
@media(max-width:870px){.layout{grid-template-columns:1fr}.agent{padding-top:28px}.placeholder{min-height:240px}}
@media(max-width:500px){.panel{padding:16px}.steps button{gap:7px;flex-wrap:wrap}.steps button>span:nth-child(2){flex:1}.headline{margin-bottom:22px}.model{margin-top:5px}.counts{gap:12px}}
</style>
