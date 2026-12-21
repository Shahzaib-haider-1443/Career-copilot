// Admin Control Panel page logic.
renderShell();

const view = document.getElementById("view");

async function load() {
  if (!isAdmin()) { view.innerHTML = `<div class="empty-state">Admin access only.</div>`; return; }
  try {
    const [stats, users, set, fees] = await Promise.all(
      [api("/admin/stats"), api("/admin/users"), api("/admin/settings"), api("/admin/fees")]);
    view.innerHTML = `
      <div class="view-header"><div><h1>Admin Control Panel</h1><p>Platform-wide stats across all accounts.</p></div></div>
      <div class="grid grid-4" style="margin-bottom:22px">
        <div class="stat-card"><div class="stat-label">Users</div><div class="stat-value">${stats.users}</div></div>
        <div class="stat-card"><div class="stat-label">Applications</div><div class="stat-value">${stats.applications}</div></div>
        <div class="stat-card"><div class="stat-label">Mock interviews taken</div><div class="stat-value">${stats.mock_interviews_taken}</div></div>
        <div class="stat-card"><div class="stat-label">Average interview score</div><div class="stat-value">${stats.average_interview_score ?? "—"}</div></div>
      </div>
      <div class="card" style="margin-bottom:22px">
        <h3 style="margin-bottom:12px">Applications by status</h3>
        ${Object.entries(stats.applications_by_status).length
          ? Object.entries(stats.applications_by_status).map(([s, c]) => `<span class="pill pill-${s}" style="margin-right:8px">${s}: ${c}</span>`).join("")
          : `<span class="field-hint">No applications yet.</span>`}
      </div>

      <div class="card" style="margin-bottom:22px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
          <h3>Jobs Listing data</h3>${jobsSourceBadge(stats.jobs_source)}
        </div>
        <p class="field-hint" id="jobs-source-detail" style="margin-bottom:10px">
          ${stats.jobs_in_catalog} postings in catalog, pulled from Arbeitnow, Remotive and Jobicy.
          ${stats.jobs_last_fetch_at ? "Last fetch " + new Date(stats.jobs_last_fetch_at * 1000).toLocaleString() + "." : "Never fetched yet."}
        </p>
        ${Object.keys(stats.jobs_sources_detail || {}).length ? `
        <div style="margin-bottom:12px">
          ${Object.entries(stats.jobs_sources_detail).map(([name, d]) => `
            <span class="pill ${d.ok ? "pill-hired" : "pill-rejected"}" style="margin-right:8px" title="${d.ok ? d.count + ' postings' : esc(d.error || '')}">
              ${name}${d.ok ? ` (${d.count})` : " (unreachable)"}
            </span>`).join("")}
        </div>` : ""}
        <button class="btn btn-ghost btn-sm" id="jobs-refresh">Refresh jobs now</button>
      </div>

      <div class="card" style="margin-bottom:22px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
          <h3>AI &amp; API settings</h3>
          <span class="pill ${set.ollama_reachable ? 'pill-hired' : 'pill-rejected'}" id="ollama-pill">
            ${set.ollama_reachable ? "Local model reachable" : "Local model not reachable"}</span>
        </div>
        <p class="field-hint" style="margin-bottom:18px">Controls which engine answers skill-extraction requests. No code or server restart needed &mdash; changes apply to the next request.</p>
        <form id="settings-form" class="grid grid-3">
          <div class="field"><label>Mode</label>
            <select name="ai_mode">
              <option value="auto" ${set.ai_mode === "auto" ? "selected" : ""}>Auto (use local model if running, else rules)</option>
              <option value="ollama" ${set.ai_mode === "ollama" ? "selected" : ""}>Always use local model</option>
              <option value="rules" ${set.ai_mode === "rules" ? "selected" : ""}>Always use rules (no AI model)</option>
            </select>
          </div>
          <div class="field"><label>Model name</label><input name="ai_model" value="${esc(set.ai_model)}" placeholder="e.g. qwen3.5:4b"></div>
          <div class="field"><label>Ollama host</label><input name="ollama_host" value="${esc(set.ollama_host)}" placeholder="http://localhost:11434"></div>
        </form>
        <h4 style="margin:18px 0 10px;font-size:14px;color:var(--text-muted)">Program rules</h4>
        <form id="rules-form" class="grid grid-2">
          <div class="field"><label>Interview pass mark (0-100)</label><input name="pass_mark" type="number" min="0" max="100" value="${esc(set.pass_mark)}"></div>
          <div class="field"><label>Fee amount charged once hired</label><input name="fee_amount" placeholder="e.g. 5000 (blank = no fixed amount yet)" value="${esc(set.fee_amount)}"></div>
        </form>
        <button class="btn btn-primary btn-sm" id="settings-save">Save settings</button>
      </div>

      <div class="card" style="margin-bottom:22px">
        <h3 style="margin-bottom:12px">Fees (${stats.fees_due ?? fees.filter(f => f.status === "due").length} due)</h3>
        ${fees.length ? `<table class="table"><thead><tr><th>User</th><th>Job</th><th>Amount</th><th>Status</th><th></th></tr></thead><tbody>
          ${fees.map(f => `<tr>
            <td>${esc(f.user_name)}<br><span class="field-hint">${esc(f.user_email)}</span></td>
            <td>${esc(f.job_title)}</td>
            <td>${f.amount != null ? esc(String(f.amount)) : "—"}</td>
            <td><span class="pill ${f.status === "paid" ? "pill-hired" : "pill-interview"}">${esc(f.status)}</span></td>
            <td>${f.status === "due" ? `<button class="btn btn-ghost btn-sm" data-fee="${f.id}">Mark paid</button>` : ""}</td>
          </tr>`).join("")}
        </tbody></table>` : `<span class="field-hint">No fee records yet.</span>`}
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px">Users</h3>
        <table class="table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Applications</th><th></th></tr></thead><tbody>
          ${users.map(u => `<tr>
            <td>${esc(u.name)}</td><td>${esc(u.email)}</td>
            <td><span class="pill ${u.is_admin ? "pill-hired" : "pill-applied"}">${u.is_admin ? "Admin" : "Student"}</span></td>
            <td>${u.applications}</td>
            <td style="display:flex;gap:6px">
              <button class="btn btn-ghost btn-sm" data-role="${u.id}" data-make-admin="${u.is_admin ? "0" : "1"}">${u.is_admin ? "Demote" : "Promote"}</button>
              <button class="btn btn-ghost btn-sm" data-del-user="${u.id}" style="color:var(--danger)">Delete</button>
            </td>
          </tr>`).join("")}
        </tbody></table>
      </div>`;

    document.getElementById("settings-save").addEventListener("click", async () => {
      const f = new FormData(document.getElementById("settings-form"));
      const r = new FormData(document.getElementById("rules-form"));
      try {
        const updated = await api("/admin/settings", {
          method: "PUT",
          body: JSON.stringify({
            ai_mode: f.get("ai_mode"), ai_model: f.get("ai_model"), ollama_host: f.get("ollama_host"),
            pass_mark: r.get("pass_mark"), fee_amount: r.get("fee_amount"),
          }),
        });
        const pill = document.getElementById("ollama-pill");
        pill.textContent = updated.ollama_reachable ? "Local model reachable" : "Local model not reachable";
        pill.className = `pill ${updated.ollama_reachable ? "pill-hired" : "pill-rejected"}`;
        toast("Settings saved");
      } catch (e) { toast(e.message, true); }
    });

    document.getElementById("jobs-refresh").addEventListener("click", async (ev) => {
      ev.target.disabled = true; ev.target.textContent = "Refreshing…";
      try {
        const r = await api("/admin/jobs/refresh", { method: "POST" });
        toast(r.refreshed ? `Fetched ${r.jobs_in_catalog} live postings` : `Not refreshed: ${r.reason || r.jobs_last_error || "unknown reason"}`,
              !r.refreshed && r.jobs_source === "dummy");
      } catch (e) { toast(e.message, true); }
      ev.target.disabled = false; ev.target.textContent = "Refresh jobs now";
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the admin panel. ${esc(e.message)}</div>`;
  }
}

view.addEventListener("click", async (ev) => {
  const feeBtn = ev.target.closest("[data-fee]");
  const roleBtn = ev.target.closest("[data-role]");
  const delBtn = ev.target.closest("[data-del-user]");
  if (feeBtn) {
    feeBtn.disabled = true;
    try { await api(`/admin/fees/${feeBtn.dataset.fee}/mark-paid`, { method: "POST" }); toast("Fee marked paid"); load(); }
    catch (e) { toast(e.message, true); feeBtn.disabled = false; }
  } else if (roleBtn) {
    roleBtn.disabled = true;
    try {
      await api(`/admin/users/${roleBtn.dataset.role}`, {
        method: "PATCH", body: JSON.stringify({ is_admin: roleBtn.dataset.makeAdmin === "1" }),
      });
      toast("Role updated"); load();
    } catch (e) { toast(e.message, true); roleBtn.disabled = false; }
  } else if (delBtn) {
    if (!confirm("Delete this user and all of their data? This cannot be undone.")) return;
    delBtn.disabled = true;
    try { await api(`/admin/users/${delBtn.dataset.delUser}`, { method: "DELETE" }); toast("User deleted"); load(); }
    catch (e) { toast(e.message, true); delBtn.disabled = false; }
  }
});

load();
