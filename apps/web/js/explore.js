/* RePlace v2.0 — Tab 3: Explore 42,828+ Skills Directory (Proxied, Ad-Free, Inline SKILL.md & Local Import) */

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
      .map(
        (item, idx) => `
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
          <div class="explore-card-actions">
            <button class="btn btn-outline btn-xs" type="button" data-preview-idx="${idx}">Preview SKILL.md</button>
            <button class="btn btn-crimson btn-xs" type="button" data-import-idx="${idx}">Save Local</button>
          </div>
        </article>
      `
      )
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

  async openPreview(item) {
    this.activeItem = item;
    document.getElementById("exploreModalCategory").textContent = item.category || "COMMUNITY";
    document.getElementById("exploreModalTitle").textContent = item.name || item.slug;
    document.getElementById("exploreModalStats").textContent = `★ ${this.fmtNum(item.stars)} stars  •  ↓ ${this.fmtNum(item.installs)} installs`;
    document.getElementById("exploreModalDesc").textContent = item.description || "";
    const gh = document.getElementById("exploreGithubLink");
    if (gh) {
      gh.href = item.github_url || "https://github.com/deepsingh-co/fashion-auto";
      gh.classList.toggle("hidden", !item.github_url);
    }
    const mdPre = document.getElementById("exploreModalMarkdown");
    mdPre.textContent = item.markdown || "Loading full SKILL.md...";
    window.RePlace.openModal("exploreModal");

    try {
      const r = await fetch(`/api/explore/item/${encodeURIComponent(item.slug)}`);
      if (r.ok) {
        const data = await r.json();
        const full = data.item || {};
        this.activeItem = { ...item, ...full };
        mdPre.textContent = full.markdown || item.description || "No SKILL.md content available.";
      }
    } catch {
      // Keep existing preview text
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
    document.getElementById("exploreCopyPromptBtn")?.addEventListener("click", () => {
      if (!this.activeItem) return;
      const md = document.getElementById("exploreModalMarkdown")?.textContent || this.activeItem.description || "";
      const prompt = `Load this creator skill inside Gemini App:\n\n**Skill:** ${this.activeItem.name}\n\n${md}\n\nConfirm once loaded.`;
      window.RePlace.copyText(prompt, "Copied as Gemini Prompt!");
    });
    document.getElementById("exploreImportBtn")?.addEventListener("click", () => {
      if (this.activeItem) this.importSkill(this.activeItem);
    });
  },
};

document.addEventListener("DOMContentLoaded", () => window.RePlaceExplore.init());
