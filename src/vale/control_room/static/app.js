const $ = id => document.getElementById(id);
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const lerp = (from, to, amount) => from + (to - from) * amount;
const safe = (value, fallback = "—") => value === null || value === undefined || value === "" ? fallback : value;
const pct = value => `${Math.round((Number(value) || 0) * 100)}%`;
const ms = value => { const n = Number(value) || 0; return n >= 1000 ? `${(n / 1000).toFixed(2)} s` : `${n.toFixed(n < 10 ? 1 : 0)} ms`; };
const escapeHtml = text => { const node = document.createElement("div"); node.textContent = text; return node.innerHTML; };
const average = values => values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : 0;
const variance = values => { if (values.length < 2) return 0; const mean = average(values); return average(values.map(value => (value - mean) ** 2)); };

const profileFields = ["curiosity", "kindness", "nonchalance", "humor", "independence", "epistemic_humility", "verbosity", "directness", "playfulness", "initiative", "motion_activity"];
const profileLabels = {curiosity:"Ciekawość",kindness:"Życzliwość",nonchalance:"Swoboda",humor:"Humor",independence:"Niezależność",epistemic_humility:"Pokora poznawcza",verbosity:"Rozmowność",directness:"Bezpośredniość",playfulness:"Figlarność",initiative:"Inicjatywa",motion_activity:"Aktywność ruchu"};
const scenarios = ["USER_ENTERS_ROOM", "USER_LEAVES", "USER_SPEAKS", "USER_LOOKS_AT_VALE", "USER_LOOKS_AWAY", "SECOND_PERSON_ENTERS", "LOUD_SOUND", "NO_ACTIVITY", "USER_INTERRUPTS", "VALE_INITIATES", "VALE_ERROR"];
const motionSequences = [
  {name:"STILLNESS", label:"Spokojna obecność", pose:{j1:0,j2:-8,j3:25,j4:0}, style:"STILL", duration:4500},
  {name:"ATTEND", label:"Zwrócenie uwagi", pose:{j1:2,j2:-15,j3:32,j4:23.5}, style:"ATTENTIVE", duration:2800},
  {name:"LISTEN", label:"Aktywne słuchanie", pose:{j1:-2,j2:-18,j3:38,j4:25.5}, style:"STILL", duration:3800},
  {name:"THINK", label:"Namysł", pose:{j1:-5,j2:0,j3:15,j4:42}, style:"CAUTIOUS", duration:3600},
  {name:"CURIOUS", label:"Ciekawość", pose:{j1:-4,j2:-22,j3:40,j4:27}, style:"ATTENTIVE", duration:3000},
  {name:"RECOVER", label:"Powrót do neutralnej", pose:{j1:0,j2:-8,j3:25,j4:0}, style:"CALM", duration:3200}
];

const motionProfiles = {
  STILL:{frequency:1.15,maxV:38,maxA:105,maxJ:520},
  CALM:{frequency:1.55,maxV:52,maxA:150,maxJ:720},
  ATTENTIVE:{frequency:2.05,maxV:72,maxA:220,maxJ:1050},
  PLAYFUL:{frequency:2.45,maxV:88,maxA:280,maxJ:1350},
  CAUTIOUS:{frequency:1,maxV:30,maxA:80,maxJ:360}
};

const attentionPresets = ["CENTER","LEFT_15","LEFT_30","RIGHT_15","RIGHT_30","UP_15","DOWN_15","UP_LEFT","UP_RIGHT","DOWN_LEFT","DOWN_RIGHT","NEAR","FAR"];
const labTarget = {x:.215617187,y:-.95,z:.568180191};
const motionTuning = {smoothing:7,deadzone:.06,persistence:.8,gaze:35,movement:.08};

class UnifiedMotionEngine {
  constructor(initial = {j1:0,j2:-8,j3:25,j4:0}) {
    this.position = {...initial}; this.velocity = {j1:0,j2:0,j3:0,j4:0}; this.acceleration = {j1:0,j2:0,j3:0,j4:0}; this.target = {...initial}; this.settled = true; this.accumulator = 0; this.elapsed = 0; this.duration = 0; this.coefficients = null; this.styleName = null;
  }
  snap(target) {
    this.position={...target};this.target={...target};this.velocity={j1:0,j2:0,j3:0,j4:0};this.acceleration={j1:0,j2:0,j3:0,j4:0};this.coefficients=null;this.elapsed=0;this.duration=0;this.settled=true;
  }
  step(target, dt, styleName) {
    const profile = motionProfiles[styleName] || motionProfiles.CALM;
    if (!this.coefficients || this.styleName !== styleName || ["j1","j2","j3","j4"].some(key => Math.abs(target[key]-this.target[key]) > .025)) this.plan(target, profile, styleName);
    this.accumulator += clamp(dt, 0, .25);
    const fixedStep = 1 / 240;
    while (this.accumulator + 1e-12 >= fixedStep) {
      this.accumulator -= fixedStep; this.elapsed = Math.min(this.duration, this.elapsed + fixedStep); this.sample(this.elapsed);
    }
    const error = Math.max(...["j1","j2","j3","j4"].map(key => Math.abs(this.target[key] - this.position[key])));
    const speed = Math.max(...Object.values(this.velocity).map(Math.abs));
    this.settled = this.elapsed >= this.duration && error < .08 && speed < .12;
    if (this.settled) {
      this.position = {...this.target};
      this.velocity = {j1:0,j2:0,j3:0,j4:0};
      this.acceleration = {j1:0,j2:0,j3:0,j4:0};
    }
    return {position:this.position, error, settled:this.settled};
  }
  plan(target, profile, styleName) {
    this.target = {...target}; this.styleName = styleName; this.elapsed = 0;
    const scales={j1:.76,j2:.56,j3:.72,j4:1};
    this.duration=Math.max(.3,...["j1","j2","j3","j4"].map(key=>{const distance=Math.abs(target[key]-this.position[key]),scale=scales[key];return Math.max(1.2*1.875*distance/(profile.maxV*scale),1.2*Math.sqrt(5.774*distance/(profile.maxA*scale)),1.2*Math.cbrt(60*distance/(profile.maxJ*scale)),1.2*Math.abs(this.velocity[key])/(profile.maxA*scale));}));
    this.coefficients={};
    for(const key of ["j1","j2","j3","j4"]){const t=this.duration,start=this.position[key],v=this.velocity[key],a=this.acceleration[key],delta=target[key]-start;this.coefficients[key]=[start,v,a/2,(20*delta-12*v*t-3*a*t*t)/(2*t**3),(-30*delta+16*v*t+3*a*t*t)/(2*t**4),(12*delta-6*v*t-a*t*t)/(2*t**5)];}
  }
  sample(time) {
    for(const key of ["j1","j2","j3","j4"]){const [a0,a1,a2,a3,a4,a5]=this.coefficients[key],t=time;this.position[key]=a0+a1*t+a2*t**2+a3*t**3+a4*t**4+a5*t**5;this.velocity[key]=a1+2*a2*t+3*a3*t**2+4*a4*t**3+5*a5*t**4;this.acceleration[key]=2*a2+6*a3*t+12*a4*t**2+20*a5*t**3;}
    if(time>=this.duration){this.position={...this.target};this.velocity={j1:0,j2:0,j3:0,j4:0};this.acceleration={j1:0,j2:0,j3:0,j4:0};}
  }
}

