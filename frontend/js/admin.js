// Admin Control Panel page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  if (!isAdmin()) { view.innerHTML = `<div class="empty-state">Admin access only.</div>`; return; }
  try {
    const [stats, users, set] = await Promise.all([api("/admin/stats"), api("/admin/users"), api("/admin/settings")]);
    view.innerHTML = `
      <div class="view-header"><div><h1>Admin Control Panel</h1><p>Platform-wide stats across all accounts.</p></div></div>
      <div class="grid grid-4" style="margin-bottom:22px">
        <div class="stat-card"><div class="stat-label">Users</div><div class="stat-value">${stats.users}</div></div>
        <div class="stat-card"><div class="stat-label">Applications</div><div class="stat-value">${stats.applications}</div></div>
        <div class="stat-card"><div class="stat-label">Mock interviews taken</div><div class="stat-value">${stats.mock_interviews_taken}</div></div>
        <div class="stat-card"><div class="stat-label">Fees due</div><div class="stat-value">${stats.fees_due}</div></div>
      </div>
      <div class="card" style="margin-bottom:22px">
        <h3 style="margin-bottom:12px">Applications by status</h3>
        ${Object.entries(stats.applications_by_status).length
          ? Object.entries(stats.applications_by_status).map(([s, c]) => `<span class="pill pill-${s}" style="margin-right:8px">${s}: ${c}</span>`).join("")
          : `<span class="field-hint">No applications yet.</span>`}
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
        <button class="btn btn-primary btn-sm" id="settings-save">Save settings</button>
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px">Users</h3>
        <table class="table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Applications</th></tr></thead><tbody>
          ${users.map(u => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${u.is_admin ? "Admin" : "Student"}</td><td>${u.applications}</td></tr>`).join("")}
        </tbody></table>
      </div>`;

    document.getElementById("settings-save").addEventListener("click", async () => {
      const f = new FormData(document.getElementById("settings-form"));
      try {
        const updated = await api("/admin/settings", {
          method: "PUT",
          body: JSON.stringify({ ai_mode: f.get("ai_mode"), ai_model: f.get("ai_model"), ollama_host: f.get("ollama_host") }),
        });
        const pill = document.getElementById("ollama-pill");
        pill.textContent = updated.ollama_reachable ? "Local model reachable" : "Local model not reachable";
        pill.className = `pill ${updated.ollama_reachable ? "pill-hired" : "pill-rejected"}`;
        toast("Settings saved");
      } catch (e) { toast(e.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the admin panel. ${esc(e.message)}</div>`;
  }
})();
