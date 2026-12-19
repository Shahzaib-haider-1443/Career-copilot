// Shared helpers used by every dashboard page: session, API calls, sidebar, toast.
const API = "/api";

function getToken() { return localStorage.getItem("cc_token"); }
function getName() { return localStorage.getItem("cc_name") || ""; }
function isAdmin() { return localStorage.getItem("cc_admin") === "1"; }

function saveSession(d) {
  localStorage.setItem("cc_token", d.token);
  localStorage.setItem("cc_name", d.name);
  localStorage.setItem("cc_admin", d.is_admin ? "1" : "0");
}
function clearSession() {
  localStorage.removeItem("cc_token");
  localStorage.removeItem("cc_name");
  localStorage.removeItem("cc_admin");
}
function requireAuth() {
  if (!getToken()) { location.href = "/login"; throw new Error("not authenticated"); }
}

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json" };
  const t = getToken();
  if (t) headers["Authorization"] = "Bearer " + t;
  const res = await fetch(API + path, { ...opts, headers: { ...headers, ...(opts.headers || {}) } });
  let data = null;
  try { data = await res.json(); } catch (_) {}
  if (!res.ok) {
    if (res.status === 401) { clearSession(); location.href = "/login"; }
    throw new Error((data && data.detail) || "Something went wrong");
  }
  return data;
}

function toast(msg, isErr) {
  let t = document.getElementById("toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast hidden"; document.body.appendChild(t); }
  t.textContent = msg; t.classList.toggle("err", !!isErr); t.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.add("hidden"), 3200);
}

function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

// ---------------------------------------------------------------- SIDEBAR / SHELL
const NAV = [
  { href: "/dashboard", icon: "⌂", label: "Dashboard" },
  { href: "/jobs", icon: "⌁", label: "Jobs" },
  { href: "/roadmap", icon: "↗", label: "Roadmap" },
  { href: "/cv", icon: "▤", label: "CV Studio" },
  { href: "/cv-checker", icon: "✓", label: "CV Checker" },
  { href: "/applications", icon: "⊞", label: "Applications" },
  { href: "/interview", icon: "◎", label: "Interview Practice" },
  { href: "/profile", icon: "☺", label: "Profile" },
];

function renderShell() {
  requireAuth();
  const items = NAV.slice();
  if (isAdmin()) items.push({ href: "/admin", icon: "⚙", label: "Admin Panel" });
  const here = location.pathname;
  document.getElementById("side-nav").innerHTML = items.map(i =>
    `<a class="side-link ${here === i.href ? "active" : ""}" href="${i.href}">
       <span class="side-icon">${i.icon}</span>${i.label}</a>`).join("");
  document.getElementById("side-name").textContent = getName() || "—";
  document.getElementById("side-avatar").textContent = (getName() || "?")[0].toUpperCase();
  document.getElementById("mobile-nav-toggle")?.addEventListener("click", () =>
    document.querySelector(".sidebar").classList.toggle("open"));
  document.getElementById("logout-btn")?.addEventListener("click", () => {
    clearSession(); location.href = "/";
  });
  const modeEl = document.getElementById("side-mode");
  if (modeEl) {
    api("/ai/status").then(s => {
      modeEl.textContent = s.ollama ? `AI: local model (${s.ai_model})` : "AI: rules only";
    }).catch(() => {});
  }
}

// ---------------------------------------------------------------- PROGRESS RING (shared SVG circle)
function progressRing(pct, size = 120) {
  const r = size / 2 - 10, c = 2 * Math.PI * r;
  const offset = c * (1 - pct / 100);
  const color = pct >= 70 ? "var(--success)" : pct >= 40 ? "var(--warning)" : "var(--danger)";
  return `<div class="progress-ring" style="width:${size}px;height:${size}px">
    <svg width="${size}" height="${size}"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" stroke="var(--surface-3)" stroke-width="10" fill="none"/>
    <circle cx="${size / 2}" cy="${size / 2}" r="${r}" stroke="${color}" stroke-width="10" fill="none"
      stroke-dasharray="${c}" stroke-dashoffset="${offset}" stroke-linecap="round"/></svg>
    <div class="ring-value" style="font-size:${Math.round(size * 0.22)}px">${Math.round(pct)}%</div>
  </div>`;
}

