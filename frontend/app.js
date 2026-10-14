const $ = id => document.getElementById(id);
let token = localStorage.getItem("cc_token") || "";
let registering = false, ivId = null;

async function api(path, method = "GET", body) {
  const r = await fetch("/api" + path, {method, headers: {"Content-Type": "application/json", Authorization: "Bearer " + token}, body: body ? JSON.stringify(body) : undefined});
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && token) { logout(); }
  if (!r.ok) throw new Error(d.detail || "Something went wrong");
  return d;
}
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const lines = id => $(id).value.split("\n").map(s => s.trim()).filter(Boolean);

// ----- login -----
$("aSwitch").onclick = e => { e.preventDefault(); registering = !registering;
  $("authTitle").textContent = registering ? "Create account" : "Log in"; $("aGo").textContent = registering ? "Sign up" : "Log in";
  $("aName").hidden = !registering; $("aSwitch").textContent = registering ? "I already have an account" : "Create a new account"; };
$("aGo").onclick = async () => {
  try { const d = await api(registering ? "/register" : "/login", "POST", {name: $("aName").value, email: $("aEmail").value, password: $("aPass").value});
    token = d.token; localStorage.setItem("cc_token", token); start(); } catch (e) { $("aMsg").textContent = e.message; } };
function logout() { token = ""; localStorage.removeItem("cc_token"); start(); }

// ----- navigation -----
const TABS = [["details","Details"],["cv","Curriculum vitae"],["jobs","Jobs"],["roadmap","Roadmap"],["dash","Dashboard"],["interview","Mock interview"]];
function show(name) {
  ["auth","details","cv","jobs","roadmap","dash","interview"].forEach(s => $(s).hidden = s !== name);
  [...$("nav").children].forEach(b => b.classList.toggle("on", b.dataset.t === name));
  ({details: loadProfile, jobs: loadJobs, roadmap: loadRoadmap, dash: loadDash, interview: loadIvStart})[name]?.();
}
function start() {
  if (!token) { $("nav").hidden = true; show("auth"); return; }
  $("nav").hidden = false; $("nav").innerHTML = "";
  TABS.forEach(([k, l]) => { const b = document.createElement("button"); b.textContent = l; b.dataset.t = k; b.onclick = () => show(k); $("nav").appendChild(b); });
  const o = document.createElement("button"); o.textContent = "Log out"; o.onclick = logout; $("nav").appendChild(o);
  show("details");
}

// ----- details -----
const F = ["full_name","email","phone","city","target","degree","institute","grad_year"];
async function loadProfile() {
  const p = await api("/profile");
  F.forEach(k => $(k).value = p[k] || "");
  $("skills").value = p.skills.join(", "); ["projects","experience","certifications"].forEach(k => $(k).value = p[k].join("\n"));
}
$("saveProfile").onclick = async () => {
  const b = {}; F.forEach(k => b[k] = $(k).value);
  b.skills = $("skills").value.split(",").map(s => s.trim()).filter(Boolean);
  ["projects","experience","certifications"].forEach(k => b[k] = lines(k));
  try { const d = await api("/profile", "PUT", b); $("pMsg").textContent = "Saved. Skills found: " + d.skills.join(", "); } catch (e) { $("pMsg").textContent = e.message; }
};

// ----- cv -----
async function genCv(jobId) {
  const d = await api("/cv" + (jobId ? "?job_id=" + jobId : "")); $("cvBox").innerHTML = d.html; $("paperPrint").innerHTML = d.html;
}
$("genCv").onclick = () => genCv().catch(e => $("cvBox").textContent = e.message);
$("printCv").onclick = () => window.print();

// ----- jobs -----
async function loadJobs() {
  const js = await api("/jobs"); $("jobsNote").textContent = "sorted by how well your skills match";
  $("jobList").innerHTML = js.map(j => `<div class="job"><h3>${esc(j.title)} <span class="muted">at ${esc(j.company)}, ${esc(j.location)}</span></h3>
    <div class="bar"><i style="width:${j.match}%"></i></div><span class="muted">${j.match}% match</span><br>
    ${j.have.map(s => `<span class="tag">${esc(s)}</span>`).join("")}${j.missing.map(s => `<span class="tag miss">${esc(s)}</span>`).join("")}
    <p class="muted">${j.email ? "Apply by email" : "Apply with link"}</p>
    <button class="sm" onclick="applyJob(${j.id})">Apply</button> <button class="sm alt" onclick="cvFor(${j.id})">View CV for this job</button></div>`).join("");
}
async function applyJob(id) { try { const d = await api("/apply", "POST", {job_id: id}); alert(d.note + (d.apply_link ? "\n" + d.apply_link : "")); } catch (e) { alert(e.message); } }
async function cvFor(id) { show("cv"); await genCv(id); }