class AttentionCascade {
  constructor(){this.x=0;this.y=0;this.held=0;this.level=1;}
  update(target,confidence,dt){const alpha=1-Math.exp(-Math.min(.25,dt)*7),wanted=confidence>=.45?target:{x:0,y:0},previous=this.x;this.x+=((wanted.x||0)-this.x)*alpha;this.y+=((wanted.y||0)-this.y)*alpha;const displacement=Math.max(Math.abs(this.x),Math.abs(this.y));this.held=Math.abs(this.x-previous)<.025?this.held+dt:0;if(displacement<.06)this.level=1;else if(displacement>.56&&this.held>.65)this.level=3;else if(displacement>.2&&this.held>.22)this.level=Math.max(this.level,2);else if(displacement<.15)this.level=1;return{eyesX:displacement<.06?0:this.x,eyesY:displacement<.06?0:this.y,displayX:this.level>=2?this.x:0,displayY:this.level>=2?this.y:0,armX:this.level>=3?this.x:0,level:this.level};}
}

let state = null;
let microphone = false;
let privacy = false;
let robotHome = null;
let faceState = "neutral";
let actionUnits = {};
let semanticTarget = {j1:0,j2:-8,j3:25,j4:0};
let gazeTarget = {x:0,y:0};
let gaze = {x:0,y:0};
let saccade = {x:0,y:0,targetX:0,targetY:0,nextAt:0};
let blink = 1;
let blinkStarted = 0;
let nextBlinkAt = performance.now() + 2800;
let motionStyle = "CALM";
let motionOverride = null;
let lastFrameAt = performance.now();
let frameTimes = [];
let uiFps = 0;
let frameCount = 0;
let frameWindowStart = performance.now();
let droppedFrames = 0;
let renderSamples = [];
let cognitiveRenders = 0;
let cognitiveWindowStart = performance.now();
let cognitiveRenderHz = 0;
let lastMessageKey = "";
let lastHistoryKey = "";
let lastPresenceAt = performance.now();
let recording = false;
let recordedFrames = [];
let replay = null;
let orbitEnabled = false;
let lastInspectorRender = 0;
const motionEngine = new UnifiedMotionEngine();
const attentionCascade = new AttentionCascade();
let attentionOutput = {eyesX:0,eyesY:0,displayX:0,displayY:0,armX:0,level:1};
let observationConfidence = 0;
let solvedPose = {j1:0,j2:-8,j3:25,j4:0};
let motionSolution = null;
let solvePending = false;
let queuedSolve = null;
let lastSolveAt = 0;
let lastTrackedAt = 0;
let filteredTrack = {x:0,y:0,initialized:false};
let lastRequestedTrack = {x:Number.NaN,y:Number.NaN};
let attentionControlMode = "TRACKING";
let labPaused = false;
let labStepRequested = false;
let labSpeed = 1;
const digitalTwin = new DigitalTwin($("digitalTwinHost"));
window.__valeTwin = digitalTwin;

async function api(path, body = {}) {
  const response = await fetch(path, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || "Runtime nie odpowiedział");
  return value;
}
function toast(text) { const node = $("toast"); node.textContent = text; node.classList.add("show"); clearTimeout(node._timer); node._timer = setTimeout(() => node.classList.remove("show"), 2400); }

async function solveAttention(request, force = false) {
  const now = performance.now();
  const payload = {...request,current:{...motionEngine.position},weights:{gaze:motionTuning.gaze,movement:motionTuning.movement}};
  if (solvePending || (!force && now-lastSolveAt < 240)) { queuedSolve=payload; return; }
  solvePending=true;lastSolveAt=now;$('solverStatus').textContent="SOLVING";
  try {
    const result=await api("/api/motion/solve",payload);
    motionSolution=result;
    solvedPose={...result.logical_angles_deg};
    const target=result.target?.position_m;
    if(target){labTarget.x=Number(target[0]);labTarget.y=Number(target[1]);labTarget.z=Number(target[2]);digitalTwin.setAttentionTarget(target);syncTargetEditor();}
    renderSolverSolution();
    $('solverStatus').textContent=result.converged===false?"BEST FEASIBLE":"CONVERGED";
  } catch(error) {$('solverStatus').textContent="ERROR";toast(error.message);}
  finally {solvePending=false;if(queuedSolve){const next=queuedSolve;queuedSolve=null;setTimeout(()=>solveAttention(next,true),0);}}
}

