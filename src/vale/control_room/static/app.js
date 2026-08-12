const $ = (id) => document.getElementById(id);
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const lerp = (from, to, amount) => from + (to - from) * amount;
const profileFields = ["curiosity", "kindness", "nonchalance", "humor", "independence", "epistemic_humility", "verbosity", "directness", "playfulness", "initiative", "motion_activity"];
const profileLabels = {curiosity:"Ciekawość",kindness:"Życzliwość",nonchalance:"Swoboda",humor:"Humor",independence:"Niezależność",epistemic_humility:"Pokora poznawcza",verbosity:"Rozmowność",directness:"Bezpośredniość",playfulness:"Figlarność",initiative:"Inicjatywa",motion_activity:"Aktywność ruchu"};
const scenarios = ["USER_ENTERS_ROOM", "USER_LEAVES", "USER_SPEAKS", "USER_LOOKS_AT_VALE", "USER_LOOKS_AWAY", "SECOND_PERSON_ENTERS", "LOUD_SOUND", "NO_ACTIVITY", "USER_INTERRUPTS", "VALE_ERROR"];
const poseLibrary = {
  REST:          {j1: 0,  j2:-9,  j3: 18, j4:-3,  y: 5,  scale:1},
  IDLE:          {j1: 0,  j2:-11, j3: 22, j4:-5,  y: 0,  scale:1},
  ATTEND_USER:   {j1: 2,  j2:-18, j3: 31, j4:-10, y:-5,  scale:1.01},
  LISTEN:        {j1:-2,  j2:-20, j3: 35, j4:-13, y:-7,  scale:1.015},
  THINK:         {j1:-5,  j2:-6,  j3: 27, j4:-17, y: 1,  scale:1},
  SPEAK:         {j1: 1,  j2:-16, j3: 28, j4:-8,  y:-3,  scale:1.01},
  CURIOUS:       {j1:-4,  j2:-24, j3: 39, j4:-17, y:-8,  scale:1.02},
  AMUSED:        {j1: 4,  j2:-15, j3: 25, j4:-4,  y:-3,  scale:1.015},
  UNCERTAIN:     {j1:-6,  j2:-8,  j3: 20, j4:-10, y: 3,  scale:.99},
  LEAN_IN:       {j1: 1,  j2:-27, j3: 43, j4:-15, y:-10, scale:1.025},
  LEAN_BACK:     {j1:-1,  j2: 0,  j3: 12, j4:-4,  y: 8,  scale:.99},
  LOOK_ASIDE:    {j1:-11, j2:-10, j3: 25, j4:-13, y: 1,  scale:1},
  SLEEP:         {j1: 0,  j2: 5,  j3: 8,  j4:-4,  y:12,  scale:.985},
  ERROR:         {j1: 0,  j2:-3,  j3: 12, j4:-8,  y: 7,  scale:1}
};

let state = null;
let microphone = false;
let privacy = false;
let lastMessageKey = "";
let lastHistoryKey = "";
let robotHome = null;
let currentPose = {...poseLibrary.IDLE};
let targetPose = {...poseLibrary.IDLE};
let gaze = {x:0, y:0};
let targetGaze = {x:0, y:0};
let faceState = "idle";
let blink = 1;
let nextBlinkAt = performance.now() + 2600;
let blinkStarted = 0;
let microSeed = Math.random() * 10;
let frameCount = 0;
let frameWindowStart = performance.now();
let uiFps = 0;
let renderSamples = [];
let cognitiveRenders = 0;
let cognitiveWindowStart = performance.now();
let cognitiveRenderHz = 0;

async function api(path, body = {}) {
  const response = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || "Runtime nie odpowiedział");
  return value;
}
const safe = (value, fallback="—") => value === null || value === undefined || value === "" ? fallback : value;
const pct = (value) => `${Math.round((Number(value) || 0) * 100)}%`;
const ms = (value) => { const n = Number(value) || 0; return n >= 1000 ? `${(n/1000).toFixed(2)} s` : `${n.toFixed(n < 10 ? 1 : 0)} ms`; };
function escapeHtml(text) { const node = document.createElement("div"); node.textContent = text; return node.innerHTML; }
function toast(text) { const node=$("toast"); node.textContent=text; node.classList.add("show"); clearTimeout(node._timer); node._timer=setTimeout(()=>node.classList.remove("show"),2400); }

