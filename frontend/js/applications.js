// Applications Tracker page logic.
renderShell();

async function loadApplications() {
  const view = document.getElementById("view");
  const d = await api("/applications");
  view.innerHTML = `
    <div class="view-header"><div><h1>Applications Tracker</h1><p>${d.items.length} applications on file.</p></div></div>
    <div class="grid grid-4" style="margin-bottom:22px">
      ${["applied", "interview", "rejected", "hired"].map(s => `
        <div class="stat-card"><div class="stat-label">${s[0].toUpperCase() + s.slice(1)}</div><div class="stat-value">${d.counts[s] || 0}</div></div>
      `).join("")}
    </div>
    <div class="card">
      ${d.items.length ? `<table class="table"><thead><tr><th>Job</th><th>Company</th><th>Status</th><th>Action</th></tr></thead><tbody>
        ${d.items.map(a => `<tr>
          <td>${esc(a.title)}</td><td>${esc(a.company)}</td>
          <td><span class="pill pill-${a.status}">${a.status}</span></td>
          <td>
            <select class="status-select" data-app="${a.id}">
              ${["applied", "interview", "rejected", "hired"].map(s => `<option value="${s}" ${s === a.status ? "selected" : ""}>${s}</option>`).join("")}
            </select>
            ${a.status === "interview" ? `<a class="btn btn-ghost btn-sm" href="/interview-run?app=${a.id}" style="margin-left:6px">Practice</a>` : ""}
          </td>
        </tr>`).join("")}</tbody></table>` : `<div class="empty-state">No applications yet. <a href="/jobs">Browse jobs</a> to get started.</div>`}
    </div>`;
  view.querySelectorAll(".status-select").forEach(sel => sel.addEventListener("change", async () => {
    try {
      const d2 = await api(`/applications/${sel.dataset.app}`, { method: "PATCH", body: JSON.stringify({ status: sel.value }) });
      toast(d2.fee || "Status updated");
      loadApplications();
    } catch (e) { toast(e.message, true); }
  }));
}
loadApplications().catch(e => {
  document.getElementById("view").innerHTML = `<div class="empty-state">Could not load applications. ${esc(e.message)}</div>`;
});