function updateTrackedAttention(observation) {
  if(attentionControlMode!=="TRACKING")return;
  const now=performance.now();
  const center=observation?.center;
  if(observation?.person_present&&Array.isArray(center)&&Number(observation.confidence)>=.45){
    let x=Number(center[0])||0,y=Number(center[1])||0;
    if(Math.abs(x)<motionTuning.deadzone)x=0;if(Math.abs(y)<motionTuning.deadzone)y=0;
    const alpha=filteredTrack.initialized?1-Math.exp(-.08*motionTuning.smoothing):1;
    filteredTrack.x=lerp(filteredTrack.x,x,alpha);filteredTrack.y=lerp(filteredTrack.y,y,alpha);filteredTrack.initialized=true;lastTrackedAt=now;
    const moved=!Number.isFinite(lastRequestedTrack.x)||Math.hypot(filteredTrack.x-lastRequestedTrack.x,filteredTrack.y-lastRequestedTrack.y)>.025;
    if(moved){lastRequestedTrack={x:filteredTrack.x,y:filteredTrack.y};solveAttention({mode:"camera",x:filteredTrack.x,y:filteredTrack.y,depth_m:.85,confidence:Number(observation.confidence)});}
  } else if(filteredTrack.initialized&&now-lastTrackedAt>motionTuning.persistence*1000){
    filteredTrack={x:0,y:0,initialized:false};solveAttention({mode:"neutral"});
  }
}

function renderSolverSolution(){
  if(!motionSolution)return;
  const target=motionSolution.target?.position_m||[0,0,0],actual=motionSolution.head_pose?.position_m||[0,0,0],logical=motionSolution.logical_angles_deg||{},urdf=motionSolution.urdf_angles_deg||{},hardware=motionSolution.hardware_angles_deg||{};
  $('targetSource').textContent=motionSolution.target?.source||motionSolution.mode||"SYNTHETIC";
  $('solverMetrics').innerHTML=[
    ["ALIGNMENT",`${Number(motionSolution.target_alignment_error_deg||0).toFixed(2)} deg`],
    ["POSITION ERROR",`${(Number(motionSolution.position_error_m||0)*1000).toFixed(1)} mm`],
    ["LIMIT MARGIN",`${Number(motionSolution.minimum_limit_margin_deg||0).toFixed(1)} deg`],
    ["TARGET",target.map(value=>Number(value).toFixed(3)).join(" / ")],
    ["ACTUAL HEAD",actual.map(value=>Number(value).toFixed(3)).join(" / ")],
    ["COST",Number(motionSolution.cost||0).toFixed(4)],
  ].map(([label,value])=>`<article><small>${label}</small><b>${value}</b></article>`).join("");
  $('frameReadout').innerHTML=[['LOGICAL',logical],['URDF',urdf],['HARDWARE',hardware]].map(([label,angles])=>`<div><small>${label}</small><b>${['j1','j2','j3','j4'].map(key=>Number(angles[key]||0).toFixed(1)).join(' / ')} deg</b></div>`).join('');
  $('solverWhy').textContent=motionSolution.why||"Constrained head-pose solution.";
}

function syncTargetEditor(){for(const axis of ['x','y','z']){const input=$(`target-${axis}`),output=$(`target-${axis}-value`);if(input)input.value=labTarget[axis];if(output)output.textContent=`${labTarget[axis].toFixed(3)} m`;}}

function faceClass(value) {
  const key = String(value || "neutral").toLowerCase();
  return {listen:"listening",answer:"speaking",speak:"speaking",think:"thinking",curious:"interested",attend_user:"interested"}[key] || key;
}
function intentCopy(intent) {
  return {
    OBSERVE:["Obserwuję","Spokojnie obserwuje otoczenie."],ATTEND_USER:["Widzę Cię","Kieruje uwagę na Ciebie."],LISTEN:["Słucham","Oddaje Ci przestrzeń i utrzymuje uwagę."],WAIT:["Myślę","Łączy wypowiedź z kontekstem."],ANSWER:["Odpowiadam","Mówi i pozostaje gotowy na przerwanie."],ASK:["Mam impuls","Inicjatywa przeszła test wartości i kosztu przerwania."],ACKNOWLEDGE:["Rozumiem","Krótko potwierdza informację."],JOKE:["Bawi mnie to","Reaguje lekkim humorem."],LOOK_ASIDE:["Rozglądam się","Krótko przenosi uwagę bez ciągłego ruchu."],NO_RESPONSE:["Zostaję w ciszy","Nie wymusza interakcji."],ERROR_RECOVERY:["Tryb ostrożny","Wraca do bezpiecznego stanu."]
  }[intent] || [String(intent || "Obserwuję").replaceAll("_"," "),"Aktualizuje zachowanie."];
}

