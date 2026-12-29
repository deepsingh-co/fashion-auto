/* RePlace v2.0 — Tab 4: Gallery & Tab 5: Settings + Fork Sync Check */

window.RePlaceGallery = {
  esc(s) {
    return window.RePlace.esc(s);
  },

  async load() {
    try {
      const r = await fetch("/api/gallery");
      if (!r.ok) return;
      const data = await r.json();
      const videos = data.videos || [];
      window.RePlace.setGalleryBadge(videos.length);

      const grid = document.getElementById("galleryGrid");
      const empty = document.getElementById("galleryEmpty");
      if (empty) empty.classList.toggle("hidden", videos.length > 0);
      if (grid) {
        grid.innerHTML = videos
          .map(
            (v) => `
            <article class="gallery-card">
              <video controls preload="metadata" playsinline src="${this.esc(v.video_url)}"></video>
              <div class="gallery-card-body">
                <span class="pill pill-amber" style="align-self: flex-start;">${this.esc(v.group || "studio")}</span>
                <h3 class="gallery-card-title">${this.esc(v.display_name)}</h3>
                <span class="mono-label">${this.esc(String(v.size_mb))} MB • ${this.esc(v.filename)}</span>
                <div class="gallery-card-actions">
                  <a class="btn btn-crimson btn-xs" href="${this.esc(v.video_url)}" download>Download</a>
                  <button class="btn btn-danger btn-xs" type="button" data-del-video="${this.esc(v.filename)}">Delete</button>
                </div>
              </div>
            </article>
          `
          )
          .join("");

        grid.querySelectorAll("[data-del-video]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const fname = btn.dataset.delVideo;
            if (!confirm(`Delete ${fname} from your local videos/ folder?`)) return;
            const res = await fetch(`/api/gallery/${fname.split("/").map(encodeURIComponent).join("/")}`, {
              method: "DELETE",
            });
            if (res.ok) {
              window.RePlace.toast("Video deleted", "success");
              this.load();
            } else {
              window.RePlace.toast("Failed to delete video", "error");
            }
          });
        });
      }

      const impList = document.getElementById("importedSkillsList");
      const imported = data.imported_skills || [];
      if (impList) {
        if (!imported.length) {
          impList.innerHTML = `<p class="muted-text">No community skills imported yet. Save any skill from the <strong>Explore 42K+ Skills</strong> tab.</p>`;
        } else {
          impList.innerHTML = imported
            .map(
              (s) => `
              <div class="imported-skill-row">
                <div>
                  <strong>${this.esc(s.title)}</strong>
                  <div class="mono-label">skills/${this.esc(s.id)}/SKILL.md</div>
                </div>
                <span class="pill pill-green">SAVED</span>
              </div>
            `
            )
            .join("");
        }
      }
    } catch {
      window.RePlace.toast("Could not load Gallery", "error");
    }
  },

  init() {
    document.getElementById("refreshGalleryBtn")?.addEventListener("click", () => this.load());
  },
};

