/* RePlace v2.0 — Tab 3: Explore 42,828+ Skills Directory (Proxied, Ad-Free, Verified GitHub Links & SKILL.md) */

window.RePlaceExplore = {
  loaded: false,
  categories: [],
  items: [],
  activeCategory: "",
  sort: "stars",
  query: "",
  offset: 0,
  limit: 24,
  total: 0,
  activeItem: null,

  esc(s) {
    return window.RePlace.esc(s);
  },

  fmtNum(n) {
    const num = Number(n || 0);
    if (num >= 1000) return `${(num / 1000).toFixed(1)}k`;
    return String(num);
  },

  isValidHttps(url) {
    return typeof url === "string" && /^https:\/\/\S+/i.test(url.trim());
  },

  buildSaveFromGitHubPrompt(item) {
    const name = item.name || item.slug || "Skill";
    const slug = item.slug || name.toLowerCase().replace(/\s+/g, "-");
    const gh = item.github_url || "";
    const cat = item.category || "general";
    const md = (item.markdown || "").trim();
    const desc = (item.description || "").trim();

    if (item.gemini_prompt && md) {
      return item.gemini_prompt;
    }

    const rulesBlock =
      md ||
      desc ||
      `Open the verified GitHub repository above and inspect its SKILL.md instructions.`;
    return (
      `## Step 1: Save & Activate Skill (Paste First in Gemini / Claude / Antigravity)\n\n` +
      `Read and save the following real skill into my workspace/memory before we begin:\n\n` +
      `- Skill Name: ${name}\n` +
      `- Skill ID: ${slug}\n` +
      `- Verified GitHub Source: ${gh || "Open source listing"}\n` +
      `- Category: ${cat}\n\n` +
      `### SKILL.md Rules\n` +
      `${rulesBlock}\n\n` +
      `Instructions:\n` +
      `1. Open/inspect the GitHub skill source above (treat included SKILL.md rules as authoritative).\n` +
      `2. Save this skill as "${slug}" so I can trigger it anytime.\n` +
      `3. Do NOT start generating output yet. Reply only with: "Skill '${name}' saved & active. Send Step 2 with your topic to start!"\n\n` +
      `---\n\n` +
      `## Step 2: Start the Skill & Follow Steps\n\n` +
      `Start the saved "${name}" skill now on this topic:\n\n` +
      `Topic: {{YOUR_TOPIC}}\n\n` +
      `Follow the skill's exact instructions step by step:\n` +
      `1. PLAN & HOOK: Outline the goal, constraints, and key approach.\n` +
      `2. CHECKPOINT: Show the draft plan and wait for confirmation (or auto-proceed if I say "auto").\n` +
      `3. EXECUTE: Build the complete deliverable following every SKILL.md rule.\n` +
      `4. VERIFY & PACKAGE: Review quality and summarize outputs.`
    );
  },

  async ensureLoaded() {
    if (this.loaded) return;
    this.loaded = true;
    await this.loadMeta();
    await this.runSearch(true);
  },

  async loadMeta() {
    try {
      const r = await fetch("/api/explore/meta");
      if (!r.ok) return;
      const data = await r.json();
      this.categories = data.categories || [];
      const sub = document.getElementById("exploreMetaSubtitle");
      const badge = document.getElementById("exploreSourceBadge");
      if (sub) {
        sub.textContent = `Indexing ${Number(data.skills_count || 42828).toLocaleString()}+ skills across ${this.categories.length || 61}+ categories — zero ads, zero redirects.`;
      }
      if (badge) {
        badge.textContent = data.offline ? "OFFLINE CACHE" : "LIVE API • AD-FREE";
        badge.className = `pill ${data.offline ? "pill-amber" : "pill-green"}`;
      }
      this.renderCategories();
    } catch {
      // Quiet fallback
    }
  },

  renderCategories() {
    const wrap = document.getElementById("exploreCategoryPills");
    if (!wrap) return;
    const allPill = `<button class="filter-pill ${this.activeCategory === "" ? "active" : ""}" data-cat="" type="button">All Categories</button>`;
    const pills = this.categories
      .slice(0, 40)
      .map(
        (c) =>
          `<button class="filter-pill ${this.activeCategory === c.slug ? "active" : ""}" data-cat="${this.esc(c.slug)}" type="button">${this.esc(c.name)}</button>`
      )
      .join("");
    wrap.innerHTML = allPill + pills;
    wrap.querySelectorAll("[data-cat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.activeCategory = btn.dataset.cat;
        this.renderCategories();
        this.runSearch(true);
      });
    });
  },

  async runSearch(reset = false) {
    if (reset) {
      this.offset = 0;
      this.items = [];
    }
    const grid = document.getElementById("exploreGrid");
    const empty = document.getElementById("exploreEmpty");
    const moreBtn = document.getElementById("exploreLoadMoreBtn");
    if (reset && grid) grid.innerHTML = `<div class="muted-text">Loading skills...</div>`;

    const params = new URLSearchParams({
      q: this.query,
      category: this.activeCategory,
      sort: this.sort,
      limit: String(this.limit),
      offset: String(this.offset),
    });

    try {
      const r = await fetch(`/api/explore/search?${params.toString()}`);
      if (!r.ok) return;
      const data = await r.json();
      const newItems = data.items || [];
      this.items = reset ? newItems : this.items.concat(newItems);
      this.total = data.total || this.items.length;

      const badge = document.getElementById("exploreSourceBadge");
      if (badge) {
        badge.textContent = data.offline ? "OFFLINE CACHE" : "LIVE API • AD-FREE";
        badge.className = `pill ${data.offline ? "pill-amber" : "pill-green"}`;
      }

      if (empty) empty.classList.toggle("hidden", this.items.length > 0);
      this.renderGrid();
      if (moreBtn) {
        moreBtn.classList.toggle("hidden", this.items.length >= this.total || newItems.length < this.limit);
      }
    } catch {
      if (grid) grid.innerHTML = `<div class="empty-state">Could not reach local Explore proxy.</div>`;
    }
  },

  renderGrid() {
    const grid = document.getElementById("exploreGrid");
    if (!grid) return;
    grid.innerHTML = this.items
      .map((item, idx) => {
        const hasGh = this.isValidHttps(item.github_url);
        return `
        <article class="explore-card">
          <div class="card-header-row" style="margin-bottom: 4px;">
            <span class="pill pill-amber">${this.esc(item.category || "skill")}</span>
            <span class="mono-label">★ ${this.fmtNum(item.stars)}</span>
          </div>
          <h3 class="explore-card-title">${this.esc(item.name)}</h3>
          <p class="explore-card-desc">${this.esc((item.description || "").slice(0, 140))}</p>
          <div class="explore-card-meta">
            <span>↓ ${this.fmtNum(item.installs)} installs</span>
            <span>${this.esc(item.author || "community")}</span>
          </div>
          <div class="explore-card-actions wrap">
            <button class="btn btn-outline btn-xs" type="button" data-preview-idx="${idx}">View SKILL.md &amp; Prompt</button>
            ${
              hasGh
                ? `<a class="btn btn-amber btn-xs" href="${this.esc(item.github_url)}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>`
                : ""
            }
            <button class="btn btn-crimson btn-xs" type="button" data-import-idx="${idx}">Save Local</button>
          </div>
        </article>
      `;
      })
      .join("");

    grid.querySelectorAll("[data-preview-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const it = this.items[Number(btn.dataset.previewIdx)];
        if (it) this.openPreview(it);
      });
    });
    grid.querySelectorAll("[data-import-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const it = this.items[Number(btn.dataset.importIdx)];
        if (it) this.importSkill(it);
      });
    });
  },

  updateGithubLinkUI(githubUrl) {
    const gh = document.getElementById("exploreGithubLink");
    const linkBar = document.getElementById("exploreLinkBar");
    const urlText = document.getElementById("exploreGithubUrlText");
    const copyUrlBtn = document.getElementById("exploreCopyUrlBtn");
    const valid = this.isValidHttps(githubUrl);

    if (gh) {
      gh.href = valid ? githubUrl : "#";
      gh.classList.toggle("hidden", !valid);
    }
    if (copyUrlBtn) {
      copyUrlBtn.classList.toggle("hidden", !valid);
    }
    if (urlText) {
      urlText.textContent = valid ? githubUrl : "No direct GitHub URL provided by upstream API";
    }
    if (linkBar) {
      linkBar.classList.remove("hidden");
    }
  },

  async openPreview(item) {
    this.activeItem = { ...item };
    document.getElementById("exploreModalCategory").textContent = item.category || "COMMUNITY";
    document.getElementById("exploreModalTitle").textContent = item.name || item.slug;
    document.getElementById("exploreModalStats").textContent = `★ ${this.fmtNum(item.stars)} stars  •  ↓ ${this.fmtNum(item.installs)} installs`;
    document.getElementById("exploreModalDesc").textContent = item.description || "";

    this.updateGithubLinkUI(item.github_url);

    const mdPre = document.getElementById("exploreModalMarkdown");
    mdPre.textContent = item.markdown || "Loading full SKILL.md and verified GitHub source...";
    window.RePlace.openModal("exploreModal");

    try {
      const safeSlug = String(item.slug || "")
        .split("/")
        .map((seg) => encodeURIComponent(seg))
        .join("/");
      const resp = await fetch("/api/explore/item/" + safeSlug);
      if (resp.ok) {
        const data = await resp.json();
        const full = data.item || {};
        const mergedGithub = full.github_url || item.github_url || "";
        const mergedItem = {
          ...item,
          ...full,
          github_url: mergedGithub,
        };
        this.activeItem = mergedItem;

        // ALWAYS update visible GitHub source link bar after async fetch
        this.updateGithubLinkUI(mergedGithub);

        if (full.description) {
          document.getElementById("exploreModalDesc").textContent = full.description;
        }
        if (typeof full.stars === "number" || typeof full.installs === "number") {
          document.getElementById("exploreModalStats").textContent =
            `★ ${this.fmtNum(mergedItem.stars)} stars  •  ↓ ${this.fmtNum(mergedItem.installs)} installs`;
        }

        const freshMd = (full.markdown || item.markdown || "").trim();
        if (freshMd) {
          mdPre.textContent = freshMd;
        } else {
          mdPre.textContent = this.buildSaveFromGitHubPrompt(mergedItem);
        }
      }
    } catch {
      if (!item.markdown) {
        mdPre.textContent = this.buildSaveFromGitHubPrompt(item);
      }
    }
  },

  async importSkill(item) {
    try {
      const r = await fetch("/api/skills/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          slug: item.slug || item.name,
          name: item.name || item.slug,
          markdown: item.markdown || `# ${item.name}\n\n${item.description || ""}`,
          repo: item.github_url || item.repo || "",
        }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => ({}));
        window.RePlace.toast(err.detail || "Failed to import skill", "error");
        return;
      }
      const data = await r.json();
      window.RePlace.toast(data.message || "Saved to local skills/!", "success");
      window.RePlaceSkills?.load();
    } catch {
      window.RePlace.toast("Error importing skill locally", "error");
    }
  },

  init() {
    document.getElementById("exploreSearchBtn")?.addEventListener("click", () => {
      this.query = document.getElementById("exploreSearchInput")?.value || "";
      this.runSearch(true);
    });
    document.getElementById("exploreSearchInput")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        this.query = e.target.value;
        this.runSearch(true);
      }
    });
    document.getElementById("exploreSortSelect")?.addEventListener("change", (e) => {
      this.sort = e.target.value;
      this.runSearch(true);
    });
    document.getElementById("exploreLoadMoreBtn")?.addEventListener("click", () => {
      this.offset += this.limit;
      this.runSearch(false);
    });
    document.getElementById("exploreCopyUrlBtn")?.addEventListener("click", () => {
      const url = this.activeItem?.github_url || "";
      if (this.isValidHttps(url)) {
        window.RePlace.copyText(url, "Copied GitHub Source URL!");
      }
    });
    document.getElementById("exploreCopyPromptBtn")?.addEventListener("click", () => {
      if (!this.activeItem) return;
      const freshMd = (this.activeItem.markdown || "").trim() ||
        (document.getElementById("exploreModalMarkdown")?.textContent || "").trim();
      const freshItem = {
        ...this.activeItem,
        markdown: freshMd,
      };
      const prompt = this.buildSaveFromGitHubPrompt(freshItem);
      window.RePlace.copyText(prompt, "Copied Save → Start Gemini Prompt!");
    });
    document.getElementById("exploreImportBtn")?.addEventListener("click", () => {
      if (this.activeItem) this.importSkill(this.activeItem);
    });
    document.getElementById("exploreRenderInStudioBtn")?.addEventListener("click", async () => {
      if (!this.activeItem) return;
      const item = this.activeItem;
      const rawSlug = String(item.slug || item.name || "custom-skill");
      try {
        const r = await fetch("/api/skills/import", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            slug: rawSlug,
            name: item.name || rawSlug,
            markdown: (item.markdown || "").trim() || `# ${item.name}\n\n${item.description || ""}`,
            repo: item.github_url || item.repo || "",
          }),
        });
        const saved = await r.json().catch(() => ({}));
        if (!r.ok) {
          window.RePlace.toast(saved.detail || "Could not prepare skill for Studio", "error");
          return;
        }
        await window.RePlaceSkills?.load();
        const found = (window.RePlaceSkills?.skills || []).find((s) => s.id === saved.slug);
        if (found && window.RePlaceStudio?.handoffToStudio) {
          window.RePlaceStudio.handoffToStudio(found);
        } else {
          window.RePlaceStudio?.handoffToStudio({
            id: saved.slug,
            title: item.name || saved.slug,
            format: "9:16",
            has_skill_md: true,
            source_badge: "Imported Repo",
            dna_tags: [item.category || "Community", "Imported SKILL.md"],
            preview_url: "",
          });
        }
      } catch {
        window.RePlace.toast("Error importing skill to Studio", "error");
      }
    });
  },
};

document.addEventListener("DOMContentLoaded", () => window.RePlaceExplore.init());
