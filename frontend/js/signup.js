// Sign-up page logic.
if (getToken()) location.href = "/dashboard";

document.getElementById("auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    const d = await api("/register", {
      method: "POST",
      body: JSON.stringify({ name: f.get("name"), email: f.get("email"), password: f.get("password") }),
    });
    saveSession(d);
    location.href = "/dashboard";
  } catch (err) {
    document.getElementById("auth-err").innerHTML = `<div class="auth-error">${esc(err.message)}</div>`;
  }
});
