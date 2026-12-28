"""Export a standalone static public landing page to landing/index.html (GitHub Pages / Vercel ready)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from apps.api.config import BRAND_TAGLINE, get_discord_url, get_github_repo_url
from apps.api.services.skills_catalog import list_all_skills


def build_static_landing() -> Path:
    css_path = ROOT_DIR / "apps" / "web" / "css" / "styles.css"
    css_text = css_path.read_text(encoding="utf-8")

    repo_url = get_github_repo_url()
    discord_url = get_discord_url()
    skills = list_all_skills()

    # Keep only public-safe fields (zero local secrets, zero machine paths)
    public_skills = []
    for s in skills[:16]:
        public_skills.append(
            {
                "id": s["id"],
                "title": s["title"],
                "subtitle": s["subtitle"],
                "category": s["category"],
                "tags": s.get("tags", []),
                "format": s.get("format", "9:16"),
                "duration": s.get("duration", "30–60 sec"),
                "accent": s.get("accent", "#DC2626"),
                "surface": s.get("surface", "#18181B"),
                "code": s.get("code", "00"),
                "source": s.get("source", "blueprint"),
                "description": s.get("description", ""),
                "reference_media": s.get("reference_media", []),
                "sample_topic": s.get("sample_topic", ""),
                "workflow": s.get("workflow", []),
                "github_url": s.get("github_url", f"{repo_url}/tree/main/skills/{s['id']}"),
                "prompt_1": s.get("prompt_1", ""),
                "prompt_2_template": s.get("prompt_2_template", ""),
            }
        )

    skills_json = json.dumps(public_skills, ensure_ascii=False).replace("</", "<\\/")
    discord_href = discord_url if discord_url else "#setup"
    discord_attr = 'target="_blank" rel="noopener noreferrer"' if discord_url else 'data-open-setup="1"'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RePlace — 16 AI Video Skills &amp; Local Studio</title>
  <meta name="description" content="{BRAND_TAGLINE} Free open-source creator video skills hub and local AI video studio." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet" />
  <style>
{css_text}
  </style>
</head>
<body>
  <header class="navbar">
    <div class="nav-inner">
      <a href="#top" class="brand">
        <span class="brand-logo" aria-hidden="true">R</span>
        <span class="brand-text">
          <span class="brand-name">RePlace</span>
          <span class="brand-sub">16 SKILLS HUB</span>
        </span>
      </a>
      <div class="nav-actions">
        <button class="btn btn-crimson btn-sm" id="openSetupBtn" type="button">Run Local Studio</button>
        <a href="{repo_url}" target="_blank" rel="noopener noreferrer" class="btn btn-amber btn-sm">⑂ Fork Repo</a>
        <a href="{discord_href}" {discord_attr} class="btn btn-outline btn-sm">Discord</a>
      </div>
    </div>
  </header>

  <main class="page-shell" id="top">
    <div class="hero-card">
      <div class="hero-eyebrow">
        <span class="pill pill-crimson">OPEN SOURCE • LOCAL-FIRST</span>
        <span class="pill pill-amber">16 CREATOR SKILLS</span>
      </div>
      <h1 class="hero-title">Everything can be replaced, <span class="text-crimson">but not RePlace.</span></h1>
      <p class="hero-subtitle">
        Pick from <strong>16 curated AI video skills</strong>, copy Master Prompt 1 &amp; Prompt 2 directly into Gemini App,
        or fork the repo and launch the full <strong>RePlace Local Auto Video Studio</strong> in one command.
      </p>
      <div class="hero-cta-row">
        <button class="btn btn-crimson" id="heroSetupBtn" type="button">1-Command Local Studio Setup</button>
        <a class="btn btn-amber" href="{repo_url}" target="_blank" rel="noopener noreferrer">⑂ Fork on GitHub</a>
        <a class="btn btn-outline" href="#skillsSection">Browse 16 Skills ↓</a>
      </div>
    </div>

    <div class="panel-card howto-card">
      <div class="howto-head">
        <div>
          <span class="section-kicker">INTERACTIVE WALKTHROUGH</span>
          <h2 class="section-title">How to Use Any Skill in 60 Seconds</h2>
        </div>
        <button id="howtoToggleBtn" class="btn btn-outline btn-xs" type="button">⏸ Pause</button>
      </div>
      <div class="howto-steps" id="howtoSteps">
        <button class="howto-step active" data-step="0" type="button"><span class="step-num">1</span><span class="step-label">Choose Skill</span><span class="step-desc">Pick from the 16 visual boxes</span></button>
        <button class="howto-step" data-step="1" type="button"><span class="step-num">2</span><span class="step-label">Copy Prompt 1</span><span class="step-desc">Load the Master Skill rules</span></button>
        <button class="howto-step" data-step="2" type="button"><span class="step-num">3</span><span class="step-label">Open Gemini App</span><span class="step-desc">Paste Prompt 1 in a new chat</span></button>
        <button class="howto-step" data-step="3" type="button"><span class="step-num">4</span><span class="step-label">Copy Prompt 2</span><span class="step-desc">Add your topic &amp; reference pack</span></button>
        <button class="howto-step" data-step="4" type="button"><span class="step-num">5</span><span class="step-label">Generate Video</span><span class="step-desc">Storyboard, voiceover &amp; 1080p</span></button>
      </div>
      <div class="howto-progress-track"><div class="howto-progress-bar" id="howtoProgressBar"></div></div>
    </div>

    <section id="skillsSection">
      <div class="toolbar-card">
        <div class="filter-pills" id="skillFilterPills">
          <button class="filter-pill active" data-filter="All">All 16</button>
          <button class="filter-pill" data-filter="2D Animation">2D Animation</button>
          <button class="filter-pill" data-filter="Documentary">Documentary</button>
          <button class="filter-pill" data-filter="3D & Voxel">3D &amp; Voxel</button>
          <button class="filter-pill" data-filter="Dev Reels">Dev Reels</button>
          <button class="filter-pill" data-filter="Faceless">Faceless</button>
          <button class="filter-pill" data-filter="Shorts">Shorts</button>
        </div>
        <div class="toolbar-right">
          <input type="search" id="skillSearchInput" class="input input-sm" placeholder="Filter skills..." />
          <div class="view-toggle">
            <button id="viewScrollBtn" class="toggle-btn active" type="button">↔ Scroll</button>
            <button id="viewGridBtn" class="toggle-btn" type="button">⊞ Grid</button>
          </div>
        </div>
      </div>

      <div id="skillsMarqueeWrap" class="marquee-wrap">
        <div class="marquee-meta">
          <span class="mono-label" id="skillsCountLabel">SHOWING 16 SKILLS</span>
          <button id="marqueePauseBtn" class="btn btn-outline btn-xs" type="button">⏸ Pause Scroll</button>
        </div>
        <div class="marquee-viewport"><div class="marquee-track" id="skillsMarqueeTrack"></div></div>
      </div>
      <div id="skillsGridWrap" class="skills-grid hidden"></div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div><strong>RePlace v2.0</strong> — <span>"{BRAND_TAGLINE}"</span></div>
      <div class="footer-links">
        <a href="{repo_url}" target="_blank" rel="noopener noreferrer">GitHub Repo</a>
        <span>•</span>
        <span>Static Public Export</span>
      </div>
    </div>
  </footer>

  <!-- Skill Detail Modal -->
  <div id="skillModal" class="modal-overlay hidden" role="dialog" aria-modal="true">
    <div class="modal-card modal-lg">
      <div class="modal-header">
        <div>
          <div class="modal-eyebrow-row">
            <span class="pill pill-crimson" id="skillModalCategory"></span>
            <span class="pill pill-amber" id="skillModalFormat"></span>
          </div>
          <h2 id="skillModalTitle" class="modal-title"></h2>
          <p id="skillModalSubtitle" class="muted-text"></p>
        </div>
        <button class="modal-close" data-close-modal="skillModal" type="button">×</button>
      </div>
      <div class="modal-body">
        <div class="skill-link-bar">
          <a id="skillOpenLinkBtn" class="btn btn-crimson btn-sm" href="#" target="_blank" rel="noopener noreferrer">↗ Open Skill Link</a>
          <button id="skillCopyLinkBtn" class="btn btn-outline btn-sm" type="button">Copy GitHub URL</button>
          <span class="mono-url" id="skillGithubUrlText"></span>
        </div>
        <p id="skillModalDesc" class="modal-desc"></p>
        <div class="topic-customizer">
          <label class="field-label" for="skillTopicLiveInput">Your Video Topic (updates Prompt 2 live)</label>
          <input type="text" id="skillTopicLiveInput" class="input" />
        </div>
        <div class="prompt-grid">
          <div class="prompt-box">
            <div class="prompt-box-head"><span><strong>Prompt 1</strong> — Master Skill</span><button id="copyPrompt1Btn" class="btn btn-crimson btn-xs" type="button">Copy Prompt 1</button></div>
            <pre id="skillPrompt1Text" class="prompt-pre"></pre>
          </div>
          <div class="prompt-box">
            <div class="prompt-box-head"><span><strong>Prompt 2</strong> — Topic + Media</span><button id="copyPrompt2Btn" class="btn btn-amber btn-xs" type="button">Copy Prompt 2</button></div>
            <pre id="skillPrompt2Text" class="prompt-pre"></pre>
          </div>
        </div>
        <div class="mt-16">
          <span class="mono-label">BUNDLED REFERENCE MEDIA &amp; SPECS</span>
          <div id="skillRefTags" class="ref-tags-row"></div>
        </div>
        <div class="workflow-section">
          <span class="mono-label">HOW THIS SKILL WORKS</span>
          <div id="skillWorkflowRow" class="workflow-row"></div>
        </div>
      </div>
    </div>
  </div>

  <!-- 1-Command Local Studio Setup Modal -->
  <div id="setupModal" class="modal-overlay hidden" role="dialog" aria-modal="true">
    <div class="modal-card">
      <div class="modal-header">
        <div>
          <span class="pill pill-crimson">ZERO CLOUD HOSTING</span>
          <h2 class="modal-title">Run RePlace Local Studio</h2>
        </div>
        <button class="modal-close" data-close-modal="setupModal" type="button">×</button>
      </div>
      <div class="modal-body">
        <p class="modal-desc">Fork the repository first so future skills sync cleanly, then run one command on your PC to launch the full studio with Auto Video Generation &amp; 42K+ Explore Proxy.</p>
        <label class="field-label">Windows (PowerShell)</label>
        <div class="cmd-box">
          <code>git clone {repo_url}.git; cd fashion-auto; .\\setup.ps1</code>
          <button class="btn btn-crimson btn-xs" type="button" data-copy="git clone {repo_url}.git; cd fashion-auto; .\\setup.ps1">Copy</button>
        </div>
        <label class="field-label">macOS / Linux (Bash)</label>
        <div class="cmd-box">
          <code>git clone {repo_url}.git &amp;&amp; cd fashion-auto &amp;&amp; chmod +x setup.sh &amp;&amp; ./setup.sh</code>
          <button class="btn btn-amber btn-xs" type="button" data-copy="git clone {repo_url}.git && cd fashion-auto && chmod +x setup.sh && ./setup.sh">Copy</button>
        </div>
      </div>
    </div>
  </div>

  <div id="toastStack" class="toast-stack"></div>

  <script>
    const SKILLS = {skills_json};
    let activeFilter = "All", searchQuery = "", viewMode = "scroll", marqueePaused = false, howtoStep = 0, howtoPlaying = true, activeSkill = null;
    const esc = (s) => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
    const toast = (m) => {{ const t = document.createElement("div"); t.className = "toast toast-success"; t.textContent = m; document.getElementById("toastStack").appendChild(t); setTimeout(() => t.remove(), 2600); }};
    const copy = async (txt, msg) => {{ try {{ await navigator.clipboard.writeText(txt); toast(msg); }} catch {{ toast("Press Ctrl+C to copy"); }} }};
    const openM = (id) => document.getElementById(id).classList.remove("hidden");
    const closeM = (id) => document.getElementById(id).classList.add("hidden");

    function renderCard(s) {{
      return `<button type="button" class="skill-card" data-id="${{esc(s.id)}}">
        <div class="skill-thumb" style="background:${{esc(s.surface || '#18181B')}}">
          <div class="skill-thumb-overlay"><span class="skill-code-badge">#${{esc(s.code)}}</span><span class="skill-fmt-badge">${{esc(s.format)}}</span></div>
          <div class="skill-art-label" style="border-left:5px solid ${{esc(s.accent || '#DC2626')}};padding-left:10px">${{esc(s.title)}}</div>
        </div>
        <div class="skill-card-body">
          <h3 class="skill-card-title">${{esc(s.title)}}</h3>
          <p class="skill-card-sub">${{esc(s.subtitle)}}</p>
          <div class="skill-card-foot"><span class="${{s.source === 'local' ? 'source-local' : 'source-blueprint'}}">${{s.source === 'local' ? '● LOCAL SKILL' : '◌ BLUEPRINT'}}</span><span>${{esc(s.duration)}}</span></div>
        </div>
      </button>`;
    }}

    function render() {{
      const q = searchQuery.toLowerCase();
      const list = SKILLS.filter((s) => (activeFilter === "All" || s.category === activeFilter || (s.tags||[]).includes(activeFilter)) && (!q || s.title.toLowerCase().includes(q) || s.subtitle.toLowerCase().includes(q)));
      document.getElementById("skillsCountLabel").textContent = `SHOWING ${{list.length}} OF ${{SKILLS.length}} SKILLS`;
      const mw = document.getElementById("skillsMarqueeWrap"), gw = document.getElementById("skillsGridWrap"), tr = document.getElementById("skillsMarqueeTrack");
      if (viewMode === "scroll") {{
        mw.classList.remove("hidden"); gw.classList.add("hidden");
        const html = list.map(renderCard).join("");
        tr.innerHTML = list.length > 2 ? html + html : html;
        tr.classList.toggle("paused", marqueePaused || list.length <= 2);
      }} else {{
        mw.classList.add("hidden"); gw.classList.remove("hidden");
        gw.innerHTML = list.map(renderCard).join("");
      }}
      document.querySelectorAll(".skill-card[data-id]").forEach((btn) => btn.addEventListener("click", () => openSkill(SKILLS.find((x) => x.id === btn.dataset.id))));
    }}

    function updatePrompt2() {{
      if (!activeSkill) return;
      const topic = document.getElementById("skillTopicLiveInput").value.trim() || activeSkill.sample_topic;
      document.getElementById("skillPrompt2Text").textContent = (activeSkill.prompt_2_template || "").replace(/\\{{\\{{TOPIC\\}}\\}}/g, topic);
    }}

    function openSkill(s) {{
      if (!s) return; activeSkill = s;
      document.getElementById("skillModalCategory").textContent = s.category;
      document.getElementById("skillModalFormat").textContent = `${{s.format}} • ${{s.duration}}`;
      document.getElementById("skillModalTitle").textContent = s.title;
      document.getElementById("skillModalSubtitle").textContent = s.subtitle;
      document.getElementById("skillModalDesc").textContent = s.description;
      document.getElementById("skillOpenLinkBtn").href = s.github_url;
      document.getElementById("skillGithubUrlText").textContent = s.github_url;
      document.getElementById("skillTopicLiveInput").value = s.sample_topic;
      document.getElementById("skillPrompt1Text").textContent = s.prompt_1;
      updatePrompt2();
      document.getElementById("skillRefTags").innerHTML = (s.reference_media || []).map((r) => `<span class="ref-tag">${{esc(r)}}</span>`).join("");
      document.getElementById("skillWorkflowRow").innerHTML = (s.workflow || []).map((st, i) => `<div class="workflow-stage"><span class="workflow-stage-num">STEP ${{i+1}}</span><strong>${{esc(st.stage)}}</strong><span>${{esc(st.detail)}}</span></div>`).join("");
      openM("skillModal");
    }}

    function setStep(i) {{
      howtoStep = i;
      document.querySelectorAll("#howtoSteps .howto-step").forEach((b, idx) => b.classList.toggle("active", idx === i));
      document.getElementById("howtoProgressBar").style.width = `${{(i+1)*20}}%`;
    }}
    setInterval(() => {{ if (howtoPlaying) setStep((howtoStep + 1) % 5); }}, 3000);
    document.querySelectorAll("#howtoSteps .howto-step").forEach((b) => b.addEventListener("click", () => setStep(Number(b.dataset.step))));
    document.getElementById("howtoToggleBtn").addEventListener("click", (e) => {{ howtoPlaying = !howtoPlaying; e.currentTarget.textContent = howtoPlaying ? "⏸ Pause" : "▶ Play"; }});
    document.querySelectorAll("#skillFilterPills .filter-pill").forEach((p) => p.addEventListener("click", () => {{ document.querySelectorAll("#skillFilterPills .filter-pill").forEach((x) => x.classList.remove("active")); p.classList.add("active"); activeFilter = p.dataset.filter; render(); }}));
    document.getElementById("skillSearchInput").addEventListener("input", (e) => {{ searchQuery = e.target.value; render(); }});
    document.getElementById("viewScrollBtn").addEventListener("click", () => {{ viewMode = "scroll"; viewScrollBtn.classList.add("active"); viewGridBtn.classList.remove("active"); render(); }});
    document.getElementById("viewGridBtn").addEventListener("click", () => {{ viewMode = "grid"; viewGridBtn.classList.add("active"); viewScrollBtn.classList.remove("active"); render(); }});
    document.getElementById("marqueePauseBtn").addEventListener("click", (e) => {{ marqueePaused = !marqueePaused; e.currentTarget.textContent = marqueePaused ? "▶ Resume Scroll" : "⏸ Pause Scroll"; document.getElementById("skillsMarqueeTrack").classList.toggle("paused", marqueePaused); }});
    document.getElementById("skillTopicLiveInput").addEventListener("input", updatePrompt2);
    document.getElementById("skillCopyLinkBtn").addEventListener("click", () => activeSkill && copy(activeSkill.github_url, "Copied GitHub URL"));
    document.getElementById("copyPrompt1Btn").addEventListener("click", () => copy(document.getElementById("skillPrompt1Text").textContent, "Prompt 1 copied!"));
    document.getElementById("copyPrompt2Btn").addEventListener("click", () => copy(document.getElementById("skillPrompt2Text").textContent, "Prompt 2 copied!"));
    document.getElementById("openSetupBtn").addEventListener("click", () => openM("setupModal"));
    document.getElementById("heroSetupBtn").addEventListener("click", () => openM("setupModal"));
    document.querySelectorAll("[data-open-setup]").forEach((el) => el.addEventListener("click", (e) => {{ e.preventDefault(); openM("setupModal"); }}));
    document.querySelectorAll("[data-copy]").forEach((el) => el.addEventListener("click", () => copy(el.dataset.copy, "Command copied!")));
    document.querySelectorAll("[data-close-modal]").forEach((el) => el.addEventListener("click", () => closeM(el.dataset.closeModal)));
    document.querySelectorAll(".modal-overlay").forEach((m) => m.addEventListener("click", (e) => {{ if (e.target === m) m.classList.add("hidden"); }}));
    render();
  </script>
</body>
</html>
"""
    out_dir = ROOT_DIR / "landing"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "index.html"
    out_file.write_text(html, encoding="utf-8")
    return out_file


if __name__ == "__main__":
    result = build_static_landing()
    print(f"[OK] Exported standalone landing page -> {result} ({result.stat().st_size:,} bytes)")