function renderCognitive(next) {
  const started = performance.now();
  state = next; cognitiveRenders += 1;
  const world = next.world || {}; const person = world.person || {}; const observation = world.observation || {}; const selfState = world.self_state || {}; const behavior = next.behavior || {}; const embodiment = next.embodiment || {}; const expression = next.expression || {};
  const degraded = selfState.runtime === "DEGRADED";
  $("runtimeStatus").classList.toggle("degraded", degraded);
  $("runtimeStatus").querySelector("span").textContent = degraded ? "DEGRADED" : "LIVE";
  $("presenceLabel").textContent = person.present ? `Obecność · ${safe(person.track_id,"detected")}` : "Czekam na obecność";
  $("trackId").textContent = safe(person.track_id,"NO TARGET"); $("confidence").textContent = pct(observation.confidence);
  observationConfidence = Number(observation.confidence || 0);
  updateTrackedAttention(observation);
  const copy = intentCopy(behavior.intent);
  $("intention").querySelector("span").textContent = behavior.intent || "OBSERVE"; $("simStatus").textContent = behavior.intent || "OBSERVE";
  $("conversationState").textContent = copy[0]; $("intentionReason").textContent = behavior.reason || copy[1];
  $("bodyPose").textContent = expression.body_pose || embodiment.body_pose || "IDLE"; $("stateWords").textContent = stateWords(next);
  $("turnPhase").textContent = expression.turn_phase || "OPEN";
  const pose = expression.target_pose || embodiment.arm_pose || {};
  semanticTarget = {
    j1:Number(pose.j1 ?? pose.base_deg ?? 0),j2:Number(pose.j2 ?? pose.shoulder_deg ?? -8),j3:Number(pose.j3 ?? pose.elbow_deg ?? 25),j4:Number(pose.j4 ?? pose.wrist_deg ?? 30)
  };
  gazeTarget = {x:clamp(Number(expression.action_units?.gaze_x ?? embodiment.gaze?.x) || 0,-1,1),y:clamp(Number(expression.action_units?.gaze_y ?? embodiment.gaze?.y) || 0,-1,1)};
  actionUnits = expression.action_units || {}; faceState = faceClass(expression.face_state || embodiment.face_state); motionStyle = expression.motion_style || embodiment.motion_style || "CALM";
  microphone = !!selfState.microphone_active; $("micButton").classList.toggle("active",microphone); $("voiceNote").textContent = microphone ? "MIKROFON SŁUCHA" : "TEKST GOTOWY";
  if (person.present) lastPresenceAt = performance.now();
  renderMeters(next.internal || {}); renderTrace(next.trace?.steps || []); renderMotion(next); renderProviders(next.providers || {}); renderPerformance(next.performance || {}); renderLatency(next.latency || {}); renderDiagnostics(next); renderMessages(next.conversation || []); renderStreaming(next.streaming_text || ""); renderMemory(next); renderHistory(next.conversation || []); renderComputeMode(next.compute_mode || "HYBRID");
  if (recording) { recordedFrames.push({at:performance.now(),target:{...semanticTarget},style:motionStyle,face:faceState,units:{...actionUnits},gaze:{...gazeTarget}}); if (recordedFrames.length > 300) stopRecording(); updateReplayStatus(); }
  renderSamples.push(performance.now() - started); if (renderSamples.length > 120) renderSamples.shift();
}

function stateWords(next) { const intent = next.behavior?.intent || "OBSERVE"; const present=!!next.world?.person?.present; const energy = Number(next.internal?.social_energy || 0); const mood = !present&&intent==="OBSERVE" ? "Spokojny" : energy > .68 ? "Zaangażowany" : energy < .32 ? "Cichy" : "Spokojny"; const focus = present ? "Obecny" : "Obserwuje"; const action = {LISTEN:"Słucha",WAIT:"Myśli",ANSWER:"Mówi",ATTEND_USER:"Uważny",JOKE:"Rozbawiony",LOOK_ASIDE:"Rozgląda się"}[intent]; return `${mood} · ${action || focus}`; }
function renderMeters(values) { const keys=["curiosity","engagement","social_energy","playfulness","seriousness","uncertainty"]; $("internalState").innerHTML=keys.map(key=>`<div class="meter"><span>${key.replaceAll("_"," ").toUpperCase()}</span><div class="meter-track"><div class="meter-fill" style="width:${pct(values[key])}"></div></div><b>${pct(values[key])}</b></div>`).join(""); }
function renderTrace(steps) { $("decisionTrace").innerHTML=steps.slice(-5).map(step=>`<div class="trace-step"><i></i><div><b>${escapeHtml(step.code)}</b><br>${escapeHtml(step.detail)}</div></div>`).join(""); }
function renderMotion(next) { const expression=next.expression||{}; const pose=expression.target_pose||{}; const geometry=next.geometry||{}; $("motionState").innerHTML=[["Plan",expression.body_pose],["Styl",expression.motion_style],["J1",`${Number(pose.j1||0).toFixed(1)}°`],["J2",`${Number(pose.j2||0).toFixed(1)}°`],["J3",`${Number(pose.j3||0).toFixed(1)}°`],["J4",`${Number(pose.j4||0).toFixed(1)}°`],["Ramię",`${Number(geometry.upper_arm_vector_mm?.[0]||0).toFixed(0)} mm`],["Ekran",geometry.display?.model]].map(([k,v])=>`<div><dt>${k}</dt><dd>${safe(v)}</dd></div>`).join(""); }
function renderProviders(providers) { $("providers").innerHTML=["llm","vision","stt","tts","memory"].map(key=>`<div class="provider"><span>${key.toUpperCase()}</span><b class="${providers[key]==="DEGRADED"?"degraded":""}">${safe(providers[key],"UNKNOWN")}</b></div>`).join(""); }
function renderPerformance(perf) { const values=[["RUNTIME",`${Number(perf.runtime_loop_hz||0).toFixed(1)} Hz`],["KAMERA",`${Number(perf.camera_source_fps||0).toFixed(1)} fps`],["UI",`${uiFps.toFixed(0)} fps`],["RENDER",`${average(renderSamples).toFixed(2)} ms`],["WARIANCJA",`${variance(frameTimes).toFixed(2)} ms²`],["DROP",String(droppedFrames)],["BŁĄD POZY",`${currentPoseError().toFixed(2)}°`],["STABILNOŚĆ",motionEngine.settled?"SETTLED":"MOVING"]]; $("performance").innerHTML=values.map(([key,value])=>`<div>${key}<b>${value}</b></div>`).join(""); }
function renderLatency(latency) { const values=[["VISION",latency.vision_latency_ms],["FIRST TOKEN",latency.llm_first_token_latency_ms],["LLM TOTAL",latency.llm_total_latency_ms],["END TO END",latency.end_to_end_latency_ms]]; $("latency").innerHTML=values.map(([key,value])=>`<div>${key}<b>${ms(value)}</b></div>`).join(""); }
function renderDiagnostics(next) { const degraded=Object.entries(next.providers||{}).filter(([,value])=>value==="DEGRADED").map(([key])=>key.toUpperCase()); $("diagnostics").textContent=degraded.length?`Ograniczone moduły: ${degraded.join(", ")}. Rdzeń produktu i tryb tekstowy pozostają aktywne.`:"Wszystkie aktywne moduły działają prawidłowo."; }
function renderMessages(messages) { const key=messages.map(message=>`${message.role}:${message.timestamp}:${message.text}`).join("|"); if(key===lastMessageKey)return; lastMessageKey=key; $("messages").innerHTML=messages.length?messages.map(message=>`<article class="message ${message.role}"><small>${message.role==="user"?"TY":"VALE"}</small><p>${escapeHtml(message.text)}</p><time>${new Date(message.timestamp*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</time></article>`).join(""):`<div class="welcome-message"><small>VALE</small><p>Jestem. Możesz mówić albo pisać.</p></div>`; $("messages").scrollTop=$("messages").scrollHeight; }
function renderStreaming(text) { const node=$("streaming"); node.classList.toggle("hidden",!text); node.querySelector("p").textContent=text; }
function renderMemory(next) { $("memoryCount").textContent=next.memory?.retrieved_count||0; const familiar=Number(next.world?.relationship?.familiarity||0); $("familiarity").textContent=familiar>.65?"znajoma obecność":familiar>.25?"rosnąca znajomość":"nowa relacja"; }
function renderHistory(messages) { const key=messages.map(message=>`${message.timestamp}:${message.text}`).join("|"); if(key===lastHistoryKey)return; lastHistoryKey=key; $("historyTimeline").innerHTML=messages.length?messages.slice().reverse().map(message=>`<article class="history-item"><time>${new Date(message.timestamp*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"})}</time><div><small>${message.role==="user"?"USER":"VALE"}</small><p>${escapeHtml(message.text)}</p></div></article>`).join(""):`<p>Historia pojawi się po pierwszej interakcji.</p>`; }
function renderComputeMode(mode) { document.querySelectorAll("[data-mode]").forEach(button=>button.classList.toggle("active",button.dataset.mode===mode)); const notes={LOCAL:"LOCAL wymusza lokalny LLM przy kolejnym uruchomieniu; percepcja, audio i pamięć pozostają lokalne.",HYBRID:"HYBRID łączy lokalną percepcję, audio i pamięć z jawnie wybraną usługą rozmowy.",QUALITY:"QUALITY przy kolejnym uruchomieniu preferuje skonfigurowany model chmurowy, a bez klucza używa lokalnego."}; $("computeModeNote").textContent=notes[mode]||notes.HYBRID; }

