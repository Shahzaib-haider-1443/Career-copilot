// Dashboard page logic: stats, top matches, skill-gap teaser, and an onboarding
// checklist (matching the original Career Copilot prototype's getting-started steps).
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const [profile, jobsD, apps, ivs, rm] = await Promise.all(
      [api("/profile"), api("/jobs"), api("/applications"), api("/interviews"), api("/roadmap")]);
    const jobs = jobsD.items;
    const topJobs = jobs.slice(0, 3);

    const steps = [
      { t: "Save your details", done: !!(profile.full_name && profile.degree && profile.institute), to: "/profile", cta: "Add your details" },
      { t: "Add at least 3 skills", done: profile.skills.length >= 3, to: "/profile", cta: "Add your skills" },
      { t: "Describe a project", done: profile.projects.some(x => x.trim()), to: "/profile", cta: "Add a project" },
      { t: "Review your CV", done: localStorage.getItem("cc_cv_seen") === "1", to: "/cv", cta: "Open CV Studio" },
      { t: "Apply to your first job", done: apps.items.length > 0, to: "/jobs", cta: "Find jobs" },
      { t: "Complete a mock interview", done: ivs.length > 0, to: "/applications", cta: "Go to your applications" },
    ];
    const doneCount = steps.filter(s => s.done).length;
    const pct = Math.round(100 * doneCount / steps.length);
    const next = steps.find(s => !s.done);
    const hour = new Date().getHours();
    const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

    view.innerHTML = `
      <div class="view-header">
        <div><h1>${greeting}, ${esc((profile.full_name || getName()).split(" ")[0])}</h1>
        <p>${next ? "Next step: " + esc(next.t.toLowerCase()) + "." : "Everything is set up — keep applying and practising."}</p></div>
        <a class="btn btn-primary" href="${next ? next.to : "/jobs"}">${next ? next.cta : "Browse jobs"}</a>
      </div>
      <div class="grid grid-4" style="margin-bottom:22px">
        <div class="stat-card"><div class="stat-label">Applications</div><div class="stat-value">${apps.items.length}</div></div>
        <div class="stat-card"><div class="stat-label">Interviews</div><div class="stat-value">${apps.counts.interview || 0}</div></div>
        <div class="stat-card"><div class="stat-label">Hired</div><div class="stat-value">${apps.counts.hired || 0}</div></div>
        <div class="stat-card"><div class="stat-label">Best job match</div><div class="stat-value">${jobs[0] ? jobs[0].match : 0}%</div></div>
      </div>
      <div class="grid grid-2" style="align-items:start;margin-bottom:22px">
        <div class="card">
          <div style="display:flex;gap:18px;align-items:center;margin-bottom:14px">
            ${progressRing(pct, 92)}
            <div><h3>Your progress</h3><p class="field-hint">${doneCount} of ${steps.length} steps done</p></div>
          </div>
          <div>${steps.map(s => `
            <div class="check-row"><span class="check-icon ${s.done ? "check-ok" : "check-no"}">${s.done ? "✓" : "○"}</span>
              <a href="${s.to}" style="${s.done ? "color:var(--text-faint);text-decoration:line-through" : ""}">${esc(s.t)}</a></div>
          `).join("")}</div>
        </div>
        <div class="card">
          <h3 style="margin-bottom:4px">Skills to learn next</h3>
          <p class="field-hint" style="margin-bottom:12px">Missing most often across ${rm.based_on_jobs} jobs matching your target role.</p>
          ${rm.items.length ? `<div>${rm.items.slice(0, 6).map(i => `<span class="skill-chip missing" style="margin-bottom:6px">${esc(i.skill)} <b>${i.asked_in_jobs}</b></span>`).join("")}</div>
            <a class="btn btn-ghost btn-sm" style="margin-top:12px" href="/roadmap">Open full roadmap</a>`
            : `<span class="field-hint">Set a target role in your Profile to see this.</span>`}
        </div>
      </div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <h3>Top matching jobs</h3>${jobsSourceBadge(jobsD.source)}
        </div>
        <div class="grid grid-3">${topJobs.map(jobCardHtml).join("")}</div>
      </div>`;
    bindApplyButtons(view);
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the dashboard. ${esc(e.message)}</div>`;
  }
})();
