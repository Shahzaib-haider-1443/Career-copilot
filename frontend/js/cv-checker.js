// CV Checker page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const d = await api("/cv/check");
    const circumference = 2 * Math.PI * 50;
    const offset = circumference * (1 - d.score / 100);
    const color = d.score >= 70 ? "var(--success)" : d.score >= 40 ? "var(--warning)" : "var(--danger)";
    view.innerHTML = `
      <div class="view-header"><div><h1>CV Checker</h1><p>A quick completeness check before you apply.</p></div></div>
      <div class="grid grid-2">
        <div class="card" style="display:flex;flex-direction:column;align-items:center;justify-content:center">
          <div class="progress-ring">
            <svg width="120" height="120"><circle cx="60" cy="60" r="50" stroke="var(--surface-3)" stroke-width="10" fill="none"/>
            <circle cx="60" cy="60" r="50" stroke="${color}" stroke-width="10" fill="none"
              stroke-dasharray="${circumference}" stroke-dashoffset="${offset}" stroke-linecap="round"/></svg>
            <div class="ring-value">${d.score}%</div>
          </div>
          <p class="field-hint" style="margin-top:14px">Completeness score</p>
        </div>
        <div class="card">${d.checks.map(c => `
          <div class="check-row"><span class="check-icon ${c.ok ? "check-ok" : "check-no"}">${c.ok ? "✓" : "✕"}</span>${esc(c.label)}</div>
        `).join("")}
        <a class="btn btn-ghost btn-block" style="margin-top:16px" href="/profile">Edit profile</a></div>
      </div>`;
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the CV Checker. ${esc(e.message)}</div>`;
  }
})();