function idleLevel(now) { const elapsed=(now-lastPresenceAt)/1000; if(state?.world?.person?.present)return 0; if(elapsed>300)return 3; if(elapsed>90)return 2; if(elapsed>20)return 1; return 0; }
function currentTarget(now) {
  if (replay) { const elapsed=now-replay.started; while(replay.index+1<replay.frames.length && replay.frames[replay.index+1].at-replay.frames[0].at<=elapsed)replay.index+=1; const frame=replay.frames[replay.index]; if(elapsed>replay.frames.at(-1).at-replay.frames[0].at){replay=null;$("motionLabStatus").textContent="RUNTIME";} else {faceState=frame.face;actionUnits=frame.units;gazeTarget=frame.gaze;motionStyle=frame.style;return frame.target;} }
  if (motionOverride && now < motionOverride.until) { motionStyle=motionOverride.style; return motionOverride.pose; }
  if (motionOverride) { motionOverride=null; $("motionLabStatus").textContent="RUNTIME"; }
  return {...solvedPose};
}
function currentPoseError(){return Math.max(...["j1","j2","j3","j4"].map(key=>Math.abs(motionEngine.target[key]-motionEngine.position[key])));}

function animate(now) {
  const started=performance.now(); const dt=Math.min(.25,(now-lastFrameAt)/1000); lastFrameAt=now; const dtMs=dt*1000; frameTimes.push(dtMs); if(frameTimes.length>180)frameTimes.shift(); if(dtMs>34)droppedFrames+=Math.max(1,Math.round(dtMs/16.667)-1);
  attentionOutput=attentionCascade.update(gazeTarget,observationConfidence,dt); const target=currentTarget(now); const motionDt=labPaused?(labStepRequested?1/60:0):dt*labSpeed;labStepRequested=false;const result=motionEngine.step(target,motionDt,motionStyle); const pose=result.position;
  gaze.x=lerp(gaze.x,attentionOutput.eyesX,1-Math.exp(-dt*7)); gaze.y=lerp(gaze.y,attentionOutput.eyesY,1-Math.exp(-dt*7));
  const level=idleLevel(now); const blinkSpacing=level>=2?5200:faceState==="listening"?3700:3000;
  if(now>=nextBlinkAt&&!blinkStarted){blinkStarted=now;nextBlinkAt=now+blinkSpacing+Math.random()*2600;}
  if(blinkStarted){const elapsed=now-blinkStarted;blink=elapsed<75?lerp(1,.04,elapsed/75):elapsed<165?lerp(.04,1,(elapsed-75)/90):1;if(elapsed>=165)blinkStarted=0;}else blink=1;
  if(now>=saccade.nextAt){const amplitude=level>=2?.08:.24;saccade.targetX=(Math.random()-.5)*amplitude;saccade.targetY=(Math.random()-.5)*amplitude*.6;saccade.nextAt=now+(level>=2?4200:1700)+Math.random()*(level>=2?4200:2500);}
  saccade.x=lerp(saccade.x,saccade.targetX,1-Math.exp(-dt*10));saccade.y=lerp(saccade.y,saccade.targetY,1-Math.exp(-dt*10));
  const openBase=level===3?.58:level===2?.84:1; const speaking=Number(actionUnits.speaking_energy||0); const speechPulse=faceState==="speaking"?Math.sin(now/190)*speaking*.04:0;
  const browInner=Number(actionUnits.brow_inner_up||0); const browL=browInner+Number(actionUnits.brow_outer_up_left||0)+speechPulse; const browR=browInner+Number(actionUnits.brow_outer_up_right||0)-speechPulse*.5;
  void openBase; void browL; void browR;
  digitalTwin.setJointState(pose,motionEngine.velocity,motionEngine.acceleration,target,now);digitalTwin.updateFace({gazeX:gaze.x+saccade.x,gazeY:gaze.y+saccade.y,blink,state:faceState,units:actionUnits,privacy});digitalTwin.face.copyTo($("faceOnlyCanvas"));digitalTwin.render(now);digitalTwin.drawInspector($("jointChart"));renderJointInspector(target);
  frameCount+=1;if(now-frameWindowStart>=1000){uiFps=frameCount*1000/(now-frameWindowStart);frameCount=0;frameWindowStart=now;cognitiveRenderHz=cognitiveRenders*1000/(now-cognitiveWindowStart);cognitiveRenders=0;cognitiveWindowStart=now;}
  renderSamples.push(performance.now()-started);if(renderSamples.length>120)renderSamples.shift();requestAnimationFrame(animate);
}

