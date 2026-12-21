// Mock Interview run page logic. Reads ?app=<application_id> from the URL.
renderShell();

(async function () {
  const view = document.getElementById("view");
  const appId = new URLSearchParams(location.search).get("app");
  if (!appId) { view.innerHTML = `<div class="empty-state">No application selected. <a href="/interview">Back to Interview Practice</a></div>`; return; }
  try {
    const d = await api("/interviews", { method: "POST", body: JSON.stringify({ application_id: Number(appId) }) });
    view.innerHTML = `
      <div class="view-header"><div><h1>Mock Interview — ${esc(d.job)}</h1><p>Answer in your own words (about 20 to 120 words each). Type or speak. Pass mark is ${d.pass_mark}/100.</p></div></div>
      <form id="interview-form">
        ${d.questions.map((q, i) => `
          <div class="card" style="margin-bottom:14px">
            <label style="font-weight:600;display:block;margin-bottom:8px">${i + 1}. ${esc(q)}</label>
            <textarea name="a${i}" rows="3" placeholder="Type your answer, or press the microphone and speak." data-wc="wc${i}"></textarea>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px">
              <button type="button" class="btn btn-ghost btn-sm" data-mic="${i}">🎤 Speak</button>
              <span class="field-hint" id="wc${i}">0 words</span>
            </div>
          </div>`).join("")}
        <button class="btn btn-primary" type="submit">Submit answers</button>
      </form>
      <div id="interview-result"></div>`;

    // live word count
    view.querySelectorAll("textarea[data-wc]").forEach(ta => {
      const update = () => {
        const w = (ta.value.match(/\w+/g) || []).length;
        document.getElementById(ta.dataset.wc).textContent = `${w} words · aim for 20 to 120`;
      };
      ta.addEventListener("input", update);
    });

    // speech-to-text (where the browser supports it)
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    view.querySelectorAll("[data-mic]").forEach(btn => {
      btn.addEventListener("click", () => {
        if (!Recognition) return toast("This browser has no speech recognition. Please type your answer.", true);
        const ta = view.querySelector(`textarea[name="a${btn.dataset.mic}"]`);
        const rec = new Recognition();
        rec.lang = "en-US"; rec.interimResults = false;
        btn.textContent = "● Listening…"; btn.disabled = true;
        rec.onresult = (e) => {
          ta.value = (ta.value + " " + e.results[0][0].transcript).trim();
          ta.dispatchEvent(new Event("input"));
        };
        rec.onend = () => { btn.textContent = "🎤 Speak"; btn.disabled = false; };
        rec.onerror = () => { btn.textContent = "🎤 Speak"; btn.disabled = false; };
        rec.start();
      });
    });

    document.getElementById("interview-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      const answers = d.questions.map((_, i) => f.get("a" + i) || "");
      try {
        const r = await api(`/interviews/${d.interview_id}/submit`, { method: "POST", body: JSON.stringify({ answers }) });
        document.getElementById("interview-result").innerHTML = `
          <div class="card" style="margin-top:10px">
            <div style="display:flex;gap:18px;align-items:center;margin-bottom:10px">
              ${progressRing(r.overall, 92)}
              <div>
                <span class="pill ${r.passed ? "pill-hired" : "pill-interview"}">${r.passed ? "Passed" : "Below the pass mark of " + d.pass_mark}</span>
                <p class="field-hint" style="margin-top:8px">${esc(r.message)}${r.best_before !== null ? ` Your best before was ${r.best_before}.` : ""}${r.improved ? " You improved." : ""}</p>
              </div>
            </div>
            ${r.per_question.map(p => `<div class="qa-block">
              <div class="q">${esc(p.question)}</div>
              <div class="field-hint">Score ${p.score}/100 · ${p.words} words · ${p.fillers} filler words</div>
              <div style="margin-top:6px">${esc(p.tip)}</div>
            </div>`).join("")}
            <div style="display:flex;gap:10px;margin-top:10px">
              <button class="btn btn-primary btn-sm" id="retake">Take it again</button>
              <a class="btn btn-ghost btn-sm" href="/interview">Back to Interview Practice</a>
            </div>
          </div>`;
        document.getElementById("retake").addEventListener("click", () => location.reload());
        window.scrollTo({ top: 0 });
      } catch (e2) { toast(e2.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not start the mock interview. ${esc(e.message)}</div>`;
  }
})();