function createValeFace(host) {
  host.innerHTML = `<div class="face-screen idle"><div class="vale-eye left"><span class="iris"></span><span class="eyelid"></span></div><div class="vale-eye right"><span class="iris"></span><span class="eyelid"></span></div></div>`;
  return host.querySelector(".face-screen");
}
const faces = [createValeFace($("stageFace")), createValeFace($("fullFace"))];

function faceClass(value) {
  const key = String(value || "idle").toLowerCase();
  return {listen:"listening",answer:"speaking",speak:"speaking",think:"thinking",curious:"interested",attend_user:"interested"}[key] || key;
}

function intentCopy(intent) {
  return {
    OBSERVE:["Obserwuję", "Spokojnie obserwuje otoczenie."],
    ATTEND_USER:["Widzę Cię", "Zauważył obecność i kieruje uwagę na Ciebie."],
    LISTEN:["Słucham", "Skupia uwagę na Twojej wypowiedzi."],
    WAIT:["Myślę", "Układa odpowiedź i sprawdza dostępny kontekst."],
    ANSWER:["Odpowiadam", "Odpowiada i utrzymuje kontakt wzrokowy."],
    ASK:["Pytam", "Potrzebuje krótkiego doprecyzowania."],
    ACKNOWLEDGE:["Rozumiem", "Potwierdza odebraną informację."],
    JOKE:["Bawi mnie to", "Reaguje z lekkim humorem."],
    LOOK_ASIDE:["Rozglądam się", "Na chwilę naturalnie przenosi uwagę."],
    NO_RESPONSE:["Jestem w ciszy", "Pozostaje obecny bez wymuszania odpowiedzi."],
    ERROR_RECOVERY:["Tryb ostrożny", "Ogranicza funkcje i chroni ciągłość działania."]
  }[intent] || [String(intent || "Obserwuję").replaceAll("_", " "), "Aktualizuje zachowanie na podstawie sytuacji."];
}

function renderCognitive(next) {
  const started = performance.now();
  state = next;
  cognitiveRenders += 1;
  const world = next.world || {};
  const person = world.person || {};
  const observation = world.observation || {};
  const selfState = world.self_state || {};
  const behavior = next.behavior || {};
  const embodiment = next.embodiment || {};
  const degraded = selfState.runtime === "DEGRADED";
  const copy = intentCopy(behavior.intent);

  $("runtimeStatus").classList.toggle("degraded", degraded);
  $("runtimeStatus").querySelector("span").textContent = degraded ? "DEGRADED" : "LIVE";
  $("presenceLabel").textContent = person.present ? `Presence ${safe(person.track_id, "detected")}` : "Waiting for presence";
  $("trackId").textContent = safe(person.track_id, "NO TARGET");
  $("confidence").textContent = pct(observation.confidence);
  $("intention").querySelector("span").textContent = behavior.intent || "OBSERVE";
  $("simStatus").textContent = behavior.intent || "OBSERVE";
  $("conversationState").textContent = copy[0];
  $("intentionReason").textContent = behavior.reason || copy[1];
  $("bodyPose").textContent = embodiment.body_pose || "IDLE";
  $("stateWords").textContent = stateWords(next);

  targetPose = {...(poseLibrary[embodiment.body_pose] || poseLibrary.IDLE)};
  targetGaze = {x:clamp(Number(embodiment.gaze?.x)||0,-1,1), y:clamp(Number(embodiment.gaze?.y)||0,-1,1)};
  targetPose.j1 += targetGaze.x * 7;
  targetPose.j4 += targetGaze.y * 4;
  faceState = faceClass(embodiment.face_state);
  microphone = !!selfState.microphone_active;
  $("micButton").classList.toggle("active", microphone);
  $("voiceNote").textContent = microphone ? "MICROPHONE LISTENING" : "TEXT READY";

  renderMeters(next.internal || {});
  renderTrace(next.trace?.steps || []);
  renderMotion(embodiment);
  renderProviders(next.providers || {});
  renderPerformance(next.performance || {});
  renderLatency(next.latency || {});
  renderDiagnostics(next);
  renderMessages(next.conversation || []);
  renderStreaming(next.streaming_text || "");
  renderMemory(next);
  renderHistory(next.conversation || []);
  renderSamples.push(performance.now() - started);
  if (renderSamples.length > 90) renderSamples.shift();
}