function renderJointInspector(target) {
  const now=performance.now();if(now-lastInspectorRender<120)return;lastInspectorRender=now;
  $("attentionLevel").textContent=`HEAD POSE IK · ${motionSolution?.target?.label||"CENTER"}`;
  $("jointReadout").innerHTML=["j1","j2","j3","j4"].map(key=>`<article><small>${key.toUpperCase()} LOGICAL</small><b>${motionEngine.position[key].toFixed(2)}°</b><span>cel ${target[key].toFixed(2)}° · ${motionEngine.velocity[key].toFixed(2)}°/s</span></article>`).join("");
  const metrics=digitalTwin.metrics();
  const trajectoryProgress=motionEngine.duration>0?Math.min(100,motionEngine.elapsed/motionEngine.duration*100):100;
  $("motionQuality").innerHTML=[["ANGULAR ERROR",`${metrics.angularErrorDeg.toFixed(2)}°`],["TRAJECTORY",`${trajectoryProgress.toFixed(0)}%`],["AVG FPS",metrics.averageFps.toFixed(0)],["MAX VELOCITY",`${metrics.maximumVelocity.toFixed(1)}°/s`],["MAX ACCEL",`${metrics.maximumAcceleration.toFixed(1)}°/s²`],["REVERSALS",Object.values(metrics.reversals).reduce((sum,value)=>sum+value,0)]].map(([label,value])=>`<div>${label}<b>${value}</b></div>`).join("");
}

function connect(){const events=new EventSource("/api/events");events.addEventListener("state",event=>renderCognitive(JSON.parse(event.data)));events.onopen=()=>{$("runtimeStatus").classList.remove("degraded");};events.onerror=()=>{$("runtimeStatus").classList.add("degraded");$("runtimeStatus").querySelector("span").textContent="RECONNECTING";};}
function selectView(view){document.querySelectorAll(".nav-item").forEach(item=>item.classList.toggle("active",item.dataset.view===view));document.querySelectorAll(".view").forEach(node=>node.classList.toggle("active",node.id===`${view}View`));if(!$("simulationOverlay").classList.contains("active")){const destination=view==="lab"?$("labTwinViewport"):$("robotScene");if($("digitalTwinHost").parentElement!==destination)destination.appendChild($("digitalTwinHost"));}digitalTwin.setOrbit(view==="lab"&&orbitEnabled);digitalTwin.setMode(view==="lab"?"engineering":"product");document.querySelectorAll("[data-twin-mode]").forEach(item=>item.classList.toggle("active",item.dataset.twinMode===(view==="lab"?"engineering":"product")));$("twinModeStatus").textContent=view==="lab"?"ENGINEERING":"PRODUCT";setTimeout(()=>digitalTwin.resize(),20);}
document.querySelectorAll("[data-view]").forEach(item=>item.addEventListener("click",()=>selectView(item.dataset.view)));document.querySelectorAll("[data-view-target]").forEach(item=>item.addEventListener("click",()=>selectView(item.dataset.viewTarget)));

function openSimulation(){robotHome=$("digitalTwinHost").parentElement;$("simulationStage").appendChild($("digitalTwinHost"));$("simulationOverlay").classList.add("active");digitalTwin.setOrbit(true);setTimeout(()=>digitalTwin.resize(),30);}
function closeSimulation(){if(robotHome)robotHome.appendChild($("digitalTwinHost"));$("simulationOverlay").classList.remove("active");digitalTwin.setOrbit(orbitEnabled);setTimeout(()=>digitalTwin.resize(),30);}
function openFace(){$("faceOverlay").classList.add("active");}function closeFace(){$("faceOverlay").classList.remove("active");}
$("simulationButton").onclick=openSimulation;$("exitSimulation").onclick=closeSimulation;$("faceOnlyButton").onclick=openFace;$("exitFace").onclick=closeFace;document.addEventListener("keydown",event=>{if(event.key==="Escape"){closeSimulation();closeFace();}});
$("drawerButton").onclick=()=>$("stateDrawer").classList.add("open");$("drawerClose").onclick=()=>$("stateDrawer").classList.remove("open");
$("chatForm").addEventListener("submit",async event=>{event.preventDefault();const input=$("chatInput");const text=input.value.trim();if(!text)return;input.value="";resizeInput();try{await api("/api/chat",{text});}catch(error){toast(error.message);}});$("chatInput").addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();$("chatForm").requestSubmit();}});$("chatInput").addEventListener("input",resizeInput);function resizeInput(){const input=$("chatInput");input.style.height="auto";input.style.height=Math.min(120,input.scrollHeight)+"px";}
$("micButton").onclick=async()=>{try{const result=await api("/api/microphone",{active:!microphone});microphone=!!result.active;toast(microphone?"Mikrofon słucha":"Mikrofon wyłączony");}catch(error){toast(error.message);}};$("stopButton").onclick=()=>api("/api/stop").catch(error=>toast(error.message));$("privacyButton").onclick=async()=>{try{privacy=!privacy;await api("/api/privacy",{active:privacy});$("privacyButton").classList.toggle("active",privacy);toast(privacy?"Prywatność włączona":"Prywatność wyłączona");}catch(error){privacy=!privacy;toast(error.message);}};

