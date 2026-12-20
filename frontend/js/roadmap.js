// Roadmap page logic: skill gap, learning steps with checkable progress (persisted
// locally per skill), and practice questions — matching the original prototype.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const r = await api("/roadmap");
    if (!r.items.length) {
      view.innerHTML = `<div class="empty-state">No skill gaps found — set a target role in your Profile, or you're already matched on everything. <a href="/profile">Edit profile</a></div>`;
      return;
    }
    const prog = JSON.parse(localStorage.getItem("cc_roadmap_progress") || "{}");
    const totalSteps = r.items.length * 3;
    const doneSteps = () => r.items.reduce((sum, it) => sum + (prog[it.skill] || []).filter(Boolean).length, 0);

    function render() {
      const pct = Math.round(100 * doneSteps() / totalSteps);
      view.innerHTML = `
        <div class="view-header"><div><h1>Roadmap</h1><p>Based on ${r.based_on_jobs} jobs matching your target role, here is what to learn next.</p></div>${jobsSourceBadge(r.jobs_source)}</div>
        <div class="card" style="display:flex;gap:18px;align-items:center;margin-bottom:18px">
          ${progressRing(pct, 92)}
          <div><h3>Your learning path</h3><p class="field-hint">Ordered by how often employers ask for each skill. Tick steps as you finish them.</p></div>
        </div>
        ${r.items.map((it, idx) => `
          <div class="card" style="margin-bottom:14px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <h3>${idx + 1}. ${esc(it.skill)} <span class="skill-chip">${esc(it.category)}</span></h3>
              <span class="field-hint">asked in ${it.asked_in_jobs}/${it.of_jobs} jobs</span>
            </div>
            <div style="margin-bottom:10px">
              ${it.steps.map((s, k) => {
                const on = !!(prog[it.skill] || [])[k];
                return `<label style="display:flex;align-items:center;gap:8px;padding:4px 0;cursor:pointer">
                  <input type="checkbox" data-skill="${esc(it.skill)}" data-step="${k}" ${on ? "checked" : ""}>
                  <span style="${on ? "color:var(--text-faint);text-decoration:line-through" : ""}">${esc(s)}</span></label>`;
              }).join("")}
            </div>
            ${it.questions.length ? `<details><summary class="field-hint" style="cursor:pointer">${it.questions.length} interview question${it.questions.length > 1 ? "s" : ""} to practise</summary>
              <ul style="margin:8px 0 0;padding-left:20px;color:var(--text-muted)">${it.questions.map(q => `<li>${esc(q)}</li>`).join("")}</ul></details>` : ""}
          </div>`).join("")}`;

      view.querySelectorAll("[data-skill]").forEach(cb => cb.addEventListener("change", () => {
        const skill = cb.dataset.skill, step = Number(cb.dataset.step);
        prog[skill] = prog[skill] || [false, false, false];
        prog[skill][step] = cb.checked;
        localStorage.setItem("cc_roadmap_progress", JSON.stringify(prog));
        render();
      }));
    }
    render();
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the roadmap. ${esc(e.message)}</div>`;
  }
})();
