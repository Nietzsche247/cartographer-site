/* Cartographer public site.
   Progressive enhancement only: the static page is the mailto fallback;
   Supabase mode switches on solely when both config values are present.
   No tracking, no storage, no third-party calls beyond the configured
   waitlist endpoint — and that only on an explicit submit. */
(function () {
  "use strict";

  var cfg = window.SITE_CONFIG || {};
  var hasSupabase = Boolean(cfg.supabaseUrl && cfg.supabaseAnonKey);

  /* ----- open-source page: repository slot ----- */
  var repoSlot = document.getElementById("repo-slot");
  if (repoSlot && cfg.repoUrl) {
    repoSlot.textContent = "The code lives at ";
    var repoLink = document.createElement("a");
    repoLink.href = cfg.repoUrl;
    repoLink.textContent = cfg.repoUrl.replace(/^https?:\/\//, "");
    repoSlot.appendChild(repoLink);
    repoSlot.appendChild(document.createTextNode("."));
  }

  /* ----- waitlist form ----- */
  var form = document.getElementById("waitlist-form");
  if (!form) return;

  var modeNote = document.getElementById("form-mode");
  if (modeNote && hasSupabase) {
    modeNote.textContent = modeNote.getAttribute("data-supabase-text");
  }

  var emailInput = document.getElementById("wl-email");
  var emailError = document.getElementById("wl-email-error");
  var done = document.getElementById("waitlist-done");
  var doneText = document.getElementById("waitlist-done-text");
  var submitting = false;

  function showDone(message) {
    if (message && doneText) doneText.textContent = message;
    form.hidden = true;
    done.hidden = false;
    done.setAttribute("tabindex", "-1");
    done.focus();
  }

  function showSubmitError(message) {
    var existing = form.querySelector(".form-submit-error");
    if (existing) existing.remove();
    var p = document.createElement("p");
    p.className = "form-submit-error";
    p.setAttribute("role", "alert");
    p.textContent = message;
    form.appendChild(p);
  }

  function mailtoFallback(name, email, useCase) {
    var to = cfg.waitlistEmail || "";
    var subject = "Waitlist: " + (cfg.productName || "the product");
    var body =
      "Please add me to the waitlist.\n\n" +
      "Email: " + email + "\n" +
      (name ? "Name: " + name + "\n" : "") +
      (useCase ? "I'd use it for: " + useCase + "\n" : "");
    var href =
      "mailto:" + encodeURIComponent(to) +
      "?subject=" + encodeURIComponent(subject) +
      "&body=" + encodeURIComponent(body);
    window.location.href = href;
    showDone(
      to
        ? "Your mail app should have opened with the details filled in — press send there and you're on the list."
        : "Your mail app should have opened with the details filled in. The waitlist address hasn't been published yet, so hold that draft — or check back shortly."
    );
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (submitting) return;

    var honeypot = document.getElementById("wl-website");
    var name = (document.getElementById("wl-name").value || "").trim();
    var email = (emailInput.value || "").trim();
    var useCase = (document.getElementById("wl-use").value || "").trim();

    /* Bots that fill every field get a quiet success and no request. */
    if (honeypot && honeypot.value) {
      showDone();
      return;
    }

    var emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    emailError.hidden = emailOk;
    if (!emailOk) {
      emailInput.focus();
      return;
    }

    if (!hasSupabase) {
      mailtoFallback(name, email, useCase);
      return;
    }

    submitting = true;
    fetch(cfg.supabaseUrl.replace(/\/+$/, "") + "/rest/v1/waitlist", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        apikey: cfg.supabaseAnonKey,
        Authorization: "Bearer " + cfg.supabaseAnonKey,
        Prefer: "return=minimal"
      },
      body: JSON.stringify({
        name: name || null,
        email: email,
        use_case: useCase || null
      })
    })
      .then(function (response) {
        if (!response.ok) throw new Error("waitlist insert failed: " + response.status);
        showDone();
      })
      .catch(function () {
        submitting = false;
        showSubmitError(
          "That didn't go through — the waitlist service may be unreachable. Nothing was stored; please try again in a moment."
        );
      });
  });
})();
