/* RePlace v2.0 — Core SPA Router, Shared Helpers, Modals & Global State */

window.RePlace = {
  state: {
    activeTab: "skills",
    githubRepoUrl: "https://github.com/deepsingh-co/fashion-auto",
    discordUrl: "",
    health: null,
  },

  esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  toast(message, kind = "default") {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const el = document.createElement("div");
    el.className = `toast ${kind === "success" ? "toast-success" : kind === "error" ? "toast-error" : ""}`;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3200);
  },

  async copyText(text, label = "Copied to clipboard") {
    try {
      await navigator.clipboard.writeText(text);
      this.toast(label, "success");
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand("copy");
        this.toast(label, "success");
      } catch {
        this.toast("Could not copy automatically", "error");
      }
      ta.remove();
    }
  },

  openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("hidden");
  },

  closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  },

  switchTab(tabName) {
    const valid = ["skills", "studio", "explore", "gallery", "settings"];
    if (!valid.includes(tabName)) tabName = "skills";
    this.state.activeTab = tabName;

    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabName}`);
    });
    document.querySelectorAll(".nav-tab, .mobile-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.getElementById("mobileDrawer")?.classList.add("hidden");
    window.location.hash = tabName;

    if (tabName === "explore" && window.RePlaceExplore) {
      window.RePlaceExplore.ensureLoaded();
    }
    if (tabName === "gallery" && window.RePlaceGallery) {
      window.RePlaceGallery.load();
    }
    if (tabName === "settings" && window.RePlaceSettings) {
      window.RePlaceSettings.load();
    }
    if (tabName === "studio" && window.RePlaceStudio) {
      window.RePlaceStudio.refreshBgmAndJobs();
    }
  },

  setGalleryBadge(count) {
    const badge = document.getElementById("galleryCountBadge");
    if (badge) badge.textContent = String(count);
  },

  updateBrandLinks(repoUrl, discordUrl) {
    if (repoUrl) {
      this.state.githubRepoUrl = repoUrl;
      const forkBtn = document.getElementById("forkRepoBtn");
      const footerRepo = document.getElementById("footerRepoLink");
      if (forkBtn) forkBtn.href = repoUrl;
      if (footerRepo) footerRepo.href = repoUrl;
    }
    if (typeof discordUrl === "string") {
      this.state.discordUrl = discordUrl;
    }
  },

  openDiscordModal() {
    const box = document.getElementById("discordLinkBox");
    if (box) {
      const url = this.state.discordUrl;
      if (url) {
        box.innerHTML = `<a class="btn btn-crimson" href="${this.esc(url)}" target="_blank" rel="noopener noreferrer">Open Discord Community ↗</a>`;
      } else {
        box.innerHTML = `
          <div class="cmd-box">
            <span>Set <code>DISCORD_INVITE_URL</code> inside the <strong>Settings</strong> tab to link your Discord server.</span>
          </div>
          <div class="mt-16">
            <button class="btn btn-amber btn-sm" type="button" id="gotoSettingsDiscordBtn">Configure in Settings →</button>
          </div>
        `;
        document.getElementById("gotoSettingsDiscordBtn")?.addEventListener("click", () => {
          this.closeModal("discordModal");
          this.switchTab("settings");
        });
      }
    }
    this.openModal("discordModal");
  },

  async fetchHealth() {
    try {
      const r = await fetch("/api/health");
      if (!r.ok) return null;
      const data = await r.json();
      this.state.health = data;
      const chip = document.getElementById("heroEngineChip");
      if (chip) {
        if (data.engine_ready) {
          chip.innerHTML = `<span class="dot dot-green"></span> Local Engine Ready ✓ (${data.skills_count} local skills)`;
        } else {
          chip.innerHTML = `<span class="dot dot-amber"></span> Run .\\setup.ps1 to enable FFmpeg`;
        }
      }
      return data;
    } catch {
      return null;
    }
  },

  init() {
    // Tab navigation buttons
    document.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => this.switchTab(btn.dataset.tab));
    });
    document.querySelectorAll("[data-tab-trigger]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.preventDefault();
        this.switchTab(el.dataset.tabTrigger);
      });
    });

    // Mobile drawer
    document.getElementById("mobileMenuBtn")?.addEventListener("click", () => {
      document.getElementById("mobileDrawer")?.classList.toggle("hidden");
    });

    // Discord button
    document.getElementById("discordNavBtn")?.addEventListener("click", () => {
      this.openDiscordModal();
    });

    // Copy buttons with data-copy attribute
    document.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => this.copyText(btn.dataset.copy, `Copied: ${btn.dataset.copy}`));
    });

    // Modal close buttons & backdrop click
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => this.closeModal(btn.dataset.closeModal));
    });
    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.classList.add("hidden");
      });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-overlay").forEach((m) => m.classList.add("hidden"));
      }
    });

    // Boot initial data
    this.fetchHealth();
    fetch("/api/settings")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) this.updateBrandLinks(d.github_repo_url, d.discord_invite_url);
      })
      .catch(() => {});
    fetch("/api/gallery")
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) this.setGalleryBadge(d.total_videos || 0);
      })
      .catch(() => {});

    // Respect initial URL hash
    const hash = (window.location.hash || "").replace("#", "").trim();
    if (["skills", "studio", "explore", "gallery", "settings"].includes(hash)) {
      this.switchTab(hash);
    }
  },
};

document.addEventListener("DOMContentLoaded", () => window.RePlace.init());