window.RePlaceSettings = {
  keyLabels: {
    GEMINI_API_KEY: "Gemini API Key",
    ANTHROPIC_API_KEY: "Claude (Anthropic) Key",
    XAI_API_KEY: "Grok (xAI) Key",
    OPENAI_API_KEY: "OpenAI API Key",
    DEEPSEEK_API_KEY: "DeepSeek API Key",
    PEXELS_API_KEY: "Pexels Free Footage Key",
    PIXABAY_API_KEY: "Pixabay Free Footage Key",
    ELEVENLABS_API_KEY: "ElevenLabs Voice Key",
  },

  esc(s) {
    return window.RePlace.esc(s);
  },

  async load() {
    try {
      const r = await fetch("/api/settings");
      if (!r.ok) return;
      const data = await r.json();
      const wrap = document.getElementById("secretKeyFields");
      const configured = data.keys_configured || {};
      const keys = data.secret_keys || Object.keys(this.keyLabels);

      if (wrap) {
        wrap.innerHTML = keys
          .map((k) => {
            const isSet = Boolean(configured[k]);
            return `
              <div>
                <div class="secret-field-head">
                  <label class="field-label" style="margin-top:0;" for="env_${this.esc(k)}">${this.esc(this.keyLabels[k] || k)}</label>
                  ${
                    isSet
                      ? `<button class="link-btn" type="button" data-clear-key="${this.esc(k)}">Clear</button>`
                      : `<span class="mono-label">Not set</span>`
                  }
                </div>
                <input
                  id="env_${this.esc(k)}"
                  class="input"
                  type="password"
                  data-secret-key="${this.esc(k)}"
                  placeholder="${isSet ? "•••• (saved locally — leave blank to keep)" : "Paste key..."}"
                  autocomplete="new-password"
                />
              </div>
            `;
          })
          .join("");

        wrap.querySelectorAll("[data-clear-key]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const key = btn.dataset.clearKey;
            const res = await fetch("/api/settings", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ updates: {}, clear_keys: [key] }),
            });
            if (res.ok) {
              window.RePlace.toast(`Cleared ${key}`, "success");
              this.load();
            }
          });
        });
      }

      document.getElementById("settingOllamaUrl").value = data.ollama_base_url || "http://localhost:11434";
      document.getElementById("settingDiscordUrl").value = data.discord_invite_url || "";
      document.getElementById("settingGithubUrl").value = data.github_repo_url || "https://github.com/deepsingh-co/fashion-auto";
      const modelInp = document.getElementById("settingGeminiModel");
      if (modelInp) modelInp.value = data.gemini_model || "gemini-3.5-flash-lite";
      window.RePlace.updateBrandLinks(data.github_repo_url, data.discord_invite_url);
    } catch {
      window.RePlace.toast("Failed to load Settings", "error");
    }
  },

  async save(e) {
    e.preventDefault();
    const updates = {
      OLLAMA_BASE_URL: document.getElementById("settingOllamaUrl").value.trim(),
      DISCORD_INVITE_URL: document.getElementById("settingDiscordUrl").value.trim(),
      GITHUB_REPO_URL: document.getElementById("settingGithubUrl").value.trim(),
    };
    const modelVal = (document.getElementById("settingGeminiModel")?.value || "").trim();
    if (modelVal) updates.GEMINI_MODEL = modelVal;
    document.querySelectorAll("[data-secret-key]").forEach((input) => {
      const val = input.value.trim();
      if (val) updates[input.dataset.secretKey] = val;
    });

    try {
      const r = await fetch("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ updates, clear_keys: [] }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        window.RePlace.toast(data.detail || "Could not save settings", "error");
        return;
      }
      const msg = document.getElementById("settingsSaveMsg");
      if (msg) msg.textContent = "Saved securely to local .env ✓";
      window.RePlace.toast("Settings saved to local .env!", "success");
      window.RePlaceStudio?.refreshBgmAndJobs();
      this.load();
    } catch {
      window.RePlace.toast("Network error saving settings", "error");
    }
  },

  async testGeminiFromSettings() {
    const out = document.getElementById("settingsGeminiTestResult");
    const typedKey = (document.getElementById("env_GEMINI_API_KEY")?.value || "").trim();
    if (out) {
      out.classList.remove("hidden", "test-ok", "test-err");
      out.textContent = typedKey ? "Testing & saving Gemini key..." : "Testing saved Gemini key...";
    }
    try {
      const r = await fetch("/api/settings/test-gemini", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: typedKey || null, save: Boolean(typedKey) }),
      });
      const data = await r.json().catch(() => ({}));
      if (data.ok) {
        if (out) {
          out.classList.add("test-ok");
          out.textContent = `Connected ✓ (${data.model}, ${data.latency_ms} ms)${data.saved ? " — saved to .env" : ""}`;
        }
        window.RePlace.toast("Gemini key verified ✓", "success");
        window.RePlaceStudio?.refreshBgmAndJobs();
        if (data.saved) this.load();
      } else {
        if (out) {
          out.classList.add("test-err");
          out.textContent = `Failed: ${data.error || "Unknown error"}`;
        }
        window.RePlace.toast("Gemini key check failed", "error");
      }
    } catch {
      if (out) {
        out.classList.add("test-err");
        out.textContent = "Could not reach local API server.";
      }
    }
  },

  async checkForkSync() {
    const out = document.getElementById("forkSyncResult");
    if (!out) return;
    out.classList.remove("hidden");
    out.textContent = "Checking upstream GitHub repository...";
    try {
      const r = await fetch("/api/settings/fork-sync");
      const d = await r.json();
      if (d.ok) {
        out.innerHTML = `
          <div><strong>${this.esc(d.repo)}</strong></div>
          <div>Local commit: <code>${this.esc(d.local_commit)}</code> • Remote: <code>${this.esc(d.remote_commit)}</code></div>
          <div>Status: <strong style="color:${d.up_to_date ? "#16A34A" : "#D97706"};">${d.up_to_date ? "Up to date ✓" : "Updates available"}</strong></div>
          <div class="muted-text">${this.esc(d.latest_message || "")}</div>
        `;
      } else {
        out.innerHTML = `<div>Local commit: <code>${this.esc(d.local_commit || "unknown")}</code></div><div class="muted-text">${this.esc(d.message || "Could not reach GitHub.")}</div>`;
      }
    } catch {
      out.textContent = "Offline — unable to check upstream right now.";
    }
  },

  init() {
    document.getElementById("settingsForm")?.addEventListener("submit", (e) => this.save(e));
    document.getElementById("settingsTestGeminiBtn")?.addEventListener("click", () => this.testGeminiFromSettings());
    document.getElementById("checkForkSyncBtn")?.addEventListener("click", () => this.checkForkSync());
  },
};

document.addEventListener("DOMContentLoaded", () => {
  window.RePlaceGallery.init();
  window.RePlaceSettings.init();
});
