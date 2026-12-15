// Mock Interview run page logic. Reads ?app=<application_id> from the URL.
renderShell();

(async function () {
  const view = document.getElementById("view");
  const appId = new URLSearchParams(location.search).get("app");
  if (!appId) { view.innerHTML = `<div class="empty-state">No application selected. <a href="/interview">Back to Interview Practice</a></div>`; return; }
  try {
    const d = await api("/interviews", { method: "POST", body: JSON.stringify({ application_id: Number(appId) }) });
    view.innerHTML = `
      <div class="view-header"><div><h1>Mock Interview — ${esc(d.job)}</h1><p>Answer in your own words. Pass mark is ${d.pass_mark}/100.</p></div></div>
      <form id="interview-form">
        ${d.questions.map((q, i) => `
          <div class="card" style="margin-bottom:14px">
            <label style="font-weight:600;display:block;margin-bottom:8px">${i + 1}. ${esc(q)}</label>
            <textarea name="a${i}" rows="3" placeholder="Type your answer…"></textarea>
          </div>`).join("")}
        <button class="btn btn-primary" type="submit">Submit answers</button>
      </form>
      <div id="interview-result"></div>`;
    document.getElementById("interview-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      const answers = d.questions.map((_, i) => f.get("a" + i) || "");
      try {
        const r = await api(`/interviews/${d.interview_id}/submit`, { method: "POST", body: JSON.stringify({ answers }) });
        document.getElementById("interview-result").innerHTML = `
          <div class="card" style="margin-top:10px">
            <h3>${r.passed ? "Passed" : "Not yet"} — ${r.overall}/100</h3>
            <p class="field-hint" style="margin:8px 0 14px">${esc(r.message)}</p>
            ${r.per_question.map(p => `<div class="qa-block">
              <div class="q">${esc(p.question)}</div>
              <div class="field-hint">Score ${p.score}/100 · ${p.words} words · ${p.fillers} filler words</div>
              <div style="margin-top:6px">${esc(p.tip)}</div>
            </div>`).join("")}
            <a class="btn btn-ghost" style="margin-top:10px" href="/interview">Back to Interview Practice</a>
          </div>`;
      } catch (e2) { toast(e2.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not start the mock interview. ${esc(e.message)}</div>`;
  }
})();
