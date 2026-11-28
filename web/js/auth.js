// chouflyAd · log in / sign up page. One page, two modes picked by the URL (/login or /signup).
(() => {
  const mode = location.pathname.startsWith("/signup") ? "signup" : "login";
  const $ = (s) => document.querySelector(s);
  const form = $("#authForm");
  document.querySelector(".auth").dataset.mode = mode;

  function render() {
    $("#tabLogin").classList.toggle("on", mode === "login");
    $("#tabSignup").classList.toggle("on", mode === "signup");
    $("#tabLogin").setAttribute("aria-selected", mode === "login");
    $("#tabSignup").setAttribute("aria-selected", mode === "signup");
    $("#title").textContent = t(mode === "login" ? "auth_login_title" : "auth_signup_title");
    $("#sub").textContent = t(mode === "login" ? "auth_login_sub" : "auth_signup_sub");
    $("#submit").textContent = t(mode === "login" ? "login" : "signup");
    $("#switchText").textContent = t(mode === "login" ? "no_account" : "have_account");
    $("#switchLink").textContent = t(mode === "login" ? "signup" : "login");
    $("#switchLink").href = mode === "login" ? "/signup" : "/login";
    form.password.autocomplete = mode === "login" ? "current-password" : "new-password";
    document.title = `${t(mode)} · chouflyAd`;
    if (!$("#err").hidden && $("#err").dataset.code) showError($("#err").dataset.code);
  }

  function showError(code) {
    const el = $("#err");
    const key = "err_" + code;
    el.dataset.code = code;
    el.textContent = t(key) === key ? t("err_generic") : t(key);
    el.hidden = false;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    $("#err").hidden = true;
    const body = { email: form.email.value, password: form.password.value };
    if (mode === "signup") { body.name = form.name.value; body.accept_terms = form.accept_terms.checked; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(body.email.trim())) return showError("bad_email");
    if (mode === "signup" && body.password.length < 8) return showError("weak_password");
    if (mode === "signup" && !body.accept_terms) return showError("terms_required");
    const btn = $("#submit");
    btn.disabled = true;
    try {
      const r = await fetch(`/api/auth/${mode}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      if (r.ok) { location.href = "/app"; return; }
      let code = "generic";
      try { code = (await r.json()).detail || code; } catch (_) {}
      showError(code);
    } catch (_) {
      showError("generic");
    } finally {
      btn.disabled = false;
    }
  });

  initLang(render);
  render();
  (mode === "signup" ? form.name : form.email).focus();
})();
