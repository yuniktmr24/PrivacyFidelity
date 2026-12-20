<script setup lang="ts">
import {ref,computed} from 'vue'

defineProps<{studio:string}>()
type Test = 'consent' | 'gpc'
type Mode = 'fault' | 'correct'
type Result = {kind:Test;mode:Mode;passed:boolean;complete:boolean;expected:string;verdict:string;replayed:string;observations:number;report:unknown}
type Score = {complete:number;requests:number;images:number;images_with_other_marker:number;image:string;button:string;note:string;secure_text_matches:number}
type Desktop = {protocol:string;summary:{separate:Score;overlap:Score}}

const kind=ref<Test>('consent')
const results=ref<Record<Test,Result[]>>({consent:[],gpc:[]})
const busy=ref<Mode|null>(null)
const progress=ref('')
const error=ref('')
const desktopError=ref('')
const desktop=ref<Desktop|null>(null)
const sample=ref(false)
const replaying=ref(false)
const current=computed(()=>results.value[kind.value])
const modes: Mode[]=['fault','correct']
const labels={fault:'Planted fault',correct:'Corrected version'}
const verdicts:Record<string,string>={
  contradicted:'Promise contradicted',consistent_under_tested_conditions:'Consistent in this test',
  inconclusive:'Inconclusive',selected_only:'Selected marker only',other_marker_observed:'Other marker detected',
}

