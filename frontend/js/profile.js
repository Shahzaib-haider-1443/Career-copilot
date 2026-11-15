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
    const p = await api("/profile");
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
          <div class="field"><label>Skills (comma separated)</label>
            <input name="skills" value="${esc(p.skills.join(', '))}" placeholder="python, react, sql">
          </div>
          ${listField("projects", "Projects (one per line: Name: what it does)", p.projects)}
          ${listField("experience", "Experience", p.experience)}
          ${listField("certifications", "Certifications", p.certifications)}
        </div>
        <button class="btn btn-primary" style="grid-column:1/-1;justify-self:start" type="submit">Save profile</button>
      </form>`;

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
        skills: f.get("skills").split(",").map(s => s.trim()).filter(Boolean),
        projects: listVals("projects"), experience: listVals("experience"), certifications: listVals("certifications"),
      };
      try {
        await api("/profile", { method: "PUT", body: JSON.stringify(body) });
        toast("Profile saved");
      } catch (err) { toast(err.message, true); }
    });
  } catch (e) {
    view.innerHTML = `<div class="empty-state">Could not load your profile. ${esc(e.message)}</div>`;
  }
})();
