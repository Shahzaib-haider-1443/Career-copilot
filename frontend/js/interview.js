// Interview Practice (list) page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const [apps, done] = await Promise.all([api("/applications"), api("/interviews")]);
    const eligible = apps.items.filter(a => a.status === "interview");
    const byApp = {};
    done.forEach(i => { (byApp[i.application_id] = byApp[i.application_id] || []).push(Math.round(i.score)); });
    const appById = Object.fromEntries(apps.items.map(a => [a.id, a]));
    view.innerHTML = `
      <div class="view-header"><div><h1>Interview Practice</h1><p>Mock interviews become available once an application's status is "interview".</p></div></div>
      <div class="grid grid-2">
        <div class="card">
          <h3 style="margin-bottom:12px">Ready to practice</h3>
          ${eligible.length ? eligible.map(a => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border)">
              <div><strong>${esc(a.title)}</strong><div class="field-hint">${esc(a.company)}${byApp[a.id] ? " · previous scores: " + byApp[a.id].join(" → ") : ""}</div></div>
              <a class="btn btn-primary btn-sm" href="/interview-run?app=${a.id}">Start</a>
            </div>`).join("") : `<div class="empty-state">No applications are at the "interview" stage yet.</div>`}
        </div>
        <div class="card">
          <h3 style="margin-bottom:12px">Past results</h3>
          ${Object.keys(byApp).length ? Object.entries(byApp).map(([appId, scores]) => `
            <div style="padding:8px 0;border-bottom:1px solid var(--border)">
              <strong>${esc(appById[appId]?.title || "Application #" + appId)}</strong>
              <div class="field-hint">${scores.join(" → ")}/100</div>
            </div>`).join("")
            : `<div class="empty-state">No completed mock interviews yet.</div>`}
        </div>
      </div>`;
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load Interview Practice. ${esc(e.message)}</div>`;
  }
})();
