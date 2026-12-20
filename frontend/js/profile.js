// Profile page logic.
renderShell();

function listField(name, label, items) {
  return `
    <div class="field"><label>${label}</label>
      <div id="${name}-list">${(items.length ? items : [""]).map((v) => `
        <div class="list-row"><input data-list="${name}" value="${esc(v)}">
        <button type="button" class="link-btn" data-remove="${name}">remove</button></div>`).join("")}</div>
      <button type="button" class="btn btn-ghost btn-sm" data-add="${name}">+ Add</button>
    </div>`;
}

(async function () {
  const view = document.getElementById("view");
  try {
    const [p, catalog] = await Promise.all([api("/profile"), api("/skills")]);
    let skills = p.skills.map(s => s.toLowerCase());
    view.innerHTML = `
      <div class="view-header"><div><h1>Profile</h1><p>Your details drive your matches, CV, and roadmap.</p></div></div>
      <form id="profile-form" class="grid grid-2">
        <div class="card">
          <div class="field"><label>Full name</label><input name="full_name" value="${esc(p.full_name)}" required></div>
          <div class="field"><label>Email</label><input name="email" type="email" value="${esc(p.email)}" required></div>
          <div class="field"><label>Phone</label><input name="phone" value="${esc(p.phone)}"></div>
          <div class="field"><label>City</label><input name="city" value="${esc(p.city)}"></div>
          <div class="field"><label>Target role</label><input name="target" value="${esc(p.target)}" placeholder="e.g. python backend"></div>
          <div class="field"><label>Degree</label><input name="degree" value="${esc(p.degree)}"></div>
          <div class="field"><label>Institute</label><input name="institute" value="${esc(p.institute)}"></div>
          <div class="field"><label>Graduation year</label><input name="grad_year" value="${esc(p.grad_year)}"></div>
        </div>
        <div class="card">
          <div class="field"><label>Skills</label>
            <p class="field-hint" style="margin-bottom:10px">Type a skill and press Enter, or click a suggestion below. Skills found in your projects and experience are added automatically.</p>
            <div id="skill-chips" style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px"></div>
            <input id="skill-input" placeholder="e.g. python" autocomplete="off">
            <div id="found-skills" style="margin-top:10px"></div>
            <div id="skill-suggestions" style="margin-top:14px;max-height:220px;overflow-y:auto"></div>
          </div>
          ${listField("projects", "Projects (one per line: Name: what it does)", p.projects)}
          ${listField("experience", "Experience", p.experience)}
          ${listField("certifications", "Certifications", p.certifications)}
        </div>
        <button class="btn btn-primary" style="grid-column:1/-1;justify-self:start" type="submit">Save profile</button>
      </form>`;

    function drawSkills() {
      document.getElementById("skill-chips").innerHTML = skills.map(s => `
        <span class="skill-chip have">${esc(s)} <button type="button" data-rm-skill="${esc(s)}" style="background:none;border:none;color:inherit;cursor:pointer;font-weight:700;margin-left:4px">&times;</button></span>`).join("");
      document.getElementById("skill-suggestions").innerHTML = Object.entries(catalog).map(([cat, list]) => `
        <div style="margin-bottom:10px"><div class="field-hint" style="margin-bottom:6px;text-transform:uppercase;letter-spacing:.04em">${esc(cat)}</div>
        <div style="display:flex;flex-wrap:wrap;gap:6px">${list.map(s => `
          <button type="button" class="skill-chip ${skills.includes(s) ? "have" : ""}" data-add-skill="${esc(s)}" style="cursor:pointer;border:none">${skills.includes(s) ? "✓ " : "+ "}${esc(s)}</button>`).join("")}</div></div>`).join("");
      view.querySelectorAll("[data-rm-skill]").forEach(b => b.addEventListener("click", () => {
        skills = skills.filter(s => s !== b.dataset.rmSkill); drawSkills();
      }));
      view.querySelectorAll("[data-add-skill]").forEach(b => b.addEventListener("click", () => addSkill(b.dataset.addSkill)));
    }
    function addSkill(v) {
      v = v.trim().toLowerCase().replace(/,$/, "");
      if (v && !skills.includes(v)) skills.push(v);
      drawSkills();
    }
    drawSkills();
    const skillInput = document.getElementById("skill-input");
    skillInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addSkill(e.target.value); e.target.value = ""; }
    });
    skillInput.addEventListener("blur", (e) => { if (e.target.value.trim()) { addSkill(e.target.value); e.target.value = ""; } });

    const form = document.getElementById("profile-form");
    form.addEventListener("click", (e) => {
      if (e.target.dataset.add) {
        const wrap = document.getElementById(e.target.dataset.add + "-list");
        const row = document.createElement("div"); row.className = "list-row";
        row.innerHTML = `<input data-list="${e.target.dataset.add}"><button type="button" class="link-btn" data-remove="${e.target.dataset.add}">remove</button>`;
        wrap.appendChild(row);
      }
      if (e.target.dataset.remove) e.target.closest(".list-row").remove();
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = new FormData(form);
      const listVals = (name) => Array.from(form.querySelectorAll(`[data-list="${name}"]`)).map(i => i.value).filter(v => v.trim());
      const body = {
        full_name: f.get("full_name"), email: f.get("email"), phone: f.get("phone"), city: f.get("city"),
        target: f.get("target"), degree: f.get("degree"), institute: f.get("institute"), grad_year: f.get("grad_year"),
        skills: [...skills],
        projects: listVals("projects"), experience: listVals("experience"), certifications: listVals("certifications"),
      };
      try {
        const d = await api("/profile", { method: "PUT", body: JSON.stringify(body) });
        const extra = d.skills.filter(s => !skills.includes(s));
        document.getElementById("found-skills").innerHTML = extra.length
          ? `<span class="field-hint">Also found in your projects/experience:</span> ` + extra.map(s => `<span class="skill-chip have">${esc(s)}</span>`).join(" ")
          : "";
        toast(`Profile saved — ${d.skills.length} skills on file`);
      } catch (err) { toast(err.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load your profile. ${esc(e.message)}</div>`;
  }
})();
