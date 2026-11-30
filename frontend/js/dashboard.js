// Dashboard page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const [profile, jobs, apps] = await Promise.all([api("/profile"), api("/jobs"), api("/applications")]);
    const topJobs = jobs.slice(0, 3);
    view.innerHTML = `
      <div class="view-header">
        <div><h1>Welcome back, ${esc((profile.full_name || getName()).split(" ")[0])}</h1>
        <p>Here's where things stand today.</p></div>
        <a class="btn btn-primary" href="/jobs">Browse jobs</a>
      </div>
      <div class="grid grid-4" style="margin-bottom:22px">
        <div class="stat-card"><div class="stat-label">Applications</div><div class="stat-value">${apps.items.length}</div></div>
        <div class="stat-card"><div class="stat-label">Interviews</div><div class="stat-value">${apps.counts.interview || 0}</div></div>
        <div class="stat-card"><div class="stat-label">Hired</div><div class="stat-value">${apps.counts.hired || 0}</div></div>
        <div class="stat-card"><div class="stat-label">Best job match</div><div class="stat-value">${jobs[0] ? jobs[0].match : 0}%</div></div>
      </div>
      <div class="card">
        <h3 style="margin-bottom:14px">Top matching jobs</h3>
        <div class="grid grid-3">${topJobs.map(jobCardHtml).join("")}</div>
      </div>`;
    bindApplyButtons(view);
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load the dashboard. ${esc(e.message)}</div>`;
  }
})();