async function loadProfile(){const profile=await fetch("/api/profile").then(response=>response.json());$("profileControls").innerHTML=profileFields.map(key=>`<div class="profile-control"><label>${profileLabels[key]} <span id="pv-${key}">${Number(profile[key]).toFixed(2)}</span></label><input data-profile="${key}" type="range" min="0" max="1" step="0.01" value="${profile[key]}"></div>`).join("");document.querySelectorAll("[data-profile]").forEach(input=>input.oninput=async()=>{const key=input.dataset.profile,value=Number(input.value);$(`pv-${key}`).textContent=value.toFixed(2);await api("/api/profile",{[key]:value});});}
$("resetProfile").onclick=async()=>{await api("/api/profile/reset");await loadProfile();toast("Przywrócono profil bazowy");};$("saveProfile").onclick=async()=>{await api("/api/profile/save");toast("Profil zapisany");};$("loadProfile").onclick=async()=>{await api("/api/profile/load");await loadProfile();toast("Profil wczytany");};
$("scenarioGrid").innerHTML=scenarios.map((name,index)=>`<button class="scenario" data-scenario="${name}"><small>SCENARIUSZ ${String(index+1).padStart(2,"0")}</small><b>${name.replaceAll("_"," ")}</b></button>`).join("");document.querySelectorAll("[data-scenario]").forEach(button=>button.onclick=async()=>{try{const text=button.dataset.scenario==="USER_SPEAKS"?"Cześć VALE, co u Ciebie?":"";await api("/api/scenario",{name:button.dataset.scenario,text});toast(`Uruchomiono ${button.dataset.scenario}`);selectView("live");}catch(error){toast(error.message);}});
$("motionSequenceGrid").innerHTML=motionSequences.map((item,index)=>`<button class="sequence" data-motion="${index}"><small>${item.style}</small><b>${item.label}</b></button>`).join("");document.querySelectorAll("[data-motion]").forEach(button=>button.onclick=()=>{const item=motionSequences[Number(button.dataset.motion)];motionOverride={pose:item.pose,style:item.style,until:performance.now()+item.duration};$("motionLabStatus").textContent=item.name;toast(`Ruch: ${item.label}`);});
const poseLimits={j1:[-180,180],j2:[-90,90],j3:[-57.296,180],j4:[-117.938,118.121]};const editorPose={j1:0,j2:-8,j3:25.004,j4:0};
$("poseEditor").innerHTML=Object.entries(poseLimits).map(([key,[minimum,maximum]])=>`<div class="pose-control"><label>${key.toUpperCase()}</label><input data-pose-joint="${key}" type="range" min="${minimum}" max="${maximum}" step="0.1" value="${editorPose[key]}"><output id="pose-${key}">${editorPose[key].toFixed(1)}°</output></div>`).join("");document.querySelectorAll("[data-pose-joint]").forEach(input=>input.oninput=()=>{const key=input.dataset.poseJoint;editorPose[key]=Number(input.value);$(`pose-${key}`).textContent=`${editorPose[key].toFixed(1)}°`;});
$("applyTestPose").onclick=()=>{motionOverride={pose:{...editorPose},style:"CAUTIOUS",until:performance.now()+15000};$("motionLabStatus").textContent="TEST POSE";toast("Zastosowano bezpieczną pozycję testową");};$("saveTestPose").onclick=()=>{localStorage.setItem("vale.testPose",JSON.stringify(editorPose));$("savedPoseStatus").textContent=new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});toast("Pozycja testowa zapisana lokalnie");};
document.querySelectorAll("[data-twin-mode]").forEach(button=>button.onclick=()=>{const mode=button.dataset.twinMode;digitalTwin.setMode(mode);document.querySelectorAll("[data-twin-mode]").forEach(item=>item.classList.toggle("active",item===button));$("twinModeStatus").textContent=mode.toUpperCase();});
$("orbitToggle").onclick=()=>{orbitEnabled=!orbitEnabled;digitalTwin.setOrbit(orbitEnabled);$("orbitToggle").classList.toggle("active",orbitEnabled);};$("resetView").onclick=()=>digitalTwin.resetView();
for(const [buttonId,method] of [["workspaceToggle","setWorkspace"],["frustumToggle","setCameraFrustum"],["gridToggle","setGrid"]]){$(buttonId).onclick=()=>{const active=!$(buttonId).classList.contains("active");$(buttonId).classList.toggle("active",active);digitalTwin[method](active);};}
$("dimensionsToggle").onclick=()=>{const active=!$("dimensionsToggle").classList.contains("active");$("dimensionsToggle").classList.toggle("active",active);$("dimensionReadout").classList.toggle("hidden",!active);digitalTwin.setDimensions(active);};