function stateWords(next) {
  const intent = next.behavior?.intent || "OBSERVE";
  const energy = Number(next.internal?.social_energy || 0);
  const mood = energy > .68 ? "Engaged" : energy < .32 ? "Quiet" : "Calm";
  const focus = next.world?.person?.present ? "Present" : "Observing";
  const action = {LISTEN:"Listening",WAIT:"Thinking",ANSWER:"Speaking",ATTEND_USER:"Attentive",JOKE:"Amused",LOOK_ASIDE:"Exploring"}[intent];
  return `${mood} · ${action || focus}`;
}

function renderMeters(values) {
  const keys=["curiosity","engagement","social_energy","playfulness","seriousness","uncertainty"];
  $("internalState").innerHTML=keys.map(key=>`<div class="meter"><span>${key.replaceAll("_"," ").toUpperCase()}</span><div class="meter-track"><div class="meter-fill" style="width:${pct(values[key])}"></div></div><b>${pct(values[key])}</b></div>`).join("");
}
function renderTrace(steps) { $("decisionTrace").innerHTML=steps.slice(-5).map(step=>`<div class="trace-step"><i></i><div><b>${escapeHtml(step.code)}</b><br>${escapeHtml(step.detail)}</div></div>`).join(""); }
function renderMotion(embodiment) {
  const arm=embodiment.arm_pose || {};
  $("motionState").innerHTML=[["Pose",embodiment.body_pose],["Face",embodiment.face_state],["Base",`${safe(arm.base_deg,0)}°`],["Shoulder",`${safe(arm.shoulder_deg,0)}°`],["Elbow",`${safe(arm.elbow_deg,0)}°`]].map(([k,v])=>`<div><dt>${k}</dt><dd>${safe(v)}</dd></div>`).join("");
}
function renderProviders(providers) { $("providers").innerHTML=["llm","vision","stt","tts","memory"].map(key=>`<div class="provider"><small>${key.toUpperCase()}</small><b class="${providers[key]==="DEGRADED"?"degraded":""}">${safe(providers[key],"UNKNOWN")}</b></div>`).join(""); }
function renderPerformance(perf) {
  const values=[["RUNTIME",`${Number(perf.runtime_loop_hz||0).toFixed(1)} Hz`],["CAMERA STREAM",`${Number(perf.camera_fps||0).toFixed(1)} fps`],["CAMERA SOURCE",`${Number(perf.camera_source_fps||0).toFixed(1)} fps`],["UI",`${uiFps.toFixed(0)} fps`],["UI RENDER",`${average(renderSamples).toFixed(2)} ms`],["EVENTS",`${cognitiveRenderHz.toFixed(1)} Hz`],["PAYLOAD",`${Math.round(Number(perf.snapshot_bytes||0)/1024*10)/10} KB`]];
  $("performance").innerHTML=values.map(([key,value])=>`<div>${key}<b>${value}</b></div>`).join("");
}
function renderLatency(latency) {
  const values=[["VISION",latency.vision_latency_ms],["FIRST TOKEN",latency.llm_first_token_latency_ms],["LLM TOTAL",latency.llm_total_latency_ms],["END TO END",latency.end_to_end_latency_ms]];
  $("latency").innerHTML=values.map(([key,value])=>`<div>${key}<b>${ms(value)}</b></div>`).join("");
}
function renderDiagnostics(next) {
  const degraded=Object.entries(next.providers||{}).filter(([,value])=>value==="DEGRADED").map(([key])=>key.toUpperCase());
  $("diagnostics").textContent=degraded.length ? `Ograniczone moduły: ${degraded.join(", ")}. System używa bezpiecznych lokalnych zastępstw.` : "Wszystkie aktywne moduły działają prawidłowo.";
}
function renderMessages(messages) {
  const key=messages.map(message=>`${message.role}:${message.timestamp}:${message.text}`).join("|");
  if(key===lastMessageKey)return;
  lastMessageKey=key;
  $("messages").innerHTML=messages.length ? messages.map(message=>`<article class="message ${message.role}"><small>${message.role==="user"?"TY":"VALE"}</small><p>${escapeHtml(message.text)}</p><time>${new Date(message.timestamp*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</time></article>`).join("") : `<div class="welcome-message"><small>VALE</small><p>Jestem. Możesz mówić albo pisać.</p></div>`;
  $("messages").scrollTop=$("messages").scrollHeight;
}
function renderStreaming(text) { const node=$("streaming"); node.classList.toggle("hidden",!text); node.querySelector("p").textContent=text; if(text) node.scrollIntoView({block:"nearest"}); }
function renderMemory(next) { const count=next.trace?.memory_count || next.trace?.retrieved_count || 0; $("memoryCount").textContent=count; const familiar=Number(next.internal?.familiarity||0); $("familiarity").textContent=familiar>.65?"Familiar presence":familiar>.25?"Growing familiarity":"New presence"; }
function renderHistory(messages) {
  const key=messages.map(message=>`${message.timestamp}:${message.text}`).join("|"); if(key===lastHistoryKey)return; lastHistoryKey=key;
  $("historyTimeline").innerHTML=messages.length?messages.slice().reverse().map(message=>`<article class="history-item"><time>${new Date(message.timestamp*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"})}</time><div><small>${message.role==="user"?"USER INPUT":"VALE RESPONSE"}</small><p>${escapeHtml(message.text)}</p></div></article>`).join(""):`<p class="empty-state">Historia pojawi się po pierwszej interakcji.</p>`;
}

