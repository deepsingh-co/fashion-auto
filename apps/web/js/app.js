/* RePlace — simple two-tab studio: Prompt Builder & Update Skills. */
(function () {
  "use strict";
  window.RP = window.RP || {};

  const api = window.RP.api;
  const ui = window.RP.ui;
  const esc = ui.esc;
  const icon = ui.icon;

  const NAV_ITEMS = [
    { id: "studio", label: "Prompt Builder", icon: "sparkles", hash: "#/studio" },
    { id: "skills", label: "Update Skills", icon: "layers", hash: "#/skills" }
  ];

  const TOOL_OPTIONS = [
    { id: "gemini", label: "Gemini / Veo", openUrl: "https://gemini.google.com/app", openLabel: "Open Gemini" },
    { id: "sora", label: "Sora", openUrl: "https://sora.chatgpt.com/", openLabel: "Open Sora" },
    { id: "kling", label: "Kling AI", openUrl: "https://klingai.com/", openLabel: "Open Kling" },
    { id: "universal", label: "Any AI Tool", openUrl: "https://gemini.google.com/app", openLabel: "Open Gemini" }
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
    route: "studio",
    promptDraft: {
      title: "",
      language: "English",
      target_duration: 30,
      target_tool: "gemini",
      copy_name: "",
      notes: ""
    },
    promptResult: null,
    githubUrl: "",
    githubSlug: "",
    skillEditor: Object.assign({}, DEFAULT_SKILL_EDITOR),
    editorOpen: false,
    busy: {},
    bound: false
  };

  /* ── Helpers ──────────────────────────────────────────────────────────── */

  function scrollTop() {
    try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch (err) { window.scrollTo(0, 0); }
  }

  function expireSession() {
    state.me = null;
    if (window.RP.auth && window.RP.auth.showLanding) { window.RP.auth.showLanding(); }
    ui.toast("Your session expired. Sign in again to continue.", "error", 5500);
  }

  function handleError(err, fallback) {
    if (err && err.status === 401) { expireSession(); return; }
    ui.toast((err && err.message) || fallback || "Something went wrong. Please try again.", "error", 5500);
  }

  function parseRoute() {
    const raw = window.location.hash.replace(/^#\/?/, "").split("/")[0] || "studio";
    return raw === "skills" ? "skills" : "studio";
  }

  function navigate(name) {
    const target = name === "skills" ? "#/skills" : "#/studio";
    if (window.location.hash === target) {
      route();
    } else {
      window.location.hash = target;
    }
  }

  function formatDuration(range) {
    const a = Array.isArray(range) ? range[0] : 0;
    const b = Array.isArray(range) ? range[1] : 0;
    return (a === b ? String(a) : a + "–" + b) + "s";
  }

  function toolMeta(id) {
    for (let i = 0; i < TOOL_OPTIONS.length; i += 1) {
      if (TOOL_OPTIONS[i].id === id) { return TOOL_OPTIONS[i]; }
    }
    return TOOL_OPTIONS[0];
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

  /* ── Navigation ───────────────────────────────────────────────────────── */

  function renderNav() {
    const nav = document.getElementById("simple-nav");
    if (!nav) { return; }
    nav.innerHTML = NAV_ITEMS.map(function (item) {
      const active = state.route === item.id;
      return '<a class="simple-nav-link' + (active ? " active" : "") + '" href="' + item.hash + '" data-nav="' + item.id + '"' +
        (active ? ' aria-current="page"' : "") + ">" + icon(item.icon) + "<span>" + esc(item.label) + "</span></a>";
    }).join("");
  }

  function route() {
    state.route = parseRoute();
    renderNav();
    const studioView = document.getElementById("view-studio");
    const skillsView = document.getElementById("view-skills");
    if (state.route === "skills") {
      studioView.classList.add("hidden");
      skillsView.classList.remove("hidden");
      document.title = "Update Skills — RePlace";
      renderSkills();
    } else {
      skillsView.classList.add("hidden");
      studioView.classList.remove("hidden");
      document.title = "Prompt Builder — RePlace";
      renderStudio();
    }
  }

  /* ── View 1: Prompt Builder ───────────────────────────────────────────── */

  function promptOutputHtml(res) {
    if (!res) { return ""; }
    const tool = toolMeta(res.target_tool);
    const isAi = res.mode === "ai";
    const modeBadge = isAi
      ? '<span class="pill pill-red">' + icon("sparkles") + " AI script (" + esc(res.provider || "ai") + ")</span>"
      : '<span class="pill pill-green">' + icon("check") + " Instant skill prompt</span>";

    let extras = "";
    if (isAi && res.seo) {
      const tags = (res.hashtags || []).map(function (t) {
        return '<span class="tag-chip">' + esc(t) + "</span>";
      }).join("");
      extras += '<div class="sp-extras">';
      if (res.seo.seo_title) {
        extras += '<div class="sp-extra-block"><div class="copy-top"><span class="label">Suggested Title</span>' +
          '<button type="button" class="copy-btn" data-action="copy-text" data-text="' + esc(res.seo.seo_title) + '">' + icon("copy") + "Copy</button></div>" +
          '<p class="sp-seo-title">' + esc(res.seo.seo_title) + "</p></div>";
      }
      if (tags) {
        extras += '<div class="sp-extra-block"><div class="copy-top"><span class="label">Hashtags</span>' +
          '<button type="button" class="copy-btn" data-action="copy-text" data-text="' + esc(res.hashtags_text || "") + '">' + icon("copy") + "Copy</button></div>" +
          '<div class="tag-row">' + tags + "</div></div>";
      }
      extras += "</div>";
    }

    return '<section class="card sp-result" id="sp-result" aria-label="Detailed Video Prompt">' +
      '<div class="sp-result-head">' +
      '<div><p class="eyebrow">Ready to paste · ' + esc(res.skill_name) + "</p>" +
      '<h2 class="card-title">' + esc(res.title) + "</h2>" +
      '<p class="hint">' + esc(res.target_duration) + "s · " + esc(res.language) + " · " + esc(tool.label) + (res.copy_name ? " · " + esc(res.copy_name) : "") + "</p></div>" +
      modeBadge +
      "</div>" +
      '<div class="sp-result-actions">' +
      '<button type="button" class="btn btn-primary" data-action="copy-prompt">' + icon("copy") + '<span class="btn-label">Copy Detailed Prompt</span></button>' +
      '<button type="button" class="btn btn-dark" data-action="copy-and-open">' + icon("external") + '<span class="btn-label">Copy &amp; ' + esc(tool.openLabel) + "</span></button>" +
      '<button type="button" class="btn btn-ghost btn-sm" data-action="download-prompt">' + icon("download") + '<span class="btn-label">Download .txt</span></button>' +
      "</div>" +
      '<pre class="sp-prompt-pre" id="sp-prompt-text">' + esc(res.prompt) + "</pre>" +
      extras +
      "</section>";
  }

  function renderStudio() {
    const view = document.getElementById("view-studio");
    const skills = state.skills || [];
    if (!state.selectedSkillId || !skills.some(function (s) { return s.id === state.selectedSkillId; })) {
      state.selectedSkillId = skills.length ? skills[0].id : null;
    }

    const head = '<div class="sp-head">' +
      '<div><p class="eyebrow">Prompt Builder</p>' +
      '<h1 class="view-title">Generate a detailed video prompt</h1>' +
      '<p class="view-sub">Pick a skill style, describe your topic, and copy a complete prompt formatted exactly like that skill.</p></div>' +
      '<a class="btn btn-ghost btn-sm" href="#/skills">' + icon("layers") + '<span class="btn-label">Update Skills</span></a>' +
      "</div>";

    if (!skills.length) {
      view.innerHTML = head +
        '<div class="empty-state"><div class="empty-mark">' + icon("layers") + "</div>" +
        '<h3>No skills installed yet.</h3><p>Add your first skill from GitHub, a <code>.zip</code> upload, or the local <code>skills/</code> folder.</p>' +
        '<a class="btn btn-primary" href="#/skills">' + icon("plus") + '<span class="btn-label">Update Skills</span></a></div>';
      return;
    }

    const skillCards = skills.map(function (s) {
      const sel = s.id === state.selectedSkillId;
      const thumb = s.has_preview
        ? '<img src="' + esc(s.preview_url) + '" alt="" loading="lazy">'
        : '<span class="sp-skill-placeholder">' + icon("film") + "</span>";
      return '<button type="button" class="sp-skill-card' + (sel ? " is-selected" : "") + '" data-action="select-skill" data-skill="' + esc(s.id) + '" aria-pressed="' + (sel ? "true" : "false") + '">' +
        '<span class="sp-skill-thumb">' + thumb + "</span>" +
        '<span class="sp-skill-info">' +
        '<span class="sp-skill-name">' + esc(s.name) + "</span>" +
        '<span class="sp-skill-meta">' + esc(s.aspect_ratio) + " · " + esc(formatDuration(s.duration_range_seconds)) + (s.is_custom ? " · Custom" : "") + "</span>" +
        "</span>" +
        '<span class="sp-skill-check">' + icon("check") + "</span>" +
        "</button>";
    }).join("");

    const selected = skills.filter(function (s) { return s.id === state.selectedSkillId; })[0];
    const d = state.promptDraft;
    const lengths = [
      { value: 30, label: "30s" },
      { value: 60, label: "60s" },
      { value: 90, label: "90s" },
      { value: 180, label: "3 min" }
    ];
    const lengthBtns = lengths.map(function (l) {
      const active = Number(d.target_duration) === l.value;
      return '<button type="button" class="seg-btn' + (active ? " active" : "") + '" data-action="set-draft" data-field="target_duration" data-value="' + l.value + '" aria-pressed="' + (active ? "true" : "false") + '">' +
        '<span class="seg-dot" aria-hidden="true"></span>' + esc(l.label) + "</button>";
    }).join("");
    const langBtns = ["English", "Hinglish"].map(function (lang) {
      const active = d.language === lang;
      return '<button type="button" class="seg-btn' + (active ? " active" : "") + '" data-action="set-draft" data-field="language" data-value="' + esc(lang) + '" aria-pressed="' + (active ? "true" : "false") + '">' +
        '<span class="seg-dot" aria-hidden="true"></span>' + esc(lang) + "</button>";
    }).join("");
    const toolOpts = TOOL_OPTIONS.map(function (t) {
      return '<option value="' + esc(t.id) + '"' + (d.target_tool === t.id ? " selected" : "") + ">" + esc(t.label) + "</option>";
    }).join("");

    const aiReady = !!((state.me && state.me.gemini && state.me.gemini.configured) || (state.me && state.me.groq_configured));

    const formHtml = '<section class="card sp-card">' +
      '<div class="sp-step-head"><span class="sp-step-badge">1</span>' +
      '<div><h2 class="sp-step-title">Choose a skill style</h2>' +
      '<p class="hint">Loaded live from <code>skills/</code>' + (selected ? (" — selected: <strong>" + esc(selected.name) + "</strong>") : "") + ".</p></div></div>" +
      '<div class="sp-skill-grid" role="group" aria-label="Choose a skill">' + skillCards + "</div>" +
      (selected && selected.tagline ? '<p class="sp-selected-note">' + esc(selected.tagline) + "</p>" : "") +
      '<hr class="sp-divider">' +
      '<div class="sp-step-head"><span class="sp-step-badge">2</span>' +
      '<div><h2 class="sp-step-title">Describe your video</h2>' +
      '<p class="hint">Only enter your topic — everything else has smart defaults.</p></div></div>' +
      '<form id="sp-form" novalidate>' +
      '<div class="sp-form-grid">' +
      '<div class="field span-8"><label class="label" for="sp-title">Video Topic / Title</label>' +
      '<input class="input sp-title-input" id="sp-title" type="text" maxlength="140" placeholder="e.g. How petrol pumps actually make money" value="' + esc(d.title) + '" data-pd="title" required></div>' +
      '<div class="field span-4"><label class="label" for="sp-tool">Video AI Tool</label>' +
      '<select class="input" id="sp-tool" data-pd="target_tool">' + toolOpts + "</select></div>" +
      '<div class="field span-4"><span class="label">Length</span><div class="seg" role="group" aria-label="Length">' + lengthBtns + "</div></div>" +
      '<div class="field span-4"><span class="label">Language</span><div class="seg" role="group" aria-label="Language">' + langBtns + "</div></div>" +
      '<div class="field span-4"><label class="label" for="sp-copy">Channel / Brand Name <span class="opt">· optional</span></label>' +
      '<input class="input" id="sp-copy" type="text" maxlength="60" placeholder="e.g. @YourHandle" value="' + esc(d.copy_name) + '" data-pd="copy_name"></div>' +
      '<div class="field span-12"><label class="label" for="sp-notes">Extra Direction <span class="opt">· optional</span></label>' +
      '<input class="input" id="sp-notes" type="text" maxlength="400" placeholder="e.g. Focus on Indian market numbers, keep opening super fast" value="' + esc(d.notes) + '" data-pd="notes"></div>' +
      "</div>" +
      '<p class="form-error hidden" id="sp-error" role="alert"></p>' +
      '<div class="sp-cta-row">' +
      '<button type="submit" class="btn btn-primary btn-lg" id="sp-gen-btn">' + icon("sparkles") + '<span class="btn-label">Generate Detailed Prompt</span></button>' +
      '<button type="button" class="btn btn-dark btn-lg" id="sp-ai-btn" data-action="generate-ai">' + icon("wand") + '<span class="btn-label">' + (aiReady ? "Write Full Script with AI" : "AI Script (Needs Gemini Key)") + "</span></button>" +
      "</div>" +
      '<p class="hint sp-cta-hint"><strong>Generate Detailed Prompt</strong> works instantly without any API key using the skill\'s exact rules. ' +
      '<strong>Write Full Script with AI</strong> uses your Gemini key to draft word-for-word narration &amp; hashtags.</p>' +
      "</form></section>";

    view.innerHTML = head + formHtml + promptOutputHtml(state.promptResult);
  }

  async function handleGeneratePrompt(useAi) {
    if (state.busy.prompt) { return; }
    const errBox = document.getElementById("sp-error");
    const btn = useAi ? document.getElementById("sp-ai-btn") : document.getElementById("sp-gen-btn");
    const titleEl = document.getElementById("sp-title");
    const title = titleEl ? titleEl.value.replace(/\s+/g, " ").trim() : state.promptDraft.title.trim();
    state.promptDraft.title = title;
    if (errBox) { errBox.classList.add("hidden"); }

    if (title.length < 3) {
      if (errBox) { errBox.textContent = "Enter a video topic of at least 3 characters."; errBox.classList.remove("hidden"); }
      if (titleEl) { titleEl.focus(); }
      return;
    }
    if (!state.selectedSkillId) {
      if (errBox) { errBox.textContent = "Pick a skill style first."; errBox.classList.remove("hidden"); }
      return;
    }
    if (useAi) {
      const aiReady = !!((state.me && state.me.gemini && state.me.gemini.configured) || (state.me && state.me.groq_configured));
      if (!aiReady) {
        window.RP.auth.openGeminiModal(false);
        ui.toast("Add a Gemini key for AI script writing — or click Generate Detailed Prompt for an instant prompt.", "info", 5000);
        return;
      }
    }

    state.busy.prompt = true;
    ui.setBusy(btn, true, useAi ? "Writing script…" : "Building prompt…");
    try {
      const res = await api.studioPrompt({
        skill_id: state.selectedSkillId,
        title: title,
        language: state.promptDraft.language,
        target_duration: Number(state.promptDraft.target_duration) || 30,
        target_tool: state.promptDraft.target_tool || "gemini",
        copy_name: String(state.promptDraft.copy_name || "").trim(),
        notes: String(state.promptDraft.notes || "").trim(),
        use_ai: !!useAi
      });
      state.busy.prompt = false;
      state.promptResult = res;
      renderStudio();
      const box = document.getElementById("sp-result");
      if (box && box.scrollIntoView) { box.scrollIntoView({ behavior: "smooth", block: "start" }); }
      ui.toast(useAi ? "Full AI script and detailed prompt ready!" : "Detailed prompt generated!", "success", 3200);
    } catch (err) {
      state.busy.prompt = false;
      ui.setBusy(btn, false);
      if (err && err.status === 401) { expireSession(); return; }
      if (errBox) { errBox.textContent = (err && err.message) || "Could not build the prompt."; errBox.classList.remove("hidden"); }
    }
  }

  /* ── View 2: Update Skills (Providers & Guide) ────────────────────────── */

  function renderSkills() {
    const view = document.getElementById("view-skills");
    const skills = state.skills || [];
    const ed = state.skillEditor;
    const isEdit = !!ed.editingId;

    const head = '<div class="sp-head">' +
      '<div><p class="eyebrow">Update Skills</p>' +
      '<h1 class="view-title">How to add or update your skills</h1>' +
      '<p class="view-sub">Every skill lives inside the local <code>skills/</code> folder. Pick any provider below — new or updated skills show up right away in Prompt Builder.</p></div>' +
      '<a class="btn btn-primary btn-sm" href="#/studio">' + icon("sparkles") + '<span class="btn-label">Go to Prompt Builder</span></a>' +
      "</div>";

    const providers = '<section class="sp-providers" aria-label="Skill update providers">' +
      '<article class="card sp-provider-card">' +
      '<div class="sp-provider-top"><span class="sp-provider-no">Provider 1</span><span class="pill pill-red">Recommended</span></div>' +
      '<h3>Update from GitHub</h3>' +
      '<p>Paste any public GitHub skill repo URL (must contain <code>SKILL.md</code> or <code>config.json</code>). RePlace shallow-clones it straight into <code>skills/</code>.</p>' +
      '<form id="skill-gh-form" class="sp-provider-form" novalidate>' +
      '<input class="input" id="skill-gh-url" type="url" placeholder="https://github.com/owner/skill-repo" value="' + esc(state.githubUrl) + '" autocomplete="off">' +
      '<input class="input" id="skill-gh-slug" type="text" placeholder="Folder name (optional, e.g. my-style)" value="' + esc(state.githubSlug) + '" autocomplete="off">' +
      '<button type="submit" class="btn btn-dark btn-block" id="skill-gh-btn">' + icon("link") + '<span class="btn-label">Import from GitHub</span></button>' +
      "</form></article>" +

      '<article class="card sp-provider-card">' +
      '<div class="sp-provider-top"><span class="sp-provider-no">Provider 2</span><span class="pill pill-slate">Offline / Drive ZIP</span></div>' +
      '<h3>Upload ZIP, MD, or JSON</h3>' +
      '<p>Have a downloaded skill archive (like a Google Drive <code>.zip</code>) or a single <code>.md</code> / <code>.json</code> file? Upload it straight into <code>skills/</code>.</p>' +
      '<div class="sp-upload-stack">' +
      '<label class="btn btn-primary btn-block file-btn">' + icon("upload") + '<span class="btn-label">Upload .zip skill pack</span>' +
      '<input type="file" id="skill-zip-input" accept=".zip,application/zip" class="sr-only"></label>' +
      '<label class="btn btn-soft btn-block file-btn">' + icon("upload") + '<span class="btn-label">Upload .md / .json file</span>' +
      '<input type="file" id="skill-file-input" accept=".md,.json,text/markdown,application/json" class="sr-only"></label>' +
      '<div class="sp-tpl-row">' +
      '<button type="button" class="link-btn" data-action="dl-tpl" data-fmt="md">Sample .md template</button>' +
      '<span>·</span>' +
      '<button type="button" class="link-btn" data-action="dl-tpl" data-fmt="json">Sample .json template</button>' +
      "</div></div></article>" +

      '<article class="card sp-provider-card">' +
      '<div class="sp-provider-top"><span class="sp-provider-no">Provider 3</span><span class="pill pill-slate">Manual Edit</span></div>' +
      '<h3>Edit Local <code>skills/</code> Folder</h3>' +
      '<p>Open the project\'s <code>skills/&lt;skill-id&gt;/</code> folder on your PC, update <code>SKILL.md</code> or <code>config.json</code>, then click Reload.</p>' +
      '<ol class="sp-manual-steps">' +
      '<li>Open <code>skills/</code> in VS Code or Explorer.</li>' +
      '<li>Keep <code>SKILL.md</code> at the folder root (heavy assets stay safely untouched on disk).</li>' +
      '<li>Click <strong>Reload Skills</strong> below to pick up edits.</li>' +
      "</ol>" +
      '<button type="button" class="btn btn-ghost btn-block" data-action="reload-skills">' + icon("refresh") + '<span class="btn-label">Reload Skills from Disk</span></button>' +
      "</article>" +
      "</section>";

    const installedCards = skills.map(function (s) {
      const actions = s.is_custom
        ? '<button type="button" class="btn btn-primary btn-sm" data-action="use-skill" data-skill="' + esc(s.id) + '">' + icon("sparkles") + '<span class="btn-label">Use</span></button>' +
          '<button type="button" class="btn btn-soft btn-sm" data-action="edit-skill" data-skill="' + esc(s.id) + '">' + icon("edit") + '<span class="btn-label">Edit</span></button>' +
          '<a class="btn btn-ghost btn-sm" href="/api/skills/' + encodeURIComponent(s.id) + '/export?fmt=md" download>' + icon("download") + '<span class="btn-label">.md</span></a>' +
          '<button type="button" class="btn btn-danger btn-sm" data-action="delete-skill" data-skill="' + esc(s.id) + '" data-name="' + esc(s.name) + '" aria-label="Delete ' + esc(s.name) + '">' + icon("trash") + "</button>"
        : '<button type="button" class="btn btn-primary btn-sm" data-action="use-skill" data-skill="' + esc(s.id) + '">' + icon("sparkles") + '<span class="btn-label">Use in Prompt Builder</span></button>';
      return '<article class="card skill-mgr-item">' +
        '<div class="skill-mgr-thumb">' + (s.has_preview ? '<img src="' + esc(s.preview_url) + '" alt="" loading="lazy">' : "") + "</div>" +
        '<div class="skill-mgr-body">' +
        '<div class="skill-mgr-top"><h3>' + esc(s.name) + "</h3>" +
        '<span class="pill ' + (s.is_custom ? "pill-red" : "pill-slate") + '">' + (s.is_custom ? "Custom" : "Built-in") + "</span></div>" +
        '<p class="skill-tagline">' + esc(s.tagline) + "</p>" +
        '<p class="hint"><code>skills/' + esc(s.id) + "</code> · " + esc(s.aspect_ratio) + " · " + esc(formatDuration(s.duration_range_seconds)) + "</p>" +
        '<div class="skill-mgr-actions">' + actions + "</div></div></article>";
    }).join("");

    const editorHtml = '<details class="card sp-editor-details"' + (state.editorOpen || isEdit ? " open" : "") + ">" +
      '<summary>' + icon("plus") + "<span>" + (isEdit ? ("Edit custom skill: " + esc(ed.editingId)) : "Or create a new skill manually here") + "</span></summary>" +
      '<form id="skill-editor-form" class="sp-editor-form" novalidate>' +
      '<div class="sp-form-grid">' +
      '<div class="field span-4"><label class="label" for="sk-name">Skill Name</label><input class="input" id="sk-name" data-sk="name" value="' + esc(ed.name) + '" placeholder="e.g. Fast Product Pitch" maxlength="80" required></div>' +
      '<div class="field span-4"><label class="label" for="sk-id">Folder ID <span class="opt">· optional</span></label><input class="input" id="sk-id" data-sk="id" value="' + esc(ed.id) + '" placeholder="fast-product-pitch" maxlength="49"' + (isEdit ? " disabled" : "") + "></div>" +
      '<div class="field span-4"><label class="label" for="sk-ar">Aspect Ratio</label><select class="input" id="sk-ar" data-sk="aspect_ratio">' +
      '<option value="9:16"' + (ed.aspect_ratio === "9:16" ? " selected" : "") + ">9:16 Vertical</option>" +
      '<option value="16:9"' + (ed.aspect_ratio === "16:9" ? " selected" : "") + ">16:9 Widescreen</option>" +
      '<option value="1:1"' + (ed.aspect_ratio === "1:1" ? " selected" : "") + ">1:1 Square</option>" +
      '<option value="4:5"' + (ed.aspect_ratio === "4:5" ? " selected" : "") + ">4:5 Portrait</option>" +
      "</select></div>" +
      '<div class="field span-12"><label class="label" for="sk-tagline">Short Description</label><input class="input" id="sk-tagline" data-sk="tagline" value="' + esc(ed.tagline) + '" placeholder="One-line summary of the style" maxlength="160"></div>' +
      '<div class="field span-6"><label class="label" for="sk-pacing">Pacing Rules</label><textarea class="input" id="sk-pacing" data-sk="pacing_rules" rows="3" placeholder="e.g. 2-second hook, switch visual every 3–4 seconds.">' + esc(ed.pacing_rules) + "</textarea></div>" +
      '<div class="field span-6"><label class="label" for="sk-cues">Visual Cues <span class="opt">· one per line</span></label><textarea class="input" id="sk-cues" data-sk="sample_cues" rows="3" placeholder="Bold opening stat\nFast zoom reveal\nClean closing card">' + esc(ed.sample_cues) + "</textarea></div>" +
      '<div class="field span-12"><label class="label" for="sk-prompt">Skill Instructions / Prompt Template</label><textarea class="input skill-prompt-ta" id="sk-prompt" data-sk="prompt_template" rows="6" placeholder="Write the exact visual style, typography, colors, camera moves, and script structure rules…">' + esc(ed.prompt_template) + "</textarea></div>" +
      "</div>" +
      '<p class="form-error hidden" id="skill-editor-error" role="alert"></p>' +
      '<div class="sp-cta-row">' +
      '<button type="submit" class="btn btn-primary" id="skill-save-btn">' + icon("check") + '<span class="btn-label">' + (isEdit ? "Save Changes" : "Save Skill to skills/") + "</span></button>" +
      (isEdit ? '<button type="button" class="btn btn-ghost" data-action="cancel-edit">Cancel</button>' : "") +
      "</div></form></details>";

    view.innerHTML = head + providers +
      '<section class="section"><div class="section-head"><div><h2 class="section-title">Installed skills (' + skills.length + ')</h2><p>All skills currently loaded from <code>skills/</code>.</p></div></div>' +
      '<div class="skill-mgr-grid">' + installedCards + "</div></section>" +
      editorHtml;
  }

  async function handleGithubImport() {
    if (state.busy.gh) { return; }
    const urlEl = document.getElementById("skill-gh-url");
    const slugEl = document.getElementById("skill-gh-slug");
    const btn = document.getElementById("skill-gh-btn");
    const url = urlEl ? urlEl.value.trim() : state.githubUrl.trim();
    const slug = slugEl ? slugEl.value.trim() : state.githubSlug.trim();
    if (!url) { ui.toast("Paste a public GitHub repo URL first.", "error", 3600); return; }
    state.busy.gh = true;
    ui.setBusy(btn, true, "Importing…");
    try {
      const res = await api.importSkillGithub(url, slug || null);
      state.busy.gh = false;
      state.skills = res.skills || state.skills;
      state.githubUrl = "";
      state.githubSlug = "";
      if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
      ui.toast("Imported skill: " + ((res.skill && res.skill.name) || "done"), "success", 4200);
      renderSkills();
    } catch (err) {
      state.busy.gh = false;
      ui.setBusy(btn, false);
      handleError(err, "Could not import skill from GitHub.");
    }
  }

  async function handleSkillFileUpload(file) {
    if (!file) { return; }
    try {
      const content = await file.text();
      const res = await api.uploadSkill(file.name, content);
      state.skills = res.skills || state.skills;
      if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
      ui.toast("Imported skill: " + ((res.skill && res.skill.name) || file.name), "success", 4000);
      renderSkills();
    } catch (err) {
      handleError(err, "Could not import that skill file.");
    }
  }

  async function handleSkillZipUpload(file) {
    if (!file) { return; }
    ui.toast("Uploading & extracting " + file.name + "…", "info", 3200);
    try {
      const res = await api.importSkillZip(file, "");
      state.skills = res.skills || state.skills;
      if (res.skill && res.skill.id) { state.selectedSkillId = res.skill.id; }
      ui.toast("Imported ZIP skill: " + ((res.skill && res.skill.name) || file.name), "success", 4200);
      renderSkills();
    } catch (err) {
      handleError(err, "Could not import that .zip skill pack.");
    }
  }

  async function handleSkillSave() {
    if (state.busy.skillSave) { return; }
    const ed = state.skillEditor;
    const errBox = document.getElementById("skill-editor-error");
    const btn = document.getElementById("skill-save-btn");
    if (errBox) { errBox.classList.add("hidden"); }
    const payload = {
      id: ed.editingId || ed.id,
      name: String(ed.name || "").trim(),
      tagline: String(ed.tagline || "").trim(),
      description: String(ed.tagline || ed.description || "").trim(),
      aspect_ratio: ed.aspect_ratio || "9:16",
      duration_min: parseInt(ed.duration_min, 10) || 20,
      duration_max: parseInt(ed.duration_max, 10) || 60,
      scenes_min: parseInt(ed.scenes_min, 10) || 4,
      scenes_max: parseInt(ed.scenes_max, 10) || 8,
      accent_color: ed.accent_color || "#DC2626",
      pacing_rules: String(ed.pacing_rules || "").trim(),
      preview_headline: String(ed.name || "").slice(0, 48),
      sample_cues: String(ed.sample_cues || ""),
      prompt_template: String(ed.prompt_template || "").trim(),
      save_format: ed.save_format || "folder"
    };
    if (payload.name.length < 2) {
      if (errBox) { errBox.textContent = "Enter a skill name (at least 2 characters)."; errBox.classList.remove("hidden"); }
      return;
    }
    if (payload.prompt_template.length < 12) {
      if (errBox) { errBox.textContent = "Add skill instructions of at least 12 characters."; errBox.classList.remove("hidden"); }
      return;
    }
    state.busy.skillSave = true;
    ui.setBusy(btn, true, "Saving…");
    try {
      const res = ed.editingId ? await api.updateSkill(ed.editingId, payload) : await api.createSkill(payload);
      state.busy.skillSave = false;
      state.skills = res.skills || state.skills;
      state.selectedSkillId = (res.skill && res.skill.id) || state.selectedSkillId;
      state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
      state.editorOpen = false;
      ui.toast("Skill saved to skills/!", "success", 3500);
      renderSkills();
    } catch (err) {
      state.busy.skillSave = false;
      ui.setBusy(btn, false);
      if (errBox) { errBox.textContent = (err && err.message) || "Could not save skill."; errBox.classList.remove("hidden"); }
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
      state.editorOpen = true;
      renderSkills();
      const ed = document.querySelector(".sp-editor-details");
      if (ed && ed.scrollIntoView) { ed.scrollIntoView({ behavior: "smooth", block: "start" }); }
    } catch (err) {
      handleError(err, "Could not load skill for editing.");
    }
  }

  async function handleDeleteSkill(skillId, name) {
    if (!window.confirm('Delete custom skill "' + name + '" from skills/?')) { return; }
    try {
      const res = await api.deleteSkill(skillId);
      state.skills = res.skills || [];
      if (state.selectedSkillId === skillId) { state.selectedSkillId = state.skills.length ? state.skills[0].id : null; }
      if (state.skillEditor.editingId === skillId) { state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR); }
      ui.toast("Deleted " + name + ".", "info", 3000);
      renderSkills();
    } catch (err) {
      handleError(err, "Could not delete skill.");
    }
  }

  /* ── Events ───────────────────────────────────────────────────────────── */

  function bindEvents() {
    if (state.bound) { return; }
    state.bound = true;

    window.addEventListener("hashchange", function () {
      if (state.me) { route(); scrollTop(); }
    });

    const logoutBtn = document.getElementById("logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", function () { window.RP.auth.logout(); });
    }

    document.addEventListener("click", async function (event) {
      const btn = event.target.closest("[data-action]");
      if (!btn) { return; }
      const act = btn.getAttribute("data-action");
      if (act === "select-skill") {
        state.selectedSkillId = btn.getAttribute("data-skill");
        renderStudio();
      } else if (act === "set-draft") {
        const field = btn.getAttribute("data-field");
        const val = btn.getAttribute("data-value");
        state.promptDraft[field] = field === "target_duration" ? parseInt(val, 10) : val;
        renderStudio();
      } else if (act === "generate-ai") {
        handleGeneratePrompt(true);
      } else if (act === "copy-prompt" && state.promptResult) {
        const ok = await ui.copyText(state.promptResult.prompt);
        ui.toast(ok ? "Detailed prompt copied!" : "Could not copy automatically — select the text manually.", ok ? "success" : "error");
      } else if (act === "copy-and-open" && state.promptResult) {
        const tool = toolMeta(state.promptResult.target_tool);
        const ok = await ui.copyText(state.promptResult.prompt);
        window.open(tool.openUrl, "_blank", "noopener,noreferrer");
        ui.toast(ok ? ("Prompt copied! Paste it into " + tool.label + ".") : ("Opened " + tool.label + " — copy the prompt manually."), ok ? "success" : "info", 5500);
      } else if (act === "download-prompt" && state.promptResult) {
        const slug = String(state.promptResult.title || "video-prompt").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "video-prompt";
        downloadTextFile(slug + "-prompt.txt", state.promptResult.prompt, "text/plain;charset=utf-8");
      } else if (act === "copy-text") {
        const ok = await ui.copyText(btn.getAttribute("data-text") || "");
        ui.toast(ok ? "Copied!" : "Could not copy.", ok ? "success" : "error", 2400);
      } else if (act === "reload-skills") {
        try {
          const res = await api.skills();
          state.skills = res.skills || [];
          ui.toast("Reloaded " + state.skills.length + " skills from disk.", "success", 3000);
          renderSkills();
        } catch (err) {
          handleError(err, "Could not reload skills.");
        }
      } else if (act === "use-skill") {
        state.selectedSkillId = btn.getAttribute("data-skill");
        navigate("studio");
      } else if (act === "edit-skill") {
        handleEditSkill(btn.getAttribute("data-skill"));
      } else if (act === "cancel-edit") {
        state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
        state.editorOpen = false;
        renderSkills();
      } else if (act === "delete-skill") {
        handleDeleteSkill(btn.getAttribute("data-skill"), btn.getAttribute("data-name") || "skill");
      } else if (act === "dl-tpl") {
        const fmt = btn.getAttribute("data-fmt");
        if (fmt === "json") {
          downloadTextFile("sample-skill.json", JSON.stringify({
            id: "my-video-skill",
            name: "My Video Skill",
            tagline: "Fast, high-contrast vertical explainer reels.",
            aspect_ratio: "9:16",
            duration_range_seconds: [30, 60],
            scene_count_range: [4, 7],
            pacing_rules: "2-second hook, change visual every 3-4 seconds.",
            sample_cues: ["Bold headline card", "Clean split comparison", "Strong closing CTA"],
            gemini_system_prompt: "Describe your exact visual style, typography, colors, camera moves, and script rules here."
          }, null, 2), "application/json");
        } else {
          downloadTextFile("SKILL.md", "---\nname: My Video Skill\ntagline: Fast, high-contrast vertical explainer reels.\naspect_ratio: 9:16\nduration_min: 30\nduration_max: 60\n---\n\n# Visual Style\nDescribe colors, framing, typography, and motion.\n\n# Pacing Rules\n- Hook in the first 2 seconds.\n- Switch visuals every 3-4 seconds.\n\n# Script Structure\n1. Hook\n2. Context\n3. Core insight\n4. Payoff & CTA\n", "text/markdown");
        }
      }
    });

    document.addEventListener("input", function (event) {
      const el = event.target;
      if (el.hasAttribute("data-pd")) {
        state.promptDraft[el.getAttribute("data-pd")] = el.value;
      } else if (el.hasAttribute("data-sk")) {
        state.skillEditor[el.getAttribute("data-sk")] = el.value;
      } else if (el.id === "skill-gh-url") {
        state.githubUrl = el.value;
      } else if (el.id === "skill-gh-slug") {
        state.githubSlug = el.value;
      }
    });

    document.addEventListener("change", function (event) {
      const el = event.target;
      if (el.hasAttribute("data-pd")) {
        state.promptDraft[el.getAttribute("data-pd")] = el.value;
      } else if (el.hasAttribute("data-sk")) {
        state.skillEditor[el.getAttribute("data-sk")] = el.value;
      } else if (el.id === "skill-file-input" && el.files && el.files[0]) {
        handleSkillFileUpload(el.files[0]);
        el.value = "";
      } else if (el.id === "skill-zip-input" && el.files && el.files[0]) {
        handleSkillZipUpload(el.files[0]);
        el.value = "";
      }
    });

    document.addEventListener("submit", function (event) {
      if (event.target.id === "sp-form") {
        event.preventDefault();
        handleGeneratePrompt(false);
      } else if (event.target.id === "skill-gh-form") {
        event.preventDefault();
        handleGithubImport();
      } else if (event.target.id === "skill-editor-form") {
        event.preventDefault();
        handleSkillSave();
      }
    });
  }

  /* ── Lifecycle ────────────────────────────────────────────────────────── */

  async function start(me) {
    state.me = me;
    bindEvents();
    window.RP.auth.updateChrome(me);
    try {
      const res = await api.skills();
      state.skills = res.skills || [];
      if (state.skills.length && !state.selectedSkillId) {
        state.selectedSkillId = state.skills[0].id;
      }
    } catch (err) {
      state.skills = [];
    }
    route();
  }

  function reset() {
    state.me = null;
    state.promptResult = null;
    state.promptDraft = { title: "", language: "English", target_duration: 30, target_tool: "gemini", copy_name: "", notes: "" };
    state.skillEditor = Object.assign({}, DEFAULT_SKILL_EDITOR);
    state.editorOpen = false;
  }

  async function refreshMe() {
    const me = await api.me();
    state.me = me;
    window.RP.auth.updateChrome(me);
    if (state.route === "studio") { renderStudio(); }
    return me;
  }

  window.RP.app = { start: start, reset: reset, refreshMe: refreshMe, navigate: navigate };
})();