$("attentionPresetGrid").innerHTML=`<button class="active" data-attention-preset="TRACK_FACE">TRACK FACE</button>`+attentionPresets.map(name=>`<button data-attention-preset="${name}">${name.replaceAll('_',' ')}</button>`).join('');
document.querySelectorAll('[data-attention-preset]').forEach(button=>button.onclick=()=>{document.querySelectorAll('[data-attention-preset]').forEach(item=>item.classList.toggle('active',item===button));if(button.dataset.attentionPreset==='TRACK_FACE'){attentionControlMode='TRACKING';lastRequestedTrack={x:Number.NaN,y:Number.NaN};return;}attentionControlMode='SYNTHETIC';solveAttention({mode:'preset',preset:button.dataset.attentionPreset},true);});
$("targetEditor").innerHTML=[['x',-.65,.85],['y',-1.6,-.35],['z',-.2,1.05]].map(([axis,minimum,maximum])=>`<div class="target-axis"><label>${axis.toUpperCase()}</label><input id="target-${axis}" type="range" min="${minimum}" max="${maximum}" step="0.005" value="${labTarget[axis]}"><output id="target-${axis}-value">${labTarget[axis].toFixed(3)} m</output></div>`).join('');
for(const axis of ['x','y','z']){$(`target-${axis}`).oninput=()=>{attentionControlMode='SYNTHETIC';labTarget[axis]=Number($(`target-${axis}`).value);$(`target-${axis}-value`).textContent=`${labTarget[axis].toFixed(3)} m`;solveAttention({mode:'point',...labTarget,label:'CUSTOM'});};}
document.querySelectorAll('[data-target-nudge]').forEach(button=>button.onclick=()=>{attentionControlMode='SYNTHETIC';const direction=button.dataset.targetNudge;if(direction==='left')labTarget.x-=.08;if(direction==='right')labTarget.x+=.08;if(direction==='up')labTarget.z+=.08;if(direction==='down')labTarget.z-=.08;if(direction==='near')labTarget.y+=.12;if(direction==='far')labTarget.y-=.12;solveAttention({mode:'point',...labTarget,label:direction.toUpperCase()},true);});
$("pauseMotion").onclick=()=>{labPaused=!labPaused;$("pauseMotion").textContent=labPaused?'RESUME':'PAUSE';$("embodimentMotionStatus").textContent=labPaused?'PAUSED':'RUNNING';};
$("stepMotion").onclick=()=>{labPaused=true;labStepRequested=true;$("pauseMotion").textContent='RESUME';$("embodimentMotionStatus").textContent='STEP';};
$("resetMotion").onclick=()=>{attentionControlMode='SYNTHETIC';labPaused=false;$("pauseMotion").textContent='PAUSE';$("embodimentMotionStatus").textContent='RESET TO NEUTRAL';solveAttention({mode:'neutral'},true);};
$("neutralMotion").onclick=()=>{attentionControlMode='SYNTHETIC';solveAttention({mode:'neutral'},true);};
$("homeMotion").onclick=()=>{attentionControlMode='SYNTHETIC';solveAttention({mode:'home'},true);};
document.querySelectorAll('[data-speed]').forEach(button=>button.onclick=()=>{labSpeed=Number(button.dataset.speed);document.querySelectorAll('[data-speed]').forEach(item=>item.classList.toggle('active',item===button));});
const tuningFields={smoothing:['TARGET SMOOTHING',1,14,.5],deadzone:['TARGET DEADZONE',0,.2,.01],persistence:['LOST TARGET HOLD',0,2,.1],gaze:['GAZE WEIGHT',10,60,1],movement:['MOVEMENT PENALTY',0,.3,.01]};
$("motionTuning").innerHTML=Object.entries(tuningFields).map(([key,[label,min,max,step]])=>`<div class="tuning-control"><label>${label}<span id="tuning-${key}-value">${motionTuning[key]}</span></label><input data-motion-tuning="${key}" type="range" min="${min}" max="${max}" step="${step}" value="${motionTuning[key]}"></div>`).join('');
document.querySelectorAll('[data-motion-tuning]').forEach(input=>input.oninput=()=>{const key=input.dataset.motionTuning;motionTuning[key]=Number(input.value);$(`tuning-${key}-value`).textContent=motionTuning[key].toFixed(2);if(key==='gaze'||key==='movement')solveAttention({mode:'point',...labTarget,label:'TUNED'});});
function stopRecording(){recording=false;$("recordCharacter").textContent="NAGRAJ ZACHOWANIE";$("replayCharacter").disabled=recordedFrames.length<2;updateReplayStatus();}function updateReplayStatus(){$("replayStatus").textContent=`${recordedFrames.length} klatek`;}
$("recordCharacter").onclick=()=>{if(recording){stopRecording();return;}recordedFrames=[];recording=true;$("recordCharacter").textContent="ZATRZYMAJ NAGRYWANIE";updateReplayStatus();};$("replayCharacter").onclick=()=>{if(recordedFrames.length<2)return;replay={frames:recordedFrames.map(frame=>({...frame})),started:performance.now(),index:0};$("motionLabStatus").textContent="REPLAY";selectView("live");};
document.querySelectorAll("[data-mode]").forEach(button=>button.onclick=async()=>{try{const result=await api("/api/compute-mode",{mode:button.dataset.mode});renderComputeMode(result.mode);toast(`Tryb ${result.mode}`);}catch(error){toast(error.message);}});
const visualRegressionPoses={IDLE:{j1:0,j2:-8,j3:25,j4:0},ATTEND:{j1:2,j2:-15,j3:32,j4:-6.5},LISTEN:{j1:-2,j2:-18,j3:38,j4:-4.5},CURIOUS:{j1:-4,j2:-22,j3:40,j4:-3},SLEEP:{j1:0,j2:55,j3:125,j4:-19}};
const visualParameters=new URLSearchParams(window.location.search);const visualPose=visualRegressionPoses[visualParameters.get("visualPose")?.toUpperCase()];if(visualPose){semanticTarget={...visualPose};motionOverride={pose:{...visualPose},style:"STILL",until:Number.POSITIVE_INFINITY};motionEngine.snap(visualPose);}digitalTwin.ready.then(()=>digitalTwin.setViewPreset(visualParameters.get("visualView")||"product"));
setInterval(()=>api("/api/client-metrics",{fps:uiFps,render_ms:average(renderSamples),renders_hz:cognitiveRenderHz,frame_variance_ms2:variance(frameTimes),dropped_frames:droppedFrames,pose_error_deg:currentPoseError(),pose_stable:motionEngine.settled}).catch(()=>{}),3000);
setInterval(()=>{if(!privacy)$("cameraFeed").src=`/api/camera.jpg?t=${Date.now()}`;},125);
loadProfile().catch(()=>{});connect();fetch("/api/state").then(response=>response.json()).then(renderCognitive).catch(()=>{});digitalTwin.ready.then(()=>solveAttention({mode:"preset",preset:"CENTER"},true));requestAnimationFrame(animate);
