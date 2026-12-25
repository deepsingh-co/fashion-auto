/* RePlace — sign-in, session bootstrap, sign-out and the 2-Tap Gemini Key Helper. */
(function () {
  "use strict";
  window.RP = window.RP || {};

  const api = window.RP.api;
  const ui = window.RP.ui;

  const authState = {
    me: null,
    config: null,
    modalOpen: false,
    modalForced: false,
    connected: false,
    clipboardBusy: false,
    clipboardWarned: false,
    verifying: false
  };

  /* ── Landing ──────────────────────────────────────────────────────────── */

  function showAuthError(message) {
    const box = document.getElementById("auth-error");
    if (!box) { return; }
    if (!message) {
      box.classList.add("hidden");
      box.textContent = "";
      return;
    }
    box.textContent = message;
    box.classList.remove("hidden");
  }

  function renderLanding(config) {
    const configured = !!(config && config.google_login_configured);
    const authBox = document.getElementById("landing-auth");
    authBox.innerHTML =
      '<div class="landing-cta-row">' +
      '<a class="google-btn' + (configured ? "" : " is-locked") + '" id="google-signin" href="/api/auth/google/start" rel="nofollow" aria-describedby="google-hint"' +
      (configured ? "" : ' title="Google OAuth is not configured yet — click for setup steps"') + ">" +
      '<span class="google-g" aria-hidden="true">G</span><span>Continue with Google</span>' +
      '<svg class="ico ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>' +
      "</a>" +
      '<button type="button" class="btn btn-ghost btn-lg" id="landing-create-free">' + ui.icon("sparkles") + '<span class="btn-label">Start Online Clip (Free)</span></button>' +
      "</div>" +
      '<span class="hint" id="google-hint">' + (configured ? "Secure OAuth 2.0 with PKCE. No passwords, no demo bypass." : "Google OAuth is not configured yet — click the button or follow the setup steps below.") + "</span>";

    const setupBox = document.getElementById("landing-setup");
    const freeBtn = document.getElementById("landing-create-free");
    if (freeBtn) {
      freeBtn.addEventListener("click", function () {
        if (configured) {
          ui.toast("Sign in with Google to generate your script, voiceover, and free Gemini video prompt.", "info", 4500);
          const signEl = document.getElementById("google-signin");
          if (signEl) { signEl.focus(); }
        } else {
          showAuthError("Sign in first to use Create a Video (Free). Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env, then restart RePlace.");
          if (setupBox) {
            setupBox.classList.remove("hidden");
            setupBox.classList.add("is-highlight");
            window.setTimeout(function () { setupBox.classList.remove("is-highlight"); }, 3600);
          }
        }
      });
    }
    const signin = document.getElementById("google-signin");
    if (signin) {
      signin.addEventListener("click", function (event) {
        if (configured) { return; }
        event.preventDefault();
        showAuthError("Google sign-in isn't configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env, then restart RePlace — the four setup steps are below.");
        const errBox = document.getElementById("auth-error");
        if (errBox && errBox.scrollIntoView) {
          errBox.scrollIntoView({ behavior: "smooth", block: "center" });
        }
        if (setupBox) {
          setupBox.classList.remove("hidden");
          setupBox.classList.add("is-highlight");
          window.setTimeout(function () { setupBox.classList.remove("is-highlight"); }, 3600);
        }
      });
    }

    if (configured) {
      setupBox.classList.add("hidden");
      setupBox.innerHTML = "";
      return;
    }

    const uris = (config && config.redirect_uris) || {};
    const loginUri = uris.google_login || (config.app_base_url || "http://127.0.0.1:8000") + "/api/auth/google/callback";
    const ytUri = uris.youtube || (config.app_base_url || "http://127.0.0.1:8000") + "/api/connect/youtube/callback";

    setupBox.innerHTML =
      '<p class="eyebrow gold">One-time setup · about 3 minutes</p>' +
      '<h3>Connect Google sign-in to unlock the studio</h3>' +
      '<p>RePlace is local-first and never ships shared credentials. Sign-in uses your own Google OAuth client, kept in <code>.env</code> on this PC.</p>' +
      "<ol class=\"setup-list\">" +
      "<li>In <a href=\"https://console.cloud.google.com/apis/credentials\" target=\"_blank\" rel=\"noopener noreferrer\">Google Cloud Console</a> → <strong>APIs &amp; Services → OAuth consent screen</strong>, configure the consent screen (User type: External, publishing status: Testing) and add your own Google account as a test user. Scopes: <code>openid</code>, <code>email</code>, <code>profile</code>, plus YouTube upload/read-only if you want to publish.</li>" +
      "<li>Under <strong>Credentials → Create credentials → OAuth client ID</strong>, choose <strong>Web application</strong> and add these Authorised redirect URIs:" +
      '<div class="copy-row"><code>' + ui.esc(loginUri) + "</code>" + copyButtonHtml(loginUri) + "</div>" +
      '<div class="copy-row"><code>' + ui.esc(ytUri) + "</code>" + copyButtonHtml(ytUri) + "</div>" +
      "</li>" +
      "<li>Open the <code>.env</code> file in the project folder (created on first run from <code>.env.example</code>) and fill in <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> from the OAuth client. (Meta / Instagram values are optional.)</li>" +
      "<li>Save <code>.env</code>, restart <code>scripts/start.bat</code> (or <code>start.sh</code>) and reload this page — the button unlocks and signs you in with Google.</li>" +
      "</ol>";
    const handlers = ui.qsa("[data-copy-inline]", setupBox);
    handlers.forEach(function (btn) {
      btn.addEventListener("click", async function () {
        const ok = await ui.copyText(btn.getAttribute("data-copy-inline"));
        ui.toast(ok ? "Copied redirect URI." : "Could not copy — select the text manually.", ok ? "success" : "error");
      });
    });
  }

  function copyButtonHtml(value) {
    return '<button type="button" class="mini-copy" data-copy-inline="' + ui.esc(value) + '">Copy</button>';
  }

  function showLanding() {
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("view-landing").classList.remove("hidden");
    document.title = "RePlace — Editorial AI Video Studio";
  }

  function hideLanding() {
    document.getElementById("view-landing").classList.add("hidden");
    document.getElementById("app-shell").classList.remove("hidden");
  }

  /* ── Session bootstrap ────────────────────────────────────────────────── */

  async function init() {
    bindStaticEvents();
    let config = null;
    try {
      config = await api.configStatus();
    } catch (err) {
      config = { google_login_configured: true, redirect_uris: {} };
    }
    authState.config = config;
    renderLanding(config);

    const params = new URLSearchParams(window.location.search);
    const landingError = params.get("auth_error");
    if (landingError) { showAuthError(landingError); }

    try {
      const me = await api.me();
      api.setCsrf(me.csrf_token);
      authState.me = me;
      authState.connected = !!me.gemini.configured;
      await enterApp(me, params);
    } catch (err) {
      showLanding();
      if (landingError) {
        showAuthError(landingError);
        history.replaceState(null, "", window.location.pathname + window.location.hash);
      }
    }
  }

  async function enterApp(me, params) {
    const onboarding = {};
    if (params) {
      if (params.get("view")) { onboarding.view = params.get("view"); }
      if (params.get("connected")) { onboarding.connected = params.get("connected"); }
      if (params.get("needs_business")) { onboarding.needsBusiness = params.get("needs_business"); }
      if (params.get("connect_error")) { onboarding.connectError = params.get("connect_error"); }
      if (window.location.search) {
        history.replaceState(null, "", window.location.pathname + window.location.hash);
      }
    }
    hideLanding();
    showAuthError("");
    await window.RP.app.start(me, onboarding);
    if (!me.gemini.configured) {
      openGeminiModal(true);
    }
  }

  async function logout() {
    try {
      await api.logout();
    } catch (err) {
      /* session may already be gone */
    }
    closeGeminiModal();
    authState.me = null;
    authState.connected = false;
    api.setCsrf("");
    if (window.RP.app && window.RP.app.reset) { window.RP.app.reset(); }
    history.replaceState(null, "", window.location.pathname);
    showLanding();
    showAuthError("");
    renderLanding(authState.config);
    ui.toast("Signed out.", "info", 2600);
  }

  /* ── 2-Tap Gemini Key Helper ──────────────────────────────────────────── */

  function setDetect(kind, text) {
    const box = document.getElementById("gk-detect");
    const label = document.getElementById("gk-detect-text");
    box.classList.remove("found", "manual");
    if (kind === "found") { box.classList.add("found"); }
    if (kind === "manual") { box.classList.add("manual"); }
    label.textContent = text;
  }

  function setStep(step, mode) {
    const el = document.getElementById("gk-step-" + step);
    const num = document.getElementById("gk-num-" + step);
    el.classList.remove("is-active", "is-done");
    if (mode === "active") { el.classList.add("is-active"); }
    if (mode === "done") {
      el.classList.add("is-done");
      num.innerHTML = ui.icon("check");
    } else {
      num.textContent = String(step);
    }
  }

  function gkError(message) {
    const box = document.getElementById("gk-error");
    const ok = document.getElementById("gk-success");
    ok.classList.add("hidden");
    ok.textContent = "";
    if (!message) {
      box.classList.add("hidden");
      box.textContent = "";
      return;
    }
    box.textContent = message;
    box.classList.remove("hidden");
  }

  function extractKey(text) {
    if (!text) { return ""; }
    const trimmed = String(text).trim().replace(/^["']+|["']+$/g, "").trim();
    // Standard keys start with AIza…; newer AI Studio authorization keys start with AQ.
    if (/^(?:AIza[0-9A-Za-z_\-]{15,120}|AQ\.[0-9A-Za-z_\-]{16,200})$/.test(trimmed)) { return trimmed; }
    const match = trimmed.match(/(?:AIza[0-9A-Za-z_\-]{15,120}|AQ\.[0-9A-Za-z_\-]{16,200})/);
    return match ? match[0] : "";
  }

  function keyTail(key) {
    return "…" + String(key).slice(-4);
  }

  function resetModal() {
    const input = document.getElementById("gk-key");
    input.value = "";
    input.type = "password";
    gkError("");
    const ok = document.getElementById("gk-success");
    ok.classList.add("hidden");
    ok.textContent = "";
    setStep(1, "active");
    setStep(2, "");
    setDetect("", "Waiting for you to copy a key from Google AI Studio…");
    const verify = document.getElementById("gk-verify");
    verify.classList.remove("hidden");
    ui.setBusy(verify, false);
    document.getElementById("gk-done").classList.add("hidden");
    const done = document.getElementById("gk-done");
    done.textContent = authState.modalForced ? "Enter the studio" : "Done";
    authState.verifying = false;
    authState.clipboardWarned = false;
  }

  function openGeminiModal(forced) {
    const modal = document.getElementById("modal-gemini");
    authState.modalOpen = true;
    authState.modalForced = !!forced;
    resetModal();
    document.getElementById("gk-close").classList.toggle("hidden", !!forced);
    modal.classList.remove("hidden");
    document.body.classList.add("modal-open");
    const open = document.getElementById("gk-open");
    if (open) { open.focus({ preventScroll: true }); }
  }

  function closeGeminiModal() {
    const modal = document.getElementById("modal-gemini");
    authState.modalOpen = false;
    authState.modalForced = false;
    modal.classList.add("hidden");
    document.body.classList.remove("modal-open");
  }

  async function readClipboard(reason) {
    if (!authState.modalOpen || authState.verifying) { return; }
    if (authState.connected && authState.modalForced) { return; }
    const input = document.getElementById("gk-key");
    const done = document.getElementById("gk-done");
    if (!done.classList.contains("hidden")) { return; }
    if (input.value.trim()) { return; }
    if (!navigator.clipboard || !navigator.clipboard.readText) {
      setDetect("manual", "This browser can't read the clipboard automatically — paste the key below.");
      return;
    }
    if (authState.clipboardBusy) { return; }
    authState.clipboardBusy = true;
    try {
      const text = await navigator.clipboard.readText();
      const key = extractKey(text);
      if (key) {
        input.value = key;
        setStep(1, "done");
        setStep(2, "active");
        setDetect("found", "Key detected from clipboard (" + keyTail(key) + ") — press Verify & connect.");
        gkError("");
      } else if (reason === "button" || reason === "focus-manual") {
        setDetect("manual", "No Gemini key found in the clipboard — copy it again from AI Studio, or paste it below.");
      }
    } catch (err) {
      if (reason === "button") {
        setDetect("manual", "Clipboard access was blocked — click the field and paste with Ctrl/⌘ + V.");
      } else if (!authState.clipboardWarned) {
        authState.clipboardWarned = true;
        setDetect("manual", "Couldn't read the clipboard automatically — click the field and paste with Ctrl/⌘ + V.");
      }
    } finally {
      authState.clipboardBusy = false;
    }
  }

  function markModalSuccess() {
    authState.connected = true;
    setStep(1, "done");
    setStep(2, "done");
    setDetect("found", "Key verified and encrypted on this PC. Gemini is ready.");
    gkError("");
    const ok = document.getElementById("gk-success");
    ok.textContent = "Success — your key was verified live against Gemini and stored with AES-256-GCM. It will never be sent to the browser again.";
    ok.classList.remove("hidden");
    document.getElementById("gk-verify").classList.add("hidden");
    const done = document.getElementById("gk-done");
    done.textContent = authState.modalForced ? "Enter the studio" : "Done";
    done.classList.remove("hidden");
    document.getElementById("gk-key").value = "";
    done.focus({ preventScroll: true });
  }

  async function verifyKey() {
    if (authState.verifying) { return; }
    const input = document.getElementById("gk-key");
    const verify = document.getElementById("gk-verify");
    const key = input.value.trim();
    if (!key) {
      gkError("Paste your Gemini API key first — it starts with AIza… or AQ…");
      input.focus();
      return;
    }
    if (key.length < 20 || /\s/.test(key)) {
      gkError("That doesn't look like a Gemini API key. Copy it again from Google AI Studio.");
      input.focus();
      return;
    }
    gkError("");
    authState.verifying = true;
    ui.setBusy(verify, true, "Verifying with Gemini…");
    setDetect("", "Checking the key live with the Gemini API…");
    try {
      await api.saveGeminiKey(key);
      authState.verifying = false;
      ui.setBusy(verify, false);
      markModalSuccess();
      try {
        await window.RP.app.refreshMe();
      } catch (err) { /* the key is saved either way */ }
    } catch (err) {
      authState.verifying = false;
      ui.setBusy(verify, false);
      if (err.status === 401) {
        closeGeminiModal();
        ui.toast("Session expired — sign in again.", "error");
        showLanding();
        return;
      }
      gkError(err.message || "Could not verify that key. Please try again.");
      setDetect("manual", "Could not connect that key — read the message above, fix it, and try again.");
      input.focus();
    }
  }

  function modalIsBlocking() {
    return authState.modalOpen && authState.modalForced;
  }

  function bindStaticEvents() {
    const modal = document.getElementById("modal-gemini");
    document.getElementById("gk-close").addEventListener("click", function () {
      if (!authState.modalForced) { closeGeminiModal(); }
    });
    document.getElementById("gk-form").addEventListener("submit", function (event) {
      event.preventDefault();
      verifyKey();
    });
    document.getElementById("gk-paste").addEventListener("click", async function () {
      let text = "";
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          text = await navigator.clipboard.readText();
        }
      } catch (err) {
        text = "";
      }
      const key = extractKey(text);
      const input = document.getElementById("gk-key");
      if (key) {
        input.value = key;
        setStep(1, "done");
        setStep(2, "active");
        setDetect("found", "Key detected from clipboard (" + keyTail(key) + ") — press Verify & connect.");
        gkError("");
      } else {
        setDetect("manual", "Clipboard was empty or blocked — click the field and paste with Ctrl/⌘ + V.");
        input.focus();
      }
    });
    document.getElementById("gk-key").addEventListener("input", function () {
      gkError("");
      if (this.value.trim()) {
        setDetect("found", "Key entered — press Verify & connect when ready.");
      } else {
        setDetect("", "Waiting for you to copy a key from Google AI Studio…");
      }
    });
    document.getElementById("gk-done").addEventListener("click", function () {
      closeGeminiModal();
      ui.toast("Gemini key connected. You're ready to create.", "success", 3200);
    });
    document.getElementById("gk-signout").addEventListener("click", function () {
      logout();
    });
    modal.addEventListener("mousedown", function (event) {
      if (event.target === modal && !authState.modalForced) { closeGeminiModal(); }
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && authState.modalOpen && !authState.modalForced) {
        closeGeminiModal();
      }
    });
    window.addEventListener("focus", function () {
      if (authState.modalOpen) {
        window.setTimeout(function () { readClipboard("silent"); }, 260);
      }
    });
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && authState.modalOpen) {
        window.setTimeout(function () { readClipboard("silent"); }, 300);
      }
    });
  }

  /* ── Topbar chrome that depends on session ────────────────────────────── */

  function updateChrome(me) {
    if (!me) { return; }
    authState.me = me;
    const chip = document.getElementById("gemini-chip");
    const connected = !!(me.gemini && me.gemini.configured);
    authState.connected = connected;
    chip.classList.toggle("ok", connected);
    chip.classList.toggle("warn", !connected);
    chip.innerHTML = connected
      ? ui.icon("key") + '<span class="gemini-chip-text">Gemini connected</span>'
      : ui.icon("key") + '<span class="gemini-chip-text">Connect Gemini key</span>';
    chip.setAttribute("aria-label", connected ? "Gemini key connected — manage" : "Connect your Gemini API key");
    chip.onclick = function () {
      if (connected) {
        openGeminiModal(false);
      } else {
        openGeminiModal(true);
      }
    };
    const avatar = document.getElementById("topbar-avatar");
    avatar.textContent = ui.initials(me.user.name, me.user.email);
    const userChip = document.getElementById("user-chip");
    userChip.innerHTML =
      '<span class="avatar crimson" aria-hidden="true">' + ui.esc(ui.initials(me.user.name, me.user.email)) + "</span>" +
      '<span class="user-chip-text"><span class="user-chip-name">' + ui.esc(me.user.name || "Signed in") + '</span><span class="user-chip-mail">' + ui.esc(me.user.email) + "</span></span>";
  }

  window.RP.auth = {
    init: init,
    logout: logout,
    openGeminiModal: openGeminiModal,
    closeGeminiModal: closeGeminiModal,
    updateChrome: updateChrome,
    modalIsBlocking: modalIsBlocking,
    showLanding: showLanding,
    landingState: function () { return authState; }
  };
})();
