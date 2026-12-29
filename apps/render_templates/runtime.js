/* Deterministic timeline utilities for RePlace v2.5 Headless Chromium Renderer */

window.RP = {
  clamp(v, a = 0, b = 1) {
    return Math.max(a, Math.min(b, v));
  },
  lerp(a, b, t) {
    return a + (b - a) * t;
  },
  easeOutCubic(t) {
    t = this.clamp(t);
    return 1 - Math.pow(1 - t, 3);
  },
  easeOutQuart(t) {
    t = this.clamp(t);
    return 1 - Math.pow(1 - t, 4);
  },
  easeInOutQuad(t) {
    t = this.clamp(t);
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  },
  easeOutBack(t, overshoot = 1.7) {
    t = this.clamp(t);
    const c3 = overshoot + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + overshoot * Math.pow(t - 1, 2);
  },
  spring(t, freq = 11, damp = 6.5) {
    t = Math.max(0, t);
    return 1 - Math.exp(-damp * t) * Math.cos(freq * t);
  },
  hash(n) {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
    return x - Math.floor(x);
  },
  esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  },

  /** Compute camera transform from scene camera_motion cue and normalized progress p in [0,1]. */
  cameraTransform(motion, p, localT, dur) {
    const ease = this.easeOutCubic(p);
    let scale = 1.0;
    let tx = 0;
    let ty = 0;
    let rot = 0;

    if (motion === "push_in") {
      scale = this.lerp(1.0, 1.065, ease);
      ty = this.lerp(10, -8, ease);
    } else if (motion === "whip_pan_left") {
      const enter = this.easeOutQuart(this.clamp(localT / 0.34));
      tx = this.lerp(140, 0, enter) - this.lerp(0, 16, p);
      scale = this.lerp(1.09, 1.03, enter);
      rot = this.lerp(1.2, 0, enter);
    } else if (motion === "shake_hit") {
      scale = this.lerp(1.0, 1.045, ease);
      if (localT > 0.22 && localT < 0.65) {
        const k = (localT - 0.22) / 0.43;
        const amp = (1 - k) * 14;
        tx = Math.sin(localT * 95) * amp;
        ty = Math.cos(localT * 112) * amp * 0.7;
        rot = Math.sin(localT * 78) * (1 - k) * 1.1;
      }
    } else {
      // subtle_float
      scale = 1.015 + Math.sin(p * Math.PI) * 0.028;
      tx = Math.sin(localT * 1.1) * 9;
      ty = Math.cos(localT * 0.9) * 7;
    }

    return `translate3d(${tx.toFixed(2)}px, ${ty.toFixed(2)}px, 0) scale(${scale.toFixed(4)}) rotate(${rot.toFixed(2)}deg)`;
  },

  /** Compute transition dip opacity at start/end of each scene. */
  dipOpacity(localT, dur) {
    if (localT < 0.14) return this.lerp(0.62, 0, localT / 0.14);
    if (dur - localT < 0.12) return this.lerp(0, 0.45, 1 - (dur - localT) / 0.12);
    return 0;
  },

  /** Locate current scene + local time from global timeline time t. */
  findScene(data, t) {
    const scenes = data.scenes || [];
    if (!scenes.length) return { scene: null, idx: 0, localT: 0, p: 0 };
    for (let i = 0; i < scenes.length; i++) {
      const s = scenes[i];
      if (t >= s.start_time && (t < s.end_time || i === scenes.length - 1)) {
        const dur = Math.max(0.2, s.duration || s.end_time - s.start_time);
        const localT = this.clamp(t - s.start_time, 0, dur);
        return { scene: s, idx: i, localT, p: this.clamp(localT / dur) };
      }
    }
    const last = scenes[scenes.length - 1];
    return { scene: last, idx: scenes.length - 1, localT: last.duration || 1, p: 1 };
  },

  /** Return visible slice of words around the active spoken word for crisp karaoke captions. */
  captionWindow(scene, localT, maxWords = 5) {
    const words = scene.word_timings || [];
    if (!words.length) {
      const tokens = String(scene.narration || "").split(/\s+/).filter(Boolean);
      const dur = Math.max(0.5, scene.duration || 3);
      const idx = Math.min(tokens.length - 1, Math.floor((localT / dur) * tokens.length));
      const start = Math.max(0, Math.floor(idx / maxWords) * maxWords);
      return {
        words: tokens.slice(start, start + maxWords).map((w, i) => ({ word: w, active: start + i === idx, spoken: start + i <= idx })),
      };
    }
    let activeIdx = 0;
    for (let i = 0; i < words.length; i++) {
      if (localT >= words[i].start) activeIdx = i;
    }
    const start = Math.floor(activeIdx / maxWords) * maxWords;
    return {
      words: words.slice(start, start + maxWords).map((w, i) => ({
        word: w.word,
        active: start + i === activeIdx,
        spoken: localT >= w.start,
      })),
    };
  },

  /** Parse numeric counter value into prefix, number, decimals, suffix (preserves leading zero width). */
  parseCounter(raw) {
    const str = String(raw || "94%").trim();
    const m = str.match(/^([^\d\-]*)(-?[\d,]+(?:\.\d+)?)(.*)$/);
    if (!m) return { prefix: "", num: null, decimals: 0, padWidth: 0, suffix: "", raw: str };
    const cleanNum = m[2].replace(/,/g, "");
    const intPart = cleanNum.split(".")[0].replace("-", "");
    const padWidth = (intPart.length > 1 && intPart.startsWith("0")) ? intPart.length : 0;
    const decimals = cleanNum.includes(".") ? cleanNum.split(".")[1].length : 0;
    return { prefix: m[1], num: parseFloat(cleanNum), decimals, padWidth, suffix: m[3], raw: str, hasComma: m[2].includes(",") };
  },

  formatCounter(parsed, progress) {
    if (parsed.num === null || Number.isNaN(parsed.num)) return parsed.raw;
    const val = parsed.num * this.easeOutQuart(progress);
    let txt = parsed.decimals > 0 ? val.toFixed(parsed.decimals) : String(Math.round(val));
    if (parsed.padWidth > 0 && parsed.decimals === 0 && !txt.startsWith("-")) {
      txt = txt.padStart(parsed.padWidth, "0");
    }
    if (parsed.hasComma) {
      const parts = txt.split(".");
      parts[0] = Number(parts[0]).toLocaleString("en-IN");
      txt = parts.join(".");
    }
    return `${parsed.prefix}${txt}${parsed.suffix}`;
  },
};
