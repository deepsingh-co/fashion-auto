/* RePlace v2.5 — Tab 2: Skill-First Auto Video Studio (No Chatbot), Skill Picker, 6-Stage Pipeline & Upload Package */

window.RePlaceStudio = {
  selectedSkillId: "",
  selectedSkill: null,
  selectedProvider: "gemini",
  renderQuality: "full_1080p",
  batchTopics: [],
  activeJobId: null,
  activeJob: null,
  pollTimer: null,
  healthTimer: null,
  providersConfigured: {},
  geminiModel: "gemini-3.5-flash-lite",
  pickerFilter: "all",
  pickerSearch: "",
  chromiumAvailable: true,

  esc(s) {
    return window.RePlace.esc(s);
  },

  async pollHealthBanner() {
    const data = await window.RePlace.fetchHealth();
    const banner = document.getElementById("engineBanner");
    const title = document.getElementById("engineBannerTitle");
    const sub = document.getElementById("engineBannerSub");
    const copyBtn = document.getElementById("copySetupCmdBtn");
    const specs = document.getElementById("engineSpecsChip");
    if (!banner || !data) return;

    if (data.engine_ready) {
      banner.classList.remove("engine-checking", "engine-missing");
      banner.classList.add("engine-ready");
      title.textContent = "Local Skill Render Engine Ready ✓";
      const extras = [
        `Python ${data.python}`,
        data.ffmpeg_installed ? "FFmpeg ✓" : "FFmpeg missing",
        this.chromiumAvailable ? "Chromium 1080p ✓" : "Pillow Fallback",
        data.edge_tts_installed ? "Edge TTS ✓" : "Edge TTS missing",
        data.ollama_running ? "Ollama Online ✓" : "Ollama offline",
      ];
      sub.textContent = extras.join("  •  ");
      copyBtn?.classList.toggle("hidden", Boolean(data.ffmpeg_installed && data.edge_tts_installed));
      if (specs) specs.textContent = `${data.skills_count} Local Skills • ${data.bgm_count} BGM Tracks`;
    } else {
      banner.classList.remove("engine-checking", "engine-ready");
      banner.classList.add("engine-missing");
      title.textContent = "1-Command Local Setup Required";
      sub.textContent = "Run .\\setup.ps1 in PowerShell to install Python, Edge TTS, and FFmpeg.";
      copyBtn?.classList.remove("hidden");
    }
  },

  getAllAvailableSkills() {
    return window.RePlaceSkills?.skills || [];
  },

  async ensureSkillsLoaded() {
    if (this.getAllAvailableSkills().length > 0) return this.getAllAvailableSkills();
    if (window.RePlaceSkills?.load) {
      await window.RePlaceSkills.load();
    }
    return this.getAllAvailableSkills();
  },

  selectSkill(skill, focusTopic = false) {
    if (!skill) return;
    this.selectedSkillId = skill.id;
    this.selectedSkill = skill;

    const card = document.getElementById("studioSkillSelector");
    const summary = document.getElementById("selectedSkillSummary");
    const btn = document.getElementById("openSkillPickerBtn");
    const ratioSelect = document.getElementById("ratioSelect");
    const topicInput = document.getElementById("studioTopicInput");

    if (card) {
      card.classList.remove("is-empty", "skill-selector-alert");
      card.classList.add("is-selected");
    }
    if (btn) btn.textContent = "Change Skill";

    const tags = Array.isArray(skill.dna_tags) && skill.dna_tags.length
      ? skill.dna_tags
      : [skill.category || "Video Skill", skill.format || "9:16"];
    const tagHtml = tags.map((t) => `<span class="dna-tag">${this.esc(t)}</span>`).join("");
    const badgeLabel = skill.has_skill_md ? "LOCAL SKILL.MD" : (skill.source_badge || "CURATED DNA");

    if (summary) {
      summary.className = "selected-skill-body";
      summary.innerHTML = `
        <img class="selected-skill-thumb" src="${this.esc(skill.preview_url || "")}" alt="${this.esc(skill.title)}" />
        <div class="selected-skill-info">
          <div class="selected-skill-meta">
            <span class="pill pill-green pill-tiny">${this.esc(badgeLabel)}</span>
            <span class="pill pill-amber pill-tiny">${this.esc(skill.format || "9:16")}</span>
            <span class="mono-label">${this.esc(skill.id)}</span>
          </div>
          <div class="selected-skill-title">${this.esc(skill.title)}</div>
          <div class="dna-tags-row">${tagHtml}</div>
        </div>
      `;
    }

    if (ratioSelect && ["9:16", "16:9", "1:1"].includes(skill.format)) {
      ratioSelect.value = skill.format;
    }
    if (topicInput && skill.sample_topic && !topicInput.value.trim()) {
      topicInput.placeholder = `e.g., ${skill.sample_topic}`;
    }
    if (focusTopic && topicInput) {
      setTimeout(() => topicInput.focus(), 100);
    }
  },

  async handoffToStudio(skill) {
    if (!skill) return;
    window.RePlace.closeModal("skillModal");
    window.RePlace.closeModal("exploreModal");
    window.RePlace.switchTab("studio");
    this.selectSkill(skill, true);
    window.RePlace.toast(`Locked Studio to '${skill.title}' (${skill.format || "9:16"})`, "success");
  },

  renderSkillPickerGrid() {
    const grid = document.getElementById("skillPickerGrid");
    if (!grid) return;
    const q = this.pickerSearch.trim().toLowerCase();
    const all = this.getAllAvailableSkills();
    const filtered = all.filter((s) => {
      if (this.pickerFilter === "local" && !s.has_skill_md) return false;
      if (this.pickerFilter === "9:16" && s.format !== "9:16") return false;
      if (this.pickerFilter === "16:9" && s.format !== "16:9") return false;
      if (!q) return true;
      const tags = (s.dna_tags || []).join(" ").toLowerCase();
      return (
        (s.id || "").toLowerCase().includes(q) ||
        (s.title || "").toLowerCase().includes(q) ||
        (s.subtitle || "").toLowerCase().includes(q) ||
        (s.category || "").toLowerCase().includes(q) ||
        (s.archetype || "").toLowerCase().includes(q) ||
        tags.includes(q)
      );
    });

    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state">No skills match that filter.</div>`;
      return;
    }

    grid.innerHTML = filtered
      .map((s) => {
        const active = s.id === this.selectedSkillId;
        const dnaTags = (s.dna_tags || [s.category || "Video"])
          .slice(0, 3)
          .map((t) => `<span class="dna-tag">${this.esc(t)}</span>`)
          .join("");
        const badge = s.has_skill_md ? "LOCAL SKILL.MD" : (s.source_badge || "CURATED");
        return `
          <button type="button" class="picker-card ${active ? "is-active" : ""}" data-pick-skill="${this.esc(s.id)}">
            <div class="picker-thumb">
              <img src="${this.esc(s.preview_url || "")}" alt="${this.esc(s.title)}" loading="lazy" />
              <span class="picker-fmt">${this.esc(s.format || "9:16")}</span>
            </div>
            <div class="picker-body">
              <div class="picker-top">
                <span class="pill ${s.has_skill_md ? "pill-green" : "pill-amber"} pill-tiny">${this.esc(badge)}</span>
                ${active ? `<span class="pill pill-crimson pill-tiny">SELECTED</span>` : ""}
              </div>
              <div class="picker-title">${this.esc(s.title)}</div>
              <div class="picker-slug">${this.esc(s.id)}</div>
              <div class="dna-tags-row">${dnaTags}</div>
            </div>
          </button>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-pick-skill]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const picked = all.find((x) => x.id === btn.dataset.pickSkill);
        if (picked) {
          this.selectSkill(picked, true);
          window.RePlace.closeModal("skillPickerModal");
          window.RePlace.toast(`Skill selected: ${picked.title}`, "success");
        }
      });
    });
  },

  async openSkillPicker() {
    await this.ensureSkillsLoaded();
    this.renderSkillPickerGrid();
    window.RePlace.openModal("skillPickerModal");
    setTimeout(() => document.getElementById("skillPickerSearch")?.focus(), 80);
  },

  updateProviderIndicators() {
    const keyMap = {
      gemini: "GEMINI_API_KEY",
      claude: "ANTHROPIC_API_KEY",
      grok: "XAI_API_KEY",
      openai: "OPENAI_API_KEY",
      deepseek: "DEEPSEEK_API_KEY",
    };
    document.querySelectorAll("#llmProviderPills .provider-pill").forEach((pill) => {
      const prov = pill.dataset.provider;
      const envKey = keyMap[prov];
      const baseLabel = {
        gemini: "Gemini",
        claude: "Claude",
        grok: "Grok",
        openai: "OpenAI",
        deepseek: "DeepSeek",
        ollama: "Ollama (Free)",
      }[prov] || prov;
      if (envKey) {
        const hasKey = Boolean(this.providersConfigured[envKey]);
        pill.innerHTML = `${this.esc(baseLabel)} <span class="key-dot ${hasKey ? "key-on" : "key-off"}" title="${hasKey ? "Key saved" : "No key set"}"></span>`;
      } else {
        pill.textContent = baseLabel;
      }
    });

    const strip = document.getElementById("geminiConnectStrip");
    const statusText = document.getElementById("geminiConnectStatusText");
    const quickRow = document.getElementById("geminiKeyQuickRow");
    const testBtn = document.getElementById("testGeminiKeyBtn");
    const editBtn = document.getElementById("toggleGeminiKeyEditBtn");
    if (!strip || !statusText || !quickRow) return;

    const geminiConnected = Boolean(this.providersConfigured.GEMINI_API_KEY);
    strip.classList.toggle("hidden", this.selectedProvider !== "gemini");
    strip.classList.toggle("is-connected", geminiConnected);
    strip.classList.toggle("is-missing", !geminiConnected);
    if (geminiConnected) {
      statusText.innerHTML = `<strong>Gemini Key Connected ✓</strong> <span class="mono-label">(${this.esc(this.geminiModel)})</span>`;
      if (!this.editingGeminiKey) quickRow.classList.add("hidden");
      editBtn?.classList.remove("hidden");
      testBtn?.classList.remove("hidden");
    } else {
      statusText.innerHTML = `<strong>Gemini Key Missing</strong> — paste key below to connect &amp; verify`;
      quickRow.classList.remove("hidden");
      editBtn?.classList.add("hidden");
      testBtn?.classList.remove("hidden");
    }
  },

  async testGeminiKey(rawKey = "", save = false) {
    const out = document.getElementById("geminiTestResult");
    if (out) {
      out.classList.remove("hidden", "test-ok", "test-err");
      out.textContent = save ? "Validating and saving Gemini key..." : "Testing Gemini connection...";
    }
    try {
      const r = await fetch("/api/settings/test-gemini", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: rawKey || null, save: Boolean(save) }),
      });
      const data = await r.json().catch(() => ({}));
      if (data.ok) {
        if (out) {
          out.classList.add("test-ok");
          out.textContent = `Connected ✓ (${data.model}, ${data.latency_ms} ms)${data.saved ? " — saved to .env" : ""}`;
        }
        window.RePlace.toast("Gemini API key verified!", "success");
        const keyInput = document.getElementById("studioGeminiKeyInput");
        if (keyInput && data.saved) keyInput.value = "";
        this.editingGeminiKey = false;
        await this.refreshBgmAndJobs();
      } else {
        if (out) {
          out.classList.add("test-err");
          out.textContent = `Connection failed: ${data.error || "Unknown error"}`;
        }
        window.RePlace.toast("Gemini key test failed", "error");
      }
    } catch {
      if (out) {
        out.classList.add("test-err");
        out.textContent = "Could not reach local API server.";
      }
    }
  },

  renderBatchQueue() {
    const box = document.getElementById("batchQueueBox");
    const list = document.getElementById("batchQueueList");
    const count = document.getElementById("batchQueueCount");
    if (!box || !list || !count) return;

    count.textContent = String(this.batchTopics.length);
    box.classList.toggle("hidden", this.batchTopics.length === 0);
    list.innerHTML = this.batchTopics
      .map(
        (t, idx) => `
        <li>
          <span>${idx + 1}. ${this.esc(t)}</span>
          <button class="link-btn" type="button" data-remove-batch="${idx}">Remove</button>
        </li>
      `
      )
      .join("");
    list.querySelectorAll("[data-remove-batch]").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.batchTopics.splice(Number(btn.dataset.removeBatch), 1);
        this.renderBatchQueue();
      });
    });
  },

  renderUploadPackage(job) {
    const card = document.getElementById("skillUploadPackageCard");
    if (!card) return;
    const up = job.upload_package || {};
    const hasContent = Boolean(job.master_skill_prompt || job.scene_plan || up.youtube_title);
    card.classList.toggle("hidden", !hasContent);
    if (!hasContent) return;

    document.getElementById("uploadYtTitle").textContent = up.youtube_title || job.topic || "";
    document.getElementById("uploadHashtags").textContent = Array.isArray(up.hashtags) ? up.hashtags.join(" ") : "";
    document.getElementById("uploadCaptionText").textContent = up.instagram_caption || "";
    document.getElementById("uploadThumbPrompt").textContent = up.thumbnail_prompt || "";
    document.getElementById("uploadMasterPromptPre").textContent = job.master_skill_prompt || "";
    document.getElementById("uploadSceneJsonPre").textContent = job.scene_plan ? JSON.stringify(job.scene_plan, null, 2) : "";
  },

  renderJobState(job) {
    if (!job) return;
    this.activeJob = job;
    this.activeJobId = job.job_id;

    const skillPrefix = job.skill_title || job.skill_id ? `[${job.skill_title || job.skill_id}] ` : "";
    document.getElementById("activeJobTitle").textContent = `${skillPrefix}${job.topic || "Untitled Video"}`;
    const pill = document.getElementById("activeJobStatusPill");
    if (pill) {
      const st = (job.status || "idle").toUpperCase();
      pill.textContent = st;
      pill.className = `pill ${
        job.status === "completed" ? "pill-green" : job.status === "failed" ? "pill-crimson" : job.status === "running" ? "pill-amber" : "pill-neutral"
      }`;
    }

    const fill = document.getElementById("studioProgressFill");
    if (fill) fill.style.width = `${job.progress || 0}%`;

    const noteEl = document.getElementById("studioNoteText");
    if (noteEl) {
      noteEl.textContent = job.error ? `Error: ${job.error}` : job.note || `Progress: ${job.progress || 0}%`;
      noteEl.classList.toggle("note-error", Boolean(job.error));
    }

    const metaRow = document.getElementById("renderEngineMetaRow");
    if (metaRow) {
      const chips = [];
      if (job.skill_id) chips.push(`<span class="mono-chip">Skill: ${this.esc(job.skill_id)}</span>`);
      if (job.render_resolution) chips.push(`<span class="mono-chip">${this.esc(job.render_resolution)} @ ${job.render_fps || 30}fps</span>`);
      if (job.render_engine) chips.push(`<span class="mono-chip">${job.render_engine === "chromium_playwright" ? "Chromium + FFmpeg ✓" : "Pillow Fallback"}</span>`);
      if (typeof job.audio_lufs === "number") chips.push(`<span class="mono-chip">${job.audio_lufs.toFixed(1)} LUFS</span>`);
      if (job.sfx_count) chips.push(`<span class="mono-chip">${job.sfx_count} SFX</span>`);
      metaRow.innerHTML = chips.join("");
      metaRow.classList.toggle("hidden", chips.length === 0);
    }

    const steps = job.steps || {};
    document.querySelectorAll("#pipelineSteps .pipeline-step").forEach((row) => {
      const key = row.dataset.pkey;
      const info = steps[key] || { status: "pending", detail: "Waiting" };
      row.classList.remove("running", "done");
      if (info.status === "running") row.classList.add("running");
      if (info.status === "done") row.classList.add("done");
      row.querySelector(".p-detail").textContent = info.detail || "";
      row.querySelector(".p-state").textContent = (info.status || "pending").toUpperCase();
    });

    const playerWrap = document.getElementById("studioPlayerWrap");
    const videoEl = document.getElementById("studioVideoPlayer");
    const dlLink = document.getElementById("studioDownloadLink");
    if (job.status === "completed" && job.video_url) {
      playerWrap?.classList.remove("hidden");
      const bustedUrl = `${job.video_url}?t=${encodeURIComponent(job.updated_at || Date.now())}`;
      if (videoEl && videoEl.dataset.src !== job.video_url) {
        videoEl.dataset.src = job.video_url;
        videoEl.src = bustedUrl;
        videoEl.load();
      }
      if (dlLink) {
        dlLink.href = job.video_url;
        dlLink.download = job.video_filename || "replace-video.mp4";
      }
      const scriptArea = document.getElementById("editScriptArea");
      if (scriptArea && !scriptArea.matches(":focus")) {
        scriptArea.value = job.script || "";
      }
      this.renderUploadPackage(job);
    } else {
      playerWrap?.classList.add("hidden");
      this.renderUploadPackage(job);
    }
  },

  startPolling(jobId) {
    if (this.pollTimer) clearInterval(this.pollTimer);
    this.activeJobId = jobId;
    const poll = async () => {
      try {
        const r = await fetch(`/api/studio/jobs/${jobId}`);
        if (!r.ok) return;
        const job = await r.json();
        this.renderJobState(job);
        if (job.status === "completed" || job.status === "failed") {
          clearInterval(this.pollTimer);
          this.pollTimer = null;
          this.refreshBgmAndJobs();
          if (job.status === "completed") {
            window.RePlace.toast("Skill video rendered and saved to Gallery!", "success");
            fetch("/api/gallery")
              .then((res) => res.json())
              .then((g) => window.RePlace.setGalleryBadge(g.total_videos || 0))
              .catch(() => {});
          }
        }
      } catch {
        // Ignore transient polling error
      }
    };
    poll();
    this.pollTimer = setInterval(poll, 1400);
  },

  async refreshBgmAndJobs() {
    try {
      const r = await fetch("/api/studio/jobs");
      if (!r.ok) return;
      const data = await r.json();

      if (data.providers_configured) this.providersConfigured = data.providers_configured;
      if (data.gemini_model) this.geminiModel = data.gemini_model;
      if (typeof data.chromium_available === "boolean") this.chromiumAvailable = data.chromium_available;
      this.updateProviderIndicators();

      const bgmSelect = document.getElementById("bgmSelect");
      if (bgmSelect) {
        const prev = bgmSelect.value;
        const tracks = data.bgm_tracks || [];
        bgmSelect.innerHTML =
          `<option value="">None (Cleared Only)</option>` +
          tracks.map((t) => `<option value="${this.esc(t.filename)}">${this.esc(t.label)}</option>`).join("");
        bgmSelect.value = prev;
      }

      const listEl = document.getElementById("recentJobsList");
      if (listEl) {
        const jobs = data.jobs || [];
        if (!jobs.length) {
          listEl.innerHTML = `<span class="muted-text">No studio renders yet.</span>`;
        } else {
          listEl.innerHTML = jobs
            .slice(0, 8)
            .map(
              (j) => `
              <div class="recent-job-item" data-job-id="${this.esc(j.job_id)}">
                <span><strong>${this.esc((j.topic || "").slice(0, 38))}</strong> <span class="mono-label">${this.esc(j.skill_id || j.provider_used || "")}</span></span>
                <span class="mono-label">${this.esc((j.status || "").toUpperCase())}</span>
              </div>
            `
            )
            .join("");
          listEl.querySelectorAll("[data-job-id]").forEach((row) => {
            row.addEventListener("click", async () => {
              const res = await fetch(`/api/studio/jobs/${row.dataset.jobId}`);
              if (res.ok) {
                const j = await res.json();
                const videoEl = document.getElementById("studioVideoPlayer");
                if (videoEl) videoEl.dataset.src = "";
                this.renderJobState(j);
              }
            });
          });
        }
      }
    } catch {
      // Quiet fail
    }
  },

  async generate() {
    // Hard guard: prevent generic accidental renders when no skill is selected!
    if (!this.selectedSkillId) {
      const card = document.getElementById("studioSkillSelector");
      if (card) {
        card.classList.add("skill-selector-alert");
        card.scrollIntoView({ behavior: "smooth", block: "center" });
      }
      window.RePlace.toast("Pick a video skill first!", "error");
      await this.openSkillPicker();
      return;
    }

    const topicInput = document.getElementById("studioTopicInput");
    const topic = (topicInput?.value || "").trim();
    if (!topic && this.batchTopics.length === 0) {
      window.RePlace.toast("Enter a video topic first.", "error");
      topicInput?.focus();
      return;
    }

    const payload = {
      skill_id: this.selectedSkillId,
      topic,
      batch_topics: [...this.batchTopics],
      llm_provider: this.selectedProvider,
      footage_source: document.getElementById("footageSelect")?.value || "pexels",
      voice_engine: document.getElementById("voiceSelect")?.value || "edge_tts",
      aspect_ratio: document.getElementById("ratioSelect")?.value || "9:16",
      subtitles_mode: document.getElementById("subsSelect")?.value || "bold_karaoke",
      bgm_track: document.getElementById("bgmSelect")?.value || "",
      render_quality: this.renderQuality,
      language: document.getElementById("languageSelect")?.value || "hinglish",
      ai_visuals_mode: document.getElementById("aiVisualsSelect")?.value || "skill_code_plus_ai",
    };

    try {
      const r = await fetch("/api/studio/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => ({}));
        window.RePlace.toast(err.detail || "Could not start render job", "error");
        return;
      }
      const data = await r.json();
      window.RePlace.toast(
        data.queued_count > 1
          ? `Queued ${data.queued_count} videos in '${this.selectedSkill?.title || this.selectedSkillId}'!`
          : `Rendering '${this.selectedSkill?.title || this.selectedSkillId}' (${this.renderQuality === "full_1080p" ? "1080p" : "720p Draft"})...`,
        "success"
      );
      this.batchTopics = [];
      this.renderBatchQueue();
      const videoEl = document.getElementById("studioVideoPlayer");
      if (videoEl) videoEl.dataset.src = "";
      this.refreshBgmAndJobs();
      this.startPolling(data.job_id);
    } catch {
      window.RePlace.toast("Network error reaching local FastAPI backend", "error");
    }
  },

  init() {
    // Skill Picker controls
    document.getElementById("openSkillPickerBtn")?.addEventListener("click", () => this.openSkillPicker());
    document.getElementById("skillPickerSearch")?.addEventListener("input", (e) => {
      this.pickerSearch = e.target.value;
      this.renderSkillPickerGrid();
    });
    document.querySelectorAll("#skillPickerFilters [data-pfilter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#skillPickerFilters [data-pfilter]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        this.pickerFilter = btn.dataset.pfilter;
        this.renderSkillPickerGrid();
      });
    });

    // Render Mode toggle
    document.querySelectorAll("#renderModeToggle [data-quality]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#renderModeToggle [data-quality]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        this.renderQuality = btn.dataset.quality;
      });
    });

    // Provider pills
    document.querySelectorAll("#llmProviderPills .provider-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.querySelectorAll("#llmProviderPills .provider-pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        this.selectedProvider = pill.dataset.provider;
        this.updateProviderIndicators();
      });
    });

    // Inline Gemini key test / quick-save / show-hide controls
    this.editingGeminiKey = false;
    document.getElementById("testGeminiKeyBtn")?.addEventListener("click", () => {
      const typed = (document.getElementById("studioGeminiKeyInput")?.value || "").trim();
      this.testGeminiKey(typed, false);
    });
    document.getElementById("toggleGeminiKeyEditBtn")?.addEventListener("click", () => {
      this.editingGeminiKey = !this.editingGeminiKey;
      document.getElementById("geminiKeyQuickRow")?.classList.toggle("hidden", !this.editingGeminiKey);
      if (this.editingGeminiKey) document.getElementById("studioGeminiKeyInput")?.focus();
    });
    document.getElementById("studioGeminiShowBtn")?.addEventListener("click", (e) => {
      const inp = document.getElementById("studioGeminiKeyInput");
      if (!inp) return;
      const isPw = inp.type === "password";
      inp.type = isPw ? "text" : "password";
      e.currentTarget.textContent = isPw ? "Hide" : "Show";
    });
    document.getElementById("saveTestGeminiKeyBtn")?.addEventListener("click", () => {
      const val = (document.getElementById("studioGeminiKeyInput")?.value || "").trim();
      if (!val) {
        window.RePlace.toast("Paste a Gemini API key first.", "error");
        document.getElementById("studioGeminiKeyInput")?.focus();
        return;
      }
      this.testGeminiKey(val, true);
    });

    // Copy setup command
    document.getElementById("copySetupCmdBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(".\\setup.ps1", "Copied .\\setup.ps1");
    });

    // Batch queue controls
    document.getElementById("addBatchBtn")?.addEventListener("click", () => {
      const input = document.getElementById("studioTopicInput");
      const val = (input?.value || "").trim();
      if (!val) {
        window.RePlace.toast("Type a topic before adding to batch.", "error");
        return;
      }
      this.batchTopics.push(val);
      input.value = "";
      this.renderBatchQueue();
      window.RePlace.toast("Added topic to batch queue");
    });

    document.getElementById("clearBatchBtn")?.addEventListener("click", () => {
      this.batchTopics = [];
      this.renderBatchQueue();
    });

    // Generate button
    document.getElementById("generateVideoBtn")?.addEventListener("click", () => this.generate());

    // Upload package copy buttons
    document.getElementById("copyUploadTitleBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadYtTitle")?.textContent || "", "Copied YouTube title!");
    });
    document.getElementById("copyUploadTagsBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadHashtags")?.textContent || "", "Copied hashtags!");
    });
    document.getElementById("copyUploadCaptionBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadCaptionText")?.textContent || "", "Copied caption!");
    });
    document.getElementById("copyThumbPromptBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadThumbPrompt")?.textContent || "", "Copied thumbnail prompt!");
    });
    document.getElementById("copyMasterPromptBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadMasterPromptPre")?.textContent || "", "Copied Master Skill Prompt!");
    });
    document.getElementById("copySceneJsonBtn")?.addEventListener("click", () => {
      window.RePlace.copyText(document.getElementById("uploadSceneJsonPre")?.textContent || "", "Copied Scene JSON!");
    });

    // Edit Script & Re-render drawer
    document.getElementById("toggleEditScriptBtn")?.addEventListener("click", () => {
      const drawer = document.getElementById("editScriptDrawer");
      drawer?.classList.toggle("hidden");
      if (this.activeJob?.script) {
        document.getElementById("editScriptArea").value = this.activeJob.script;
      }
    });
    document.getElementById("cancelEditScriptBtn")?.addEventListener("click", () => {
      document.getElementById("editScriptDrawer")?.classList.add("hidden");
    });
    document.getElementById("rerenderScriptBtn")?.addEventListener("click", async () => {
      if (!this.activeJobId) return;
      const script = (document.getElementById("editScriptArea")?.value || "").trim();
      if (script.length < 5) {
        window.RePlace.toast("Script is too short.", "error");
        return;
      }
      const r = await fetch(`/api/studio/jobs/${this.activeJobId}/regenerate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ script }),
      });
      if (r.ok) {
        document.getElementById("editScriptDrawer")?.classList.add("hidden");
        const videoEl = document.getElementById("studioVideoPlayer");
        if (videoEl) videoEl.dataset.src = "";
        window.RePlace.toast("Re-rendering skill video with edited script...", "success");
        this.startPolling(this.activeJobId);
      } else {
        window.RePlace.toast("Failed to re-render script", "error");
      }
    });

    // Safe-Rate Auto-Post modal
    document.getElementById("openAutoPostBtn")?.addEventListener("click", () => {
      const up = this.activeJob?.upload_package || {};
      const cap = up.instagram_caption || `${this.activeJob?.topic || "RePlace Video"}\n\nEverything can be replaced, but not RePlace.`;
      const tags = Array.isArray(up.hashtags) ? "\n" + up.hashtags.join(" ") : "";
      document.getElementById("autoPostCaption").value = cap + tags;
      window.RePlace.openModal("autoPostModal");
    });
    document.getElementById("copyMetadataPackBtn")?.addEventListener("click", () => {
      const plat = document.getElementById("autoPostPlatform").value;
      const cool = document.getElementById("autoPostCooldown").value;
      const cap = document.getElementById("autoPostCaption").value;
      window.RePlace.copyText(`[${plat} | Cooldown: ${cool}h]\n${cap}`, "Copied metadata pack!");
    });
    document.getElementById("scheduleCooldownBtn")?.addEventListener("click", () => {
      const cool = document.getElementById("autoPostCooldown").value || "4";
      window.RePlace.toast(`Safe-rate cooldown saved (${cool}h minimum spacing).`, "success");
      window.RePlace.closeModal("autoPostModal");
    });

    // Auto-detect engine readiness
    this.pollHealthBanner();
    this.healthTimer = setInterval(() => this.pollHealthBanner(), 10000);
    this.refreshBgmAndJobs();
  },
};

document.addEventListener("DOMContentLoaded", () => window.RePlaceStudio.init());
