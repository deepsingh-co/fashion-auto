/* RePlace — studio application: routing, views, forms and polling. */
(function () {
  "use strict";
  window.RP = window.RP || {};

  const api = window.RP.api;
  const ui = window.RP.ui;
  const esc = ui.esc;
  const icon = ui.icon;

  const NAV_ITEMS = [
    { id: "studio", label: "Studio", icon: "sparkles", hash: "#/studio", top: "Create a video" },
    { id: "skills", label: "Skills", icon: "layers", hash: "#/skills", top: "Skills Manager" },
    { id: "projects", label: "Projects", icon: "folder", hash: "#/projects", top: "Your projects" },
    { id: "connections", label: "Connections", icon: "plug", hash: "#/connections", top: "Accounts & alerts" },
    { id: "schedule", label: "Schedule", icon: "calendar", hash: "#/schedule", top: "Smart mapping & queue" },
    { id: "tracker", label: "Tracker", icon: "table", hash: "#/tracker", top: "Content tracker" }
  ];

  const DEFAULT_SKILL_EDITOR = {
    editingId: null,
    name: "",
    id: "",
    tagline: "",
    description: "",
    aspect_ratio: "9:16",
    duration_min: 20,
    duration_max: 60,
    scenes_min: 4,
    scenes_max: 8,
    accent_color: "#DC2626",
    pacing_rules: "",
    preview_headline: "",
    sample_cues: "",
    prompt_template: "",
    save_format: "folder"
  };

  const state = {
    me: null,
    skills: [],
    selectedSkillId: null,
    studioOptions: {
      voices: [
        { id: "Kore", label: "Kore — Warm Narrator" },
        { id: "Puck", label: "Puck — Energetic Creator" },
        { id: "Charon", label: "Charon — Deep Documentary" },
        { id: "Leda", label: "Leda — Soft Storyteller" },
        { id: "Orus", label: "Orus — Crisp Explainer" },
        { id: "Aoede", label: "Aoede — Bright Host" }
      ],
      accents: [
        { id: "en-US", label: "English (US)", language: "English" },
        { id: "en-GB", label: "English (UK)", language: "English" },
        { id: "en-IN", label: "English (India)", language: "English" },
        { id: "hinglish", label: "Hinglish (India)", language: "Hinglish" }
      ],
      tones: ["Conversational", "Dramatic", "Energetic", "Calm", "Witty"],
      lengths: [
        { seconds: 30, label: "30s" },
        { seconds: 60, label: "60s" },
        { seconds: 90, label: "90s" },
        { seconds: 180, label: "3 min" }
      ],
      gemini_configured: false,
      groq_configured: false,
      output_watch_dir: "",
      engines: [
        { id: "auto", label: "Auto (Gemini TTS → Local OS Voice)" },
        { id: "gemini", label: "Gemini TTS (Free Tier)" },
        { id: "local", label: "Offline OS Voice" }
      ],
      speed: { min: 0.75, max: 1.5, default: 1.0, step: 0.05 }
    },
    generation: null,
    recentGenerations: [],
    outputFolder: {
      mode: "none",
      dirHandle: null,
      folderName: "",
      folderPath: "",
      baseline: {},
      pending: {},
      detected: null,
      statusText: "",
      importing: false,
      merging: false,
      replaceAudio: true
    },
    respeedValue: 1.0,
    githubImportUrl: "",
    githubImportSlug: "",
    skillEditor: Object.assign({}, DEFAULT_SKILL_EDITOR),
    projects: [],
    project: null,
    projectVersion: null,
    connections: [],
    connectionsMeta: null,
    alerts: null,
    schedules: [],
    queue: [],
    tracker: null,
    notif: { items: [], unread: 0, open: false },
    draft: {
      title: "",
      copy_name: "",
      reference_url: "",
      language: "English",
      alert_method: "in_app",
      voice_name: "Kore",
      voice_accent: "en-US",
      voice_tone: "Conversational",
      voice_engine: "auto",
      speed_shift: 1.0,
      target_duration: 30,
      include_music: true
    },
    scheduleDraft: { skill_id: "", platform: "youtube", connection_id: "", times: "" },
    feedbackDraft: "",
    copyRegistry: {},
    lastProjectKey: "",
    route: { name: "studio", id: null },
    timers: { project: null, projects: null, queue: null, notif: null, folder: null },
    bound: false,
    submitting: {}
  };

  /* ── Small helpers ────────────────────────────────────────────────────── */

  function setTopbar(eyebrow, title) {
    document.getElementById("topbar-eyebrow").textContent = eyebrow.toUpperCase();
    document.getElementById("topbar-title").textContent = title;
    document.title = title + " — RePlace";
  }

  function scrollTop() {
    try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch (err) { window.scrollTo(0, 0); }
  }

  function navigate(path) {
    const hash = "#/" + String(path).replace(/^#?\/?/, "");
    if (window.location.hash === hash) {
      route();
    } else {
      window.location.hash = hash;
    }
  }

  function parseRoute() {
    const raw = window.location.hash.replace(/^#\/?/, "");
    const parts = raw.split("/").filter(Boolean);
    const name = parts[0] || "studio";
    if (name === "projects" && parts[1]) {
      const id = parseInt(parts[1], 10);
      if (id > 0) { return { name: "project", id: id }; }
    }
    if (["studio", "skills", "projects", "connections", "schedule", "tracker"].indexOf(name) !== -1) {
      return { name: name, id: null };
    }
    return { name: "studio", id: null };
  }

  function expireSession() {
    clearAllTimers();
    state.me = null;
    if (window.RP.auth && window.RP.auth.showLanding) { window.RP.auth.showLanding(); }
    ui.toast("Your session expired. Sign in with Google to continue.", "error", 6000);
  }

  function handleError(err, fallback) {
    if (err && err.status === 401) { expireSession(); return; }
    ui.toast((err && err.message) || fallback || "Something went wrong. Please try again.", "error", 5500);
  }

  function clearAllTimers() {
    clearTimeout(state.timers.project);
    clearTimeout(state.timers.projects);
    clearInterval(state.timers.queue);
    clearInterval(state.timers.notif);
    clearInterval(state.timers.folder);
    state.timers.project = null;
    state.timers.projects = null;
    state.timers.queue = null;
    state.timers.notif = null;
    state.timers.folder = null;
  }

  function clearViewTimers() {
    clearTimeout(state.timers.project);
    clearTimeout(state.timers.projects);
    clearInterval(state.timers.queue);
    state.timers.project = null;
    state.timers.projects = null;
    state.timers.queue = null;
  }

  function segButton(field, value, label, active, disabled, title) {
    return '<button type="button" class="seg-btn' + (active ? " active" : "") + '" data-action="set-seg" data-field="' + esc(field) + '" data-value="' + esc(value) + '" aria-pressed="' + (active ? "true" : "false") + '"' +
      (disabled ? ' disabled title="' + esc(title || "") + '"' : "") + ">" +
      '<span class="seg-dot" aria-hidden="true"></span>' + esc(label) + "</button>";
  }

  function copyButtonHtml(value) {
    return '<button type="button" class="mini-copy" data-copy-inline="' + esc(value) + '">Copy</button>';
  }

  /* ── Navigation chrome ────────────────────────────────────────────────── */

  function renderNav() {
    const side = document.getElementById("side-nav");
    const bottom = document.getElementById("bottom-nav");
    const projectsCount = state.projects.length > 0
      ? '<span class="nav-count">' + state.projects.length + "</span>"
      : "";
    side.innerHTML =
      '<span class="nav-label">Workspace</span>' +
      NAV_ITEMS.map(function (item) {
        return '<a class="nav-item" href="' + item.hash + '" data-nav="' + item.id + '">' +
          icon(item.icon) + "<span>" + esc(item.label) + "</span>" +
          (item.id === "projects" ? projectsCount : "") + "</a>";
      }).join("");
    bottom.innerHTML = NAV_ITEMS.map(function (item) {
      return '<a class="bottom-item" href="' + item.hash + '" data-nav="' + item.id + '">' + icon(item.icon) + "<span>" + esc(item.label) + "</span></a>";
    }).join("");
    renderNavActive(state.route.name === "project" ? "projects" : state.route.name);
  }

  function renderNavActive(activeId) {
    ui.qsa("[data-nav]").forEach(function (el) {
      el.classList.toggle("active", el.getAttribute("data-nav") === activeId);
      if (el.classList.contains("nav-item")) {
        if (el.getAttribute("data-nav") === activeId) { el.setAttribute("aria-current", "page"); }
        else { el.removeAttribute("aria-current"); }
      }
    });
  }

  /* ── Notifications ────────────────────────────────────────────────────── */

  function updateBell() {
    const badge = document.getElementById("bell-count");
    const count = state.notif.unread || 0;
    if (count > 0) {
      badge.textContent = count > 9 ? "9+" : String(count);
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
    document.getElementById("bell-btn").setAttribute("aria-label", count > 0 ? "Notifications (" + count + " unread)" : "Notifications");
  }

  function renderNotifList() {
    const list = document.getElementById("notif-list");
    const items = state.notif.items || [];
    if (!items.length) {
      list.innerHTML = '<div class="notif-empty">Nothing yet. Draft-ready and publishing alerts will land here.</div>';
      return;
    }
    list.innerHTML = items.map(function (n) {
      const dotCls = n.kind === "success" ? " success" : n.kind === "warning" ? " warning" : "";
      return '<button type="button" class="notif-item' + (n.read ? "" : " unread") + '" data-notif-id="' + n.id + '" data-project="' + (n.project_id || "") + '">' +
        '<span class="notif-dot' + dotCls + '" aria-hidden="true"></span>' +
        '<span class="notif-body"><span class="notif-msg">' + esc(n.message) + '</span><span class="notif-time">' + esc(ui.timeAgo(n.created_at)) + "</span></span>" +
        "</button>";
    }).join("");
  }

  async function loadNotifications() {
    if (!state.me) { return; }
    try {
      const res = await api.notifications();
      state.notif.items = res.notifications || [];
      state.notif.unread = res.unread || 0;
      updateBell();
      if (state.notif.open) { renderNotifList(); }
    } catch (err) {
      if (err && err.status === 401) { expireSession(); }
    }
  }

  function setNotifPanel(open) {
    state.notif.open = !!open;
    document.getElementById("notif-panel").classList.toggle("hidden", !open);
    document.getElementById("bell-btn").setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      renderNotifList();
      loadNotifications();
    }
  }

  async function markAllRead() {
    try {
      await api.readNotifications();
      state.notif.items.forEach(function (n) { n.read = 1; });
      state.notif.unread = 0;
      updateBell();
      renderNotifList();
    } catch (err) {
      handleError(err, "Could not update notifications.");
    }
  }

  async function openNotification(id, projectId) {
    setNotifPanel(false);
    if (!state.notif.unread) {
      /* already read */
    }
    try {
      await api.readNotifications();
      state.notif.unread = 0;
      state.notif.items.forEach(function (n) { n.read = 1; });
      updateBell();
    } catch (err) { /* non-critical */ }
    if (projectId) {
      navigate("projects/" + projectId);
    } else if (state.route.name === "projects") {
      route();
    }
  }

  /* ── Connections cache ────────────────────────────────────────────────── */

  function applyConnections(res) {
    state.connections = res.connections || [];
    state.connectionsMeta = {
      google_configured: !!res.google_configured,
      meta_configured: !!res.meta_configured,
      public_media_base_url_configured: !!res.public_media_base_url_configured
    };
  }

  async function loadConnectionsCache() {
    const res = await api.connections();
    applyConnections(res);
    return res;
  }

  /* ── Router ───────────────────────────────────────────────────────────── */

  function route() {
    clearViewTimers();
    const r = parseRoute();
    const prev = state.route;
    state.route = r;
    ui.qsa(".view").forEach(function (v) { v.classList.add("hidden"); });
    const targetId = r.name === "project" ? "view-project" : "view-" + r.name;
    const target = document.getElementById(targetId) || document.getElementById("view-studio");
    target.classList.remove("hidden");
    renderNavActive(r.name === "project" ? "projects" : r.name);
    if (r.name !== "project") {
      state.project = null;
      state.projectVersion = null;
      state.feedbackDraft = "";
    }
    if (prev.name !== r.name || prev.id !== r.id) { scrollTop(); }

    if (r.name === "studio") {
      setTopbar("Studio", "Create a video");
      renderStudio();
    } else if (r.name === "skills") {
      setTopbar("Skills Manager", "Custom video skills");
      loadSkillsView();
    } else if (r.name === "projects") {
      setTopbar("Projects", "Your projects");
      loadProjectsView();
    } else if (r.name === "project") {
      setTopbar("Project", "Draft desk");
      loadProjectView(r.id);
    } else if (r.name === "connections") {
      setTopbar("Connections", "Accounts & alerts");
      loadConnectionsView();
    } else if (r.name === "schedule") {
      setTopbar("Schedule", "Smart mapping & queue");
      loadScheduleView();
    } else if (r.name === "tracker") {
      setTopbar("Tracker", "Content tracker");
      loadTrackerView();
    }
  }

  /* ── Start / reset ────────────────────────────────────────────────────── */

  async function start(me, onboarding) {
    state.me = me;
    state.alerts = me.alerts || null;
    state.draft = {
      title: "",
      reference_url: "",
      language: "English",
      alert_method: "in_app",
      voice_name: "Kore",
      voice_accent: "en-US",
      voice_tone: "Conversational",
      target_duration: 30,
      include_music: true
    };
    state.generation = null;
    state.recentGenerations = [];
    state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
    state.scheduleDraft = { skill_id: "", platform: "youtube", connection_id: "", times: "" };
    state.feedbackDraft = "";
    state.project = null;
    state.projectVersion = null;
    state.projects = [];
    state.notif = { items: [], unread: 0, open: false };
    document.getElementById("notif-panel").classList.add("hidden");
    window.RP.auth.updateChrome(me);
    bindStatic();

    try {
      const results = await Promise.all([api.skills(), api.studioOptions(), api.studioGenerations()]);
      state.skills = results[0].skills || [];
      if (results[1]) { state.studioOptions = results[1]; }
      state.recentGenerations = results[2].generations || [];
    } catch (err) {
      try {
        const res = await api.skills();
        state.skills = res.skills || [];
      } catch (e2) {
        state.skills = [];
        handleError(e2, "Could not load the video styles.");
      }
    }
    if (!state.selectedSkillId || !state.skills.some(function (s) { return s.id === state.selectedSkillId; })) {
      state.selectedSkillId = state.skills.length ? state.skills[0].id : null;
    }
    if (!state.scheduleDraft.skill_id && state.skills.length) {
      state.scheduleDraft.skill_id = state.skills[0].id;
    }
    try {
      await loadConnectionsCache();
    } catch (err) { /* connections view shows details */ }

    renderNav();
    loadNotifications();
    if (!state.timers.notif) {
      state.timers.notif = setInterval(function () {
        if (state.me && !document.hidden) { loadNotifications(); }
      }, 30000);
    }

    if (onboarding) {
      if (onboarding.connected === "youtube") { ui.toast("YouTube channel connected.", "success", 4200); }
      if (onboarding.connected === "meta") { ui.toast("Instagram account connected.", "success", 4200); }
      if (onboarding.needsBusiness === "meta") {
        ui.toast("Instagram needs a Business or Creator account linked to a Facebook Page — follow the guidance in Connections.", "info", 7000);
      }
      if (onboarding.connectError) { ui.toast(onboarding.connectError, "error", 7500); }
    }

    let desired = "#/studio";
    if (onboarding && onboarding.view === "connections") { desired = "#/connections"; }
    else if (window.location.hash && /^#\/(studio|skills|projects|connections|schedule|tracker)/.test(window.location.hash)) { desired = window.location.hash; }
    if (window.location.hash === desired) {
      route();
    } else {
      window.location.hash = desired;
    }
  }

  function reset() {
    clearAllTimers();
    state.me = null;
    state.skills = [];
    state.selectedSkillId = null;
    state.projects = [];
    state.project = null;
    state.projectVersion = null;
    state.connections = [];
    state.connectionsMeta = null;
    state.schedules = [];
    state.queue = [];
    state.tracker = null;
    state.notif = { items: [], unread: 0, open: false };
    state.generation = null;
    state.recentGenerations = [];
    if (state.outputFolder && state.outputFolder.detected && state.outputFolder.detected.blobUrl) {
      try { URL.revokeObjectURL(state.outputFolder.detected.blobUrl); } catch (e) { /* ignore */ }
    }
    state.outputFolder = {
      mode: "none", dirHandle: null, folderName: "", folderPath: "",
      baseline: {}, pending: {}, detected: null, statusText: "", importing: false, merging: false
    };
    state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
    state.draft = {
      title: "", reference_url: "", language: "English", alert_method: "in_app",
      voice_name: "Kore", voice_accent: "en-US", voice_tone: "Conversational",
      target_duration: 30, include_music: true
    };
    state.scheduleDraft = { skill_id: "", platform: "youtube", connection_id: "", times: "" };
    state.feedbackDraft = "";
    state.copyRegistry = {};
    state.route = { name: "studio", id: null };
    document.getElementById("notif-panel").classList.add("hidden");
    ui.qsa(".view").forEach(function (v) { v.classList.add("hidden"); });
  }

  async function refreshMe() {
    const me = await api.me();
    state.me = me;
    state.alerts = me.alerts || state.alerts;
    window.RP.auth.updateChrome(me);
    if (state.route.name === "studio") {
      renderStudio();
    }
    return me;
  }

  /* ── Studio view ──────────────────────────────────────────────────────── */

  function formatDuration(range) {
    const a = Array.isArray(range) ? range[0] : 0;
    const b = Array.isArray(range) ? range[1] : 0;
    return (a === b ? String(a) : a + "–" + b) + "s";
  }

  function formatScenes(range) {
    const a = Array.isArray(range) ? range[0] : 0;
    const b = Array.isArray(range) ? range[1] : 0;
    return a === b ? a + " scenes" : a + "–" + b + " scenes";
  }

  function alertHint(method, alerts) {
    const smtp = alerts && alerts.smtp ? alerts.smtp : {};
    const tg = alerts && alerts.telegram ? alerts.telegram : {};
    if (method === "email") {
      return smtp.to_addr ? "Sends to <strong>" + esc(smtp.to_addr) + "</strong> through your SMTP settings." : "Email alerts need SMTP settings — add them in Connections.";
    }
    if (method === "telegram") {
      return tg.chat_id ? "Sends a message to chat <code>" + esc(tg.chat_id) + "</code> via your bot." : "Telegram alerts need a bot token and chat ID — add them in Connections.";
    }
    return "Always included — look for the bell badge in the top bar.";
  }

  function formatLengthLabel(seconds) {
    const n = Number(seconds) || 30;
    if (n === 180) { return "3 min"; }
    return n + "s";
  }

  function fullScriptText(script) {
    if (!script || !Array.isArray(script.scenes)) { return ""; }
    const lines = [];
    if (script.title) { lines.push(script.title); }
    if (script.hook) { lines.push("HOOK: " + script.hook); }
    script.scenes.forEach(function (s, idx) {
      const st = Number(s.start) || 0;
      const en = Number(s.end) || (st + (Number(s.duration_seconds) || 4));
      lines.push(
        "[" + st.toFixed(1) + "s–" + en.toFixed(1) + "s] " + (s.badge || ("SCENE " + (idx + 1))) +
        " — " + (s.headline || "") + "\n" + (s.narration || "") +
        (s.visual_cue ? "\n(Visual: " + s.visual_cue + ")" : "")
      );
    });
    if (script.cta) { lines.push("CTA: " + script.cta); }
    return lines.join("\n\n");
  }

  function readyToPostCardHtml(g) {
    if (!g) { return ""; }
    const of = state.outputFolder;
    const hasHostedVideo = !!g.video_url;
    const hasBlob = !!(of.detected && of.detected.blobUrl);
    if (!hasHostedVideo && !hasBlob) { return ""; }

    const previewUrl = hasHostedVideo ? g.video_url + "&t=" + encodeURIComponent(g.updated_at || "") : of.detected.blobUrl;
    const fileLabel = g.imported_video_name || (of.detected && of.detected.name) || "output.mp4";
    const isMerged = !!g.has_merged_video;
    const hasAudio = isMerged || g.video_has_audio === true;
    const audioKnownSilent = g.video_has_audio === false && hasHostedVideo;
    const absVideoLink = hasHostedVideo ? (window.location.origin + g.video_url) : "";
    state.copyRegistry["rtp_title"] = String((g.seo && g.seo.seo_title) || g.title || "");
    state.copyRegistry["rtp_hashtags"] = String(g.hashtags_text || "");
    state.copyRegistry["rtp_caption"] = String((g.seo && g.seo.caption) || "");
    state.copyRegistry["rtp_link"] = absVideoLink || fileLabel;

    let audioBadge = '<span class="pill pill-slate">' + icon("volume") + " Checking audio…</span>";
    if (isMerged) {
      audioBadge = '<span class="pill pill-green">' + icon("volume") + " Voiceover merged</span>";
    } else if (hasAudio) {
      audioBadge = '<span class="pill pill-green">' + icon("volume") + " Audio detected</span>";
    } else if (audioKnownSilent) {
      audioBadge = '<span class="pill pill-amber">' + icon("alert") + " Silent video detected</span>";
    }

    const canMerge = hasHostedVideo && !!g.audio_url;
    const mergeBtn = canMerge
      ? '<button type="button" class="btn ' + (audioKnownSilent ? "btn-primary" : "btn-ghost") + ' btn-sm" id="merge-audio-btn" data-action="merge-gen-audio">' +
        icon("volume") + '<span class="btn-label">' + (isMerged ? "Re-merge Voiceover Audio" : audioKnownSilent ? "Merge Generated Voiceover" : "Replace with RePlace audio") + "</span></button>"
      : "";

    const linkBlock = hasHostedVideo
      ? '<div class="copy-row"><code>' + esc(absVideoLink) + '</code><a class="mini-copy" href="' + esc(absVideoLink) + '" target="_blank" rel="noopener noreferrer">Open</a>' + copyButtonHtml(absVideoLink) + "</div>"
      : '<div class="copy-row"><code>Local file: ' + esc(fileLabel) + "</code>" + (of.importing ? '<span class="pill pill-amber">Importing…</span>' : "") + "</div>";

    return '<section class="card rtp-card" aria-label="Ready to Post Output Card">' +
      '<div class="card-head">' +
      '<div><p class="eyebrow">Output detected · ' + esc(fileLabel) + '</p><h3 class="card-title">Ready to Post</h3>' +
      "<p>Preview your saved video, copy your title and hashtags in one click, or merge the auto-generated voiceover if the imported clip is silent.</p></div>" +
      '<div class="pkg-head-side">' + audioBadge + '<span class="pill pill-green"><span class="dot"></span>Ready to post</span></div>' +
      "</div>" +
      '<div class="rtp-grid">' +
      '<div class="rtp-preview">' +
      '<div class="video-frame rtp-video"><video controls playsinline preload="metadata" src="' + esc(previewUrl) + '"></video></div>' +
      '<div class="rtp-video-actions">' +
      (hasHostedVideo ? '<a class="btn btn-soft btn-sm" href="' + esc(g.video_url) + '&download=1" download>' + icon("download") + '<span class="btn-label">Download .mp4</span></a>' : "") +
      mergeBtn +
      "</div>" +
      linkBlock +
      "</div>" +
      '<div class="copy-stack">' +
      copyBlockHtml("Provided / SEO Title", state.copyRegistry["rtp_title"], "rtp_title", "title-text") +
      '<div class="copy-block">' +
      '<div class="copy-top"><span class="label">Generated Hashtags · ' + (g.hashtags || []).length + '</span><button type="button" class="copy-btn" data-action="copy-reg" data-reg="rtp_hashtags">' + icon("copy") + "Copy</button></div>" +
      '<div class="tag-row">' + (g.hashtags || []).map(function (t) { return '<span class="tag-chip">' + esc(t) + "</span>"; }).join("") + "</div>" +
      "</div>" +
      copyBlockHtml("Ready-to-paste Caption", state.copyRegistry["rtp_caption"], "rtp_caption") +
      "</div>" +
      "</div>" +
      "</section>";
  }

  function outputFolderCardHtml(g) {
    const of = state.outputFolder;
    const fsaSupported = typeof window.showDirectoryPicker === "function";
    const connected = of.mode !== "none";
    const statusPill = connected
      ? '<span class="pill pill-green pill-pulse"><span class="dot"></span>Watching: ' + esc(of.folderName || "folder") + "</span>"
      : '<span class="pill pill-slate"><span class="dot"></span>Not connected</span>';
    const guide = of.statusText
      ? '<p class="hint folder-status">' + esc(of.statusText) + "</p>"
      : '<p class="hint folder-status">When you save a generated <code>.mp4</code> from Gemini into your connected folder, RePlace detects it automatically and opens the Ready to Post card.</p>';

    const defaultWatchPath = of.folderPath || (state.studioOptions && state.studioOptions.output_watch_dir) || "";
    return '<section class="card folder-sync-card" aria-label="Connect Website Output Folder">' +
      '<div class="card-head">' +
      '<div><p class="eyebrow muted">Step 3 · Website output folder</p><h3 class="card-title">Connect Website Output Folder</h3>' +
      "<p>Save your generated <code>.mp4</code> from Gemini into your connected folder (or upload it directly). RePlace detects it, stores it in the website's <code>videos/</code> folder, merges voiceover if silent, and shows the Ready to Post card.</p></div>" +
      statusPill +
      "</div>" +
      '<div class="folder-actions">' +
      '<button type="button" class="btn ' + (connected ? "btn-ghost" : "btn-dark") + '" data-action="connect-folder"' + (fsaSupported ? "" : " disabled") + ">" +
      icon("folderCheck") + '<span class="btn-label">' + (connected ? "Change Output Folder" : "Connect Website Output Folder") + "</span></button>" +
      '<label class="btn btn-soft file-btn">' + icon("upload") + '<span class="btn-label">Upload / Import .mp4</span>' +
      '<input type="file" id="manual-mp4-input" accept="video/mp4,.mp4" class="sr-only"></label>' +
      '<label class="check-inline"><input type="checkbox" id="replace-audio-toggle" data-folder-check="replaceAudio"' + (of.replaceAudio ? " checked" : "") + "><span>Auto-merge generated voiceover if silent</span></label>" +
      (connected ? '<button type="button" class="btn btn-danger btn-sm" data-action="disconnect-folder">Disconnect</button>' : "") +
      "</div>" +
      guide +
      (!fsaSupported ? '<p class="hint">Your browser does not support <code>showDirectoryPicker()</code> — use <strong>Import .mp4 manually</strong> or the local folder path watcher below.</p>' : "") +
      '<details class="folder-fallback"' + (defaultWatchPath ? " open" : "") + '><summary>' + icon("chevronRight") + "Or watch a local folder path on this PC</summary>" +
      '<form id="folder-watch-form" class="folder-watch-form" novalidate>' +
      '<input class="input" id="folder-path-input" type="text" placeholder="e.g. C:\\Users\\You\\Downloads" value="' + esc(defaultWatchPath) + '" autocomplete="off">' +
      '<button type="submit" class="btn btn-ghost btn-sm">' + icon("refresh") + '<span class="btn-label">Watch path</span></button>' +
      "</form></details>" +
      (g ? readyToPostCardHtml(g) : "") +
      "</section>";
  }

  function generatedPackHtml(g) {
    if (!g) { return ""; }
    const seo = g.seo || {};
    const audioMeta = g.audio || {};
    const script = g.script || {};
    const scenes = Array.isArray(script.scenes) ? script.scenes : [];
    state.copyRegistry["gen_title"] = String(seo.seo_title || g.title || "");
    state.copyRegistry["gen_hashtags"] = String(g.hashtags_text || "");
    state.copyRegistry["gen_caption"] = String(seo.caption || "");
    state.copyRegistry["gen_script"] = fullScriptText(script);
    state.copyRegistry["gen_prompt"] = String(g.gemini_prompt || "");

    const voiceLabel = audioMeta.voice || g.voice_name || "Voiceover";
    const speedNum = Number(g.speed_shift || audioMeta.speed_shift || 1.0);
    const curRespeed = Number(state.respeedValue || speedNum);
    const srcPill = audioMeta.has_audio
      ? '<span class="pill pill-red">' + icon("volume") + " " + esc(voiceLabel) + " · " + speedNum.toFixed(2) + "x" + (audioMeta.music ? " + music" : "") + "</span>"
      : '<span class="pill pill-slate">' + icon("volume") + " Audio unavailable</span>";

    const audioBox = g.audio_url
      ? '<div class="gen-audio-box">' +
        '<div class="gen-audio-top"><span class="label">Generated Voiceover Track</span>' + srcPill + "</div>" +
        '<audio controls preload="metadata" src="' + esc(g.audio_url) + '?t=' + encodeURIComponent(g.updated_at || "") + '"></audio>' +
        '<div class="respeed-row">' +
        '<label class="respeed-label" for="respeed-slider">Speed Shift: <strong id="respeed-val">' + curRespeed.toFixed(2) + 'x</strong></label>' +
        '<input class="speed-range" id="respeed-slider" type="range" min="0.75" max="1.5" step="0.05" value="' + curRespeed.toFixed(2) + '">' +
        '<button type="button" class="btn btn-ghost btn-sm" id="respeed-btn" data-action="respeed-gen">' + icon("refresh") + '<span class="btn-label">Re-render speed</span></button>' +
        "</div>" +
        '<div class="gen-audio-foot">' +
        '<a class="btn btn-soft btn-sm" href="' + esc(g.audio_url) + '&download=1" download>' + icon("download") + '<span class="btn-label">Download voiceover (.wav)</span></a>' +
        '<span class="hint">' + esc(g.voice_tone || "Conversational") + " · " + esc(g.voice_accent || g.language) + " · " + esc(formatLengthLabel(g.target_duration)) + "</span>" +
        "</div></div>"
      : '<div class="alert alert-warn">' + icon("alert") + "<span>" + esc(audioMeta.reason || "No voiceover track could be generated for this run.") + "</span></div>";

    const scenesHtml = scenes.map(function (s, idx) {
      const st = Number(s.start) || 0;
      const en = Number(s.end) || (st + (Number(s.duration_seconds) || 4));
      return '<article class="gen-scene">' +
        '<div class="gen-scene-top"><span class="scene-badge">' + esc(s.badge || ("SCENE " + (idx + 1))) + '</span>' +
        '<span class="scene-dur">' + st.toFixed(1) + "s–" + en.toFixed(1) + "s</span></div>" +
        '<h4>' + esc(s.headline || "") + "</h4>" +
        '<p class="scene-narration">' + esc(s.narration || "") + "</p>" +
        (s.visual_cue ? '<p class="scene-cue">' + icon("wand") + "<span>" + esc(s.visual_cue) + "</span></p>" : "") +
        "</article>";
    }).join("");

    return '<section class="card gen-result-card" id="gen-result-card" aria-label="Generated video package">' +
      '<div class="card-head">' +
      '<div><p class="eyebrow">Step 2 · Generated pack · ' + esc(g.skill_name) + '</p><h2 class="card-title">' + esc(g.title) + "</h2>" +
      "<p>Script, voiceover audio, SEO title and hashtags are ready. Render locally with synced audio or open Gemini directly with the complete prompt copied to your clipboard.</p></div>" +
      srcPill +
      "</div>" +
      audioBox +
      '<div class="gen-action-bar">' +
      '<button type="button" class="btn btn-primary btn-lg" id="gen-render-btn" data-action="gen-render">' + icon("film") + '<span class="btn-label">Re-generate Video in Skill Format</span></button>' +
      '<button type="button" class="btn btn-dark btn-lg" id="gen-free-btn" data-action="gen-open-gemini">' + icon("external") + '<span class="btn-label">Copy Mega Prompt &amp; Open Gemini</span></button>' +
      '<span class="hint"><strong>Re-generate Video in Skill Format</strong> renders locally in the exact selected skill layout with synced voiceover + music. <strong>Copy Mega Prompt &amp; Open Gemini</strong> copies the complete prompt &amp; opens gemini.google.com/app so you can press <code>Ctrl+V</code> → <code>Enter</code>.</span>' +
      "</div>" +
      '<div class="gen-grid">' +
      '<div class="copy-stack">' +
      copyBlockHtml("SEO-Ready Title", state.copyRegistry["gen_title"], "gen_title", "title-text") +
      '<div class="copy-block">' +
      '<div class="copy-top"><span class="label">Generated Hashtags</span><button type="button" class="copy-btn" data-action="copy-reg" data-reg="gen_hashtags">' + icon("copy") + "Copy</button></div>" +
      '<div class="tag-row">' + (g.hashtags || []).map(function (t) { return '<span class="tag-chip">' + esc(t) + "</span>"; }).join("") + "</div>" +
      "</div>" +
      copyBlockHtml("Social Caption", state.copyRegistry["gen_caption"], "gen_caption") +
      "</div>" +
      '<div class="gen-script-col">' +
      '<div class="copy-top"><span class="label">Skill-formatted script · ' + scenes.length + ' scenes</span><button type="button" class="copy-btn" data-action="copy-reg" data-reg="gen_script">' + icon("copy") + "Copy full script</button></div>" +
      '<div class="gen-scenes">' + scenesHtml + "</div>" +
      "</div>" +
      "</div>" +
      '<details class="gen-prompt-details" open><summary><span>Mega Video Generation Prompt (exact skill format + script + copy name)</span>' + icon("chevronRight") + "</summary>" +
      '<div class="gen-prompt-body">' +
      copyBlockHtml("Mega Prompt", state.copyRegistry["gen_prompt"], "gen_prompt") +
      "</div></details>" +
      "</section>";
  }

  function renderStudio() {
    const view = document.getElementById("view-studio");
    const skills = state.skills || [];
    const alerts = state.alerts || (state.me && state.me.alerts) || {};
    const emailOk = !!(alerts.smtp && alerts.smtp.configured);
    const telegramOk = !!(alerts.telegram && alerts.telegram.configured);
    const opts = state.studioOptions || {};
    const voices = opts.voices || [];
    const accents = opts.accents || [];
    const tones = opts.tones || [];
    const lengths = opts.lengths || [{ seconds: 30, label: "30s" }, { seconds: 60, label: "60s" }, { seconds: 90, label: "90s" }, { seconds: 180, label: "3 min" }];

    if (!state.selectedSkillId || !skills.some(function (s) { return s.id === state.selectedSkillId; })) {
      state.selectedSkillId = skills.length ? skills[0].id : null;
    }
    if (state.draft.alert_method === "email" && !emailOk) { state.draft.alert_method = "in_app"; }
    if (state.draft.alert_method === "telegram" && !telegramOk) { state.draft.alert_method = "in_app"; }

    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">The Studio</p>
          <h1 class="view-title">Create a video with voiceover</h1>
          <p class="view-sub">Pick a skill from <code>skills/</code>, enter your topic, choose voiceover &amp; length, then generate the script, voiceover audio, SEO title and hashtags — or render a finished 1080×1920 MP4 with synced audio right away.</p>
        </div>
        <div class="view-actions">
          <a class="btn btn-ghost btn-sm" href="#/skills">${icon("layers")}<span class="btn-label">Skills Manager</span></a>
        </div>
      </div>`;

    if (!skills.length) {
      view.innerHTML = head + '<div class="empty-state"><div class="empty-mark">' + icon("film") + '</div><h3>No video styles found.</h3><p>Create or upload a custom skill in the <a href="#/skills">Skills Manager</a> or add a folder inside <code>skills/</code>.</p></div>';
      return;
    }

    const connected = !!(state.me && state.me.gemini && state.me.gemini.configured);
    const hasGroq = !!(state.me && state.me.groq_configured);
    const banner = (connected || hasGroq) ? "" :
      '<div class="alert alert-warn studio-banner">' + icon("key") +
      "<div><strong>Connect a free Gemini API key to generate.</strong> The 2-tap helper takes about 20 seconds — " +
      '<button type="button" class="link-btn" data-action="open-gemini">connect a key</button> to unlock script, voiceover &amp; video generation.</div></div>';

    const skillSelectOpts = skills.map(function (s) {
      return '<option value="' + esc(s.id) + '"' + (s.id === state.selectedSkillId ? " selected" : "") + ">" +
        esc(s.name) + (s.is_custom ? " (Custom)" : "") + "</option>";
    }).join("");
    const voiceSelectOpts = voices.map(function (v) {
      return '<option value="' + esc(v.id) + '"' + (v.id === state.draft.voice_name ? " selected" : "") + ">" + esc(v.label) + "</option>";
    }).join("");
    const engineList = opts.engines || [{ id: "auto", label: "Auto (Gemini TTS → Local OS Voice)" }];
    const engineSelectOpts = engineList.map(function (eng) {
      return '<option value="' + esc(eng.id) + '"' + (eng.id === state.draft.voice_engine ? " selected" : "") + ">" + esc(eng.label) + "</option>";
    }).join("");
    const accentSelectOpts = accents.map(function (a) {
      return '<option value="' + esc(a.id) + '"' + (a.id === state.draft.voice_accent ? " selected" : "") + ">" + esc(a.label) + "</option>";
    }).join("");
    const toneSelectOpts = tones.map(function (t) {
      return '<option value="' + esc(t) + '"' + (t === state.draft.voice_tone ? " selected" : "") + ">" + esc(t) + "</option>";
    }).join("");
    const lengthBtns = lengths.map(function (l) {
      return segButton("target_duration", String(l.seconds), l.label, Number(state.draft.target_duration) === Number(l.seconds));
    }).join("");
    const draftSpeed = Number(state.draft.speed_shift || 1.0);

    const createHtml = `
      <section class="card create-card studio-quick-card" aria-label="Create a video">
        <div class="create-body">
          <form id="studio-quick-form" novalidate>
            <div class="create-grid">
              <div class="field span-4">
                <label class="label" for="f-skill">Video Category / Skill Type <span class="opt">· <a href="#/skills">Manage skills</a></span></label>
                <select class="input" id="f-skill" data-draft="skill_id">${skillSelectOpts}</select>
                <p class="hint">Exact format loaded from <code>skills/</code>.</p>
              </div>
              <div class="field span-4">
                <label class="label" for="f-title">Video Title / Topic</label>
                <input class="input" id="f-title" name="title" type="text" maxlength="140" placeholder="e.g. Why your best ideas arrive in the shower" value="${esc(state.draft.title)}" data-draft="title" required>
                <p class="hint">RePlace writes the hook, script, Mega Prompt &amp; SEO.</p>
              </div>
              <div class="field span-4">
                <label class="label" for="f-copy-name">Copy / Channel Name <span class="opt">· optional</span></label>
                <input class="input" id="f-copy-name" name="copy_name" type="text" maxlength="60" placeholder="e.g. @YourChannel" value="${esc(state.draft.copy_name || "")}" data-draft="copy_name">
                <p class="hint">Included in the Mega Prompt &amp; video watermark.</p>
              </div>
              <div class="field span-3">
                <label class="label" for="f-engine">TTS Engine</label>
                <select class="input" id="f-engine" data-draft="voice_engine">${engineSelectOpts}</select>
              </div>
              <div class="field span-3">
                <label class="label" for="f-voice">Voiceover Style</label>
                <select class="input" id="f-voice" data-draft="voice_name">${voiceSelectOpts}</select>
              </div>
              <div class="field span-3">
                <label class="label" for="f-accent">Language / Accent</label>
                <select class="input" id="f-accent" data-draft="voice_accent">${accentSelectOpts}</select>
              </div>
              <div class="field span-3">
                <label class="label" for="f-tone">Tone</label>
                <select class="input" id="f-tone" data-draft="voice_tone">${toneSelectOpts}</select>
              </div>
              <div class="field span-4">
                <span class="label" id="lbl-length">Video Length</span>
                <div class="seg" role="group" aria-labelledby="lbl-length" data-seg="target_duration">
                  ${lengthBtns}
                </div>
              </div>
              <div class="field span-4">
                <label class="label" for="f-speed">Speed Shift <span class="opt" id="draft-speed-val">${draftSpeed.toFixed(2)}x</span></label>
                <input class="speed-range" id="f-speed" type="range" min="0.75" max="1.5" step="0.05" value="${draftSpeed.toFixed(2)}" data-draft="speed_shift">
                <p class="hint">0.75x slower · 1.00x natural · 1.50x brisk pacing.</p>
              </div>
              <div class="field span-4 field-music-toggle">
                <label class="check-row" for="f-music">
                  <input id="f-music" type="checkbox" data-draft-check="include_music"${state.draft.include_music ? " checked" : ""}>
                  <span>Include style-matched background music / SFX bed</span>
                </label>
                <p class="hint">Voiceover + music are automatically synced and muxed into every rendered video.</p>
              </div>
            </div>

            <details class="create-advanced">
              <summary>${icon("chevronRight")}Optional reference URL &amp; alert method</summary>
              <div class="create-grid adv-grid">
                <div class="field span-6">
                  <label class="label" for="f-ref">Reference URL <span class="opt">· optional</span></label>
                  <input class="input" id="f-ref" name="reference_url" type="url" maxlength="2048" placeholder="https://example.com/article" value="${esc(state.draft.reference_url)}" data-draft="reference_url" inputmode="url" autocomplete="off" spellcheck="false">
                </div>
                <div class="field span-6">
                  <span class="label" id="lbl-alert">Alert when a rendered draft is ready</span>
                  <div class="seg" role="group" aria-labelledby="lbl-alert" data-seg="alert_method">
                    ${segButton("alert_method", "in_app", "In-app", state.draft.alert_method === "in_app")}
                    ${segButton("alert_method", "email", "Email", state.draft.alert_method === "email", !emailOk, "Configure Email SMTP in Connections first")}
                    ${segButton("alert_method", "telegram", "Telegram", state.draft.alert_method === "telegram", !telegramOk, "Configure Telegram alerts in Connections first")}
                  </div>
                  <p class="hint" id="alert-hint">${alertHint(state.draft.alert_method, alerts)}</p>
                </div>
              </div>
            </details>

            <p class="form-error hidden" id="create-error" role="alert"></p>
            <div class="studio-cta-row">
              <button class="btn btn-primary btn-lg" id="gen-pack-btn" type="submit">${icon("sparkles")}<span class="btn-label">Generate</span></button>
              <button class="btn btn-dark btn-lg" id="create-btn" type="button" data-action="render-direct">${icon("film")}<span class="btn-label">Render Local MP4 + Audio</span></button>
            </div>
            <div class="create-foot">
              <span class="flow"><b>1</b> Generate script + voiceover + SEO <span>→</span> <b>2</b> Create with Gemini or Free <span>→</span> <b>3</b> Sync output folder &amp; post</span>
              <span>Voiceover + SFX auto-muxed via FFmpeg on this PC.</span>
            </div>
          </form>
        </div>
      </section>`;

    const genHtml = generatedPackHtml(state.generation);
    const folderHtml = outputFolderCardHtml(state.generation);

    const recentHtml = (state.recentGenerations && state.recentGenerations.length)
      ? '<section class="section"><div class="section-head"><div><h2 class="section-title">Recent generated packs</h2><p>Click any previous pack to replay its audio, copy its Gemini prompt, or import its output video.</p></div></div>' +
        '<div class="recent-gen-list">' + state.recentGenerations.slice(0, 6).map(function (rg) {
          const isCur = state.generation && state.generation.id === rg.id;
          return '<button type="button" class="recent-gen-chip' + (isCur ? " active" : "") + '" data-action="select-gen" data-id="' + rg.id + '">' +
            '<strong>' + esc(rg.title) + '</strong>' +
            '<span>' + esc(rg.skill_name) + " · " + esc(formatLengthLabel(rg.target_duration)) + (rg.has_merged_video ? " · Merged" : rg.video_url ? " · Video saved" : "") + "</span>" +
            "</button>";
        }).join("") + "</div></section>"
      : "";

    const cards = skills.map(function (s, i) {
      const sel = s.id === state.selectedSkillId;
      const cover = s.has_preview
        ? '<img src="' + esc(s.preview_url) + '" alt="' + esc(s.name) + ' cover art" loading="lazy">'
        : "";
      const cues = (s.sample_cues || []).length
        ? '<details class="skill-cues"><summary>' + icon("chevronRight") + "Visual grammar</summary><ul>" +
          s.sample_cues.map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("") + "</ul></details>"
        : "";
      return '<div class="skill-card' + (sel ? " is-selected" : "") + '" role="radio" aria-checked="' + (sel ? "true" : "false") + '" tabindex="0" data-action="select-skill" data-skill="' + esc(s.id) + '">' +
        '<div class="skill-cover">' + cover +
        '<span class="skill-no">' + (s.is_custom ? "Custom" : ("No. " + String(i + 1).padStart(2, "0"))) + '</span><span class="skill-check">' + icon("check") + "</span></div>" +
        '<div class="skill-body">' +
        '<h3 class="skill-name">' + esc(s.name) + "</h3>" +
        '<p class="skill-tagline">' + esc(s.tagline) + "</p>" +
        '<div class="skill-meta">' +
        '<span class="pill pill-slate">' + esc(s.aspect_ratio) + " · " + esc(s.resolution[0]) + "×" + esc(s.resolution[1]) + "</span>" +
        '<span class="pill pill-slate">' + esc(formatDuration(s.duration_range_seconds)) + "</span>" +
        '<span class="pill pill-slate">' + esc(formatScenes(s.scene_count_range)) + "</span>" +
        "</div>" + cues + "</div></div>";
    }).join("");

    view.innerHTML = head + banner + createHtml + genHtml + folderHtml + recentHtml +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Browse video styles</h2><p>Click any style card to select it in the creation form above.</p></div>' +
      '<a class="btn btn-soft btn-sm" href="#/skills">' + icon("plus") + '<span class="btn-label">Add custom skill</span></a></div>' +
      '<div class="skill-grid" role="radiogroup" aria-label="Video styles">' + cards + "</div></section>";
  }

  function accentToLanguage(accent) {
    const found = ((state.studioOptions && state.studioOptions.accents) || []).filter(function (a) { return a.id === accent; })[0];
    return found ? found.language : (accent === "hinglish" ? "Hinglish" : "English");
  }

  async function handleGeneratePack() {
    if (state.submitting.genPack) { return; }
    const errorBox = document.getElementById("create-error");
    const btn = document.getElementById("gen-pack-btn");
    const titleInput = document.getElementById("f-title");
    const refInput = document.getElementById("f-ref");
    const title = titleInput ? titleInput.value.replace(/\s+/g, " ").trim() : state.draft.title.trim();
    const ref = refInput ? refInput.value.trim() : state.draft.reference_url.trim();
    if (errorBox) { errorBox.classList.add("hidden"); }

    if (title.length < 3) {
      if (errorBox) { errorBox.textContent = "Enter a video title or topic of at least 3 characters."; errorBox.classList.remove("hidden"); }
      if (titleInput) { titleInput.focus(); }
      return;
    }
    if (ref && !/^https:\/\/[^\s]+$/i.test(ref)) {
      if (errorBox) { errorBox.textContent = "Reference URL must start with https:// — or leave it blank."; errorBox.classList.remove("hidden"); }
      if (refInput) { refInput.focus(); }
      return;
    }
    const gemOk = !!(state.me && state.me.gemini && state.me.gemini.configured);
    const groqOk = !!(state.me && state.me.groq_configured);
    if (!gemOk && !groqOk) {
      window.RP.auth.openGeminiModal(true);
      return;
    }
    state.submitting.genPack = true;
    ui.setBusy(btn, true, "Generating script & audio…");
    try {
      const gen = await api.studioGenerate({
        skill_id: state.selectedSkillId,
        title: title,
        copy_name: String(state.draft.copy_name || "").trim(),
        voice_name: state.draft.voice_name,
        voice_accent: state.draft.voice_accent,
        voice_tone: state.draft.voice_tone,
        voice_engine: state.draft.voice_engine || "auto",
        speed_shift: Number(state.draft.speed_shift) || 1.0,
        target_duration: Number(state.draft.target_duration) || 30,
        include_music: !!state.draft.include_music,
        reference_url: ref || null
      });
      state.submitting.genPack = false;
      state.generation = gen;
      state.respeedValue = Number(gen.speed_shift) || 1.0;
      state.recentGenerations = [gen].concat((state.recentGenerations || []).filter(function (x) { return x.id !== gen.id; })).slice(0, 12);
      state.draft.language = accentToLanguage(state.draft.voice_accent);
      ui.toast("Script, voiceover audio, title & hashtags are ready!", "success", 4800);
      renderStudio();
      const card = document.getElementById("gen-result-card");
      if (card && card.scrollIntoView) { card.scrollIntoView({ behavior: "smooth", block: "start" }); }
    } catch (err) {
      state.submitting.genPack = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (errorBox) { errorBox.textContent = (err && err.message) || "Could not generate script and audio."; errorBox.classList.remove("hidden"); }
    }
  }

  async function handleRenderGeneration(btn) {
    const g = state.generation;
    if (!g || state.submitting.genRender) { return; }
    if (!state.me || !state.me.gemini || !state.me.gemini.configured) {
      window.RP.auth.openGeminiModal(true);
      return;
    }
    state.submitting.genRender = true;
    ui.setBusy(btn, true, "Starting render…");
    try {
      const project = await api.renderGeneration(g.id, state.draft.alert_method);
      state.submitting.genRender = false;
      ui.toast("Rendering started — your synced video + voiceover MP4 will be ready shortly.", "success", 4800);
      navigate("projects/" + project.id);
    } catch (err) {
      state.submitting.genRender = false;
      ui.setBusy(btn, false);
      handleError(err, "Could not start the local render.");
    }
  }

  async function handleOpenGeminiFree() {
    if (!state.me) {
      expireSession();
      return;
    }
    const g = state.generation;
    if (!g || !g.gemini_prompt) {
      ui.toast("Generate your script first so the complete prompt is ready.", "info", 3800);
      return;
    }
    const ok = await ui.copyText(g.gemini_prompt);
    window.open("https://gemini.google.com/app", "_blank", "noopener,noreferrer");
    if (ok) {
      ui.toast("Prompt copied! Paste it into Gemini (Ctrl+V / Cmd+V), generate the video, then save the .mp4 into your connected output folder.", "success", 7500);
    } else {
      ui.toast("Opened Gemini — copy the prompt below manually and paste it in.", "info", 6500);
    }
  }

  /* ── Local Output Folder Sync ─────────────────────────────────────────── */

  async function snapshotDirHandle(handle) {
    const snap = {};
    for await (const entry of handle.values()) {
      if (entry.kind === "file" && /\.mp4$/i.test(entry.name)) {
        try {
          const f = await entry.getFile();
          snap[entry.name] = { size: f.size, mtime: f.lastModified };
        } catch (err) { /* ignore transient file lock */ }
      }
    }
    return snap;
  }

  async function connectOutputFolder() {
    if (typeof window.showDirectoryPicker !== "function") {
      ui.toast("Your browser doesn't support File System Access API. Use Import .mp4 manually or the local path watcher.", "info", 5500);
      return;
    }
    try {
      let handle;
      try {
        handle = await window.showDirectoryPicker({ mode: "readwrite" });
      } catch (permErr) {
        if (permErr && permErr.name === "AbortError") { return; }
        handle = await window.showDirectoryPicker({ mode: "read" });
      }
      clearInterval(state.timers.folder);
      const baseline = await snapshotDirHandle(handle);
      state.outputFolder.mode = "fsa";
      state.outputFolder.dirHandle = handle;
      state.outputFolder.folderName = handle.name || "Output Folder";
      state.outputFolder.folderPath = "";
      state.outputFolder.baseline = baseline;
      state.outputFolder.pending = {};
      state.outputFolder.statusText = "Connected to \"" + state.outputFolder.folderName + "\". Watching for new .mp4 files every 2.5 seconds…";
      state.timers.folder = setInterval(pollOutputFolder, 2500);
      ui.toast("Connected output folder: " + state.outputFolder.folderName, "success", 3600);
      if (state.route.name === "studio") { renderStudio(); }
    } catch (err) {
      if (err && err.name === "AbortError") { return; }
      ui.toast("Could not connect folder: " + ((err && err.message) || "Permission denied."), "error", 5000);
    }
  }

  async function connectServerFolderPath() {
    const input = document.getElementById("folder-path-input");
    const raw = input ? input.value.trim() : state.outputFolder.folderPath;
    if (!raw) { ui.toast("Enter a local folder path to watch.", "error", 3500); return; }
    try {
      const res = await api.scanOutputFolder(raw);
      clearInterval(state.timers.folder);
      const baseline = {};
      (res.files || []).forEach(function (f) { baseline[f.name] = { size: f.size, mtime: f.mtime }; });
      state.outputFolder.mode = "server";
      state.outputFolder.dirHandle = null;
      state.outputFolder.folderPath = res.folder_path;
      state.outputFolder.folderName = res.folder_path.split(/[\\/]/).filter(Boolean).pop() || res.folder_path;
      state.outputFolder.baseline = baseline;
      state.outputFolder.pending = {};
      state.outputFolder.statusText = "Watching \"" + res.folder_path + "\". Save your Gemini .mp4 there to auto-detect it.";
      state.timers.folder = setInterval(pollOutputFolder, 2500);
      ui.toast("Watching local folder: " + state.outputFolder.folderName, "success", 3600);
      if (state.route.name === "studio") { renderStudio(); }
    } catch (err) {
      handleError(err, "Could not watch that folder path.");
    }
  }

  function disconnectOutputFolder() {
    clearInterval(state.timers.folder);
    state.timers.folder = null;
    state.outputFolder.mode = "none";
    state.outputFolder.dirHandle = null;
    state.outputFolder.folderName = "";
    state.outputFolder.folderPath = "";
    state.outputFolder.baseline = {};
    state.outputFolder.pending = {};
    state.outputFolder.statusText = "";
    if (state.route.name === "studio") { renderStudio(); }
    ui.toast("Disconnected output folder.", "info", 2400);
  }

  async function ingestDetectedFile(file, sourceMode, serverFilename) {
    const of = state.outputFolder;
    if (of.importing) { return; }
    if (file) {
      if (of.detected && of.detected.blobUrl) {
        try { URL.revokeObjectURL(of.detected.blobUrl); } catch (e) { /* ignore */ }
      }
      of.detected = { name: file.name, size: file.size, lastModified: file.lastModified, blobUrl: URL.createObjectURL(file) };
    }
    of.statusText = "Detected new video: " + (file ? file.name : serverFilename) + "!";
    if (!state.generation) {
      ui.toast("New video detected: " + (file ? file.name : serverFilename) + ". Generate a script pack first to pair title, hashtags and voiceover.", "info", 5500);
      if (state.route.name === "studio") { renderStudio(); }
      return;
    }
    of.importing = true;
    if (state.route.name === "studio") { renderStudio(); }
    try {
      let updated;
      if (sourceMode === "server") {
        updated = await api.importGenerationFromFolder(state.generation.id, of.folderPath, serverFilename);
      } else {
        updated = await api.uploadGenerationVideo(state.generation.id, file);
      }
      of.statusText = "Imported \"" + (updated.imported_video_name || "video.mp4") + "\" — " +
        (updated.imported_has_audio ? "audio track detected." : "silent video detected! Merging voiceover…");
      if (of.replaceAudio && updated.audio_url && updated.imported_has_audio === false) {
        try {
          updated = await api.mergeGenerationAudio(updated.id);
          of.statusText = "Auto-merged generated voiceover into \"" + (updated.imported_video_name || "video.mp4") + "\".";
        } catch (mergeErr) {
          of.statusText = "Imported \"" + (updated.imported_video_name || "video.mp4") + "\" (silent) — click Merge Generated Voiceover below.";
        }
      }
      of.importing = false;
      state.generation = updated;
      state.recentGenerations = state.recentGenerations.map(function (r) { return r.id === updated.id ? updated : r; });
      ui.toast("Video detected & ready to post!", "success", 5000);
      if (state.route.name === "studio") {
        renderStudio();
        const rtp = document.querySelector(".rtp-card");
        if (rtp && rtp.scrollIntoView) { rtp.scrollIntoView({ behavior: "smooth", block: "center" }); }
      }
    } catch (err) {
      of.importing = false;
      handleError(err, "Detected the video, but could not import it for audio merging.");
      if (state.route.name === "studio") { renderStudio(); }
    }
  }

  async function pollOutputFolder() {
    const of = state.outputFolder;
    if (of.mode === "none" || of.importing || !state.me) { return; }
    try {
      if (of.mode === "fsa" && of.dirHandle) {
        for await (const entry of of.dirHandle.values()) {
          if (entry.kind !== "file" || !/\.mp4$/i.test(entry.name)) { continue; }
          let f;
          try { f = await entry.getFile(); } catch (err) { continue; }
          if (f.size < 1024) { continue; }
          const prev = of.baseline[entry.name];
          if (prev && prev.size === f.size && prev.mtime === f.lastModified) { continue; }
          const pend = of.pending[entry.name];
          if (!pend || pend.size !== f.size) {
            of.pending[entry.name] = { size: f.size, mtime: f.lastModified };
            continue;
          }
          delete of.pending[entry.name];
          of.baseline[entry.name] = { size: f.size, mtime: f.lastModified };
          await ingestDetectedFile(f, "fsa", f.name);
          break;
        }
      } else if (of.mode === "server" && of.folderPath) {
        const res = await api.scanOutputFolder(of.folderPath);
        const files = res.files || [];
        for (let i = 0; i < files.length; i += 1) {
          const item = files[i];
          if (item.size < 1024) { continue; }
          const prev = of.baseline[item.name];
          if (prev && prev.size === item.size && prev.mtime === item.mtime) { continue; }
          const pend = of.pending[item.name];
          if (!pend || pend.size !== item.size) {
            of.pending[item.name] = { size: item.size, mtime: item.mtime };
            continue;
          }
          delete of.pending[item.name];
          of.baseline[item.name] = { size: item.size, mtime: item.mtime };
          await ingestDetectedFile(null, "server", item.name);
          break;
        }
      }
    } catch (err) {
      if (err && err.status === 401) { expireSession(); }
    }
  }

  async function handleMergeGenerationAudio(btn) {
    const g = state.generation;
    if (!g || state.outputFolder.merging) { return; }
    state.outputFolder.merging = true;
    ui.setBusy(btn, true, "Merging voiceover…");
    try {
      const updated = await api.mergeGenerationAudio(g.id);
      state.outputFolder.merging = false;
      state.generation = updated;
      state.recentGenerations = state.recentGenerations.map(function (r) { return r.id === updated.id ? updated : r; });
      ui.toast("Voiceover audio merged into your MP4!", "success", 4500);
      if (state.route.name === "studio") { renderStudio(); }
    } catch (err) {
      state.outputFolder.merging = false;
      ui.setBusy(btn, false);
      handleError(err, "Could not merge voiceover audio into the video.");
    }
  }

  async function handleCreate() {
    if (state.submitting.create) { return; }
    const errorBox = document.getElementById("create-error");
    const btn = document.getElementById("create-btn");
    const titleInput = document.getElementById("f-title");
    const refInput = document.getElementById("f-ref");
    const title = titleInput ? titleInput.value.replace(/\s+/g, " ").trim() : state.draft.title.trim();
    const ref = refInput ? refInput.value.trim() : state.draft.reference_url.trim();
    if (errorBox) { errorBox.classList.add("hidden"); }

    if (title.length < 3) {
      if (errorBox) { errorBox.textContent = "Give your topic a title of at least 3 characters."; errorBox.classList.remove("hidden"); }
      if (titleInput) { titleInput.focus(); }
      return;
    }
    if (ref && !/^https:\/\/[^\s]+$/i.test(ref)) {
      if (errorBox) { errorBox.textContent = "Reference URL must start with https:// and point to a public page — or leave it blank."; errorBox.classList.remove("hidden"); }
      if (refInput) { refInput.focus(); }
      return;
    }
    if (!state.selectedSkillId) {
      if (errorBox) { errorBox.textContent = "Choose a video style first."; errorBox.classList.remove("hidden"); }
      return;
    }
    if (!state.me || !state.me.gemini || !state.me.gemini.configured) {
      window.RP.auth.openGeminiModal(true);
      return;
    }

    state.submitting.create = true;
    ui.setBusy(btn, true, "Creating draft…");
    try {
      const lang = accentToLanguage(state.draft.voice_accent);
      const project = await api.createProject({
        skill_id: state.selectedSkillId,
        title: title,
        reference_url: ref || null,
        language: lang,
        alert_method: state.draft.alert_method,
        target_duration: Number(state.draft.target_duration) || 30,
        voice_name: state.draft.voice_name,
        voice_accent: state.draft.voice_accent,
        voice_tone: state.draft.voice_tone,
        voice_engine: state.draft.voice_engine || "auto",
        speed_shift: Number(state.draft.speed_shift) || 1.0,
        include_music: !!state.draft.include_music
      });
      state.submitting.create = false;
      state.draft.title = "";
      state.draft.reference_url = "";
      ui.toast("Draft started — Gemini writes the storyboard, then RePlace attaches voice-over + music and renders the video in one pass.", "info", 5200);
      navigate("projects/" + project.id);
    } catch (err) {
      state.submitting.create = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (err && err.status === 400 && /Gemini API key/i.test(err.message || "")) {
        if (errorBox) { errorBox.textContent = err.message; errorBox.classList.remove("hidden"); }
        window.RP.auth.openGeminiModal(true);
        return;
      }
      if (errorBox) { errorBox.textContent = (err && err.message) || "Could not create the draft. Please try again."; errorBox.classList.remove("hidden"); }
    }
  }

  /* ── Skills Manager view ──────────────────────────────────────────────── */

  async function loadSkillsView() {
    try {
      const res = await api.skills();
      state.skills = res.skills || [];
    } catch (err) {
      handleError(err, "Could not load skills.");
    }
    if (state.route.name === "skills") { renderSkillsManager(); }
  }

  function downloadTextFile(filename, content, mime) {
    const blob = new Blob([content], { type: mime || "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function renderSkillsManager() {
    const view = document.getElementById("view-skills");
    const ed = state.skillEditor;
    const isEdit = !!ed.editingId;
    const accentChoices = ["#DC2626", "#D97706", "#15803D", "#2563EB", "#18181B", "#B45309"];

    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">Skills Manager</p>
          <h1 class="view-title">Custom user skills</h1>
          <p class="view-sub">Every skill lives in the <code>skills/</code> folder as <code>config.json</code> / <code>SKILL.md</code> (or standalone <code>.json</code> / <code>.md</code>). New skills appear immediately in the Studio creation form.</p>
        </div>
        <div class="view-actions">
          <a class="btn btn-primary btn-sm" href="#/studio">${icon("sparkles")}<span class="btn-label">Back to Studio</span></a>
        </div>
      </div>`;

    const listCards = (state.skills || []).map(function (s) {
      const actions = s.is_custom
        ? '<button type="button" class="btn btn-soft btn-sm" data-action="edit-skill" data-skill="' + esc(s.id) + '">' + icon("edit") + '<span class="btn-label">Edit</span></button>' +
          '<a class="btn btn-ghost btn-sm" href="/api/skills/' + encodeURIComponent(s.id) + '/export?fmt=md" download>' + icon("download") + '<span class="btn-label">.md</span></a>' +
          '<a class="btn btn-ghost btn-sm" href="/api/skills/' + encodeURIComponent(s.id) + '/export?fmt=json" download>' + icon("download") + '<span class="btn-label">.json</span></a>' +
          '<button type="button" class="btn btn-danger btn-sm" data-action="delete-skill" data-skill="' + esc(s.id) + '" data-name="' + esc(s.name) + '">' + icon("trash") + "</button>"
        : '<button type="button" class="btn btn-ghost btn-sm" data-action="use-skill" data-skill="' + esc(s.id) + '">' + icon("sparkles") + '<span class="btn-label">Use in Studio</span></button>';
      const assetNote = (s.asset_dirs && s.asset_dirs.length)
        ? ' · <span class="hint-inline">assets on disk: ' + esc(s.asset_dirs.join(", ")) + "</span>"
        : "";
      return '<article class="card skill-mgr-item">' +
        '<div class="skill-mgr-thumb">' + (s.has_preview ? '<img src="' + esc(s.preview_url) + '?t=' + Date.now() + '" alt="">' : "") + "</div>" +
        '<div class="skill-mgr-body">' +
        '<div class="skill-mgr-top"><h3>' + esc(s.name) + '</h3>' +
        '<span class="pill ' + (s.is_custom ? "pill-red" : "pill-slate") + '">' + (s.is_custom ? ("Custom · " + esc(s.source_format)) : "Built-in") + "</span></div>" +
        '<p class="skill-tagline">' + esc(s.tagline) + "</p>" +
        '<p class="hint"><code>skills/' + esc(s.id) + '</code> · ' + esc(s.aspect_ratio) + " · " + esc(formatDuration(s.duration_range_seconds)) + " · " + esc(formatScenes(s.scene_count_range)) + assetNote + "</p>" +
        '<div class="skill-mgr-actions">' + actions + "</div></div></article>";
    }).join("");

    const uploadCard = '<section class="card card-pad section-card">' +
      '<div class="card-head"><div><p class="eyebrow muted">Import</p><h3 class="card-title">Import from GitHub or Upload a Skill Archive</h3>' +
      "<p>Shallow-clone any public GitHub skill repo, upload a <code>.zip</code> skill pack (such as <code>meanwhile-mayank-updated.zip</code>), or import a single <code>.md</code> / <code>.json</code> file. Heavy media folders stay safely on disk.</p></div></div>" +
      '<form id="skill-github-form" class="folder-watch-form" novalidate>' +
      '<input class="input" id="skill-gh-url" type="url" placeholder="https://github.com/owner/skill-repo" value="' + esc(state.githubImportUrl || "") + '" autocomplete="off">' +
      '<input class="input skill-slug-in" id="skill-gh-slug" type="text" placeholder="folder-slug (optional)" value="' + esc(state.githubImportSlug || "") + '" autocomplete="off">' +
      '<button type="submit" class="btn btn-dark btn-sm" id="skill-gh-btn">' + icon("link") + '<span class="btn-label">Import from GitHub</span></button>' +
      "</form>" +
      '<div class="upload-skill-row">' +
      '<label class="btn btn-primary file-btn">' + icon("upload") + '<span class="btn-label">Upload .zip skill folder</span>' +
      '<input type="file" id="skill-zip-input" accept=".zip,application/zip" class="sr-only"></label>' +
      '<label class="btn btn-soft file-btn">' + icon("upload") + '<span class="btn-label">Upload .md / .json skill</span>' +
      '<input type="file" id="skill-file-input" accept=".md,.json,text/markdown,application/json" class="sr-only"></label>' +
      '<button type="button" class="btn btn-ghost btn-sm" data-action="dl-skill-tpl" data-fmt="md">' + icon("download") + '<span class="btn-label">Sample .md template</span></button>' +
      '<button type="button" class="btn btn-ghost btn-sm" data-action="dl-skill-tpl" data-fmt="json">' + icon("download") + '<span class="btn-label">Sample .json template</span></button>' +
      "</div></section>";

    const accentSwatches = accentChoices.map(function (c) {
      return '<option value="' + c + '"' + (ed.accent_color.toUpperCase() === c ? " selected" : "") + ">" + c + "</option>";
    }).join("");

    const editorCard = '<section class="card card-pad section-card">' +
      '<div class="card-head"><div><p class="eyebrow muted">' + (isEdit ? ("Editing custom skill · " + esc(ed.editingId)) : "Create custom skill") + "</p>" +
      '<h3 class="card-title">' + (isEdit ? "Update skill template" : "Build a new video skill") + "</h3>" +
      "<p>Define the prompt template, pacing rules, scene count, duration range and storage format inside <code>skills/</code>.</p></div>" +
      (isEdit ? '<button type="button" class="btn btn-ghost btn-sm" data-action="cancel-skill-edit">Cancel edit</button>' : "") + "</div>" +
      '<form id="skill-editor-form" novalidate>' +
      '<div class="create-grid">' +
      '<div class="field span-4"><label class="label" for="sk-name">Skill Name</label><input class="input" id="sk-name" data-sk="name" value="' + esc(ed.name) + '" placeholder="e.g. Fast Product Pitch" maxlength="80" required></div>' +
      '<div class="field span-4"><label class="label" for="sk-id">Folder / File ID <span class="opt">· optional</span></label><input class="input" id="sk-id" data-sk="id" value="' + esc(ed.id) + '" placeholder="fast-product-pitch" maxlength="49"' + (isEdit ? " disabled" : "") + "></div>" +
      '<div class="field span-4"><label class="label" for="sk-format">Save Format</label><select class="input" id="sk-format" data-sk="save_format">' +
      '<option value="folder"' + (ed.save_format === "folder" ? " selected" : "") + ">Folder (config.json + SKILL.md + preview)</option>" +
      '<option value="md"' + (ed.save_format === "md" ? " selected" : "") + ">Standalone Markdown (.md)</option>" +
      '<option value="json"' + (ed.save_format === "json" ? " selected" : "") + ">Standalone JSON (.json)</option>" +
      "</select></div>" +
      '<div class="field span-6"><label class="label" for="sk-tagline">Tagline</label><input class="input" id="sk-tagline" data-sk="tagline" value="' + esc(ed.tagline) + '" placeholder="One-line promise shown on the card" maxlength="160"></div>' +
      '<div class="field span-6"><label class="label" for="sk-headline">Preview Cover Headline</label><input class="input" id="sk-headline" data-sk="preview_headline" value="' + esc(ed.preview_headline) + '" placeholder="e.g. Launch In 30 Seconds" maxlength="60"></div>' +
      '<div class="field span-12"><label class="label" for="sk-desc">Description</label><input class="input" id="sk-desc" data-sk="description" value="' + esc(ed.description) + '" placeholder="Short description of when to use this skill." maxlength="600"></div>' +
      '<div class="field span-3"><label class="label" for="sk-ar">Aspect Ratio</label><select class="input" id="sk-ar" data-sk="aspect_ratio">' +
      '<option value="9:16"' + (ed.aspect_ratio === "9:16" ? " selected" : "") + ">9:16 Vertical</option>" +
      '<option value="16:9"' + (ed.aspect_ratio === "16:9" ? " selected" : "") + ">16:9 Widescreen</option>" +
      '<option value="1:1"' + (ed.aspect_ratio === "1:1" ? " selected" : "") + ">1:1 Square</option>" +
      '<option value="4:5"' + (ed.aspect_ratio === "4:5" ? " selected" : "") + ">4:5 Portrait</option>" +
      "</select></div>" +
      '<div class="field span-3"><label class="label" for="sk-accent">Accent Color</label><select class="input" id="sk-accent" data-sk="accent_color">' + accentSwatches + "</select></div>" +
      '<div class="field span-3"><label class="label" for="sk-dmin">Duration (sec min–max)</label><div class="pair-inputs"><input class="input" id="sk-dmin" data-sk="duration_min" type="number" min="5" max="300" value="' + esc(ed.duration_min) + '"><input class="input" id="sk-dmax" data-sk="duration_max" type="number" min="5" max="300" value="' + esc(ed.duration_max) + '"></div></div>' +
      '<div class="field span-3"><label class="label" for="sk-smin">Scenes (min–max)</label><div class="pair-inputs"><input class="input" id="sk-smin" data-sk="scenes_min" type="number" min="1" max="16" value="' + esc(ed.scenes_min) + '"><input class="input" id="sk-smax" data-sk="scenes_max" type="number" min="1" max="16" value="' + esc(ed.scenes_max) + '"></div></div>' +
      '<div class="field span-6"><label class="label" for="sk-pacing">Pacing Rules</label><textarea class="input" id="sk-pacing" data-sk="pacing_rules" rows="3" placeholder="e.g. Fast 2-second hook, switch visual every 3–4 seconds, pause briefly before the reveal.">' + esc(ed.pacing_rules) + "</textarea></div>" +
      '<div class="field span-6"><label class="label" for="sk-cues">Sample Visual Cues <span class="opt">· one per line</span></label><textarea class="input" id="sk-cues" data-sk="sample_cues" rows="3" placeholder="Bold opening stat\nSplit-screen comparison\nClear final CTA">' + esc(ed.sample_cues) + "</textarea></div>" +
      '<div class="field span-12"><label class="label" for="sk-prompt">Prompt Template (System Instructions)</label><textarea class="input skill-prompt-ta" id="sk-prompt" data-sk="prompt_template" rows="6" placeholder="Describe the editorial voice, story arc, hook rules, narration rhythm and visual style for Gemini…">' + esc(ed.prompt_template) + "</textarea></div>" +
      "</div>" +
      '<p class="form-error hidden" id="skill-editor-error" role="alert"></p>' +
      '<div class="studio-cta-row"><button type="submit" class="btn btn-primary" id="skill-save-btn">' + icon("check") + '<span class="btn-label">' + (isEdit ? "Save skill changes" : "Save skill to skills/") + "</span></button></div>" +
      "</form></section>";

    view.innerHTML = head + uploadCard + editorCard +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Installed skills (' + state.skills.length + ')</h2><p>Built-in styles plus your custom skills saved inside <code>skills/</code>.</p></div></div>' +
      '<div class="skill-mgr-grid">' + listCards + "</div></section>";
  }

  async function handleSkillSave() {
    if (state.submitting.skillSave) { return; }
    const ed = state.skillEditor;
    const errBox = document.getElementById("skill-editor-error");
    const btn = document.getElementById("skill-save-btn");
    if (errBox) { errBox.classList.add("hidden"); }
    const payload = {
      id: ed.editingId || ed.id,
      name: String(ed.name || "").trim(),
      tagline: String(ed.tagline || "").trim(),
      description: String(ed.description || "").trim(),
      aspect_ratio: ed.aspect_ratio || "9:16",
      duration_min: parseInt(ed.duration_min, 10) || 20,
      duration_max: parseInt(ed.duration_max, 10) || 60,
      scenes_min: parseInt(ed.scenes_min, 10) || 4,
      scenes_max: parseInt(ed.scenes_max, 10) || 8,
      accent_color: ed.accent_color || "#DC2626",
      pacing_rules: String(ed.pacing_rules || "").trim(),
      preview_headline: String(ed.preview_headline || "").trim(),
      sample_cues: String(ed.sample_cues || ""),
      prompt_template: String(ed.prompt_template || "").trim(),
      save_format: ed.save_format || "folder"
    };
    if (payload.name.length < 2) {
      if (errBox) { errBox.textContent = "Enter a skill name (at least 2 characters)."; errBox.classList.remove("hidden"); }
      return;
    }
    if (payload.prompt_template.length < 12) {
      if (errBox) { errBox.textContent = "Provide a prompt template of at least 12 characters."; errBox.classList.remove("hidden"); }
      return;
    }
    state.submitting.skillSave = true;
    ui.setBusy(btn, true, "Saving skill…");
    try {
      const res = ed.editingId
        ? await api.updateSkill(ed.editingId, payload)
        : await api.createSkill(payload);
      state.submitting.skillSave = false;
      state.skills = res.skills || state.skills;
      state.selectedSkillId = (res.skill && res.skill.id) || state.selectedSkillId;
      state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
      ui.toast("Skill saved to skills/ and added to the Studio dropdown!", "success", 4200);
      renderSkillsManager();
    } catch (err) {
      state.submitting.skillSave = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (errBox) { errBox.textContent = (err && err.message) || "Could not save skill."; errBox.classList.remove("hidden"); }
    }
  }

  async function handleSkillFileUpload(file) {
    if (!file) { return; }
    try {
      const content = await file.text();
      const res = await api.uploadSkill(file.name, content);
      state.skills = res.skills || state.skills;
      if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
      ui.toast("Imported custom skill: " + ((res.skill && res.skill.name) || file.name), "success", 4200);
      if (state.route.name === "skills") { renderSkillsManager(); }
    } catch (err) {
      handleError(err, "Could not import that skill file.");
    }
  }

  async function handleEditSkill(skillId) {
    try {
      const res = await api.customSkill(skillId);
      const s = res.skill;
      state.skillEditor = {
        editingId: s.id,
        name: s.name || "",
        id: s.id || "",
        tagline: s.tagline || "",
        description: s.description || "",
        aspect_ratio: s.aspect_ratio || "9:16",
        duration_min: (s.duration_range_seconds && s.duration_range_seconds[0]) || 20,
        duration_max: (s.duration_range_seconds && s.duration_range_seconds[1]) || 60,
        scenes_min: (s.scene_count_range && s.scene_count_range[0]) || 4,
        scenes_max: (s.scene_count_range && s.scene_count_range[1]) || 8,
        accent_color: s.accent_color || "#DC2626",
        pacing_rules: s.pacing_rules || "",
        preview_headline: s.preview_headline || "",
        sample_cues: (s.sample_cues || []).join("\n"),
        prompt_template: s.prompt_template || "",
        save_format: s.source_format || "folder"
      };
      renderSkillsManager();
      scrollTop();
    } catch (err) {
      handleError(err, "Could not load custom skill for editing.");
    }
  }

  async function handleDeleteSkill(skillId, name) {
    if (!window.confirm('Delete custom skill "' + name + '" from skills/?')) { return; }
    try {
      const res = await api.deleteSkill(skillId);
      state.skills = res.skills || [];
      if (state.selectedSkillId === skillId) { state.selectedSkillId = state.skills.length ? state.skills[0].id : null; }
      if (state.skillEditor.editingId === skillId) { state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR); }
      ui.toast("Deleted skill " + name + ".", "info", 3200);
      renderSkillsManager();
    } catch (err) {
      handleError(err, "Could not delete skill.");
    }
  }

  /* ── Projects list ────────────────────────────────────────────────────── */

  function projectRowHtml(p) {
    const cover = '<img src="/api/skill-previews/' + encodeURIComponent(p.skill_id) + '.png" alt="" loading="lazy">';
    return '<button type="button" class="project-row" data-action="open-project" data-id="' + p.id + '">' +
      '<span class="project-cover">' + cover + "</span>" +
      '<span class="project-main">' +
      '<span class="project-title">' + esc(p.title) + "</span>" +
      '<span class="project-meta"><span>' + esc(p.skill_name) + '</span><span class="sep"></span><span>' + esc(p.language) + '</span><span class="sep"></span><span>' + esc(ui.alertLabel(p.alert_method)) + "</span>" +
      (p.has_audio ? '<span class="sep"></span><span class="proj-sound">' + icon("volume") + " Voice-over + music</span>" : "") +
      '<span class="sep"></span><span>Updated ' + esc(ui.timeAgo(p.updated_at)) + "</span></span>" +
      "</span>" +
      '<span class="project-side">' + ui.statusPill(p.status) + '<span class="project-ver">' + (p.version > 0 ? "v" + p.version : "") + "</span></span>" +
      '<span class="project-go">' + icon("chevronRight") + "</span>" +
      "</button>";
  }

  function renderProjects() {
    const view = document.getElementById("view-projects");
    const list = state.projects || [];
    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">Projects</p>
          <h1 class="view-title">Your projects</h1>
          <p class="view-sub">Every draft, revision and final package you create, newest first. Open one to preview it, request changes or approve &amp; package.</p>
        </div>
        <div class="view-actions">
          <a class="btn btn-primary" href="#/studio">${icon("plus")}<span class="btn-label">New draft</span></a>
        </div>
      </div>`;
    if (!list.length) {
      view.innerHTML = head +
        '<div class="empty-state"><div class="empty-mark">' + icon("folder") + "</div>" +
        "<h3>Nothing on the desk yet.</h3>" +
        "<p>Pick a video style, type a topic, and RePlace will write, render and package your first reel — all on this PC.</p>" +
        '<a class="btn btn-primary" href="#/studio">' + icon("sparkles") + '<span class="btn-label">Choose a video type</span></a></div>';
      return;
    }
    view.innerHTML = head + '<div class="project-list">' + list.map(projectRowHtml).join("") + "</div>";
  }

  async function loadProjectsView() {
    try {
      const res = await api.projects();
      if (state.route.name !== "projects") { return; }
      state.projects = res.projects || [];
      renderProjects();
      if (state.projects.some(function (p) { return ui.isActive(p.status); })) {
        scheduleProjectsPoll();
      }
    } catch (err) {
      handleError(err, "Could not load your projects.");
    }
  }

  function scheduleProjectsPoll() {
    clearTimeout(state.timers.projects);
    state.timers.projects = setTimeout(async function () {
      if (state.route.name !== "projects") { return; }
      let next = null;
      try {
        const res = await api.projects();
        next = res.projects || [];
      } catch (err) {
        if (err && err.status === 401) { expireSession(); return; }
      }
      if (state.route.name !== "projects") { return; }
      if (next) {
        const key = function (p) { return p.id + ":" + p.status + ":" + p.version + ":" + p.updated_at; };
        if (next.map(key).join("|") !== state.projects.map(key).join("|")) {
          state.projects = next;
          renderProjects();
          loadNotifications();
        } else {
          state.projects = next;
        }
      }
      if (state.projects.some(function (p) { return ui.isActive(p.status); })) {
        scheduleProjectsPoll();
      }
    }, 3000);
  }

  /* ── Project detail ───────────────────────────────────────────────────── */

  function projectKey(p) {
    const queueKey = (p.queue || []).map(function (q) { return q.status + ":" + (q.remote_id || ""); }).join(",");
    const media = p.media || {};
    const audioKey = p.audio ? (p.audio.has_audio ? "sound" : "silent") + ":" + (p.audio.narration_source || "") + ":" + (p.audio.voice || "") : "";
    return [p.status, p.version, p.error || "", media.video_url || "", media.thumbnail_url || "", p.seo ? "1" : "0", audioKey, queueKey].join("|");
  }

  async function loadProjectView(id) {
    try {
      const p = await api.project(id);
      if (state.route.name !== "project" || state.route.id !== id) { return; }
      state.project = p;
      state.projectVersion = null;
      state.lastProjectKey = projectKey(p);
      state.feedbackDraft = "";
      renderProject();
      if (ui.isActive(p.status)) { scheduleProjectPoll(); }
    } catch (err) {
      if (err && err.status === 404) {
        ui.toast("That project no longer exists.", "error");
        navigate("projects");
        return;
      }
      handleError(err, "Could not open this project.");
    }
  }

  function scheduleProjectPoll() {
    clearTimeout(state.timers.project);
    state.timers.project = setTimeout(async function () {
      if (state.route.name !== "project" || !state.project) { return; }
      const id = state.project.id;
      let fresh = null;
      try {
        fresh = await api.project(id);
      } catch (err) {
        if (err && err.status === 401) { expireSession(); return; }
        if (state.route.name === "project" && state.project && state.project.id === id) { scheduleProjectPoll(); }
        return;
      }
      if (state.route.name !== "project" || !state.project || state.project.id !== id) { return; }
      const prev = state.project;
      const key = projectKey(fresh);
      if (key !== state.lastProjectKey) {
        state.lastProjectKey = key;
        if (state.projectVersion !== null && state.projectVersion === prev.version) { state.projectVersion = null; }
        state.project = fresh;
        renderProject();
        if (prev.status !== fresh.status) {
          if (fresh.status === "draft_ready") {
            ui.toast("Draft v" + fresh.version + " is ready — video + audio attached. Unmute to hear it.", "success", 5000);
          } else if (fresh.status === "packaged") {
            ui.toast("Final package ready — video + audio, SEO copy, thumbnail and tracker row saved.", "success", 5000);
          } else if (fresh.status === "failed") {
            ui.toast("The pipeline stopped — read the note and retry.", "error", 5500);
          }
          loadNotifications();
        }
      }
      if (state.project && ui.isActive(state.project.status)) { scheduleProjectPoll(); }
    }, 2500);
  }

  /* ── Audio metadata helpers ───────────────────────────────────────────── */

  function audioInfo(p, version) {
    const v = Number(version) || 0;
    const latest = Number(p.version) || 0;
    const row = (p.versions || []).filter(function (item) { return Number(item.version) === v; })[0];
    if (row && row.audio && (v !== latest || !p.audio)) { return row.audio; }
    if (v === latest && p.audio) { return p.audio; }
    return row && row.audio ? row.audio : null;
  }

  function audioKindLabel(a) {
    if (a.narration && a.music) { return "Voice-over + music"; }
    if (a.narration) { return "Voice-over"; }
    if (a.music) { return "Music bed"; }
    return "Audio";
  }

  function audioDetails(a) {
    const parts = [];
    if (a.narration) {
      const narrated = Number(a.scenes_narrated) || 0;
      const total = Number(a.scenes_total) || 0;
      let line = "Voice-over";
      if (a.voice) { line += " by " + a.voice; }
      if (total > 0) { line += " (" + narrated + " of " + total + " scenes)"; }
      parts.push(line);
    }
    if (a.music) { parts.push("Music: " + (a.music_label || a.music_style || "original bed")); }
    return parts.join(" · ");
  }

  function audioStripHtml(a) {
    if (!a) { return ""; }
    if (a.has_audio) {
      return '<div class="audio-strip"><span class="pill pill-red">' + icon("volume") + " " + esc(audioKindLabel(a)) + '</span>' +
        '<span class="audio-desc">' + esc(audioDetails(a)) + "</span></div>";
    }
    if (a.reason) {
      return '<div class="audio-strip"><span class="pill pill-slate">' + icon("volume") + ' Silent cut</span><span class="audio-desc">' + esc(a.reason) + "</span></div>";
    }
    return "";
  }

  function progressMeta(p) {
    const v = p.version || 0;
    switch (p.status) {
      case "queued": return { title: "Queued", sub: "Your draft is next in line on this PC." };
      case "generating": return { title: "Gemini is writing the storyboard", sub: "Structuring the hook, scenes and a speakable takeaway for your topic." };
      case "rendering": return { title: "Rendering Draft v" + Math.max(1, v) + " with audio", sub: "Adding voice-over and a music bed, then encoding the 1080×1920 MP4. Video + audio land together — this usually takes 1–3 minutes." };
      case "revising": return { title: "Gemini is applying your notes", sub: "Rewriting the storyboard for Draft v" + Math.max(1, v) + "." };
      case "packaging": return { title: "Packaging your final cut", sub: "Writing SEO copy, drawing the 4:5 thumbnail, logging the tracker row and queueing scheduled uploads." };
      default: return { title: "Working…", sub: "Hang tight." };
    }
  }

  function progressSteps(p) {
    const s = p.status;
    if (s === "packaging") {
      return [
        { label: "Storyboard, audio & render", state: "done" },
        { label: "SEO copy & 4:5 thumbnail", state: "now" },
        { label: "Tracker row & queue", state: "todo" }
      ];
    }
    if (s === "rendering") {
      return [
        { label: "Storyboard written", state: "done" },
        { label: "Voice-over + music + 1080×1920 MP4", state: "now" },
        { label: "Draft ready", state: "todo" }
      ];
    }
    if (s === "revising") {
      return [
        { label: "Gemini revising the storyboard", state: "now" },
        { label: "Fresh voice-over + music + MP4", state: "todo" },
        { label: "Draft ready", state: "todo" }
      ];
    }
    return [
      { label: "Gemini writing the storyboard", state: "now" },
      { label: "Voice-over + music + 1080×1920 MP4", state: "todo" },
      { label: "Draft ready", state: "todo" }
    ];
  }

  function progressCardHtml(p) {
    const meta = progressMeta(p);
    const steps = progressSteps(p).map(function (st, idx) {
      return '<div class="step-item ' + st.state + '"><span class="step-dot" aria-hidden="true">' + (st.state === "done" ? icon("check") : idx + 1) + "</span><span>" + esc(st.label) + "</span></div>";
    }).join("");
    return '<section class="card progress-card" role="status" aria-live="polite">' +
      '<div class="progress-top"><span class="spinner" aria-hidden="true"></span><div><div class="progress-title">' + esc(meta.title) + '</div><div class="progress-sub">' + esc(meta.sub) + "</div></div></div>" +
      '<div class="steps">' + steps + "</div></section>";
  }

  function errorCardHtml(p) {
    return '<section class="error-card">' +
      "<h3>The run stopped before finishing</h3>" +
      "<p>" + esc(p.error || "Something went wrong while building this project.") + "</p>" +
      '<button class="btn btn-dark btn-sm" type="button" data-action="retry-project">' + icon("refresh") + '<span class="btn-label">Retry draft generation</span></button>' +
      "</section>";
  }

  function copyBlockHtml(label, text, regKey, extraClass) {
    state.copyRegistry[regKey] = String(text || "");
    return '<div class="copy-block">' +
      '<div class="copy-top"><span class="label">' + esc(label) + '</span><button type="button" class="copy-btn" data-action="copy-reg" data-reg="' + esc(regKey) + '">' + icon("copy") + "Copy</button></div>" +
      '<p class="copy-text ' + (extraClass || "") + '">' + esc(text || "") + "</p></div>";
  }

  function packageCardHtml(p) {
    const seo = p.seo;
    const media = p.media || {};
    if (!seo || !media.thumbnail_url) { return ""; }
    const pkgAudio = audioInfo(p, p.version);
    const tags = Array.isArray(seo.tags) ? seo.tags : [];
    state.copyRegistry["seo_title"] = String(seo.seo_title || "");
    state.copyRegistry["caption"] = String(seo.caption || "");
    state.copyRegistry["description"] = String(seo.description || "");
    state.copyRegistry["tags"] = tags.map(function (t) { return "#" + String(t).replace(/^#+/, ""); }).join(" ");

    const meta = state.connectionsMeta || {};
    const igNote = meta.public_media_base_url_configured ? "" :
      '<div class="alert alert-warn pkg-note">' + icon("info") +
      "<div><strong>Posting to Instagram?</strong> Automated Reels publishing needs <code>PUBLIC_MEDIA_BASE_URL</code> pointing at a public HTTPS copy of your <code>videos/</code> folder. Without it, use <strong>Copy-Paste &amp; Save</strong>: download the <code>.mp4</code> and thumbnail, press Copy on the caption above, and upload from the Instagram app in under a minute.</div></div>";

    const queue = p.queue || [];
    const queueHtml = queue.length ? '<div class="queue-mini">' +
      '<p class="label">Scheduled uploads</p>' +
      queue.map(function (q) {
        return '<div class="queue-mini-row">' +
          '<span class="pill pill-ink">' + esc(ui.platformLabel(q.platform)) + "</span>" +
          '<span class="qm-name">' + esc(q.connection_name || "Connected account") + "</span>" +
          ui.publishPill(q.status) +
          '<span class="qm-time">' + esc(ui.fmtShort(q.scheduled_at)) + "</span>" +
          (q.last_error ? '<span class="qm-err">' + esc(q.last_error) + "</span>" : "") +
          "</div>";
      }).join("") + "</div>" : "";

    return '<section class="card package-card">' +
      '<div class="card-head">' +
      '<div><p class="eyebrow">Final package · v' + p.version + '</p><h3 class="card-title">Approved &amp; packaged</h3>' +
      "<p>Saved under <code>videos/" + esc(p.skill_id) + "/…</code> and logged as a row in <code>content_tracker.xlsx</code>.</p></div>" +
      '<div class="pkg-head-side">' +
      (pkgAudio && pkgAudio.has_audio ? '<span class="pill pill-red">' + icon("volume") + " " + esc(audioKindLabel(pkgAudio)) + "</span>" : "") +
      '<span class="pill pill-green"><span class="dot"></span>Ready to publish</span></div>' +
      "</div>" +
      '<div class="package-grid">' +
      '<div class="thumb-wrap">' +
      '<img class="thumb-img" src="' + esc(media.thumbnail_url) + '" alt="4:5 thumbnail with the headline: ' + esc(seo.thumbnail_headline || "") + '">' +
      '<div class="thumb-meta">4:5 thumbnail · 1080×1350</div>' +
      '<a class="btn btn-soft btn-sm" href="/api/projects/' + p.id + '/media/thumbnail?download=1" download>' + icon("download") + '<span class="btn-label">Thumbnail PNG</span></a>' +
      "</div>" +
      '<div class="copy-stack">' +
      copyBlockHtml("SEO title", seo.seo_title, "seo_title", "title-text") +
      copyBlockHtml("Caption", seo.caption, "caption") +
      copyBlockHtml("Description", seo.description, "description") +
      '<div class="copy-block">' +
      '<div class="copy-top"><span class="label">Tags · ' + tags.length + '</span><button type="button" class="copy-btn" data-action="copy-reg" data-reg="tags">' + icon("copy") + "Copy</button></div>" +
      '<div class="tag-row">' + tags.map(function (t) { return '<span class="tag-chip">#' + esc(String(t).replace(/^#+/, "")) + "</span>"; }).join("") + "</div>" +
      "</div>" +
      "</div>" +
      "</div>" +
      (pkgAudio && pkgAudio.has_audio ? audioStripHtml(pkgAudio) : "") +
      '<div class="download-row">' +
      '<a class="btn btn-primary btn-sm" href="' + esc(media.video_url || "#") + '&download=1" download>' + icon("download") + '<span class="btn-label">' + (pkgAudio && pkgAudio.has_audio ? "Download .mp4 with audio" : "Download .mp4") + "</span></a>" +
      '<a class="btn btn-ghost btn-sm" href="/api/projects/' + p.id + '/media/thumbnail?download=1" download>' + icon("image") + '<span class="btn-label">Download thumbnail</span></a>' +
      (media.tracker_url ? '<a class="btn btn-ghost btn-sm" href="/api/tracker.xlsx" download>' + icon("table") + '<span class="btn-label">content_tracker.xlsx</span></a>' : "") +
      "</div>" +
      igNote + queueHtml +
      "</section>";
  }

  function feedbackCardHtml(p) {
    const canRevise = p.status === "draft_ready" || p.status === "packaged";
    const canApprove = p.status === "draft_ready";
    const nextV = (p.version || 0) + 1;
    let hint;
    if (canRevise) {
      hint = p.status === "packaged"
        ? "Sending a note reopens the loop: Gemini revises, RePlace adds fresh voice-over + music and renders Draft v" + nextV + ", and your next approval replaces this package."
        : "Saved with Draft v" + nextV + ". Video + audio render together in 1–3 minutes.";
    } else if (p.status === "failed") {
      hint = "Retry the failed run before sending feedback.";
    } else {
      hint = "Feedback unlocks as soon as this run finishes.";
    }
    return '<section class="card feedback-card">' +
      '<div class="card-head"><div><p class="eyebrow muted">Feedback loop</p><h3 class="card-title">Not quite right? Ask for a change.</h3>' +
      "<p>Describe what to fix or sharpen. Gemini rewrites the storyboard, then RePlace renders Draft v" + nextV + " with fresh voice-over + music on this PC. Happy with it? Final approve &amp; package it.</p></div></div>" +
      '<form id="feedback-form" novalidate>' +
      '<label class="label" for="feedback-input">Notes for Gemini</label>' +
      '<textarea class="input" id="feedback-input" maxlength="1500" placeholder="e.g. Make the hook punchier, cut scene 3, add a surprising stat in scene 2, keep the ending." data-feedback="1"' + (canRevise ? "" : " disabled") + ">" + esc(state.feedbackDraft) + "</textarea>" +
      '<div class="feedback-actions">' +
      '<span class="hint">' + esc(hint) + "</span>" +
      '<div class="btn-row">' +
      '<button class="btn btn-ghost" id="revise-btn" type="submit"' + (canRevise ? "" : " disabled") + ">" + icon("refresh") + '<span class="btn-label">Re-render video + audio · v' + nextV + "</span></button>" +
      (canApprove ? '<button class="btn btn-primary" id="approve-btn" type="button" data-action="approve-project">' + icon("check") + '<span class="btn-label">Final approve &amp; package</span></button>' : "") +
      "</div></div>" +
      '<p class="form-error hidden" id="feedback-error" role="alert"></p>' +
      "</form></section>";
  }

  function storyboardHtml(p) {
    const script = p.script;
    if (!script || !Array.isArray(script.scenes) || !script.scenes.length) {
      if (p.status === "failed") { return ""; }
      return '<section class="card card-pad section"><p class="eyebrow muted">Storyboard</p>' +
        '<h3 class="card-title">The scene breakdown will appear here.</h3>' +
        '<p class="view-sub">Gemini is writing it right now — scenes show up as soon as the draft is stored.</p></section>';
    }
    const scenes = script.scenes;
    const latest = p.version || 0;
    const total = scenes.reduce(function (sum, s) { return sum + (Number(s.duration_seconds) || 0); }, 0);
    const storyAudio = p.audio && p.audio.has_audio ? p.audio : null;
    const audioLine = storyAudio
      ? '<p class="story-audio">' + icon("volume") + "<span>" + esc(audioDetails(storyAudio)) + ". Mixed into the .mp4 as AAC audio — unmute the player to hear it.</span></p>"
      : "";
    const beats = (script.hook || script.cta) ? '<div class="story-beats">' +
      (script.hook ? '<div class="story-beat"><span class="label">Opening hook</span><p>' + esc(script.hook) + "</p></div>" : "") +
      (script.cta ? '<div class="story-beat"><span class="label">Closing call-to-action</span><p>' + esc(script.cta) + "</p></div>" : "") +
      "</div>" : "";
    const scenesHtml = scenes.map(function (scene, idx) {
      const n = String(scene.index || idx + 1).padStart(2, "0");
      const dur = Number(scene.duration_seconds) || 0;
      return '<article class="scene-card">' +
        '<div class="scene-no" aria-hidden="true">' + n + "</div>" +
        '<div class="scene-body">' +
        '<div class="scene-top"><span class="scene-badge">' + esc(scene.badge || "Scene " + (idx + 1)) + '</span><span class="scene-dur">' + (dur ? (Math.round(dur * 10) / 10) + "s" : "") + "</span></div>" +
        '<h4 class="scene-headline">' + esc(scene.headline || "") + "</h4>" +
        (scene.narration ? '<p class="scene-narration">' + esc(scene.narration) + "</p>" : "") +
        (scene.caption ? '<p class="scene-caption">' + "\u201C" + esc(scene.caption) + "\u201D</p>" : "") +
        (scene.visual_cue ? '<p class="scene-cue">' + icon("wand") + "<span>" + esc(scene.visual_cue) + "</span></p>" : "") +
        "</div></article>";
    }).join("");
    const log = (p.feedback_log || []).slice().reverse().map(function (item) {
      return '<div class="fb-item"><span class="fb-ver">v' + esc(item.version) + '</span><span class="fb-text">' + esc(item.feedback || "") + '</span><span class="fb-date">' + esc(ui.timeAgo(item.created_at)) + "</span></div>";
    }).join("");
    return '<section class="card storyboard-card section">' +
      '<div class="card-head">' +
      '<div><p class="eyebrow muted">Storyboard · Draft v' + latest + '</p><h3 class="card-title">' + esc(script.title || p.title) + "</h3>" +
      "<p>" + scenes.length + " scenes · about " + Math.round(total) + " seconds · 9:16 (1080×1920)</p></div>" +
      '<span class="pill pill-gold">' + icon("film") + " " + scenes.length + " scenes</span>" +
      "</div>" + audioLine + beats +
      '<div class="scene-list">' + scenesHtml + "</div>" +
      (log ? '<div class="feedback-log"><h4>Feedback history</h4>' + log + "</div>" : "") +
      "</section>";
  }

  function renderProject() {
    const view = document.getElementById("view-project");
    const p = state.project;
    if (!p) { view.innerHTML = ""; return; }
    setTopbar("Project", p.title);
    const latest = p.version || 0;
    const shown = state.projectVersion && state.projectVersion <= latest ? state.projectVersion : latest;
    const media = p.media || {};
    const versions = (p.versions || []).slice().sort(function (a, b) { return a.version - b.version; });
    let videoSrc = media.video_url || "";
    if (shown !== latest) {
      const row = versions.filter(function (v) { return v.version === shown; })[0];
      videoSrc = row && row.video_url ? row.video_url : "";
    }
    const active = ui.isActive(p.status);
    const shownAudio = audioInfo(p, shown);
    const latestAudio = audioInfo(p, latest);
    const hasSound = !!(shownAudio && shownAudio.has_audio);
    const soundPill = latestAudio && latestAudio.has_audio
      ? '<span class="pill pill-red">' + icon("volume") + " " + esc(audioKindLabel(latestAudio)) + "</span>"
      : "";

    const headHtml =
      '<a class="back-link" href="#/projects">' + icon("arrowLeft") + " All projects</a>" +
      '<div class="project-head">' +
      '<div class="project-head-main">' +
      '<p class="eyebrow">' + esc(p.skill_name) + " · Draft desk</p>" +
      '<h1 class="project-h1">' + esc(p.title) + "</h1>" +
      '<div class="project-pills">' +
      ui.statusPill(p.status) +
      '<span class="pill pill-slate">v' + latest + "</span>" +
      soundPill +
      '<span class="pill pill-slate">' + esc(p.language) + "</span>" +
      '<span class="pill pill-slate">' + esc(ui.alertLabel(p.alert_method)) + "</span>" +
      (p.reference_url ? '<a class="pill pill-link" href="' + esc(p.reference_url) + '" target="_blank" rel="noopener noreferrer">' + icon("link") + " Reference page</a>" : "") +
      "</div></div>" +
      '<div class="project-head-actions">' +
      (p.status === "packaged" && videoSrc ? '<a class="btn btn-primary btn-sm" href="' + esc(videoSrc) + '&download=1" download>' + icon("download") + '<span class="btn-label">' + (hasSound ? "Download .mp4 with audio" : "Download .mp4") + '</span></a>' : "") +
      (!active ? '<button class="btn btn-danger btn-sm" type="button" data-action="delete-project">' + icon("trash") + '<span class="btn-label">Delete</span></button>' : "") +
      "</div></div>";

    let frame;
    let previewNote;
    if (videoSrc) {
      const posterAttr = media.thumbnail_url ? ' poster="' + esc(media.thumbnail_url + "&t=" + Date.now()) + '"' : "";
      const soundHint = hasSound ? '<span class="sound-hint">' + icon("volume") + " Unmute for sound</span>" : "";
      frame = '<video controls playsinline autoplay muted loop preload="metadata" title="Preview — unmute to hear the voice-over and music"' + posterAttr + ' src="' + esc(videoSrc) + '"></video>' + soundHint;
      const soundTail = hasSound ? " Voice-over + music are attached — unmute the player to hear it." : "";
      if (shown !== latest) {
        previewNote = "You're previewing Draft v" + shown + ". Switch to v" + latest + " to revise or approve the latest cut." + soundTail;
      } else if (p.status === "packaged") {
        previewNote = "Approved cut · v" + latest + " · 1080×1920 H.264" + (hasSound ? " + AAC audio" : "") + ". The full package sits to the right." + soundTail;
      } else {
        previewNote = "Draft v" + latest + " · 1080×1920 H.264" + (hasSound ? " + AAC audio" : "") + " rendered on this PC. Watch it" + (hasSound ? " with sound" : "") + ", then approve or ask for changes." + soundTail;
      }
    } else if (active) {
      frame = '<div class="video-placeholder"><span class="vp-loader" aria-hidden="true"></span>' +
        '<span class="vp-eyebrow">' + esc(ui.projectStatus(p.status).label) + "</span>" +
        '<span class="vp-title">' + esc(progressMeta(p).title) + "</span>" +
        '<span class="vp-note">RePlace adds voice-over + music and refreshes this page automatically while the pipeline runs.</span></div>';
      previewNote = "No video yet — the draft preview (with sound) appears here as soon as rendering finishes.";
    } else if (p.status === "failed") {
      frame = '<div class="video-placeholder"><span class="vp-eyebrow">Pipeline stopped</span><span class="vp-title">No draft yet</span><span class="vp-note">Read the error note and retry — the storyboard, voice-over and music will be built again.</span></div>';
      previewNote = "The last run stopped before finishing.";
    } else {
      frame = '<div class="video-placeholder"><span class="vp-eyebrow">Awaiting render</span><span class="vp-title">Your reel will appear here</span><span class="vp-note">1080×1920 · H.264 + AAC audio · rendered on this PC.</span></div>';
      previewNote = "No draft rendered yet.";
    }

    const chips = versions.length ? '<div class="version-chips">' + versions.map(function (v) {
      const cls = "version-chip" + (v.version === shown ? " active" : "");
      const tip = v.feedback ? "Draft v" + v.version + " — feedback: " + v.feedback : "Draft v" + v.version;
      return '<button type="button" class="' + cls + '" data-action="show-version" data-version="' + v.version + '" title="' + esc(tip) + '">v' + v.version +
        (v.version === latest ? '<span class="cur" aria-label="latest version">•</span>' : "") + "</button>";
    }).join("") + "</div>" : '<span class="hint">No rendered versions yet</span>';

    const previewCard =
      '<div class="preview-card">' +
      '<div class="video-frame">' + frame + "</div>" +
      (videoSrc ? audioStripHtml(shownAudio) : "") +
      '<div class="preview-foot">' + chips +
      '<div class="preview-foot-btns">' +
      (videoSrc && !hasSound && !active ? '<button type="button" class="btn btn-primary btn-sm" id="attach-audio-btn" data-action="attach-project-audio" data-version="' + shown + '">' + icon("volume") + '<span class="btn-label">Attach audio</span></button>' : "") +
      (videoSrc ? '<a class="btn btn-soft btn-sm" href="' + esc(videoSrc) + '&download=1" download>' + icon("download") + '<span class="btn-label">Download</span></a>' : "") +
      "</div></div></div>" +
      '<div class="preview-note">' + esc(previewNote) + "</div>";

    const stack = [];
    if (p.status === "failed") { stack.push(errorCardHtml(p)); }
    if (active) { stack.push(progressCardHtml(p)); }
    if (p.status === "packaged") { stack.push(packageCardHtml(p)); }
    stack.push(feedbackCardHtml(p));

    view.innerHTML = headHtml +
      '<div class="detail-grid">' +
      '<div class="preview-col">' + previewCard + "</div>" +
      '<div class="detail-stack">' + stack.join("") + "</div>" +
      "</div>" +
      storyboardHtml(p);
  }

  /* ── Connections view ─────────────────────────────────────────────────── */

  function connPill(status) {
    if (status === "connected") { return '<span class="pill pill-green"><span class="dot"></span>Connected</span>'; }
    if (status === "needs_business") { return '<span class="pill pill-amber"><span class="dot"></span>Needs Business account</span>'; }
    return '<span class="pill pill-slate"><span class="dot"></span>' + esc(status || "Unknown") + "</span>";
  }

  function redirectRow(label, value) {
    return '<div class="copy-row"><code>' + esc(value) + "</code>" + copyButtonHtml(value) + "</div>";
  }

  async function loadConnectionsView() {
    try {
      await loadConnectionsCache();
      const alerts = await api.alerts();
      state.alerts = alerts;
      if (state.me) { state.me.alerts = alerts; }
      if (state.route.name !== "connections") { return; }
      renderConnections();
    } catch (err) {
      handleError(err, "Could not load your connections.");
    }
  }

  function youtubeCardHtml() {
    const meta = state.connectionsMeta || {};
    const yt = state.connections.filter(function (c) { return c.provider === "youtube"; })[0];
    let stateHtml;
    if (yt) {
      const bits = [ui.providerLabel(yt.provider)];
      if (yt.external_id) { bits.push("Channel ID " + yt.external_id); }
      stateHtml = '<div class="conn-state ' + (yt.status === "connected" ? "ok" : "warn") + '">' + connPill(yt.status) +
        '<span class="conn-name">' + esc(yt.display_name) + "</span>" +
        '<span class="conn-meta">' + esc(bits.join(" · ")) + "</span></div>";
    } else {
      stateHtml = '<div class="conn-state"><span class="pill pill-slate"><span class="dot"></span>Not connected</span><span>No YouTube channel linked yet.</span></div>';
    }

    let actions = "";
    if (meta.google_configured) {
      if (yt) {
        actions += (yt.meta && yt.meta.channel_url)
          ? '<a class="btn btn-soft btn-sm" href="' + esc(yt.meta.channel_url) + '" target="_blank" rel="noopener noreferrer">' + icon("external") + '<span class="btn-label">Open channel</span></a>'
          : "";
        actions += '<a class="btn btn-ghost btn-sm" href="/api/connect/youtube/start">' + icon("refresh") + '<span class="btn-label">Reconnect</span></a>';
        actions += '<button class="btn btn-danger btn-sm" type="button" data-action="disconnect" data-id="' + yt.id + '" data-name="' + esc(yt.display_name) + '">' + icon("trash") + '<span class="btn-label">Disconnect</span></button>';
      } else {
        actions += '<a class="btn btn-primary" href="/api/connect/youtube/start">' + icon("link") + '<span class="btn-label">Connect YouTube</span></a>';
      }
    } else {
      actions += '<div class="alert alert-warn"><span>Google OAuth isn\'t configured in <code>.env</code> yet — add <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code>, then restart RePlace.</span></div>';
    }

    return '<section class="card account-card">' +
      '<div class="account-top"><span class="provider-mark yt" aria-hidden="true">YT</span><div><h3 class="account-name">YouTube</h3>' +
      '<p class="account-desc">Publishes your approved reels as 1080×1920 Shorts on your own channel through the YouTube Data API.</p></div></div>' +
      stateHtml +
      '<p class="account-note">Scopes: <code>youtube.upload</code> + <code>youtube.readonly</code>, kept separate from your RePlace sign-in. Default upload privacy: <strong>' + esc("private") + '</strong> (set <code>YOUTUBE_PRIVACY</code> in <code>.env</code> to change).</p>' +
      '<div class="account-actions">' + actions + "</div></section>";
  }

  function metaCardHtml() {
    const meta = state.connectionsMeta || {};
    const conn = state.connections.filter(function (c) { return c.provider === "meta"; })[0];
    let stateHtml;
    let guidance = "";
    let actions = "";

    if (conn && conn.status === "connected") {
      const bits = ["Instagram Business"];
      if (conn.meta && conn.meta.page_name) { bits.push("Page: " + conn.meta.page_name); }
      stateHtml = '<div class="conn-state ok">' + connPill(conn.status) +
        '<span class="conn-name">' + esc(conn.display_name) + "</span>" +
        '<span class="conn-meta">' + esc(bits.join(" · ")) + "</span></div>";
    } else if (conn && conn.status === "needs_business") {
      const reason = conn.meta && conn.meta.reason;
      stateHtml = '<div class="conn-state warn">' + connPill(conn.status) +
        '<span class="conn-name">' + esc(conn.display_name || "Instagram account") + "</span></div>";
      guidance = '<div class="guidance"><strong>Almost there — Instagram needs a professional account linked to a Page.</strong>' +
        "<p>Automated Reels publishing only works for Instagram <strong>Business</strong> or <strong>Creator</strong> accounts linked to a Facebook Page. " +
        (reason === "no_instagram_business_account"
          ? "We couldn't find a Facebook Page with a linked Instagram account on that login."
          : "We couldn't verify a professional account type yet.") + "</p>" +
        "<ol><li>In the Instagram app: <strong>Settings → Account type</strong> → switch to <strong>Business</strong> or <strong>Creator</strong> (free).</li>" +
        "<li>Link it to a Facebook Page you manage.</li>" +
        "<li>Come back and press <strong>Reconnect Instagram</strong>.</li></ol>" +
        "<p>Until then, use <strong>Copy-Paste &amp; Save</strong> from any packaged project: download the <code>.mp4</code> and thumbnail, copy the caption, and post from the Instagram app in under a minute.</p></div>";
    } else {
      stateHtml = '<div class="conn-state"><span class="pill pill-slate"><span class="dot"></span>Not connected</span><span>No Instagram Business account linked yet.</span></div>';
    }

    if (meta.meta_configured) {
      if (conn && conn.status === "connected") {
        const uname = conn.meta && conn.meta.username;
        if (uname) {
          actions += '<a class="btn btn-soft btn-sm" href="https://www.instagram.com/' + encodeURIComponent(uname) + '/" target="_blank" rel="noopener noreferrer">' + icon("external") + '<span class="btn-label">Open Instagram</span></a>';
        }
        actions += '<a class="btn btn-ghost btn-sm" href="/api/connect/meta/start">' + icon("refresh") + '<span class="btn-label">Reconnect</span></a>';
        actions += '<button class="btn btn-danger btn-sm" type="button" data-action="disconnect" data-id="' + conn.id + '" data-name="' + esc(conn.display_name) + '">' + icon("trash") + '<span class="btn-label">Disconnect</span></button>';
      } else if (conn && conn.status === "needs_business") {
        actions += '<a class="btn btn-primary btn-sm" href="/api/connect/meta/start">' + icon("refresh") + '<span class="btn-label">Reconnect Instagram</span></a>';
        actions += '<button class="btn btn-danger btn-sm" type="button" data-action="disconnect" data-id="' + conn.id + '" data-name="' + esc(conn.display_name) + '">' + icon("trash") + '<span class="btn-label">Remove</span></button>';
      } else {
        actions += '<a class="btn btn-primary" href="/api/connect/meta/start">' + icon("link") + '<span class="btn-label">Connect Instagram</span></a>';
      }
    } else {
      actions += '<div class="alert alert-warn"><span>Meta app credentials aren\'t configured in <code>.env</code> yet — add <code>META_APP_ID</code> and <code>META_APP_SECRET</code>, then restart RePlace. Instagram still works with Copy-Paste &amp; Save.</span></div>';
    }

    const modeNote = meta.public_media_base_url_configured
      ? '<p class="account-note">' + icon("check") + ' <strong>Automated Reels enabled</strong> — <code>PUBLIC_MEDIA_BASE_URL</code> is set, so queued Instagram uploads can fetch the <code>.mp4</code>.</p>'
      : '<p class="account-note">Automated Instagram uploads need <code>PUBLIC_MEDIA_BASE_URL</code> in <code>.env</code> (a public HTTPS base serving your <code>videos/</code> folder). Without it, packaged projects keep the one-tap <strong>Copy-Paste &amp; Save</strong> flow.</p>';

    return '<section class="card account-card">' +
      '<div class="account-top"><span class="provider-mark ig" aria-hidden="true">IG</span><div><h3 class="account-name">Instagram</h3>' +
      '<p class="account-desc">Connects an Instagram Business or Creator account linked to a Facebook Page through the Meta Graph API.</p></div></div>' +
      stateHtml + guidance + modeNote +
      '<div class="account-actions">' + actions + "</div></section>";
  }

  function setupDetailsHtml() {
    const base = (state.me && state.me.app_base_url) || "http://127.0.0.1:8000";
    return '<details class="setup-details"><summary><span>OAuth redirect URIs &amp; scopes reference</span>' + icon("chevronRight") + "</summary>" +
      '<div class="setup-body">' +
      "<p>Register these exact values in your Google Cloud and Meta dashboards. They follow <code>APP_BASE_URL</code> in <code>.env</code> (" + esc(base) + ").</p>" +
      "<h4>Google OAuth 2.0 client · Web application</h4>" +
      redirectRow("Sign-in callback", base + "/api/auth/google/callback") +
      redirectRow("YouTube connect callback", base + "/api/connect/youtube/callback") +
      "<p>Sign-in scopes: <code>openid email profile</code>. YouTube connect scopes: <code>youtube.upload</code> and <code>youtube.readonly</code>. Enable <strong>YouTube Data API v3</strong> in the same Google Cloud project.</p>" +
      "<h4>Meta (Facebook) app</h4>" +
      redirectRow("Instagram connect callback", base + "/api/connect/meta/callback") +
      "<p>Scopes: <code>instagram_basic</code>, <code>instagram_content_publish</code>, <code>pages_show_list</code>. Use a Business app with a linked Facebook Page.</p>" +
      "<h4>After changing .env</h4><p>Restart <code>scripts/start.bat</code> (Windows) or <code>scripts/start.sh</code> (macOS / Linux), then reload this page.</p>" +
      "</div></details>";
  }

  function smtpCardHtml() {
    const smtp = (state.alerts && state.alerts.smtp) || {};
    const configured = !!smtp.configured;
    return '<section class="card alert-card">' +
      '<div class="card-head">' +
      '<div class="account-top"><span class="provider-mark alert" aria-hidden="true">' + icon("mail") + '</span><div><h3 class="account-name">Email alerts</h3><p class="account-desc">RePlace emails you when a draft or final package is ready. Works with any SMTP inbox.</p></div></div>' +
      '<span class="pill ' + (configured ? "pill-green" : "pill-slate") + '"><span class="dot"></span>' + (configured ? "Configured" : "Not set") + "</span>" +
      "</div>" +
      '<form id="smtp-form" novalidate>' +
      '<div class="field-row">' +
      '<div class="field"><label class="label" for="smtp-host">SMTP host</label><input class="input" id="smtp-host" name="host" type="text" placeholder="smtp.gmail.com" value="' + esc(smtp.host || "") + '" autocomplete="off" spellcheck="false"></div>' +
      '<div class="field"><label class="label" for="smtp-port">Port</label><input class="input" id="smtp-port" name="port" type="number" min="1" max="65535" value="' + esc(smtp.port || 465) + '"></div>' +
      "</div>" +
      '<div class="field"><label class="label" for="smtp-security">Encryption</label><select class="input" id="smtp-security" name="security">' +
      '<option value="ssl"' + ((smtp.security || "ssl") === "ssl" ? " selected" : "") + ">SSL / TLS (usually port 465)</option>" +
      '<option value="starttls"' + (smtp.security === "starttls" ? " selected" : "") + ">STARTTLS (usually port 587)</option>" +
      '<option value="none"' + (smtp.security === "none" ? " selected" : "") + ">None (local relay only)</option>" +
      "</select></div>" +
      '<div class="field-row">' +
      '<div class="field"><label class="label" for="smtp-username">Username <span class="opt">· optional</span></label><input class="input" id="smtp-username" name="username" type="text" placeholder="you@gmail.com" value="' + esc(smtp.username || "") + '" autocomplete="off" spellcheck="false"></div>' +
      '<div class="field"><label class="label" for="smtp-password">Password / app password</label><input class="input" id="smtp-password" name="password" type="password" placeholder="' + (smtp.has_password ? "Saved — leave blank to keep" : "App password") + '" autocomplete="new-password"></div>' +
      "</div>" +
      '<div class="field-row">' +
      '<div class="field"><label class="label" for="smtp-from">From address</label><input class="input" id="smtp-from" name="from_addr" type="email" placeholder="you@gmail.com" value="' + esc(smtp.from_addr || "") + '" autocomplete="off"></div>' +
      '<div class="field"><label class="label" for="smtp-to">Send alerts to</label><input class="input" id="smtp-to" name="to_addr" type="email" placeholder="you@example.com" value="' + esc(smtp.to_addr || "") + '" autocomplete="off"></div>' +
      "</div>" +
      '<p class="form-error hidden" id="smtp-error" role="alert"></p>' +
      '<div class="alert-foot">' +
      '<button class="btn btn-primary btn-sm" type="submit" id="smtp-save"><span class="btn-label">Save SMTP settings</span></button>' +
      '<button class="btn btn-ghost btn-sm" type="button" data-action="test-alert" data-channel="email"' + (configured ? "" : " disabled") + ">" + icon("send") + '<span class="btn-label">Send test email</span></button>' +
      "</div></form></section>";
  }

  function telegramCardHtml() {
    const tg = (state.alerts && state.alerts.telegram) || {};
    const configured = !!tg.configured;
    return '<section class="card alert-card">' +
      '<div class="card-head">' +
      '<div class="account-top"><span class="provider-mark alert" aria-hidden="true">' + icon("send") + '</span><div><h3 class="account-name">Telegram alerts</h3><p class="account-desc">A Telegram bot messages you when a draft or final package is ready.</p></div></div>' +
      '<span class="pill ' + (configured ? "pill-green" : "pill-slate") + '"><span class="dot"></span>' + (configured ? "Configured" : "Not set") + "</span>" +
      "</div>" +
      '<form id="telegram-form" novalidate>' +
      '<div class="field"><label class="label" for="tg-token">Bot token</label><input class="input" id="tg-token" name="bot_token" type="password" placeholder="' + (tg.has_token ? "Saved — leave blank to keep" : "123456789:AA… from @BotFather") + '" autocomplete="new-password" spellcheck="false"></div>' +
      '<div class="field"><label class="label" for="tg-chat">Chat ID</label><input class="input" id="tg-chat" name="chat_id" type="text" placeholder="123456789 or @yourchannel" value="' + esc(tg.chat_id || "") + '" autocomplete="off" spellcheck="false">' +
      '<p class="hint">Create a bot with <strong>@BotFather</strong>, send it a message, then copy your numeric chat ID — or use <code>@channelname</code> for a channel the bot administers.</p></div>' +
      '<p class="form-error hidden" id="telegram-error" role="alert"></p>' +
      '<div class="alert-foot">' +
      '<button class="btn btn-primary btn-sm" type="submit" id="tg-save"><span class="btn-label">Save Telegram settings</span></button>' +
      '<button class="btn btn-ghost btn-sm" type="button" data-action="test-alert" data-channel="telegram"' + (configured ? "" : " disabled") + ">" + icon("send") + '<span class="btn-label">Send test message</span></button>' +
      "</div></form></section>";
  }

  function renderConnections() {
    const view = document.getElementById("view-connections");
    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">Connections</p>
          <h1 class="view-title">Accounts &amp; alerts</h1>
          <p class="view-sub">Link the channels you publish to, and choose how RePlace taps you on the shoulder when a draft or package is ready. Tokens and passwords are encrypted with AES-256-GCM on this PC and never sent back to the browser.</p>
        </div>
      </div>`;
    view.innerHTML = head +
      '<section aria-label="Publishing accounts">' +
      '<div class="section-head"><div><h2 class="section-title">Publishing accounts</h2><p>Official OAuth only — no password sharing. Your RePlace sign-in stays separate from these connections.</p></div></div>' +
      '<div class="account-grid">' + youtubeCardHtml() + metaCardHtml() + "</div>" +
      setupDetailsHtml() +
      "</section>" +
      '<section class="section" aria-label="Alert channels">' +
      '<div class="section-head"><div><h2 class="section-title">Alert channels</h2><p>In-app notifications are always on. Add Email or Telegram if you want a ping outside the studio.</p></div></div>' +
      '<div class="alert alert-info section-note">' + icon("info") + "<div><strong>In-app alerts are always on.</strong> Draft-ready, package-ready, publish and failure notices collect behind the bell icon in the top bar.</div></div>" +
      '<div class="alert-grid">' + smtpCardHtml() + telegramCardHtml() + "</div>" +
      "</section>";
  }

  function showFormError(id, message) {
    const el = document.getElementById(id);
    if (!el) { return; }
    if (!message) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = message;
    el.classList.remove("hidden");
  }

  async function handleSmtp(form) {
    if (state.submitting.smtp) { return; }
    const btn = document.getElementById("smtp-save");
    const host = form.elements.host.value.trim();
    const port = parseInt(form.elements.port.value, 10);
    const security = form.elements.security.value;
    const username = form.elements.username.value.trim();
    const password = form.elements.password.value;
    const from_addr = form.elements.from_addr.value.trim();
    const to_addr = form.elements.to_addr.value.trim();
    showFormError("smtp-error", "");
    if (!host || /\s/.test(host)) { showFormError("smtp-error", "Enter a valid SMTP host, e.g. smtp.gmail.com."); return; }
    if (!port || port < 1 || port > 65535) { showFormError("smtp-error", "Port must be between 1 and 65535."); return; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(to_addr)) { showFormError("smtp-error", "Enter the email address that should receive alerts."); return; }
    if (from_addr && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(from_addr)) { showFormError("smtp-error", "Enter a valid From address — or leave it blank to use the username."); return; }
    state.submitting.smtp = true;
    ui.setBusy(btn, true, "Saving…");
    try {
      const res = await api.saveSmtp({ host: host, port: port, username: username, password: password, from_addr: from_addr, to_addr: to_addr, security: security });
      state.submitting.smtp = false;
      state.alerts = res;
      if (state.me) { state.me.alerts = res; }
      renderConnections();
      ui.toast("SMTP settings saved — your password is encrypted at rest.", "success");
    } catch (err) {
      state.submitting.smtp = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      showFormError("smtp-error", (err && err.message) || "Could not save SMTP settings.");
    }
  }

  async function handleTelegram(form) {
    if (state.submitting.telegram) { return; }
    const btn = document.getElementById("tg-save");
    const bot_token = form.elements.bot_token.value.trim();
    const chat_id = form.elements.chat_id.value.trim();
    showFormError("telegram-error", "");
    const savedToken = !!(state.alerts && state.alerts.telegram && state.alerts.telegram.has_token);
    if (!bot_token && !savedToken) { showFormError("telegram-error", "Enter your Telegram bot token from @BotFather."); return; }
    if (!/^(-?\d{3,20}|@[A-Za-z0-9_]{4,32})$/.test(chat_id)) { showFormError("telegram-error", "Chat ID should look like 123456789 or @channelname."); return; }
    state.submitting.telegram = true;
    ui.setBusy(btn, true, "Saving…");
    try {
      const res = await api.saveTelegram({ bot_token: bot_token, chat_id: chat_id });
      state.submitting.telegram = false;
      state.alerts = res;
      if (state.me) { state.me.alerts = res; }
      renderConnections();
      ui.toast("Telegram settings saved — your bot token is encrypted at rest.", "success");
    } catch (err) {
      state.submitting.telegram = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      showFormError("telegram-error", (err && err.message) || "Could not save Telegram settings.");
    }
  }

  async function handleTestAlert(btn) {
    const channel = btn.getAttribute("data-channel");
    ui.setBusy(btn, true, "Sending test…");
    try {
      const res = await api.testAlert(channel);
      ui.setBusy(btn, false);
      ui.toast((res && res.message) || "Test alert sent.", "success", 4200);
    } catch (err) {
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "The test alert could not be sent.", "error", 6500);
    }
  }

  async function handleDisconnect(btn) {
    const id = btn.getAttribute("data-id");
    const name = btn.getAttribute("data-name") || "this account";
    if (!window.confirm("Disconnect " + name + "? Scheduled uploads using it will be skipped until you reconnect.")) { return; }
    ui.setBusy(btn, true, "Disconnecting…");
    try {
      await api.deleteConnection(id);
      ui.toast("Disconnected " + name + ".", "info", 3200);
      await loadConnectionsView();
    } catch (err) {
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "Could not disconnect the account.", "error");
    }
  }

  /* ── Schedule view ────────────────────────────────────────────────────── */

  function eligibleConnections(platform) {
    const provider = platform === "instagram" ? "meta" : "youtube";
    return (state.connections || []).filter(function (c) { return c.provider === provider && c.status === "connected"; });
  }

  function normalizeScheduleDraft() {
    const d = state.scheduleDraft;
    const eligible = eligibleConnections(d.platform);
    if (!eligible.some(function (c) { return String(c.id) === String(d.connection_id); })) {
      d.connection_id = eligible.length ? String(eligible[0].id) : "";
    }
  }

  function scheduleFormHtml() {
    const d = state.scheduleDraft;
    const eligible = eligibleConnections(d.platform);
    const skillOptions = (state.skills || []).map(function (s) {
      return '<option value="' + esc(s.id) + '"' + (s.id === d.skill_id ? " selected" : "") + ">" + esc(s.name) + "</option>";
    }).join("");
    const accountOptions = eligible.length
      ? eligible.map(function (c) {
          return '<option value="' + c.id + '"' + (String(c.id) === String(d.connection_id) ? " selected" : "") + ">" + esc(c.display_name || (c.provider === "meta" ? "Instagram account" : "YouTube channel")) + "</option>";
        }).join("")
      : '<option value="">No eligible account connected</option>';
    const accountHint = eligible.length
      ? "Only connected accounts appear here. " + '<a href="#/connections">Manage in Connections</a>'
      : (d.platform === "instagram"
        ? "Connect an eligible Instagram Business/Creator account first — <a href=\"#/connections\">Open Connections</a>."
        : "Connect a YouTube channel first — <a href=\"#/connections\">Open Connections</a>.");
    return '<form id="schedule-form" novalidate>' +
      '<div class="mapping-form">' +
      '<div class="field"><label class="label" for="sch-skill">Video style</label><select class="input" id="sch-skill" data-sch="skill_id">' + skillOptions + "</select></div>" +
      '<div class="field"><label class="label" for="sch-platform">Platform</label><select class="input" id="sch-platform" data-sch="platform">' +
      '<option value="youtube"' + (d.platform === "youtube" ? " selected" : "") + ">YouTube Shorts</option>" +
      '<option value="instagram"' + (d.platform === "instagram" ? " selected" : "") + ">Instagram Reels</option>" +
      "</select></div>" +
      '<div class="field"><label class="label" for="sch-account">Connected account</label><select class="input" id="sch-account" data-sch="connection_id">' + accountOptions + "</select>" +
      '<p class="hint">' + accountHint + "</p></div>" +
      '<div class="field"><label class="label" for="sch-times">Publish times (24h, local)</label><input class="input" id="sch-times" type="text" data-sch="times" placeholder="11:00, 19:00" value="' + esc(d.times) + '" autocomplete="off">' +
      '<p class="hint">Comma-separated, up to six — e.g. 09:00, 13:30, 20:00.</p></div>' +
      '<div class="field mapping-submit"><button class="btn btn-primary" type="submit" id="schedule-btn"' + (eligible.length ? "" : " disabled") + ">" + icon("plus") + '<span class="btn-label">Add mapping</span></button></div>' +
      "</div>" +
      '<p class="form-error hidden" id="schedule-error" role="alert"></p>' +
      "</form>";
  }

  function mappingRowHtml(m) {
    return '<div class="mapping-row">' +
      '<div class="mapping-skill"><strong>' + esc(m.skill_name) + "</strong><span>" + esc(m.skill_id) + "</span></div>" +
      '<div class="mapping-arrow">' + icon("arrowRight") + "</div>" +
      '<div class="mapping-target"><div class="t-name"><span class="pill pill-ink">' + esc(ui.platformLabel(m.platform)) + "</span> " + esc(m.connection_name || "Connected account") + "</div>" +
      '<div class="mapping-times">' + (m.times || []).map(function (t) { return '<span class="time-chip">' + esc(t) + "</span>"; }).join("") + "</div></div>" +
      '<button class="btn btn-danger btn-sm mapping-del" type="button" data-action="delete-schedule" data-id="' + m.id + '" title="Remove this mapping">' + icon("trash") + '<span class="btn-label">Remove</span></button>' +
      "</div>";
  }

  function queueInnerHtml(queue) {
    if (!queue || !queue.length) {
      return '<div class="empty-state"><div class="empty-mark">' + icon("upload") + "</div>" +
        "<h3>The queue is empty.</h3>" +
        "<p>Approve &amp; package a project in a mapped style — its upload will appear here, scheduled for the next publish time.</p></div>";
    }
    const rows = queue.map(function (q) {
      let remote = "";
      if (q.remote_id) {
        remote = q.platform === "youtube"
          ? '<a class="q-link" href="https://youtube.com/shorts/' + encodeURIComponent(q.remote_id) + '" target="_blank" rel="noopener noreferrer">Open Short ↗</a>'
          : '<span class="q-sub">Media ID: ' + esc(q.remote_id) + "</span>";
      }
      const action = q.status === "failed"
        ? '<button class="btn btn-ghost btn-sm" type="button" data-action="retry-job" data-id="' + q.id + '">' + icon("refresh") + '<span class="btn-label">Retry</span></button>'
        : '<span class="q-sub">' + (q.attempts ? "Attempts: " + esc(q.attempts) : "") + "</span>";
      return "<tr>" +
        '<td><button type="button" class="link-btn q-title-link" data-action="open-project" data-id="' + q.project_id + '">' + esc(q.project_title || "Project #" + q.project_id) + "</button></td>" +
        '<td><span class="pill pill-ink">' + esc(ui.platformLabel(q.platform)) + '</span><span class="q-sub">' + esc(q.connection_name || "Connected account") + "</span></td>" +
        '<td><span class="q-time">' + esc(ui.fmtShort(q.scheduled_at)) + "</span></td>" +
        "<td>" + ui.publishPill(q.status) + (q.last_error ? '<span class="q-err">' + esc(q.last_error) + "</span>" : "") + remote + "</td>" +
        "<td>" + action + "</td>" +
        "</tr>";
    }).join("");
    return '<div class="card queue-wrap"><table class="queue-table"><thead><tr><th>Project</th><th>Platform / account</th><th>Scheduled (local)</th><th>Status</th><th>Action</th></tr></thead><tbody>' + rows + "</tbody></table></div>";
  }

  function renderSchedule() {
    const view = document.getElementById("view-schedule");
    const count = state.schedules.length;
    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">Schedule</p>
          <h1 class="view-title">Smart mapping &amp; local queue</h1>
          <p class="view-sub">Map each video style to a connected channel and the local times you publish. New approvals in that style queue themselves automatically.</p>
        </div>
      </div>`;
    const info = '<div class="alert alert-info">' + icon("clock") +
      "<div><strong>Local scheduler — runs only while this PC is on.</strong> If a publish time passes while the computer is asleep or off, the overdue upload is picked up automatically the next time RePlace is running.</div></div>";
    const formCard = '<section class="card card-pad section-card">' +
      '<div class="card-head"><div><p class="eyebrow muted">Topic-to-channel mapping</p><h3 class="card-title">Map a video style to a channel</h3>' +
      "<p>When you approve &amp; package a project in a mapped style, RePlace schedules its upload for the next publish time below (your local timezone).</p></div></div>" +
      '<div id="schedule-form-slot">' + scheduleFormHtml() + "</div></section>";
    const mappingHtml = count
      ? '<div class="mapping-list">' + state.schedules.map(mappingRowHtml).join("") + "</div>"
      : '<div class="empty-state"><div class="empty-mark">' + icon("calendar") + "</div><h3>No mappings yet.</h3><p>Pick a style, a platform and a connected account above. RePlace will queue each new approved project for the next publish time.</p></div>";
    view.innerHTML = head + info + formCard +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Smart mappings</h2><p>' +
      (count ? esc(count + " active mapping" + (count === 1 ? "" : "s")) + " — style → account → publish times." : "Saved mappings appear here.") +
      "</p></div></div>" + mappingHtml + "</section>" +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Publish queue</h2>' +
      "<p>Uploads run in the background while RePlace is open. Retryable failures back off for 10 minutes and stop after 3 attempts.</p></div></div>" +
      '<div id="queue-slot">' + queueInnerHtml(state.queue) + "</div></section>";
  }

  async function loadScheduleView() {
    try {
      const results = await Promise.all([api.schedules(), api.connections(), api.queue()]);
      applyConnections(results[1]);
      state.schedules = results[0].schedules || [];
      state.queue = results[2].queue || [];
      if (state.route.name !== "schedule") { return; }
      if (!state.skills.some(function (s) { return s.id === state.scheduleDraft.skill_id; })) {
        state.scheduleDraft.skill_id = state.skills.length ? state.skills[0].id : "";
      }
      normalizeScheduleDraft();
      renderSchedule();
      clearInterval(state.timers.queue);
      state.timers.queue = setInterval(pollQueue, 10000);
    } catch (err) {
      handleError(err, "Could not load the schedule.");
    }
  }

  async function pollQueue() {
    if (state.route.name !== "schedule") { return; }
    let res;
    try {
      res = await api.queue();
    } catch (err) {
      if (err && err.status === 401) { expireSession(); }
      return;
    }
    if (state.route.name !== "schedule") { return; }
    const next = res.queue || [];
    const key = function (q) { return [q.id, q.status, q.attempts, q.scheduled_at, q.remote_id || "", q.last_error || ""].join(":"); };
    if (next.map(key).join("|") !== state.queue.map(key).join("|")) {
      state.queue = next;
      const slot = document.getElementById("queue-slot");
      if (slot) { slot.innerHTML = queueInnerHtml(state.queue); }
      loadNotifications();
    } else {
      state.queue = next;
    }
  }

  async function handleSchedule() {
    if (state.submitting.schedule) { return; }
    const d = state.scheduleDraft;
    showFormError("schedule-error", "");
    const skillSel = document.getElementById("sch-skill");
    const platformSel = document.getElementById("sch-platform");
    const accountSel = document.getElementById("sch-account");
    const timesInput = document.getElementById("sch-times");
    if (skillSel) { d.skill_id = skillSel.value; }
    if (platformSel) { d.platform = platformSel.value; }
    if (accountSel) { d.connection_id = accountSel.value; }
    if (timesInput) { d.times = timesInput.value; }
    const btn = document.getElementById("schedule-btn");

    if (!d.skill_id) { showFormError("schedule-error", "Choose a video style."); return; }
    if (!d.connection_id) { showFormError("schedule-error", "Connect an eligible " + ui.platformLabel(d.platform) + " account in Connections first."); return; }
    const rawTimes = String(d.times || "").split(/[\s,;]+/).map(function (t) { return t.trim(); }).filter(Boolean);
    if (!rawTimes.length) { showFormError("schedule-error", "Add at least one publish time, e.g. 11:00, 19:00."); return; }
    const times = [];
    for (let i = 0; i < rawTimes.length; i += 1) {
      if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(rawTimes[i])) {
        showFormError("schedule-error", "\u201C" + rawTimes[i] + "\u201D isn't a 24-hour HH:MM time — try 09:30 or 19:00.");
        return;
      }
      if (times.indexOf(rawTimes[i]) === -1) { times.push(rawTimes[i]); }
    }
    if (times.length > 6) { showFormError("schedule-error", "Use up to six publish times per mapping."); return; }

    state.submitting.schedule = true;
    ui.setBusy(btn, true, "Adding…");
    try {
      await api.createSchedule({ skill_id: d.skill_id, platform: d.platform, connection_id: parseInt(d.connection_id, 10), times: times });
      state.submitting.schedule = false;
      d.times = "";
      ui.toast("Mapping added — new packages in this style will be queued automatically.", "success", 4200);
      const results = await Promise.all([api.schedules(), api.queue()]);
      state.schedules = results[0].schedules || [];
      state.queue = results[1].queue || [];
      if (state.route.name === "schedule") { renderSchedule(); }
    } catch (err) {
      state.submitting.schedule = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      showFormError("schedule-error", (err && err.message) || "Could not add the mapping.");
    }
  }

  async function handleDeleteSchedule(btn) {
    const id = btn.getAttribute("data-id");
    ui.setBusy(btn, true, "Removing…");
    try {
      await api.deleteSchedule(id);
      state.schedules = state.schedules.filter(function (m) { return String(m.id) !== String(id); });
      ui.toast("Mapping removed.", "info", 2600);
      if (state.route.name === "schedule") { renderSchedule(); }
    } catch (err) {
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "Could not remove the mapping.", "error");
    }
  }

  async function handleRetryJob(btn) {
    const id = btn.getAttribute("data-id");
    ui.setBusy(btn, true, "Re-queuing…");
    try {
      await api.retryJob(id);
      ui.toast("Upload re-queued — the scheduler picks it up within about 10 seconds.", "success", 4200);
      const res = await api.queue();
      state.queue = res.queue || [];
      const slot = document.getElementById("queue-slot");
      if (slot) { slot.innerHTML = queueInnerHtml(state.queue); }
      if (state.project) {
        try {
          const fresh = await api.project(state.project.id);
          state.project = fresh;
          state.lastProjectKey = projectKey(fresh);
          renderProject();
        } catch (e) { /* package card refreshes on next poll */ }
      }
    } catch (err) {
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "Could not retry the upload.", "error");
    }
  }

  /* ── Tracker view ─────────────────────────────────────────────────────── */

  async function loadTrackerView() {
    try {
      const res = await api.tracker();
      if (state.route.name !== "tracker") { return; }
      state.tracker = res;
      renderTracker();
    } catch (err) {
      handleError(err, "Could not load the content tracker.");
    }
  }

  function renderTracker() {
    const view = document.getElementById("view-tracker");
    const t = state.tracker || { exists: false, packaged: [] };
    const head = `
      <div class="view-head">
        <div>
          <p class="eyebrow">Tracker</p>
          <h1 class="view-title">Content tracker</h1>
          <p class="view-sub">One spreadsheet row for every final package — SEO copy, files, language and version — plus a download of the workbook any time.</p>
        </div>
      </div>`;
    const cols = ["Logged at", "Video skill", "Project title", "SEO title", "Caption", "Description", "Tags", "Thumbnail headline", "Language", "Version", "Video file", "Thumbnail file"];
    const download = t.exists
      ? '<a class="btn btn-primary" href="/api/tracker.xlsx" download>' + icon("download") + '<span class="btn-label">Download .xlsx</span></a>'
      : '<button class="btn btn-primary" type="button" disabled>' + icon("download") + '<span class="btn-label">Download .xlsx</span></button><p class="hint">No workbook yet — it is created with your first final package.</p>';
    const hero = '<section class="card tracker-hero">' +
      "<div>" +
      '<p class="eyebrow">videos/content_tracker.xlsx</p>' +
      "<h3>Every approved package gets a tracker row.</h3>" +
      "<p>Each time you press <strong>Final approve &amp; package</strong>, RePlace appends one row to <code>videos/content_tracker.xlsx</code> with the SEO copy, files and version. Text values are neutralised against spreadsheet formula injection, so titles starting with <code>=</code>, <code>+</code>, <code>-</code> or <code>@</code> stay plain text.</p>" +
      '<div class="tracker-cols">' + cols.map(function (c) { return '<span class="tag-chip">' + esc(c) + "</span>"; }).join("") + "</div>" +
      "</div>" +
      '<div class="tracker-dl">' + download + "</div>" +
      "</section>";
    const packaged = t.packaged || [];
    const list = packaged.length
      ? '<div class="packaged-list">' + packaged.map(function (p) {
          return '<div class="packaged-row">' +
            '<div><div class="p-title">' + esc(p.title) + '</div><div class="p-meta">' + esc(p.skill_name) + " · v" + p.version + " · packaged " + esc(ui.fmtShort(p.updated_at)) + "</div></div>" +
            '<button class="btn btn-ghost btn-sm" type="button" data-action="open-project" data-id="' + p.id + '">' + icon("chevronRight") + '<span class="btn-label">Open project</span></button>' +
            "</div>";
        }).join("") + "</div>"
      : '<div class="empty-state"><div class="empty-mark">' + icon("table") + "</div><h3>No packaged projects yet.</h3><p>Approve a draft and RePlace will add its row to the workbook and list it here.</p></div>";
    view.innerHTML = head + hero +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Packaged projects</h2>' +
      "<p>Files are saved locally under <code>videos/&lt;skill-id&gt;/&lt;project-slug&gt;/</code>: <code>draft_vN.mp4</code> and <code>thumbnail.png</code>.</p></div></div>" +
      list + "</section>";
  }

  /* ── Project actions ──────────────────────────────────────────────────── */

  async function handleFeedback() {
    const p = state.project;
    if (!p || state.submitting.revise) { return; }
    const errorBox = document.getElementById("feedback-error");
    const btn = document.getElementById("revise-btn");
    const input = document.getElementById("feedback-input");
    if (!input || !btn) { return; }
    const feedback = input.value.trim();
    if (errorBox) { errorBox.classList.add("hidden"); }
    if (feedback.length < 3) {
      if (errorBox) {
        errorBox.textContent = "Write a short note about what to change (at least 3 characters).";
        errorBox.classList.remove("hidden");
      }
      input.focus();
      return;
    }
    state.submitting.revise = true;
    ui.setBusy(btn, true, "Sending notes to Gemini…");
    try {
      const updated = await api.reviseProject(p.id, feedback);
      state.submitting.revise = false;
      state.project = updated;
      state.projectVersion = null;
      state.lastProjectKey = projectKey(updated);
      state.feedbackDraft = "";
      renderProject();
      ui.toast("Gemini is revising your storyboard — Draft v" + ((updated.version || 0) + 1) + " is on its way.", "info", 4500);
      scheduleProjectPoll();
      scrollTop();
    } catch (err) {
      state.submitting.revise = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (err && err.status === 400 && /Gemini API key/i.test(err.message || "")) {
        window.RP.auth.openGeminiModal(true);
        return;
      }
      if (errorBox) {
        errorBox.textContent = (err && err.message) || "Could not send your notes. Please try again.";
        errorBox.classList.remove("hidden");
      }
    }
  }

  async function handleApprove(btn) {
    const p = state.project;
    if (!p || state.submitting.approve) { return; }
    state.submitting.approve = true;
    ui.setBusy(btn, true, "Starting package…");
    try {
      const updated = await api.approveProject(p.id);
      state.submitting.approve = false;
      state.project = updated;
      state.lastProjectKey = projectKey(updated);
      renderProject();
      ui.toast("Packaging started — Gemini is writing SEO copy and drawing your 4:5 thumbnail.", "info", 4500);
      scheduleProjectPoll();
    } catch (err) {
      state.submitting.approve = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (err && err.status === 400 && /Gemini API key/i.test(err.message || "")) {
        window.RP.auth.openGeminiModal(true);
        return;
      }
      ui.toast((err && err.message) || "Could not start packaging.", "error");
      try {
        const fresh = await api.project(p.id);
        if (state.project && state.project.id === p.id) {
          state.project = fresh;
          state.lastProjectKey = projectKey(fresh);
          renderProject();
          if (ui.isActive(fresh.status)) { scheduleProjectPoll(); }
        }
      } catch (e) { /* keep the current view */ }
    }
  }

  async function handleRetryProject(btn) {
    const p = state.project;
    if (!p || state.submitting.retry) { return; }
    state.submitting.retry = true;
    ui.setBusy(btn, true, "Re-queuing…");
    try {
      const updated = await api.retryProject(p.id);
      state.submitting.retry = false;
      state.project = updated;
      state.projectVersion = null;
      state.lastProjectKey = projectKey(updated);
      renderProject();
      ui.toast("Retrying — Gemini is writing a fresh storyboard.", "info");
      scheduleProjectPoll();
    } catch (err) {
      state.submitting.retry = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "Could not retry the project.", "error");
    }
  }

  async function handleDeleteProject(btn) {
    const p = state.project;
    if (!p) { return; }
    const ok = window.confirm('Delete "' + p.title + '" and its rendered files? This cannot be undone.');
    if (!ok) { return; }
    ui.setBusy(btn, true, "Deleting…");
    try {
      await api.deleteProject(p.id);
      clearTimeout(state.timers.project);
      state.project = null;
      ui.toast("Project deleted.", "info", 3000);
      navigate("projects");
    } catch (err) {
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      ui.toast((err && err.message) || "Could not delete the project.", "error");
    }
  }

  async function handleCopyButton(btn) {
    const reg = btn.getAttribute("data-reg");
    const text = state.copyRegistry[reg] || "";
    const ok = await ui.copyText(text);
    if (!ok) {
      ui.toast("Could not copy — select the text and copy manually.", "error");
      return;
    }
    const original = btn.innerHTML;
    btn.classList.add("copied");
    btn.innerHTML = icon("check") + "Copied";
    window.setTimeout(function () {
      if (btn.isConnected) {
        btn.classList.remove("copied");
        btn.innerHTML = original;
      }
    }, 1800);
  }

  /* ── Event wiring ─────────────────────────────────────────────────────── */

  function onMainClick(event) {
    const inlineCopy = event.target.closest("[data-copy-inline]");
    if (inlineCopy) {
      const value = inlineCopy.getAttribute("data-copy-inline");
      ui.copyText(value).then(function (ok) {
        ui.toast(ok ? "Copied to clipboard." : "Could not copy — select the text manually.", ok ? "success" : "error", 2400);
      });
      return;
    }
    const el = event.target.closest("[data-action]");
    if (!el) { return; }
    const action = el.getAttribute("data-action");

    if (action === "select-skill") {
      if (event.target.closest(".skill-cues")) { return; }
      const id = el.getAttribute("data-skill");
      if (id && id !== state.selectedSkillId) {
        state.selectedSkillId = id;
        renderStudio();
      }
      return;
    }
    if (action === "set-seg") {
      const field = el.getAttribute("data-field");
      const value = el.getAttribute("data-value");
      if (field === "target_duration") {
        state.draft.target_duration = parseInt(value, 10) || 30;
      } else if (field === "language" || field === "alert_method") {
        state.draft[field] = value;
      } else {
        return;
      }
      const group = el.closest(".seg");
      if (group) {
        ui.qsa(".seg-btn", group).forEach(function (b) {
          const on = b === el;
          b.classList.toggle("active", on);
          b.setAttribute("aria-pressed", on ? "true" : "false");
        });
      }
      if (field === "alert_method") {
        const hint = document.getElementById("alert-hint");
        if (hint) { hint.innerHTML = alertHint(value, state.alerts || {}); }
      }
      return;
    }
    if (action === "render-direct") { handleCreate(); return; }
    if (action === "gen-render") { handleRenderGeneration(el); return; }
    if (action === "gen-open-gemini") { handleOpenGeminiFree(); return; }
    if (action === "connect-folder") { connectOutputFolder(); return; }
    if (action === "disconnect-folder") { disconnectOutputFolder(); return; }
    if (action === "merge-gen-audio") { handleMergeGenerationAudio(el); return; }
    if (action === "respeed-gen") {
      const g = state.generation;
      if (!g) { return; }
      const speed = Number(state.respeedValue || 1.0);
      ui.setBusy(el, true, "Re-rendering…");
      api.respeedGeneration(g.id, speed).then(function (updated) {
        state.generation = updated;
        state.respeedValue = Number(updated.speed_shift) || speed;
        state.recentGenerations = state.recentGenerations.map(function (r) { return r.id === updated.id ? updated : r; });
        ui.toast("Voiceover re-rendered at " + state.respeedValue.toFixed(2) + "x!", "success", 3800);
        renderStudio();
      }).catch(function (err) {
        ui.setBusy(el, false);
        handleError(err, "Could not re-render voiceover at that speed.");
      });
      return;
    }
    if (action === "select-gen") {
      const gid = parseInt(el.getAttribute("data-id"), 10);
      const found = (state.recentGenerations || []).filter(function (item) { return item.id === gid; })[0];
      if (found) { state.generation = found; state.respeedValue = Number(found.speed_shift) || 1.0; renderStudio(); }
      return;
    }
    if (action === "attach-project-audio") {
      const ver = parseInt(el.getAttribute("data-version"), 10) || null;
      const p = state.project;
      if (!p) { return; }
      ui.setBusy(el, true, "Adding audio…");
      api.attachProjectAudio(p.id, ver).then(function (updated) {
        state.project = updated;
        state.lastProjectKey = projectKey(updated);
        ui.toast("Voiceover + music attached to Draft v" + (ver || updated.version) + "!", "success", 4500);
        renderProject();
      }).catch(function (err) {
        ui.setBusy(el, false);
        handleError(err, "Could not attach audio to this draft.");
      });
      return;
    }
    if (action === "edit-skill") { handleEditSkill(el.getAttribute("data-skill")); return; }
    if (action === "delete-skill") { handleDeleteSkill(el.getAttribute("data-skill"), el.getAttribute("data-name") || "skill"); return; }
    if (action === "use-skill") {
      const sid = el.getAttribute("data-skill");
      if (sid) { state.selectedSkillId = sid; navigate("studio"); }
      return;
    }
    if (action === "cancel-skill-edit") {
      state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
      renderSkillsManager();
      return;
    }
    if (action === "dl-skill-tpl") {
      const fmt = el.getAttribute("data-fmt");
      if (fmt === "json") {
        downloadTextFile("my-custom-skill.json", JSON.stringify({
          id: "my-custom-skill",
          name: "My Custom Skill",
          tagline: "Fast, punchy vertical explainer with strong hooks.",
          description: "Custom style loaded dynamically from skills/.",
          aspect_ratio: "9:16",
          duration_range_seconds: [20, 60],
          scene_count_range: [4, 8],
          accent_color: "#DC2626",
          pacing_rules: "Hook within 2 seconds; change visual cue every 4 seconds.",
          sample_cues: ["Bold opening question", "Numbered key takeaway", "Strong closing CTA"],
          gemini_system_prompt: "You are a sharp short-form video writer. Open with tension, deliver one clear insight per scene, and close with a memorable call to action."
        }, null, 2), "application/json");
      } else {
        downloadTextFile("my-custom-skill.md", [
          "---",
          "id: my-custom-skill",
          "name: My Custom Skill",
          "tagline: Fast, punchy vertical explainer with strong hooks.",
          "description: Custom style loaded dynamically from skills/.",
          "aspect_ratio: 9:16",
          "duration_range_seconds: [20, 60]",
          "scene_count_range: [4, 8]",
          "accent_color: #DC2626",
          "pacing_rules: Hook within 2 seconds; change visual cue every 4 seconds.",
          "sample_cues: [\"Bold opening question\", \"Numbered key takeaway\", \"Strong closing CTA\"]",
          "---",
          "",
          "You are a sharp short-form video writer.",
          "Open with tension, deliver one clear insight per scene, and close with a memorable call to action."
        ].join("\n"), "text/markdown");
      }
      return;
    }
    if (action === "go") { navigate(el.getAttribute("data-to")); return; }
    if (action === "open-project") {
      const id = el.getAttribute("data-id");
      if (id) { navigate("projects/" + id); }
      return;
    }
    if (action === "open-gemini") { window.RP.auth.openGeminiModal(false); return; }
    if (action === "copy-reg") { handleCopyButton(el); return; }
    if (action === "show-version") {
      const v = parseInt(el.getAttribute("data-version"), 10);
      if (v > 0) {
        state.projectVersion = v;
        renderProject();
      }
      return;
    }
    if (action === "approve-project") { handleApprove(el); return; }
    if (action === "retry-project") { handleRetryProject(el); return; }
    if (action === "delete-project") { handleDeleteProject(el); return; }
    if (action === "disconnect") { handleDisconnect(el); return; }
    if (action === "test-alert") { handleTestAlert(el); return; }
    if (action === "delete-schedule") { handleDeleteSchedule(el); return; }
    if (action === "retry-job") { handleRetryJob(el); return; }
  }

  function onMainSubmit(event) {
    const form = event.target;
    if (form.id === "studio-quick-form") { event.preventDefault(); handleGeneratePack(); }
    else if (form.id === "skill-github-form") {
      event.preventDefault();
      const urlEl = document.getElementById("skill-gh-url");
      const slugEl = document.getElementById("skill-gh-slug");
      const btn = document.getElementById("skill-gh-btn");
      const repoUrl = urlEl ? urlEl.value.trim() : "";
      const slug = slugEl ? slugEl.value.trim() : "";
      if (!repoUrl) { ui.toast("Enter a GitHub repository URL.", "error", 3500); return; }
      ui.setBusy(btn, true, "Cloning…");
      api.importSkillGithub(repoUrl, slug || null).then(function (res) {
        state.skills = res.skills || state.skills;
        state.githubImportUrl = "";
        state.githubImportSlug = "";
        if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
        ui.toast("Imported skill from GitHub: " + ((res.skill && res.skill.name) || slug), "success", 4500);
        renderSkillsManager();
      }).catch(function (err) {
        ui.setBusy(btn, false);
        handleError(err, "Could not clone GitHub skill repository.");
      });
    }
    else if (form.id === "create-form") { event.preventDefault(); handleCreate(); }
    else if (form.id === "folder-watch-form") { event.preventDefault(); connectServerFolderPath(); }
    else if (form.id === "skill-editor-form") { event.preventDefault(); handleSkillSave(); }
    else if (form.id === "feedback-form") { event.preventDefault(); handleFeedback(); }
    else if (form.id === "smtp-form") { event.preventDefault(); handleSmtp(form); }
    else if (form.id === "telegram-form") { event.preventDefault(); handleTelegram(form); }
    else if (form.id === "schedule-form") { event.preventDefault(); handleSchedule(); }
  }

  function onMainInput(event) {
    const t = event.target;
    if (!t || !t.hasAttribute) { return; }
    if (t.id === "respeed-slider") {
      state.respeedValue = parseFloat(t.value) || 1.0;
      const lbl = document.getElementById("respeed-val");
      if (lbl) { lbl.textContent = state.respeedValue.toFixed(2) + "x"; }
      return;
    }
    if (t.id === "skill-gh-url") { state.githubImportUrl = t.value; return; }
    if (t.id === "skill-gh-slug") { state.githubImportSlug = t.value; return; }
    if (t.hasAttribute("data-draft")) {
      const key = t.getAttribute("data-draft");
      if (key === "skill_id") { state.selectedSkillId = t.value; }
      else if (key === "speed_shift") {
        state.draft.speed_shift = parseFloat(t.value) || 1.0;
        const lbl = document.getElementById("draft-speed-val");
        if (lbl) { lbl.textContent = state.draft.speed_shift.toFixed(2) + "x"; }
      } else { state.draft[key] = t.value; }
    } else if (t.hasAttribute("data-sk")) {
      state.skillEditor[t.getAttribute("data-sk")] = t.value;
    } else if (t.hasAttribute("data-feedback")) {
      state.feedbackDraft = t.value;
    } else if (t.hasAttribute("data-sch")) {
      state.scheduleDraft[t.getAttribute("data-sch")] = t.value;
    }
  }

  function onMainChange(event) {
    const t = event.target;
    if (!t || !t.hasAttribute) { return; }
    if (t.id === "skill-zip-input") {
      if (t.files && t.files[0]) {
        const zfile = t.files[0];
        ui.toast("Uploading and extracting " + zfile.name + "…", "info", 3800);
        api.importSkillZip(zfile, state.githubImportSlug || null).then(function (res) {
          state.skills = res.skills || state.skills;
          if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
          ui.toast("Imported ZIP skill: " + ((res.skill && res.skill.name) || zfile.name), "success", 4500);
          if (state.route.name === "skills") { renderSkillsManager(); }
        }).catch(function (err) {
          handleError(err, "Could not import that .zip skill archive.");
        });
      }
      t.value = "";
      return;
    }
    if (t.id === "skill-file-input") {
      if (t.files && t.files[0]) { handleSkillFileUpload(t.files[0]); }
      t.value = "";
      return;
    }
    if (t.hasAttribute("data-folder-check")) {
      state.outputFolder[t.getAttribute("data-folder-check")] = !!t.checked;
      return;
    }
    if (t.id === "manual-mp4-input") {
      if (t.files && t.files[0]) { ingestDetectedFile(t.files[0], "fsa", t.files[0].name); }
      t.value = "";
      return;
    }
    if (t.id === "sch-platform") {
      state.scheduleDraft.platform = t.value;
      state.scheduleDraft.connection_id = "";
      normalizeScheduleDraft();
      const slot = document.getElementById("schedule-form-slot");
      if (slot) { slot.innerHTML = scheduleFormHtml(); }
      return;
    }
    if (t.hasAttribute("data-draft-check")) {
      state.draft[t.getAttribute("data-draft-check")] = !!t.checked;
      return;
    }
    if (t.hasAttribute("data-sk")) {
      state.skillEditor[t.getAttribute("data-sk")] = t.value;
      return;
    }
    if (t.hasAttribute("data-sch")) {
      state.scheduleDraft[t.getAttribute("data-sch")] = t.value;
      return;
    }
    if (t.hasAttribute("data-draft")) {
      const key = t.getAttribute("data-draft");
      if (key === "skill_id") {
        state.selectedSkillId = t.value;
        renderStudio();
      } else {
        state.draft[key] = t.value;
        if (key === "voice_accent") { state.draft.language = accentToLanguage(t.value); }
      }
    }
  }

  function onMainKeydown(event) {
    if (event.key !== "Enter" && event.key !== " ") { return; }
    if (event.target.closest && event.target.closest(".skill-cues")) { return; }
    const card = event.target.closest ? event.target.closest(".skill-card") : null;
    if (!card || event.target !== card) { return; }
    event.preventDefault();
    const id = card.getAttribute("data-skill");
    if (id && id !== state.selectedSkillId) {
      state.selectedSkillId = id;
      renderStudio();
      const again = document.querySelector(".skill-card.is-selected");
      if (again) { again.focus(); }
    }
  }

  function bindStatic() {
    if (state.bound) { return; }
    state.bound = true;
    const main = document.getElementById("main");

    window.addEventListener("hashchange", route);

    document.getElementById("logout-btn").addEventListener("click", function () {
      window.RP.auth.logout();
    });

    document.getElementById("bell-btn").addEventListener("click", function (event) {
      event.stopPropagation();
      setNotifPanel(!state.notif.open);
    });
    document.getElementById("notif-read-all").addEventListener("click", markAllRead);
    document.getElementById("notif-list").addEventListener("click", function (event) {
      const item = event.target.closest("[data-notif-id]");
      if (!item) { return; }
      const projectId = item.getAttribute("data-project");
      openNotification(item.getAttribute("data-notif-id"), projectId ? parseInt(projectId, 10) : null);
    });
    document.addEventListener("click", function (event) {
      if (!state.notif.open) { return; }
      if (event.target.closest("#notif-panel") || event.target.closest("#bell-btn")) { return; }
      setNotifPanel(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && state.notif.open) { setNotifPanel(false); }
    });

    main.addEventListener("click", onMainClick);
    main.addEventListener("submit", onMainSubmit);
    main.addEventListener("input", onMainInput);
    main.addEventListener("change", onMainChange);
    main.addEventListener("keydown", onMainKeydown);
  }

  window.RP.app = {
    start: start,
    reset: reset,
    navigate: navigate,
    refreshMe: refreshMe,
    route: route
  };

  window.RP.auth.init();
})();
