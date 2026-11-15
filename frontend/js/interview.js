// Interview Practice (list) page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const [apps, done] = await Promise.all([api("/applications"), api("/interviews")]);
    const eligible = apps.items.filter(a => a.status === "interview");
    view.innerHTML = `
      <div class="view-header"><div><h1>Interview Practice</h1><p>Mock interviews become available once an application's status is "interview".</p></div></div>
      <div class="grid grid-2">
        <div class="card">
          <h3 style="margin-bottom:12px">Ready to practice</h3>
          ${eligible.length ? eligible.map(a => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border)">
              <div><strong>${esc(a.title)}</strong><div class="field-hint">${esc(a.company)}</div></div>
              <a class="btn btn-primary btn-sm" href="/interview-run?app=${a.id}">Start</a>
            </div>`).join("") : `<div class="empty-state">No applications are at the "interview" stage yet.</div>`}
        </div>
        <div class="card">
          <h3 style="margin-bottom:12px">Past results</h3>
          ${done.length ? done.map(i => `<div class="field-hint" style="margin-bottom:8px">Interview #${i.id} — score ${i.score}/100</div>`).join("")
            : `<div class="empty-state">No completed mock interviews yet.</div>`}
        </div>
      </div>`;
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load Interview Practice. ${esc(e.message)}</div>`;
  }
})();