// ---------------------------------------------------------------- CV TEMPLATE GALLERY
// 30 templates = 6 layout shapes x 5 accent colors. One semantic CV markup (from the
// backend's build_cv), restyled entirely in CSS — see the "CV TEMPLATE GALLERY" block
// in style.css for what each shape/color pair actually changes.
const CV_SHAPES = [
  { id: "plain", label: "Classic" },
  { id: "banner", label: "Banner" },
  { id: "strip", label: "Side Strip" },
  { id: "framed", label: "Framed" },
  { id: "boxed", label: "Boxed" },
  { id: "underline", label: "Underline" },
];
const CV_COLORS = [
  { id: "indigo", label: "Indigo", swatch: "#6c4ef5" },
  { id: "teal", label: "Teal", swatch: "#0ea5a0" },
  { id: "coral", label: "Coral", swatch: "#ff6b4d" },
  { id: "navy", label: "Navy", swatch: "#1e3a5f" },
  { id: "forest", label: "Forest", swatch: "#1f7a4d" },
  { id: "slate", label: "Slate", swatch: "#475266" },
];
const CV_TEMPLATES = CV_SHAPES.flatMap(sh => CV_COLORS.map(c => ({
  id: sh.id + "-" + c.id,
  label: sh.label + " " + c.label,
  shape: sh.id,
  color: c.id,
  swatch: c.swatch,
})));
function cvTemplateClass(tplId) {
  const t = CV_TEMPLATES.find(x => x.id === tplId) || CV_TEMPLATES[0];
  return `cv-preview shape-${t.shape} clr-${t.color}`;
}

// ---------------------------------------------------------------- JOBS SOURCE BADGE
function jobsSourceBadge(source) {
  const map = {
    live: { cls: "pill-hired", label: "Live postings" },
    cached: { cls: "pill-interview", label: "Live postings (cached)" },
    dummy: { cls: "pill-rejected", label: "Offline sample data" },
  };
  const m = map[source] || map.dummy;
  return `<span class="pill ${m.cls}">${m.label}</span>`;
}

// ---------------------------------------------------------------- JOB CARD (shared by dashboard + jobs page)
function matchClass(m) { return m >= 70 ? "match-high" : m >= 40 ? "match-mid" : "match-low"; }
function jobCardHtml(j) {
  const byEmail = !!j.email;
  return `<div class="job-card">
    <div class="job-top"><div><h3>${esc(j.title)}</h3><div class="company">${esc(j.company)} · ${esc(j.location)}</div></div>
    <span class="match-badge ${matchClass(j.match)}">${j.match}%</span></div>
    <div>${j.have.slice(0, 4).map(s => `<span class="skill-chip have">${esc(s)}</span>`).join("")}
    ${j.missing.slice(0, 3).map(s => `<span class="skill-chip missing">${esc(s)}</span>`).join("")}</div>
    <div class="field-hint" style="margin:0">${byEmail ? "Applies by email — your CV is sent automatically" : "Applies via the employer's website"}</div>
    <button class="btn btn-ghost btn-sm apply-btn" data-job="${j.id}" style="align-self:flex-start">Apply</button>
  </div>`;
}
function bindApplyButtons(scope) {
  scope.querySelectorAll(".apply-btn").forEach(btn => btn.addEventListener("click", async () => {
    btn.disabled = true;
    try {
      const d = await api("/apply", { method: "POST", body: JSON.stringify({ job_id: Number(btn.dataset.job) }) });
      toast(d.note || "Applied!");
      btn.textContent = "Applied";
      if (d.apply_link) window.open(d.apply_link, "_blank", "noopener");
    } catch (e) { toast(e.message, true); btn.disabled = false; }
  }));
}
