/* RePlace — shared UI helpers: escaping, icons, toasts, formatting, status maps. */
(function () {
  "use strict";
  window.RP = window.RP || {};

  const ICONS = {
    sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>',
    plug: '<path d="M9 2v6M15 2v6M6 8h12v3a6 6 0 0 1-12 0V8zM12 17v5"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/><path d="M12 14v3l2 1"/>',
    table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16M15 4v16"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>',
    download: '<path d="M12 4v11M7.5 11.5L12 16l4.5-4.5M4 20h16"/>',
    external: '<path d="M7 17L17 7M9 7h8v8"/>',
    arrowLeft: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    chevronRight: '<path d="M9 6l6 6-6 6"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.5 4.5L20 16M20 20v-4h-4"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    alert: '<path d="M12 4l9.5 16.5h-19L12 4z"/><path d="M12 10v4M12 17.2v.1"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="M10.8 12.2L20 3M16 7l3 3M13 10l2 2"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    play: '<path d="M7 4.5v15l12-7.5-12-7.5z"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    film: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="M21 16l-5-5-9 9"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.8v.1"/>',
    upload: '<path d="M12 16V5M7.5 9.5L12 5l4.5 4.5M4 20h16"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/>',
    send: '<path d="M21 3L3 10.5l7 2.5 2.5 7L21 3z"/><path d="M10 13l4.5-4.5"/>',
    eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    logout: '<path d="M10 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4M15 8l4 4-4 4M19 12H9"/>',
    bolt: '<path d="M13 2L4 14h6l-1 8 9-12h-6l1-8z"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z"/><path d="M9 12l2 2 4-4"/>',
    wand: '<path d="M15 4V2M15 10V8M11 6H9M21 6h-2M18.5 3.5l-1 1M18.5 8.5l-1-1M11.5 3.5l1 1M4 20L13 11"/>',
    volume: '<path d="M4 9.5v5h3.8l4.7 3.8V5.7L7.8 9.5H4z"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.6 7.6 0 0 1 0 11"/>',
    music: '<path d="M9 17.5V5.8l10-2v11.4"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.2" r="2.5"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/>',
    layers: '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
    folderCheck: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/><path d="M9 13.5l2 2 4-4"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z"/>'
  };

  function esc(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function icon(name, cls) {
    const body = ICONS[name] || "";
    return '<svg class="ico ' + esc(cls || "") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + "</svg>";
  }

  function qs(selector, root) {
    return (root || document).querySelector(selector);
  }

  function qsa(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }

  function toast(message, kind, ms) {
    const root = document.getElementById("toast-root");
    if (!root) { return; }
    const k = kind === "success" || kind === "error" || kind === "info" ? kind : "info";
    const iconName = k === "success" ? "check" : k === "error" ? "alert" : "info";
    const el = document.createElement("div");
    el.className = "toast toast-" + k;
    el.setAttribute("role", k === "error" ? "alert" : "status");
    el.innerHTML = icon(iconName) + "<span>" + esc(message) + "</span>";
    const remove = function () {
      if (!el.isConnected) { return; }
      el.classList.add("leaving");
      setTimeout(function () { if (el.isConnected) { el.remove(); } }, 220);
    };
    el.addEventListener("click", remove);
    root.appendChild(el);
    while (root.children.length > 4) { root.firstElementChild.remove(); }
    setTimeout(remove, ms || 4600);
  }

  function parseDate(iso) {
    if (!iso) { return null; }
    let value = String(iso);
    if (!/[zZ]|[+-]\d{2}:?\d{2}$/.test(value)) { value += "Z"; }
    const d = new Date(value);
    return isNaN(d.getTime()) ? null : d;
  }

  function fmtDate(iso) {
    const d = parseDate(iso);
    if (!d) { return "—"; }
    return d.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
  }

  function fmtShort(iso) {
    const d = parseDate(iso);
    if (!d) { return "—"; }
    return d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
  }

  function timeAgo(iso) {
    const d = parseDate(iso);
    if (!d) { return ""; }
    const diff = Date.now() - d.getTime();
    const sec = Math.round(diff / 1000);
    if (sec < 45) { return "just now"; }
    const min = Math.round(sec / 60);
    if (min < 60) { return min + "m ago"; }
    const hr = Math.round(min / 60);
    if (hr < 24) { return hr + "h ago"; }
    const day = Math.round(hr / 24);
    if (day < 7) { return day + "d ago"; }
    return fmtShort(iso);
  }

  function fmtBytes(n) {
    const num = Number(n) || 0;
    if (num < 1024) { return num + " B"; }
    if (num < 1024 * 1024) { return (num / 1024).toFixed(1) + " KB"; }
    return (num / (1024 * 1024)).toFixed(1) + " MB";
  }

  function initials(name, email) {
    const source = String(name || email || "?").trim();
    const parts = source.split(/\s+/).filter(Boolean);
    let out = "";
    if (parts.length >= 2) {
      out = parts[0].charAt(0) + parts[parts.length - 1].charAt(0);
    } else {
      out = source.slice(0, 2);
    }
    return out.toUpperCase();
  }

  const PROJECT_STATUS = {
    queued: { label: "Queued", cls: "pill-slate", pulse: true },
    generating: { label: "Writing storyboard", cls: "pill-amber", pulse: true },
    rendering: { label: "Rendering video + audio", cls: "pill-amber", pulse: true },
    revising: { label: "Revising draft", cls: "pill-amber", pulse: true },
    packaging: { label: "Packaging", cls: "pill-amber", pulse: true },
    draft_ready: { label: "Draft ready", cls: "pill-green", pulse: false },
    packaged: { label: "Packaged", cls: "pill-green", pulse: false },
    failed: { label: "Failed", cls: "pill-red", pulse: false }
  };

  const ACTIVE_STATUSES = { queued: true, generating: true, rendering: true, revising: true, packaging: true };

  const PUBLISH_STATUS = {
    queued: { label: "Queued", cls: "pill-slate", pulse: false },
    uploading: { label: "Uploading", cls: "pill-amber", pulse: true },
    published: { label: "Published", cls: "pill-green", pulse: false },
    failed: { label: "Failed", cls: "pill-red", pulse: false }
  };

  function projectStatus(status) {
    return PROJECT_STATUS[status] || { label: String(status || "Unknown"), cls: "pill-slate", pulse: false };
  }

  function publishStatus(status) {
    return PUBLISH_STATUS[status] || { label: String(status || "Unknown"), cls: "pill-slate", pulse: false };
  }

  function statusPill(status) {
    const info = projectStatus(status);
    return '<span class="pill ' + info.cls + (info.pulse ? " pill-pulse" : "") + '"><span class="dot"></span>' + esc(info.label) + "</span>";
  }

  function publishPill(status) {
    const info = publishStatus(status);
    return '<span class="pill ' + info.cls + (info.pulse ? " pill-pulse" : "") + '"><span class="dot"></span>' + esc(info.label) + "</span>";
  }

  function isActive(status) {
    return !!ACTIVE_STATUSES[status];
  }

  function alertLabel(method) {
    if (method === "email") { return "Email alert"; }
    if (method === "telegram") { return "Telegram alert"; }
    return "In-app alert";
  }

  function platformLabel(platform) {
    return platform === "instagram" ? "Instagram" : platform === "youtube" ? "YouTube" : String(platform || "");
  }

  function providerLabel(provider) {
    return provider === "youtube" ? "YouTube" : provider === "meta" ? "Instagram · Meta" : String(provider || "");
  }

  async function copyText(text) {
    const value = String(text === null || text === undefined ? "" : text);
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
        return true;
      }
    } catch (err) {
      /* fall through to the legacy path */
    }
    try {
      const area = document.createElement("textarea");
      area.value = value;
      area.setAttribute("readonly", "readonly");
      area.className = "sr-only";
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand("copy");
      area.remove();
      return ok;
    } catch (err) {
      return false;
    }
  }

  function setBusy(btn, busy, busyLabel) {
    if (!btn) { return; }
    if (busy) {
      if (!btn.dataset.labelHtml) { btn.dataset.labelHtml = btn.innerHTML; }
      btn.classList.add("is-busy");
      btn.disabled = true;
      btn.innerHTML = '<span class="btn-spin" aria-hidden="true"></span><span class="btn-label">' + esc(busyLabel || "Working…") + "</span>";
    } else {
      btn.classList.remove("is-busy");
      btn.disabled = false;
      if (btn.dataset.labelHtml) {
        btn.innerHTML = btn.dataset.labelHtml;
        delete btn.dataset.labelHtml;
      }
    }
  }

  window.RP.ui = {
    esc: esc,
    icon: icon,
    qs: qs,
    qsa: qsa,
    toast: toast,
    parseDate: parseDate,
    fmtDate: fmtDate,
    fmtShort: fmtShort,
    timeAgo: timeAgo,
    fmtBytes: fmtBytes,
    initials: initials,
    projectStatus: projectStatus,
    publishStatus: publishStatus,
    statusPill: statusPill,
    publishPill: publishPill,
    isActive: isActive,
    alertLabel: alertLabel,
    platformLabel: platformLabel,
    providerLabel: providerLabel,
    copyText: copyText,
    setBusy: setBusy
  };
})();
