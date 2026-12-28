/* RePlace v2.0 — Tab 1: Animated How-To Header, Creator Option Filter Bar, 16-Skill Marquee & Detail Modal */

window.RePlaceSkills = {
  skills: [],
  filter: "All",
  search: "",
  view: "scroll",
  marqueePaused: false,
  howtoStep: 0,
  howtoPlaying: true,
  howtoTimer: null,
  activeSkill: null,

  esc(s) {
    return window.RePlace.esc(s);
  },

  startHowto() {
    if (this.howtoTimer) clearInterval(this.howtoTimer);
    this.howtoTimer = setInterval(() => {
      if (!this.howtoPlaying) return;
      this.setHowtoStep((this.howtoStep + 1) % 5);
    }, 3000);
  },

  setHowtoStep(idx) {
    this.howtoStep = idx;
    document.querySelectorAll("#howtoSteps .howto-step").forEach((btn, i) => {
      btn.classList.toggle("active", i === idx);
    });
    const bar = document.getElementById("howtoProgressBar");
    if (bar) bar.style.width = `${(idx + 1) * 20}%`;
  },

  filteredSkills() {
    const q = this.search.trim().toLowerCase();
    return this.skills.filter((s) => {
      const catOk =
        this.filter === "All" ||
        s.category === this.filter ||
        (Array.isArray(s.tags) && s.tags.includes(this.filter));
      if (!catOk) return false;
      if (!q) return true;
      return (
        (s.title || "").toLowerCase().includes(q) ||
        (s.subtitle || "").toLowerCase().includes(q) ||
        (s.id || "").toLowerCase().includes(q) ||
        (s.description || "").toLowerCase().includes(q)
      );
    });
  },

  renderCard(s) {
    const surface = s.surface || "#18181B";
    const accent = s.accent || "#DC2626";
    const hasImg = Boolean(s.preview_url);
    const sourceLabel = s.source === "local" ? "● LOCAL SKILL" : s.source === "imported" ? "● IMPORTED" : "◌ BLUEPRINT";
    const sourceClass = s.source === "blueprint" ? "source-blueprint" : "source-local";
    const bgStyle = `background-color: ${this.esc(surface)}; border-bottom-color: #18181B;`;

    return `
      <button type="button" class="skill-card" data-skill-id="${this.esc(s.id)}" aria-label="Open ${this.esc(s.title)}">
        <div class="skill-thumb" style="${bgStyle}">
          ${hasImg ? `<img src="${this.esc(s.preview_url)}" alt="${this.esc(s.title)}" loading="lazy" />` : ""}
          <div class="skill-thumb-overlay">
            <span class="skill-code-badge">#${this.esc(s.code || "00")}</span>
            <span class="skill-fmt-badge">${this.esc(s.format || "9:16")}</span>
          </div>
          ${
            hasImg
              ? ""
              : `<div class="skill-art-label" style="border-left: 5px solid ${this.esc(accent)}; padding-left: 10px;">${this.esc(s.title)}</div>`
          }
        </div>
        <div class="skill-card-body">
          <h3 class="skill-card-title">${this.esc(s.title)}</h3>
          <p class="skill-card-sub">${this.esc(s.subtitle || s.description || "")}</p>
          <div class="skill-card-foot">
            <span class="${sourceClass}">${sourceLabel}</span>
            <span>${this.esc(s.duration || "30–60s")}</span>
          </div>
        </div>
      </button>
    `;
  },

  render() {
    const list = this.filteredSkills();
    const countLabel = document.getElementById("skillsCountLabel");
    if (countLabel) {
      countLabel.textContent = `SHOWING ${list.length} OF ${this.skills.length} SKILLS`;
    }

    const marqueeWrap = document.getElementById("skillsMarqueeWrap");
    const gridWrap = document.getElementById("skillsGridWrap");
    const track = document.getElementById("skillsMarqueeTrack");

    if (this.view === "scroll") {
      marqueeWrap?.classList.remove("hidden");
      gridWrap?.classList.add("hidden");
      if (track) {
        const baseHtml = list.length ? list.map((s) => this.renderCard(s)).join("") : `<div class="empty-state">No skills match that filter.</div>`;
        // Duplicate track items for seamless continuous marquee loop
        track.innerHTML = list.length > 2 ? baseHtml + baseHtml : baseHtml;
        track.classList.toggle("paused", this.marqueePaused || list.length <= 2);
      }
    } else {
      marqueeWrap?.classList.add("hidden");
      gridWrap?.classList.remove("hidden");
      if (gridWrap) {
        gridWrap.innerHTML = list.length
          ? list.map((s) => this.renderCard(s)).join("")
          : `<div class="empty-state">No skills match that filter.</div>`;
      }
    }

    document.querySelectorAll(".skill-card[data-skill-id]").forEach((card) => {
      card.addEventListener("click", () => {
        const s = this.skills.find((x) => x.id === card.dataset.skillId);
        if (s) this.openSkillModal(s);
      });
    });
  },

  updatePrompt2Live() {
    const s = this.activeSkill;
    if (!s) return;
    const topicInput = document.getElementById("skillTopicLiveInput");
    const topic = (topicInput?.value || "").trim() || s.sample_topic || "Your Video Topic";
    const template = s.prompt_2_template || "";
    const out = template.replace(/\{\{TOPIC\}\}/g, topic);
    const pre = document.getElementById("skillPrompt2Text");
    if (pre) pre.textContent = out;
  },

  openSkillModal(s) {
    this.activeSkill = s;
    document.getElementById("skillModalCategory").textContent = s.category || "SKILL";
    document.getElementById("skillModalFormat").textContent = `${s.format || "9:16"} • ${s.duration || "30–60s"}`;
    document.getElementById("skillModalSource").textContent =
      s.source === "local" ? "LOCAL SKILL" : s.source === "imported" ? "IMPORTED" : "BLUEPRINT";
    document.getElementById("skillModalTitle").textContent = s.title;
    document.getElementById("skillModalSubtitle").textContent = s.subtitle || "";
    document.getElementById("skillModalDesc").textContent = s.description || "";

    const linkBtn = document.getElementById("skillOpenLinkBtn");
    const urlText = document.getElementById("skillGithubUrlText");
    if (linkBtn) linkBtn.href = s.github_url || window.RePlace.state.githubRepoUrl;
    if (urlText) urlText.textContent = s.github_url || "";

    const topicInput = document.getElementById("skillTopicLiveInput");
    if (topicInput) topicInput.value = s.sample_topic || "";

    document.getElementById("skillPrompt1Text").textContent = s.prompt_1 || "";
    this.updatePrompt2Live();

    const refRow = document.getElementById("skillRefTags");
    if (refRow) {
      const refs = s.reference_media || ["SKILL.md"];
      refRow.innerHTML = refs.map((r) => `<span class="ref-tag">${this.esc(r)}</span>`).join("");
    }

    const wfRow = document.getElementById("skillWorkflowRow");
    if (wfRow) {
      const stages = s.workflow || [];
      wfRow.innerHTML = stages
        .map(
          (st, i) => `
          <div class="workflow-stage">
            <span class="workflow-stage-num">STEP ${i + 1}</span>
            <strong>${this.esc(st.stage)}</strong>
            <span>${this.esc(st.detail)}</span>
          </div>
        `
        )
        .join("");
    }

    window.RePlace.openModal("skillModal");
  },

  async load() {
    try {
      const r = await fetch("/api/skills");
      if (!r.ok) return;
      const data = await r.json();
      this.skills = data.skills || [];
      if (data.github_repo_url) {
        window.RePlace.updateBrandLinks(data.github_repo_url, undefined);
      }
      this.render();
    } catch {
      window.RePlace.toast("Failed to load skills catalog", "error");
    }
  },

  init() {
    // How-To clickable steps + Pause/Play
    document.querySelectorAll("#howtoSteps .howto-step").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.setHowtoStep(Number(btn.dataset.step));
      });
    });
    document.getElementById("howtoToggleBtn")?.addEventListener("click", (e) => {
      this.howtoPlaying = !this.howtoPlaying;
      e.currentTarget.textContent = this.howtoPlaying ? "⏸ Pause" : "▶ Play";
    });
    this.startHowto();

    // Filter pills
    document.querySelectorAll("#skillFilterPills .filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.querySelectorAll("#skillFilterPills .filter-pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        this.filter = pill.dataset.filter;
        this.render();
      });
    });

    // Search input
    document.getElementById("skillSearchInput")?.addEventListener("input", (e) => {
      this.search = e.target.value;
      this.render();
    });

    // View toggle
    const scrollBtn = document.getElementById("viewScrollBtn");
    const gridBtn = document.getElementById("viewGridBtn");
    scrollBtn?.addEventListener("click", () => {
      this.view = "scroll";
      scrollBtn.classList.add("active");
      gridBtn?.classList.remove("active");
      this.render();
    });
    gridBtn?.addEventListener("click", () => {
      this.view = "grid";
      gridBtn.classList.add("active");
      scrollBtn?.classList.remove("active");
      this.render();
    });

    // Marquee manual pause
    document.getElementById("marqueePauseBtn")?.addEventListener("click", (e) => {
      this.marqueePaused = !this.marqueePaused;
      e.currentTarget.textContent = this.marqueePaused ? "▶ Resume Scroll" : "⏸ Pause Scroll";
      document.getElementById("skillsMarqueeTrack")?.classList.toggle("paused", this.marqueePaused);
    });

    // Modal interactive controls
    document.getElementById("skillTopicLiveInput")?.addEventListener("input", () => this.updatePrompt2Live());
    document.getElementById("skillCopyLinkBtn")?.addEventListener("click", () => {
      if (this.activeSkill?.github_url) {
        window.RePlace.copyText(this.activeSkill.github_url, "Copied GitHub Skill URL");
      }
    });
    document.getElementById("copyPrompt1Btn")?.addEventListener("click", () => {
      const txt = document.getElementById("skillPrompt1Text")?.textContent || "";
      window.RePlace.copyText(txt, "Prompt 1 copied — paste into Gemini App!");
    });
    document.getElementById("copyPrompt2Btn")?.addEventListener("click", () => {
      const txt = document.getElementById("skillPrompt2Text")?.textContent || "";
      window.RePlace.copyText(txt, "Prompt 2 copied with your topic!");
    });

    this.load();
  },
};

document.addEventListener("DOMContentLoaded", () => window.RePlaceSkills.init());
