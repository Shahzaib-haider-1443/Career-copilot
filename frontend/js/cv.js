// CV Studio page logic.
renderShell();

(async function () {
  const view = document.getElementById("view");
  try {
    const jobs = await api("/jobs");
    view.innerHTML = `
      <div class="view-header"><div><h1>CV Studio</h1><p>Generate a CV, optionally personalised for one job.</p></div></div>
      <div class="grid grid-2">
        <div class="card">
          <div class="field"><label>Personalise for a job (optional)</label>
            <select id="cv-job"><option value="">General CV</option>
            ${jobs.map(j => `<option value="${j.id}">${esc(j.title)} — ${esc(j.company)}</option>`).join("")}</select>
          </div>
          <button class="btn btn-primary" id="cv-generate">Generate CV</button>
        </div>
        <div class="card"><div id="cv-output" class="cv-preview">Pick an option and generate your CV.</div></div>
      </div>`;
    document.getElementById("cv-generate").addEventListener("click", async () => {
      const jobId = document.getElementById("cv-job").value;
      try {
        const d = await api("/cv" + (jobId ? `?job_id=${jobId}` : ""));
        document.getElementById("cv-output").innerHTML = d.html;
      } catch (e) { toast(e.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load CV Studio. ${esc(e.message)}</div>`;
  }
})();