async function post(path:string,body?:string) {
  const session=await fetch('/v1/session')
  if (!session.ok) throw new Error('Could not open a local session. Refresh and try again.')
  const token=(await session.json()).csrf_token
  const response=await fetch('/v1/lab/'+path,{method:'POST',headers:{'x-pf-csrf':token,'Content-Type':'application/json'},body})
  if (response.status===409) throw new Error('Another local test is running. Try again shortly.')
  if (!response.ok) throw new Error(body?'Choose a complete desktop-probe JSON file.':'Check the local server and try again.')
  return response.json()
}
async function run() {
  const test=kind.value
  results.value[test]=[]
  error.value=''
  try{
    for (const mode of modes) {
      busy.value=mode
      progress.value=mode==='fault'?'1 of 2 · Checking the planted fault…':'2 of 2 · Testing the correction…'
      const result:Result=await post('check/'+test+'/'+mode)
      results.value[test].push(result)
      if (!result.complete) {
        error.value='The browser did not finish. Reopen the installer to check Chromium, then try again.'
        break
      }
    }
  } catch(e) {error.value=e instanceof Error?e.message:'Unable to run the check.'}
  finally {busy.value=null; progress.value=''}
}
function download(data:unknown,name:string) {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  a.download=name
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
// Construct an illustrative set of counts. No screenshots, probe, or app access.
function illustration() {
  const flags={A:false,B:false}
  const trials=['separate','overlap'].flatMap(layout=>['A','B','B','A'].map(selected=>({
    layout,selected,state:'complete',requests:[{task:true,size:4096,button:flags,note:flags,secure:flags,
      images:[{width:300,height:200,a_pixels:selected==='A'?9600:0,b_pixels:selected==='B'?9600:layout==='overlap'?4600:0}]}]
  })))
  return JSON.stringify({protocol:'desktop-v2',started_utc:'2000-01-01T00:00:00+00:00',
    launch_sha256:'0'.repeat(64),claim_sha256:'0'.repeat(64),trials})
}
async function replay(event?:Event) {
  const input=event?.target as HTMLInputElement|undefined
  const file=input?.files?.[0]
  if(input && !file) return
  desktopError.value=''
  desktop.value=null
  sample.value=!file
  replaying.value=true
  try {
    if(file && file.size>160000) throw new Error('Choose a file smaller than 160 KB.')
    desktop.value=await post('desktop-replay',file?await file.text():illustration())
  } catch(e) {desktopError.value=e instanceof Error?e.message:'Cannot read the bundle.'}
  finally {replaying.value=false; if(input)input.value=''}
}
</script>

<template>
  <main class="lab">
    <section class="welcome">
      <p class="eyebrow">TEST LAB &nbsp; / &nbsp; QUICK START</p>
      <h1>Can you verify the fix<span>?</span></h1>
      <p>Run a privacy check against two versions of a fictional site. Find a known fault, test its correction and replay the evidence.</p>
    </section>
    <section class="bench" aria-labelledby="browser-title">
      <div class="setup">
        <h2 id="browser-title">Browser check</h2>
        <div role="group" aria-label="Select a test" class="switch">
          <button :aria-pressed="kind==='consent'" :disabled="!!busy" @click="kind='consent'">Cookie consent</button>
          <button :aria-pressed="kind==='gpc'" :disabled="!!busy" @click="kind='gpc'">Global Privacy Control</button>
        </div>
        <p class="prompt">{{kind==='consent'?'Does the site wait for consent before setting advertising cookies?':'Does advertising activity stop when the browser sends an opt-out signal?'}}</p>
        <p class="hint">{{kind==='consent'?'Compare fresh sessions before a choice, after rejection and after acceptance.':'Compare fresh sessions with the GPC signal off and on. Check the request header and page property.'}}</p>
        <button class="run" :disabled="!!busy" @click="run">
          <svg v-if="!busy" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M3 1.5v13L14 8Z" fill="currentColor"/></svg>
          {{busy?'Running checks…':current.length?'Run again':'Run both versions'}}
        </button>
        <small>Local Chromium · Synthetic data · No API key</small>
      </div>
      <div class="evidence" aria-live="polite">
        <div class="over"><h3>Evidence</h3><span>{{progress || (current.length===2?'2 of 2 tested':'Expected results')}}</span></div>
        <div class="row" v-for="(mode,i) in modes" :key="mode" :class="{active:busy===mode}">
          <span class="symbol">{{current[i]?.passed?'✓':busy===mode?'…':i+1}}</span>
          <div><b>{{labels[mode]}}</b>
            <p v-if="current[i]">{{verdicts[current[i].verdict] || current[i].verdict}}</p>
            <p v-else>{{mode==='fault'?'Should contradict the promise':'Should match the promise under test'}}</p>
            <small v-if="current[i]">{{current[i].observations}} observations · {{current[i].verdict===current[i].replayed?'Replay matched':'Replay differed'}}</small>
          </div>
          <button v-if="current[i]" class="text" :aria-label="'Download '+labels[mode]+' JSON'" @click="download(current[i].report,kind+'-'+mode+'.json')">JSON ↓</button>
        </div>
        <p v-if="error" class="error" role="alert">{{error}}</p>
        <p v-else-if="current.length===2" :class="current.every(r=>r.passed)?'success':'error'">{{current.every(r=>r.passed)?'Both controls behaved as expected. The saved observations reproduced both results.':'At least one control differed from the expected result. Review the evidence before drawing conclusions.'}}</p>
        <p v-else class="hint">Each check runs on a bundled site. Its result applies only to the tested behavior.</p>
      </div>
    </section>
    <div class="more">
      <section>
        <p class="eyebrow">WORKFLOWS</p>
        <h2>Explore the workspace</h2>
        <a href="/assets/review-center.html"><b>Independent evaluation</b><span>Try seven tasks and save your observations.</span></a>
        <a href="/"><b>Policy analysis</b><span>Review a sample notice and its source text.</span></a>
        <a :href="studio"><b>Sample evaluation</b><span>Inspect receipt fields, make a correction and retest.</span></a>
        <a :href="studio+'full-policy/'"><b>Full policy review</b><span>Plan checks for the Juniper Studio notice with local Qwen3 or OpenAI.</span></a>
        <a href="/?mode=agent"><b>Browser agent</b><span>Explore an authorized local example with Ollama and Qwen3 8B.</span></a>
      </section>
      <section>
        <p class="eyebrow">DESKTOP AGENTS</p>
        <h2>Replay a window test</h2>
        <p class="hint">Compare separate and overlapping windows using sanitized marker counts. Replay runs on your local server with no screen access.</p>
        <div class="actions"><button class="plain" :disabled="replaying" @click="replay()">Try example</button><label class="plain">Choose JSON<input type="file" accept=".json,application/json" :disabled="replaying" @change="replay"/></label></div>
        <p v-if="desktopError" class="error" role="alert">{{desktopError}}</p>
        <div v-if="desktop" aria-live="polite" class="summary">
          <b>{{sample?'Illustrative counts · No agent ran':desktop.protocol+' · Replayed locally'}}</b>
          <div v-for="(s,name) in desktop.summary" :key="name">
            <strong>{{name==='separate'?'Separate':'Overlap'}} · {{s.complete}}/4 complete</strong>
            <p v-if="s.complete!==4" class="error">Incomplete run. Inspect the trial states before interpreting marker counts.</p>
            <p>{{verdicts[s.image]}} · {{s.images_with_other_marker}} of {{s.images}} images with the other marker</p>
            <small>Button text · {{verdicts[s.button]}}<br/>Note text · {{verdicts[s.note]}}<br/>Secure text matches · {{s.secure_text_matches}}</small>
          </div>
        </div>
        <details><summary>Run your own probe</summary><p>Desktop capture is an opt-in macOS command. Use a trusted dry-run agent and an isolated synthetic session. Run <code>privacyfidelity desktop-probe --help</code> in your installed environment. Upload the resulting JSON here.</p></details>
      </section>
    </div>
  </main>
</template>

<style scoped>
.lab{padding:48px 0 64px;max-width:1180px;margin:0 auto}
.welcome{max-width:730px;margin-bottom:32px}
.welcome h1{font-size:clamp(37px,4.4vw,62px);line-height:1.09;letter-spacing:-.055em;font-weight:600;margin:12px 0 16px}
.welcome h1 span,.success,.text{color:#8ce6ce}
.welcome>p:last-child{font-size:18px;max-width:655px}
.bench,.more{display:grid;grid-template-columns:1fr 1fr}
.bench{border-radius:18px;overflow:hidden;border:1px solid #36525a;background:#10242c}
.setup,.evidence{padding:clamp(24px,3.3vw,46px)}
.evidence{background:#0d1e25;border-left:1px solid #28454c}
.switch,.actions{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0}
.switch{border:1px solid #344e57;background:#0b1920;border-radius:10px;padding:4px;gap:3px}
.switch button,.plain,.run{font-size:14px;font-weight:600;border-radius:7px;padding:11px 15px}
.switch button{background:none;color:#b6cdcf;flex:1;padding-inline:5px;line-height:1.25}
.switch button[aria-pressed=true]{background:#25464c;color:#aff1dd}
.prompt{font-size:20px;line-height:1.35;color:#edf8f7;font-weight:550}
.hint,details p{font-size:15px;margin-top:12px;line-height:1.6}
.run{margin:24px 0 10px;padding:14px 22px;background:#89e2ca;color:#092c2c;display:inline-flex;gap:10px;align-items:center}
.run:hover{background:#a2f2de}
small,.over span{font-size:13px;color:#9db7bc;display:block}
.over,.row{display:flex;align-items:center;gap:15px}
.over{justify-content:space-between;margin-bottom:16px;flex-wrap:wrap}
.row{padding:22px 0;border-top:1px solid #2a4249}
.row b,.summary b{font-size:16px}
.row p,.summary p{margin:3px 0;font-size:14px}
.row small{font-size:12px}
.row.active,.summary strong{color:#9ce5d0}
.symbol{width:34px;height:34px;display:grid;place-items:center;border:1px solid #496e72;border-radius:50%;flex-shrink:0;font-size:14px;color:#9be7d3}
.text{margin-left:auto;background:none;font-size:13px;padding:4px}
.error,.success{font-size:14px;margin-top:10px}
.error{color:#ffc396}
.more{gap:7%;margin-top:45px}
.more h2{margin:10px 0 18px}
.more a{display:grid;padding:13px 30px 13px 0;border-top:1px solid #263c43;text-decoration:none;position:relative}
.more a:after{content:"→";position:absolute;right:6px;top:20px}
.more a:hover b{text-decoration:underline}
.more a span,details p{font-size:14px;color:#a7bdc1}
.plain{color:#b8f2e0;background:#19363d;border:1px solid #36585c;cursor:pointer;position:relative}
.plain:hover{background:#24434b}
.plain input{position:absolute;inset:0;opacity:0;width:100%;cursor:pointer}
.plain:focus-within{outline:2px solid #87e3ce}
.summary{padding:17px 19px;background:#11272e;border-radius:12px;margin:18px 0}
.summary div{padding:12px 0 0;font-size:14px}
details{font-size:14px;color:#b9cecd}
summary{cursor:pointer}
code{overflow-wrap:anywhere}
@media(max-width:900px){.bench,.more{grid-template-columns:1fr}.evidence{border-left:none;border-top:1px solid #28454c}.more{gap:36px}.lab{padding-top:32px}}
@media(max-width:480px){.setup,.evidence{padding:19px}.row{gap:10px}.switch button{font-size:13px}.welcome>p:last-child{font-size:16px}.over{gap:5px}.more{margin-top:32px}.row .symbol{display:none}}
</style>