// ----- roadmap -----
async function loadRoadmap() {
  const d = await api("/roadmap"); $("rmNote").textContent = `built from ${d.based_on_jobs} jobs`;
  $("rmList").innerHTML = d.items.length ? d.items.map(i => `<div class="job"><h3>${esc(i.skill)} <span class="muted">${esc(i.category)} · asked in ${i.asked_in_jobs} of ${i.of_jobs} jobs</span></h3>
    <ol>${i.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol>${i.questions.length ? "<b>Interview questions</b><ul>" + i.questions.map(q => `<li>${esc(q)}</li>`).join("") + "</ul>" : ""}</div>`).join("")
    : "<p>No missing skills. Add your details first, or you already have all the skills these jobs ask for.</p>";
}

// ----- dashboard -----
const NEXT = {applied: ["interview","rejected"], interview: ["hired","rejected"], rejected: [], hired: []};
async function loadDash() {
  const d = await api("/applications");
  $("counts").innerHTML = Object.entries(d.counts).map(([k, v]) => `<div><b>${v}</b>${k}</div>`).join("");
  $("appTable").tBodies[0].innerHTML = d.items.map(a => `<tr><td>${esc(a.title)}<br><span class="muted">${esc(a.company)}</span></td>
    <td>${a.method === "email" ? "Email" : `<a href="${esc(a.apply_link)}" target="_blank">Apply link</a>`}</td><td>${a.status}</td>
    <td>${NEXT[a.status].map(s => `<button class="sm alt" onclick="setStatus(${a.id},'${s}')">Mark ${s}</button>`).join(" ")}</td></tr>`).join("");
  const f = await api("/fees"); $("feeNote").textContent = f.length ? `${f.length} fee record(s) due, created only after hire.` : "No fee yet. A fee record appears only after you are hired.";
}
async function setStatus(id, s) { await api("/applications/" + id, "PATCH", {status: s}); loadDash(); }

// ----- mock interview -----
async function loadIvStart() {
  const d = await api("/applications"); const list = d.items.filter(a => a.status === "interview");
  $("ivBox").innerHTML = ""; $("ivResult").innerHTML = "";
  $("ivStart").innerHTML = list.length ? list.map(a => `<button onclick="startIv(${a.id})">Start for ${esc(a.title)} at ${esc(a.company)}</button>`).join(" ")
    : "<p>No application has the status 'interview' yet. Change a status on the Dashboard.</p>";
}
async function startIv(appId) {
  const d = await api("/interviews", "POST", {application_id: appId}); ivId = d.interview_id; $("ivResult").innerHTML = "";
  $("ivBox").innerHTML = `<p>Pass mark: ${d.pass_mark}</p>` + d.questions.map((q, i) => `<div class="q"><b>${i + 1}. ${esc(q)}</b>
    <textarea class="ans"></textarea><button class="sm alt" onclick="listen(this)">Microphone</button></div>`).join("") + `<button onclick="submitIv()">Submit answers</button>`;
}
function listen(btn) {
  const R = window.SpeechRecognition || window.webkitSpeechRecognition; if (!R) { alert("Speech recognition is not supported in this browser. Type your answer."); return; }
  const r = new R(); r.lang = "en-US"; const box = btn.previousElementSibling; btn.textContent = "Listening...";
  r.onresult = e => box.value += " " + e.results[0][0].transcript; r.onend = () => btn.textContent = "Microphone"; r.start();
}
async function submitIv() {
  const a = [...document.querySelectorAll(".ans")].map(t => t.value);
  const d = await api(`/interviews/${ivId}/submit`, "POST", {answers: a});
  $("ivResult").innerHTML = `<h3>Score: ${d.overall} / 100 ${d.passed ? "(passed)" : "(below " + d.pass_mark + ")"}</h3><p>${esc(d.message)}${d.best_before !== null ? ` Best before: ${d.best_before}.` : ""}${d.improved ? " You improved." : ""}</p>` +
    d.per_question.map(p => `<div class="res"><b>${esc(p.question)}</b><br>Score ${p.score} · ${p.words} words · ${p.fillers} filler words<br>${esc(p.tip)}</div>`).join("");
}
start();
