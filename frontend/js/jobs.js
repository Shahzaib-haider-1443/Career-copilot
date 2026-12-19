// Jobs Listing page logic: fetch, then filter by search text, location, and minimum match — client-side,
// like the original Career Copilot prototype.
renderShell();

(async function () {
  const view = document.getElementById("view");
  let allJobs = [], source = "dummy", lastError = null;
  let q = "", loc = "All", min = 0;

  try {
    const d = await api("/jobs");
    allJobs = d.items;
    source = d.source;
    lastError = d.last_error;
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load jobs. ${esc(e.message)}</div>`;
    return;
  }

  const locations = ["All", ...new Set(allJobs.map(j => j.location))];

  view.innerHTML = `
    <div class="view-header">
      <div><h1>Jobs Listing</h1><p>${allJobs.length} postings, ranked by how well they match your skills.</p></div>
      ${jobsSourceBadge(source)}
    </div>
    ${source === "dummy" ? `<div class="field-hint" style="margin-bottom:16px">Could not reach the live job feed${lastError ? " (" + esc(lastError) + ")" : ""} — showing bundled sample postings instead.</div>` : ""}
    <div class="card" style="margin-bottom:18px;display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end">
      <div class="field" style="flex:1;min-width:220px"><label>Search</label>
        <input id="job-search" placeholder="Search title, company or skill">
      </div>
      <div class="field" style="min-width:220px">
        <label>Minimum match <span id="min-val" style="color:var(--text-faint)">0%</span></label>
        <input id="job-min" type="range" min="0" max="100" step="10" value="0" style="width:100%">
      </div>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px" id="loc-pills">
      ${locations.map(l => `<button class="btn btn-sm ${l === "All" ? "btn-primary" : "btn-ghost"}" data-loc="${esc(l)}">${esc(l)}</button>`).join("")}
    </div>
    <p class="field-hint" id="job-count" style="margin-bottom:14px"></p>
    <div class="grid grid-3" id="job-grid"></div>`;

  function draw() {
    const list = allJobs.filter(j =>
      (loc === "All" || j.location === loc) &&
      j.match >= min &&
      (j.title + " " + j.company + " " + j.skills.join(" ")).toLowerCase().includes(q.toLowerCase()));
    document.getElementById("job-count").textContent = `Showing ${list.length} of ${allJobs.length}`;
    const grid = document.getElementById("job-grid");
    grid.innerHTML = list.length
      ? list.map(jobCardHtml).join("")
      : `<div class="empty-state" style="grid-column:1/-1">No jobs match these filters. Lower the minimum match or clear the search.</div>`;
    bindApplyButtons(grid);
  }

  document.getElementById("job-search").addEventListener("input", e => { q = e.target.value; draw(); });
  document.getElementById("job-min").addEventListener("input", e => {
    min = Number(e.target.value);
    document.getElementById("min-val").textContent = min + "%";
    draw();
  });
  document.getElementById("loc-pills").addEventListener("click", e => {
    const btn = e.target.closest("[data-loc]");
    if (!btn) return;
    loc = btn.dataset.loc;
    document.querySelectorAll("#loc-pills [data-loc]").forEach(b =>
      b.classList.toggle("btn-primary", b === btn) || b.classList.toggle("btn-ghost", b !== btn));
    draw();
  });

  draw();
})();
