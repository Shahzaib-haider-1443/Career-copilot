// Jobs Listing page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const jobs = await api("/jobs");
    view.innerHTML = `
      <div class="view-header"><div><h1>Jobs Listing</h1><p>${jobs.length} sample postings, ranked by how well they match your skills.</p></div></div>
      <div class="grid grid-3">${jobs.map(jobCardHtml).join("")}</div>`;
    bindApplyButtons(view);
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load jobs. ${esc(e.message)}</div>`;
  }
})();