function animate(now) {
  const started=performance.now();
  const smoothing=1-Math.pow(.0008,1/60);
  for(const key of ["j1","j2","j3","j4","y","scale"]) currentPose[key]=lerp(currentPose[key],targetPose[key],smoothing);
  gaze.x=lerp(gaze.x,targetGaze.x,.13); gaze.y=lerp(gaze.y,targetGaze.y,.13);
  const root=$("robotRoot");
  const breathing=Math.sin(now/1550)*.75;
  const speaking=faceState==="speaking"?Math.sin(now/310)*1.25:0;
  root.style.setProperty("--j1",`${currentPose.j1+Math.sin(now/2400)*.5}deg`);
  root.style.setProperty("--j2",`${currentPose.j2+breathing*.35}deg`);
  root.style.setProperty("--j3",`${currentPose.j3-breathing*.48+speaking*.25}deg`);
  root.style.setProperty("--j4",`${currentPose.j4+breathing*.32+speaking*.38}deg`);
  root.style.setProperty("--robot-y",`${currentPose.y+breathing*.35}px`);
  root.style.setProperty("--robot-scale",currentPose.scale);

  if(now>=nextBlinkAt && !blinkStarted){blinkStarted=now; nextBlinkAt=now+2800+Math.random()*3600;}
  if(blinkStarted){const elapsed=now-blinkStarted; blink=elapsed<85?lerp(1,.06,elapsed/85):elapsed<180?lerp(.06,1,(elapsed-85)/95):1; if(elapsed>=180)blinkStarted=0;} else blink=1;
  const saccadeX=Math.sin(now/1700+microSeed)*.42+Math.sin(now/4100)*.25;
  const saccadeY=Math.sin(now/2600+microSeed*.7)*.28;
  faces.forEach((face,index)=>{
    face.className=`face-screen ${faceState}`;
    face.style.setProperty("--gx",`${gaze.x*(index?27:7)+saccadeX}px`);
    face.style.setProperty("--gy",`${gaze.y*(index?16:5)+saccadeY}px`);
    face.style.setProperty("--open",blink.toFixed(3));
    face.style.setProperty("--asym",(Math.sin(now/3200+index)*.75).toFixed(2));
  });

  frameCount+=1;
  if(now-frameWindowStart>=1000){uiFps=frameCount*1000/(now-frameWindowStart); frameCount=0; frameWindowStart=now; cognitiveRenderHz=cognitiveRenders*1000/(now-cognitiveWindowStart); cognitiveRenders=0; cognitiveWindowStart=now;}
  renderSamples.push(performance.now()-started); if(renderSamples.length>90)renderSamples.shift();
  requestAnimationFrame(animate);
}
function average(values){return values.length?values.reduce((sum,value)=>sum+value,0)/values.length:0;}

function connect() {
  const events=new EventSource("/api/events");
  events.addEventListener("state",event=>renderCognitive(JSON.parse(event.data)));
  events.onopen=()=>$("runtimeStatus").querySelector("span").textContent="LIVE";
  events.onerror=()=>{$("runtimeStatus").classList.add("degraded");$("runtimeStatus").querySelector("span").textContent="RECONNECTING";};
}

function selectView(view) {
  document.querySelectorAll(".nav-item").forEach(item=>item.classList.toggle("active",item.dataset.view===view));
  document.querySelectorAll(".view").forEach(node=>node.classList.toggle("active",node.id===`${view}View`));
}
document.querySelectorAll("[data-view]").forEach(item=>item.addEventListener("click",()=>selectView(item.dataset.view)));
document.querySelectorAll("[data-view-target]").forEach(item=>item.addEventListener("click",()=>selectView(item.dataset.viewTarget)));

