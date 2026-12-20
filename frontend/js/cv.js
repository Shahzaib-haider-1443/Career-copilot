// CV Studio page logic: generate a CV, optionally personalised for a job, and choose
// from 30 templates (6 layouts x 5 accent colors — see common.js CV_TEMPLATES).
renderShell();

(async function () {
  const view = document.getElementById("view");
  let tpl = localStorage.getItem("cc_cv_tpl") || CV_TEMPLATES[0].id;
  try {
    const jobsD = await api("/jobs");
    const jobs = jobsD.items;
    view.innerHTML = `
      <div class="view-header"><div><h1>CV Studio</h1><p>Generate a CV, optionally personalised for one job, in any of 30 templates.</p></div></div>
      <div class="grid grid-2" style="align-items:flex-start">
        <div class="card">
          <div class="field"><label>Personalise for a job (optional)</label>
            <select id="cv-job"><option value="">General CV</option>
            ${jobs.map(j => `<option value="${j.id}">${esc(j.title)} — ${esc(j.company)}</option>`).join("")}</select>
          </div>
          <button class="btn btn-primary" id="cv-generate" style="margin-bottom:18px">Generate CV</button>
          <div class="field"><label>Template</label></div>
          <div id="tpl-grid" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-height:360px;overflow-y:auto;padding-right:4px">
            ${CV_TEMPLATES.map(t => `
              <button class="tpl-swatch" data-tpl="${t.id}" title="${esc(t.label)}"
                style="border:2px solid ${t.id === tpl ? "var(--primary)" : "var(--border)"};border-radius:var(--radius-sm);padding:8px;background:var(--surface-2);cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:6px">
                <span style="width:100%;height:28px;border-radius:4px;background:${t.swatch}"></span>
                <span style="font-size:11px;color:var(--text-muted);text-align:center;line-height:1.2">${esc(t.label)}</span>
              </button>`).join("")}
          </div>
        </div>
        <div class="card"><div id="cv-output" class="${cvTemplateClass(tpl)}">Pick an option and generate your CV.</div>
          <button class="btn btn-ghost btn-sm" id="cv-print" style="margin-top:14px">Download / print as PDF</button>
        </div>
      </div>`;

    async function generate() {
      const jobId = document.getElementById("cv-job").value;
      try {
        const d = await api("/cv" + (jobId ? `?job_id=${jobId}` : ""));
        const out = document.getElementById("cv-output");
        out.className = cvTemplateClass(tpl);
        out.innerHTML = d.html;
        localStorage.setItem("cc_cv_seen", "1");
      } catch (e) { toast(e.message, true); }
    }

    document.getElementById("cv-generate").addEventListener("click", generate);
    document.getElementById("tpl-grid").addEventListener("click", e => {
      const btn = e.target.closest("[data-tpl]");
      if (!btn) return;
      tpl = btn.dataset.tpl;
      localStorage.setItem("cc_cv_tpl", tpl);
      document.querySelectorAll("#tpl-grid [data-tpl]").forEach(b =>
        b.style.borderColor = b === btn ? "var(--primary)" : "var(--border)");
      const out = document.getElementById("cv-output");
      if (out.querySelector(".cv")) out.className = cvTemplateClass(tpl);
    });
    document.getElementById("cv-print").addEventListener("click", () => {
      if (!document.getElementById("cv-output").querySelector(".cv")) return toast("Generate a CV first", true);
      window.print();
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load CV Studio. ${esc(e.message)}</div>`;
  }
})();
