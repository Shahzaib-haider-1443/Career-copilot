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
}

// ---------------------------------------------------------------- JOB CARD (shared by dashboard + jobs page)
function matchClass(m) { return m >= 70 ? "match-high" : m >= 40 ? "match-mid" : "match-low"; }
function jobCardHtml(j) {
  return `<div class="job-card">
    <div class="job-top"><div><h3>${esc(j.title)}</h3><div class="company">${esc(j.company)} · ${esc(j.location)}</div></div>
    <span class="match-badge ${matchClass(j.match)}">${j.match}%</span></div>
    <div>${j.have.slice(0, 4).map(s => `<span class="skill-chip have">${esc(s)}</span>`).join("")}
    ${j.missing.slice(0, 3).map(s => `<span class="skill-chip missing">${esc(s)}</span>`).join("")}</div>
    <button class="btn btn-ghost btn-sm apply-btn" data-job="${j.id}" style="align-self:flex-start">Apply</button>
  </div>`;
}
function bindApplyButtons(scope) {
  scope.querySelectorAll(".apply-btn").forEach(btn => btn.addEventListener("click", async () => {
    try {
      const d = await api("/apply", { method: "POST", body: JSON.stringify({ job_id: Number(btn.dataset.job) }) });
      toast(d.note || "Applied!");
      btn.textContent = "Applied"; btn.disabled = true;
    } catch (e) { toast(e.message, true); }
  }));
}
