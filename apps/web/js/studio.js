/* RePlace v2.0 — Tab 2: Direct Auto Video Studio (No Chatbot), Batch Queue & 5-Step Pipeline Tracker */

window.RePlaceStudio = {
  selectedProvider: "gemini",
  batchTopics: [],
  activeJobId: null,
  activeJob: null,
  pollTimer: null,
  healthTimer: null,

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
      title.textContent = "Local Engine Ready ✓";
      const extras = [
        `Python ${data.python}`,
        data.ffmpeg_installed ? "FFmpeg ✓" : "FFmpeg missing",
        data.mpt_installed ? "mpt ✓" : "mpt optional",
        data.edge_tts_installed ? "Edge TTS ✓" : "Edge TTS pending",
        data.ollama_running ? "Ollama Online ✓" : "Ollama offline",
      ];
      sub.textContent = extras.join("  •  ");
      copyBtn?.classList.toggle("hidden", data.mpt_installed && data.ffmpeg_installed);
      if (specs) specs.textContent = `${data.skills_count} Local Skills • ${data.bgm_count} BGM Tracks`;
    } else {
      banner.classList.remove("engine-checking", "engine-ready");
      banner.classList.add("engine-missing");
      title.textContent = "1-Command Local Setup Required";
      sub.textContent = "Run .\\setup.ps1 in PowerShell to install Python 3.11, official mpt, and FFmpeg.";
      copyBtn?.classList.remove("hidden");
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

  renderJobState(job) {
    if (!job) return;
    this.activeJob = job;
    this.activeJobId = job.job_id;

    document.getElementById("activeJobTitle").textContent = job.topic || "Untitled Video";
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
    } else if (job.status !== "completed") {
      playerWrap?.classList.add("hidden");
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
            window.RePlace.toast("Video rendered and saved to Gallery!", "success");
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

      // Populate BGM dropdown strictly from cleared bgm/royalty-free/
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
            .slice(0, 6)
            .map(
              (j) => `
              <div class="recent-job-item" data-job-id="${this.esc(j.job_id)}">
                <span><strong>${this.esc((j.topic || "").slice(0, 44))}</strong></span>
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
    const topicInput = document.getElementById("studioTopicInput");
    const topic = (topicInput?.value || "").trim();
    if (!topic && this.batchTopics.length === 0) {
      window.RePlace.toast("Enter a video topic first.", "error");
      topicInput?.focus();
      return;
    }

    const payload = {
      topic,
      batch_topics: [...this.batchTopics],
      llm_provider: this.selectedProvider,
      footage_source: document.getElementById("footageSelect")?.value || "pexels",
      voice_engine: document.getElementById("voiceSelect")?.value || "edge_tts",
      aspect_ratio: document.getElementById("ratioSelect")?.value || "9:16",
      subtitles_mode: document.getElementById("subsSelect")?.value || "bold_karaoke",
      bgm_track: document.getElementById("bgmSelect")?.value || "",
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
        data.queued_count > 1 ? `Queued ${data.queued_count} batch videos!` : "Render pipeline started!",
        "success"
      );
      this.batchTopics = [];
      this.renderBatchQueue();
      const videoEl = document.getElementById("studioVideoPlayer");
      if (videoEl) videoEl.dataset.src = "";
      this.startPolling(data.job_id);
    } catch {
      window.RePlace.toast("Network error reaching local FastAPI backend", "error");
    }
  },

  init() {
    // Provider pills
    document.querySelectorAll("#llmProviderPills .provider-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.querySelectorAll("#llmProviderPills .provider-pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        this.selectedProvider = pill.dataset.provider;
      });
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
        window.RePlace.toast("Re-rendering MP4 with edited script...", "success");
        this.startPolling(this.activeJobId);
      } else {
        window.RePlace.toast("Failed to re-render script", "error");
      }
    });

    // Safe-Rate Auto-Post modal
    document.getElementById("openAutoPostBtn")?.addEventListener("click", () => {
      const topic = this.activeJob?.topic || "RePlace Video";
      const cap = `${topic}\n\nEverything can be replaced, but not RePlace.\n#RePlace #AIVideo #Creators`;
      document.getElementById("autoPostCaption").value = cap;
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
