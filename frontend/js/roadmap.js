// Roadmap page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const r = await api("/roadmap");
    view.innerHTML = `
      <div class="view-header"><div><h1>Roadmap</h1><p>Based on ${r.based_on_jobs} jobs matching your target role, here is what to learn next.</p></div></div>
      ${r.items.length ? r.items.map((it, idx) => `
        <div class="card" style="margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <h3>${idx + 1}. ${esc(it.skill)} <span class="skill-chip">${esc(it.category)}</span></h3>
            <span class="field-hint">asked in ${it.asked_in_jobs}/${it.of_jobs} jobs</span>
          </div>
          <ul style="margin-bottom:${it.questions.length ? "10px" : 0};padding-left:20px;color:var(--text-muted)">
            ${it.steps.map(s => `<li>${esc(s)}</li>`).join("")}
          </ul>
          ${it.questions.length ? `<div class="field-hint">Practice questions: ${it.questions.map(esc).join(" · ")}</div>` : ""}
        </div>`).join("") : `<div class="empty-state">No skill gaps found — set a target role in your Profile, or you're already matched on everything.</div>`}`;
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the roadmap. ${esc(e.message)}</div>`;
  }
})();