function openSimulation() { robotHome=$("robotRoot").parentElement; $("simulationStage").appendChild($("robotRoot")); $("simulationOverlay").classList.add("active"); $("simulationOverlay").setAttribute("aria-hidden","false"); }
function closeSimulation() { if(robotHome)robotHome.appendChild($("robotRoot")); $("simulationOverlay").classList.remove("active"); $("simulationOverlay").setAttribute("aria-hidden","true"); }
function openFace(){ $("faceOverlay").classList.add("active"); $("faceOverlay").setAttribute("aria-hidden","false"); }
function closeFace(){ $("faceOverlay").classList.remove("active"); $("faceOverlay").setAttribute("aria-hidden","true"); }
$("simulationButton").onclick=openSimulation; $("exitSimulation").onclick=closeSimulation; $("faceOnlyButton").onclick=openFace; $("exitFace").onclick=closeFace;
document.addEventListener("keydown",event=>{if(event.key==="Escape"){closeSimulation();closeFace();}});
$("cameraCard").onclick=()=>$("cameraCard").classList.toggle("expanded");
$("drawerButton").onclick=()=>{$("stateDrawer").classList.add("open");$("stateDrawer").setAttribute("aria-hidden","false");};
$("drawerClose").onclick=()=>{$("stateDrawer").classList.remove("open");$("stateDrawer").setAttribute("aria-hidden","true");};

$("chatForm").addEventListener("submit",async event=>{event.preventDefault();const input=$("chatInput");const text=input.value.trim();if(!text)return;input.value="";resizeInput();try{await api("/api/chat",{text});}catch(error){toast(error.message);}});
$("chatInput").addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();$("chatForm").requestSubmit();}});
$("chatInput").addEventListener("input",resizeInput);
function resizeInput(){const input=$("chatInput");input.style.height="auto";input.style.height=Math.min(120,input.scrollHeight)+"px";}
$("micButton").onclick=async()=>{try{const result=await api("/api/microphone",{active:!microphone});microphone=!!result.active;toast(microphone?"Mikrofon słucha":"Mikrofon wyłączony");}catch(error){toast(error.message);}};
$("stopButton").onclick=()=>api("/api/stop").catch(error=>toast(error.message));
$("privacyButton").onclick=async()=>{try{privacy=!privacy;await api("/api/privacy",{active:privacy});$("privacyButton").classList.toggle("active",privacy);toast(privacy?"Tryb prywatności włączony":"Tryb prywatności wyłączony");}catch(error){privacy=!privacy;toast(error.message);}};

async function loadProfile(){const profile=await fetch("/api/profile").then(response=>response.json());$("profileControls").innerHTML=profileFields.map(key=>`<div class="profile-control"><label>${profileLabels[key]} <span id="pv-${key}">${Number(profile[key]).toFixed(2)}</span></label><input data-profile="${key}" type="range" min="0" max="1" step="0.01" value="${profile[key]}"></div>`).join("");document.querySelectorAll("[data-profile]").forEach(input=>input.oninput=async()=>{const key=input.dataset.profile,value=Number(input.value);$(`pv-${key}`).textContent=value.toFixed(2);await api("/api/profile",{[key]:value});});}
$("resetProfile").onclick=async()=>{await api("/api/profile/reset");await loadProfile();toast("Przywrócono profil bazowy");};
$("saveProfile").onclick=async()=>{await api("/api/profile/save");toast("Profil zapisany");};
$("loadProfile").onclick=async()=>{await api("/api/profile/load");await loadProfile();toast("Profil wczytany");};
$("scenarioGrid").innerHTML=scenarios.map((name,index)=>`<button class="scenario" data-scenario="${name}"><small>SCENARIO ${String(index+1).padStart(2,"0")}</small><b>${name.replaceAll("_"," ")}</b></button>`).join("");
document.querySelectorAll("[data-scenario]").forEach(button=>button.onclick=async()=>{try{const text=button.dataset.scenario==="USER_SPEAKS"?"Cześć VALE, co u Ciebie?":"";await api("/api/scenario",{name:button.dataset.scenario,text});toast(`Uruchomiono ${button.dataset.scenario}`);selectView("live");}catch(error){toast(error.message);}});

setInterval(()=>api("/api/client-metrics",{fps:uiFps,render_ms:average(renderSamples),renders_hz:cognitiveRenderHz}).catch(()=>{}),3000);
loadProfile().catch(()=>{});
connect();
fetch("/api/state").then(response=>response.json()).then(renderCognitive).catch(()=>{});
requestAnimationFrame(animate);
