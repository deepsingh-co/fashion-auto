/* Money-explainer canvas engine (skill: paisa-decode-reels).
 * draw(t) paints the whole frame from window.SCENE. Pure function of time: no Math.random, no clock,
 * no network; every "random" value is hash(seed, i). Works at 1080x1920 (9:16) or 1920x1080 (16:9).
 * World units = 9:16 design pixels. The camera {x, y, z} is the world point at the frame centre + zoom,
 * so all "canvas" scenes live on one endless dot-grid board and the camera glides between them.
 * Screen-space items (HUD, subtitles, headlines with space:"screen") are pinned to the frame.
 * Values marked [M] are measured from the reference study (references/STYLE_BIBLE.md).
 */
(function () {
  'use strict';
  const S = window.SCENE;
  const W = S.width || 1080, H = S.height || 1920, CX = W / 2, CY = H / 2;
  const WIDE = W > H;
  const BASEZ = S.baseZoom || (WIDE ? 0.75 : 1);
  const ST = Object.assign({
    // surfaces [M] (bible §2): cream canvas #F1EBE6, dots #DDD4CE r 3.3 every 90 px (1080p), glow #F4DBCA
    cream: '#F1EBE6', creamGlow: 'rgba(244,214,196,0.85)', glowX: 0.45, glowY: 0.39, glowR: 0.36, dot: '#DDD4CE', dotR: 3.3, dotGap: 90,
    indigoIn: '#3A2B72', indigoOut: '#241C4A', slateIn: '#2A2F3F', slateOut: '#15131F',
    pastelTop: '#F2ECFD', pastelBot: '#F8E6F0', peachTop: '#FEF4E7', peachBot: '#FDEBD6',
    mistTop: '#EEF1F6', mistBot: '#E1E6EF',
    blobs: ['#D9CBF7', '#F6CBE2', '#F6E3A4', '#C3CFF2', '#CDEBD9'],
    // full-bleed colour boards [M] edge colour; centre = edge lifted ~12 %
    boards: { red: '#7E1118', yellow: '#F5B416', green: '#17825C', blue: '#234BA7', orange: '#D34F01', purple: '#392495', indigo: '#241C4A', black: '#0F0E14', teal: '#0E7A60', maroon: '#7A1020', slate: '#302C39' },
    boardsLit: { red: '#B81D28', yellow: '#FED048', green: '#21A577', blue: '#366AD1', orange: '#F07020', purple: '#5236C8', indigo: '#3A2B72', black: '#1C1A24', teal: '#17A07E', maroon: '#A0202E', slate: '#3D3848' },
    // [M] 1.1M reference: dot-free backdrops by default (dots = opt-in legacy "dots": true)
    dots: false, tabletop: '#D7C5A9', tableLit: '#DFCFB5', tableEdge: '#C9B697',
    nightTop: '#1A1833', nightLit: '#231F45', nightEdge: '#0C0A19', nightBlobs: ['#31285D', '#786DCC', '#222251', '#4A3A8C'],
    lavender: '#DFD5F4', lavenderLit: '#ECE5FA', lavBlobs: ['#F6CBE2', '#BFE3C9', '#D3C6F5', '#F9E3B5'],
    peachBg: '#FDE0C3', peachLit: '#FFF0DF', peachBlobs: ['#FCCD8A', '#E8BBBB', '#F6CBE2', '#FDE7A8'],
    vsGreen: '#1C9E71', vsRed: '#D12F35', vsSlate: '#373342', vsBadge: '#FFF9F4', boardNavy: '#221B2F', accentOrange: '#E65C00',
    paper: '#FFFCF6', rule: '#E3E8F0', margin: '#F3B9C1', inkDark: '#221D28', inkRed: '#E23643', inkBlue: '#253C99', fHand: 'Kalam',
    // ink + accents [M]
    ink: '#141414', inkSoft: '#6C6663', white: '#FFFFFF', yellow: '#FDC83F', red: '#E8265E', orange: '#F26B21',
    green: '#2FB36A', navy: '#1E1B33', pillBg: '#FBF6EF', pillRed: '#D1213F', stripe: '#FE3A59',
    // card [M] radius 0.20 of card height, shadow falls mostly downward (half-drop at ~25 px, gone by ~90 px)
    cardR: 0.2, shadowNear: [0, 3, 8, 0.10], shadowFar: [0, 20, 44, 0.20],
    // type [E] families matched by eye (bible §4)
    fHero: 'Inter', fWide: 'Archivo', fBody: 'Poppins', fMono: 'GeistMono', fSerif: 'InstrumentSerif',
  }, S.style || {});

  /* ---------------- helpers ---------------- */
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, k) => a + (b - a) * k;
  const E = {
    lin: k => k, sine: k => 0.5 - 0.5 * Math.cos(Math.PI * k),
    out: k => 1 - Math.pow(1 - k, 3), in: k => k * k * k,
    io: k => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2),
    expo: k => (k >= 1 ? 1 : 1 - Math.pow(2, -10 * k)),
    back: k => { const c = 1.9; return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); },
  };
  // measured camera-move easing [M camera_moves.py: mean speed profile of 24 pans + 124 whips, ref 2]: position = integral of the measured speed profile
  // (fast build, peak at ~42 % of the move, long settling tail). Plan keys use ease "cam" (default for camera keys).
  const CAM_PROFILE = (S.style && S.style.camProfile) || [0.085, 0.182, 0.258, 0.318, 0.351, 0.42, 0.526, 0.611, 0.642, 0.577, 0.487, 0.426, 0.373, 0.32, 0.273, 0.237, 0.197, 0.163, 0.138, 0.102, 0.064];
  const CAM_CDF = (() => { const c = [0]; for (let i = 1; i < CAM_PROFILE.length; i++) c.push(c[i - 1] + (CAM_PROFILE[i] + CAM_PROFILE[i - 1]) / 2); const m = c[c.length - 1]; return c.map(v => v / m); })();
  E.cam = k => { const x = Math.max(0, Math.min(1, k)) * (CAM_CDF.length - 1), i = Math.min(CAM_CDF.length - 2, Math.floor(x)); return CAM_CDF[i] + (CAM_CDF[i + 1] - CAM_CDF[i]) * (x - i); };
  // damped spring 0 -> 1, overshoot ~ [M] 8-12 % for card/mascot pops, settles in `d` seconds
  function spring(x, d, zeta) {
    if (x <= 0) return 0; if (x >= d * 1.6) return 1;
    const z = zeta || 0.55, w = 9.5 / d, wd = w * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w * x) * (Math.cos(wd * x) + (z * w / wd) * Math.sin(wd * x));
  }
  function hash(a, b) { let h = (a * 374761393 + b * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967295; }
  function rgb(hex) { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }
  function rgba(hex, a) { const c = rgb(hex); return `rgba(${c[0]},${c[1]},${c[2]},${a})`; }
  function shade(hex, f) { const c = rgb(hex).map(v => clamp(Math.round(f < 1 ? v * f : v + (255 - v) * (f - 1)), 0, 255)); return '#' + c.map(v => v.toString(16).padStart(2, '0')).join(''); }
  function keyed(keys, t, prop, def, easeName) {
    if (!keys || !keys.length) return def;
    let p = null, n = null;
    for (const k of keys) { if (k[prop] === undefined) continue; if (k.t <= t) p = k; else { n = k; break; } }
    if (!p && !n) return def; if (!p) return n[prop]; if (!n) return p[prop];
    const e = E[n.ease || easeName || 'io'](clamp((t - p.t) / Math.max(1e-6, n.t - p.t), 0, 1));
    return lerp(p[prop], n[prop], e);
  }
  const imgs = {};
  function img(src) { if (!imgs[src]) { const im = new Image(); im.src = src; imgs[src] = im; } return imgs[src]; }

  /* ---------------- text ---------------- */
  // time of on-screen token i: its spoken word when tied, else right after the last tied word
  function wtime(wl, i, per) { if (!wl || !wl.length) return i * per; return i < wl.length ? wl[i] : wl[wl.length - 1] + (i - wl.length + 1) * per; }
  function font(c, fam, size, weight, stretch) {
    c.font = `${weight || 800} ${size}px "${fam}"`;
    try { c.fontStretch = stretch || 'normal'; } catch (e) { /* older canvas */ }
  }
  function track(c, px) { try { c.letterSpacing = px + 'px'; } catch (e) { /* ignore */ } }
  // markup: *word* = accent colour, [word] = filled highlight pill, ~word~ = struck through
  function tokens(text) {
    const out = []; const re = /(\*[^*]+\*|\[[^\]]+\]|~[^~]+~|\S+)/g; let m;
    while ((m = re.exec(text))) {
      const s = m[0];
      if (s[0] === '*') s.slice(1, -1).split(' ').forEach(w => out.push({ w, k: 'acc' }));
      else if (s[0] === '[') out.push({ w: s.slice(1, -1), k: 'pill' });
      else if (s[0] === '~') out.push({ w: s.slice(1, -1), k: 'strike' });
      else out.push({ w: s, k: '' });
    }
    return out;
  }
  // lay out tokens into lines within maxW; returns [{toks:[{w,k,x,wd}], wd}]
  function layout(c, toks, maxW, space) {
    const lines = []; let cur = [], x = 0;
    for (const tk of toks) {
      const wd = c.measureText(tk.w).width;
      if (cur.length && x + wd > maxW) { lines.push({ toks: cur, wd: x - space }); cur = []; x = 0; }
      cur.push(Object.assign({}, tk, { x, wd })); x += wd + space;
    }
    if (cur.length) lines.push({ toks: cur, wd: x - space });
    return lines;
  }

  /* ---------------- shapes ---------------- */
  function rr(c, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }
  function softShadow(c, drawPath, fill, layers) {
    for (const L of layers) {
      c.save(); c.shadowOffsetX = L[0]; c.shadowOffsetY = L[1]; c.shadowBlur = L[2]; c.shadowColor = `rgba(40,28,20,${L[3]})`;
      drawPath(); c.fillStyle = fill; c.fill(); c.restore();
    }
    drawPath(); c.fillStyle = fill; c.fill();
  }
  function sparkle(c, x, y, r, col) {
    c.beginPath();
    for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4 - Math.PI / 2, rr2 = i % 2 ? r * 0.28 : r; c.lineTo(x + Math.cos(a) * rr2, y + Math.sin(a) * rr2); }
    c.closePath(); c.fillStyle = col; c.fill();
  }
  function icon(c, name, x, y, s, col) {
    c.save(); c.translate(x, y); c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.16; c.lineCap = 'round'; c.lineJoin = 'round';
    if (name === 'sparkle') sparkle(c, 0, 0, s * 0.5, col);
    else if (name === 'check') { c.beginPath(); c.moveTo(-s * .32, 0); c.lineTo(-s * .08, s * .24); c.lineTo(s * .34, -s * .26); c.stroke(); }
    else if (name === 'cross') { c.beginPath(); c.moveTo(-s * .26, -s * .26); c.lineTo(s * .26, s * .26); c.moveTo(s * .26, -s * .26); c.lineTo(-s * .26, s * .26); c.stroke(); }
    else if (name === 'up' || name === 'down') { const d = name === 'up' ? -1 : 1; c.beginPath(); c.moveTo(0, -d * s * .34); c.lineTo(0, d * s * .3); c.moveTo(-s * .26, -d * s * .08); c.lineTo(0, -d * s * .36); c.lineTo(s * .26, -d * s * .08); c.stroke(); }
    else if (name === 'bolt') { c.beginPath(); c.moveTo(s * .08, -s * .45); c.lineTo(-s * .26, s * .06); c.lineTo(-s * .01, s * .06); c.lineTo(-s * .1, s * .45); c.lineTo(s * .26, -s * .08); c.lineTo(s * .01, -s * .08); c.closePath(); c.fill(); }
    else if (name === 'clock') { c.beginPath(); c.arc(0, 0, s * .36, 0, 7); c.stroke(); c.beginPath(); c.moveTo(0, -s * .2); c.lineTo(0, 0); c.lineTo(s * .14, s * .1); c.stroke(); }
    else if (name === 'home') { c.beginPath(); c.moveTo(-s * .34, -s * .02); c.lineTo(0, -s * .36); c.lineTo(s * .34, -s * .02); c.moveTo(-s * .24, -s * .1); c.lineTo(-s * .24, s * .32); c.lineTo(s * .24, s * .32); c.lineTo(s * .24, -s * .1); c.stroke(); }
    else if (name === 'rupee') { font(c, ST.fHero, s * .8, 800); c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText('₹', 0, s * .04); }
    else if (name === 'book') { rr(c, -s * .34, -s * .28, s * .68, s * .56, s * .06); c.stroke(); c.beginPath(); c.moveTo(0, -s * .28); c.lineTo(0, s * .28); c.stroke(); }
    c.restore();
  }

  /* ---------------- entrance / exit state ---------------- */
  // returns {a, s, dx, dy, rot, h} where h = lift above the ground (for contact shadows)
  function state(it, t) {
    const st = { a: 1, s: 1, sx: 1, sy: 1, dx: 0, dy: 0, rot: 0, h: 0, k: 1 };
    const t0 = it.at ?? 0, x = t - t0, d = it.dur || 0.5;
    if (x < 0) { st.a = 0; return st; }
    const SELF = ['notebook', 'kicker', 'number', 'stamp', 'headline', 'statement', 'quote', 'coins', 'bars', 'compare', 'arrow', 'math', 'progress', 'barrier', 'block'];
    const en = it.enter || (SELF.includes(it.type) ? 'self' : 'pop');
    if (en === 'pop') {           // [M] scale overshoot then settle (bible §3.2)
      const k = spring(x, d, 0.5); st.s = lerp(0.55, 1, k); st.a = clamp(x / 0.12, 0, 1); st.dy = (1 - k) * 30; st.k = clamp(x / d, 0, 1);
    } else if (en === 'rise') {
      const k = spring(x, d, 0.62); st.dy = (1 - k) * 120; st.a = clamp(x / 0.18, 0, 1); st.k = clamp(x / d, 0, 1);
    } else if (en === 'drop') {   // gravity drop with 2 bounces, squash on contact
      const T = d * 0.55, hgt = it.dropH || 520;
      let y, sq = 0;
      if (x < T) { y = hgt * (1 - (x / T) * (x / T)); }
      else { const b = [0.26, 0.1], bt = [T * 0.52, T * 0.32]; let u = x - T, done = true; y = 0;
        for (let i = 0; i < 2; i++) { if (u < bt[i]) { const p = u / bt[i]; y = hgt * b[i] * 4 * p * (1 - p); done = false; break; } u -= bt[i]; }
        const ct = x - T; sq = Math.exp(-ct * 14) * Math.cos(ct * 40) * 0.16; if (done) y = 0; }
      st.dy = -y; st.h = y; st.sx = 1 + sq; st.sy = 1 - sq; st.a = clamp(x / 0.06, 0, 1); st.k = clamp(x / d, 0, 1);
    } else if (en === 'slide') {  // from the side named by it.from (left/right/up/down)
      const k = E.out(clamp(x / d, 0, 1)), dir = it.from || 'right', L = 260;
      st.dx = dir === 'left' ? -(1 - k) * L : dir === 'right' ? (1 - k) * L : 0; st.dy = dir === 'up' ? -(1 - k) * L : dir === 'down' ? (1 - k) * L : 0;
      st.a = clamp(x / 0.15, 0, 1); st.k = k;
    } else if (en === 'fade') { st.a = clamp(x / d, 0, 1); st.k = st.a; }
    else { st.k = clamp(x / d, 0, 1); st.a = 1; } // type / draw / count: the item animates itself with st.k
    if (it.out != null && t > it.out) {
      const y = clamp((t - it.out) / 0.3, 0, 1); const ex = it.exit || 'fade';
      if (ex === 'pop') { st.s *= 1 - E.in(y) * 0.6; }
      if (ex === 'slide') st.dx -= E.in(y) * 300;
      st.a *= 1 - y;
    }
    // idle life: mascots bob, cards float, never fully static
    if (it.idle !== false && x > d) {
      const ph = hash(it.seed || 1, 3) * 6.28, u = x - d;
      if (it.type === 'mascot' || it.type === 'person' || it.type === 'image' || it.type === 'cup') { const b = Math.abs(Math.sin(u * 3.0 + ph)); st.dy -= b * (it.bob ?? 10); st.h += b * (it.bob ?? 10); st.sy *= 1 + 0.02 * Math.sin(u * 6 + ph); }
      else if (it.type === 'card' || it.type === 'math' || it.type === 'quote' || it.type === 'compare') { st.dy += Math.sin(u * 1.6 + ph) * 3; st.rot += Math.sin(u * 1.1 + ph) * 0.004; }
    }
    return st;
  }

  /* ---------------- surfaces ---------------- */
  let PD3D_OK = false;
  function radial(c, lit, mid, edge) {
    const g = c.createRadialGradient(CX, H * 0.42, 0, CX, CY, Math.hypot(W, H) * 0.62); g.addColorStop(0, lit); g.addColorStop(0.45, mid); g.addColorStop(1, edge);
    c.fillStyle = g; c.fillRect(0, 0, W, H);
  }
  function bokeh(c, sc, t, cam, cols, alpha) {   // [M] soft out-of-focus blobs r ~ 100 px @1080p, slow drift + parallax
    const n = sc.blobs || 5, seed = sc.seed || 11, k = Math.min(W, H) / 1080;
    for (let i = 0; i < n; i++) {
      const bx = W * (0.06 + 0.88 * hash(seed, i * 3)) + Math.sin(t * 0.22 + i) * 30 * k - (cam.x - 540) * 0.2 * cam.z;
      const by = H * (0.06 + 0.88 * hash(seed, i * 3 + 1)) + Math.cos(t * 0.18 + i * 2) * 36 * k - (cam.y - 960) * 0.2 * cam.z;
      const br = (90 + 110 * hash(seed, i * 3 + 2)) * k * 1.4, col = cols[i % cols.length];
      const g = c.createRadialGradient(bx, by, 0, bx, by, br); g.addColorStop(0, rgba(col, alpha)); g.addColorStop(0.6, rgba(col, alpha * 0.6)); g.addColorStop(1, rgba(col, 0));
      c.fillStyle = g; c.fillRect(bx - br, by - br, br * 2, br * 2);
    }
  }
  function moon(c, t) {   // crescent moon with a soft halo (night scenes)
    const k = Math.min(W, H) / 1080, x = W * 0.84, y = H * (WIDE ? 0.2 : 0.14) + Math.sin(t * 0.5) * 6 * k, r = 46 * k;
    const g = c.createRadialGradient(x, y, r * 0.5, x, y, r * 3); g.addColorStop(0, 'rgba(142,124,255,0.35)'); g.addColorStop(1, 'rgba(142,124,255,0)'); c.fillStyle = g; c.fillRect(x - r * 3, y - r * 3, r * 6, r * 6);
    c.save(); c.beginPath(); c.arc(x, y, r, 0, 7); c.arc(x + r * 0.45, y - r * 0.3, r * 0.85, 0, 7, true); c.fillStyle = '#9C8CFF'; c.fill('evenodd'); c.restore();
    c.fillStyle = '#F5C842'; c.beginPath(); c.arc(x + r * 0.95, y - r * 0.15, 4 * k, 0, 7); c.fill();
  }
  const tsA = document.createElement('canvas'), tsB = document.createElement('canvas');
  function tiltShift(c, src, amt) {   // blur the top and bottom bands, keep the middle band sharp [M]
    if (!amt) return;
    for (const cv of [tsA, tsB]) { if (cv.width !== W) { cv.width = W; cv.height = H; } }
    const a = tsA.getContext('2d'), b = tsB.getContext('2d');
    a.setTransform(1, 0, 0, 1, 0, 0); a.clearRect(0, 0, W, H); a.filter = `blur(${Math.round(Math.min(W, H) * 0.012 * amt)}px)`; a.drawImage(src, 0, 0, W, H); a.filter = 'none';
    b.setTransform(1, 0, 0, 1, 0, 0); b.clearRect(0, 0, W, H);
    const g = b.createLinearGradient(0, 0, 0, H); g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(0.24, 'rgba(0,0,0,0)'); g.addColorStop(0.72, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,1)');
    b.fillStyle = g; b.fillRect(0, 0, W, H); b.globalCompositeOperation = 'source-in'; b.drawImage(tsA, 0, 0); b.globalCompositeOperation = 'source-over';
    c.drawImage(tsB, 0, 0);
  }
  function surface(c, sc, t, cam) {
    const kind = sc.surface || 'canvas';
    if (kind === 'diorama3d') {   // true 3D iso diorama (three_diorama.mjs) + 2D tilt-shift [M sharp band 25-70 % of height]
      c.fillStyle = '#F9E6D2'; c.fillRect(0, 0, W, H);
      if (window.PD3D && PD3D_OK) { const D = window.PD3D.diorama(sc._key, sc, t); sc._project = D.project; c.drawImage(D.canvas, 0, 0, W, H); tiltShift(c, D.canvas, sc.tilt ?? 1); }
      return;
    }
    if (kind === 'tabletop') { radial(c, ST.tableLit, ST.tabletop, ST.tableEdge); return; }
    if (kind === 'night_bokeh') { radial(c, ST.nightLit, ST.nightTop, ST.nightEdge); bokeh(c, sc, t, cam, ST.nightBlobs, 0.55); if (sc.moon) moon(c, t); return; }
    if (kind === 'pastel_bokeh') { radial(c, ST.lavenderLit, ST.lavender, ST.lavender); bokeh(c, sc, t, cam, ST.lavBlobs, 0.8); return; }
    if (kind === 'peach_bokeh') { radial(c, ST.peachLit, ST.peachLit, ST.peachBg); bokeh(c, sc, t, cam, ST.peachBlobs, 0.8); return; }
    if (kind === 'split_vs') {   // [M] halves split at 50 %, each with a soft lit centre; badge drawn on top in drawScene
      const L = ST[sc.left] || sc.left || ST.vsGreen, Rr = ST[sc.right] || sc.right || ST.vsRed;
      const splitX = CX + ((sc.splitX ?? 540) - cam.x) * cam.z, splitY = CY + ((sc.splitY ?? 960) - cam.y) * cam.z;
      for (const [cc, side] of [[L, 0], [Rr, 1]]) {
        const x0 = WIDE ? (side ? splitX : -W) : -W, y0 = WIDE ? -H : (side ? splitY : -H), w = WIDE ? (side ? 2 * W : splitX + W) : 3 * W, h = WIDE ? 3 * H : (side ? 2 * H : splitY + H);
        c.save(); c.beginPath(); c.rect(x0, y0, w, h); c.clip();
        const hx = WIDE ? (side ? splitX + CX * cam.z * 0.5 : splitX - CX * cam.z * 0.5) : CX, hy = WIDE ? CY : (side ? splitY + CY * cam.z * 0.5 : splitY - CY * cam.z * 0.5);
        const g = c.createRadialGradient(hx, hy, 0, hx, hy, Math.hypot(CX, CY) * 0.9 * cam.z); g.addColorStop(0, shade(cc, 1.12)); g.addColorStop(1, shade(cc, 0.94));
        c.fillStyle = g; c.fillRect(x0, y0, w, h); c.restore();
      }
      return;
    }
    if (kind === 'canvas' || kind === 'cream_smooth') {
      c.fillStyle = ST.cream; c.fillRect(0, 0, W, H);
      // warm radial glow, drifts slowly [M] centre near frame middle, radius ~ 0.45 of the long side
      const gx = W * ST.glowX + Math.sin(t * 0.21) * W * 0.05, gy = H * (WIDE ? ST.glowY : 0.42) + Math.cos(t * 0.17) * H * 0.03, R = Math.max(W, H) * ST.glowR;
      const g = c.createRadialGradient(gx, gy, 0, gx, gy, R); g.addColorStop(0, ST.creamGlow); g.addColorStop(0.5, 'rgba(244,214,196,0.35)'); g.addColorStop(1, 'rgba(244,214,196,0)');
      c.fillStyle = g; c.fillRect(0, 0, W, H);
      // dot grid in world space: LEGACY, opt-in only ("dots": true on the scene or in style) [1.1M reference: dot-free]
      if (!(sc.dots ?? S.dots ?? ST.dots)) return;
      const z = cam.z, gap = ST.dotGap * z, r = Math.max(1.1, ST.dotR * z);
      const ox = ((CX - cam.x * z) % gap + gap) % gap, oy = ((CY - cam.y * z) % gap + gap) % gap;
      c.fillStyle = ST.dot;
      for (let y = oy - gap; y < H + gap; y += gap) for (let x = ox - gap; x < W + gap; x += gap) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); }
    } else if (kind === 'board') {
      const edge = ST.boards[sc.color] || sc.color || ST.boards.red, mid = ST.boardsLit[sc.color] || shade(edge, sc.color === 'black' ? 1.08 : 1.3);
      // [M] boards stay close to their edge colour; the lit glow sits in the middle ~half (1.1M reference)
      const g = c.createRadialGradient(CX, CY * 0.9, 0, CX, CY, Math.hypot(W, H) * 0.6); g.addColorStop(0, mid); g.addColorStop(0.5, edge); g.addColorStop(1, shade(edge, 0.94));
      c.fillStyle = g; c.fillRect(0, 0, W, H);
    } else if (kind === 'indigo' || kind === 'slate') {
      const a = kind === 'indigo' ? ST.indigoIn : ST.slateIn, b = kind === 'indigo' ? ST.indigoOut : ST.slateOut;
      const g = c.createRadialGradient(CX, CY * 0.82, 0, CX, CY, Math.hypot(W, H) * 0.62); g.addColorStop(0, a); g.addColorStop(1, b);
      c.fillStyle = g; c.fillRect(0, 0, W, H);
      if (kind === 'slate') { c.strokeStyle = 'rgba(255,255,255,0.035)'; c.lineWidth = 1; const gap = 72 * cam.z; const ox = ((CX - cam.x * cam.z) % gap + gap) % gap, oy = ((CY - cam.y * cam.z) % gap + gap) % gap;
        c.beginPath(); for (let x = ox; x < W; x += gap) { c.moveTo(x, 0); c.lineTo(x, H); } for (let y = oy; y < H; y += gap) { c.moveTo(0, y); c.lineTo(W, y); } c.stroke(); }
    } else {
      const top = kind === 'peach' ? ST.peachTop : kind === 'mist' ? ST.mistTop : ST.pastelTop;
      const bot = kind === 'peach' ? ST.peachBot : kind === 'mist' ? ST.mistBot : ST.pastelBot;
      const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, top); g.addColorStop(1, bot); c.fillStyle = g; c.fillRect(0, 0, W, H);
      if (kind !== 'peach') {   // soft floating colour blobs, slight parallax with the camera
        const n = sc.blobs || 4, seed = sc.seed || 7;
        for (let i = 0; i < n; i++) {
          const bx = W * (0.12 + 0.76 * hash(seed, i * 3)) + Math.sin(t * 0.25 + i) * 40 - (cam.x - 540) * 0.25 * cam.z;
          const by = H * (0.1 + 0.8 * hash(seed, i * 3 + 1)) + Math.cos(t * 0.2 + i * 2) * 50 - (cam.y - 960) * 0.25 * cam.z;
          const br = Math.min(W, H) * (0.14 + 0.12 * hash(seed, i * 3 + 2));
          const col = ST.blobs[(i + seed) % ST.blobs.length];
          const gg = c.createRadialGradient(bx, by, 0, bx, by, br); gg.addColorStop(0, rgba(col, 0.85)); gg.addColorStop(0.55, rgba(col, 0.55)); gg.addColorStop(1, rgba(col, 0));
          c.fillStyle = gg; c.fillRect(bx - br, by - br, br * 2, br * 2);
        }
      }
    }
  }

  /* ---------------- items ---------------- */
  function drawCard(c, it, st) {
    const w = it.w || 520, h = it.h || (it.sub ? 210 : 140), r = it.r ?? Math.round(h * ST.cardR);
    const x = -w / 2, y = -h / 2;
    softShadow(c, () => rr(c, x, y, w, h, r), it.fill || ST.white, [ST.shadowNear, ST.shadowFar]);
    const pad = it.pad || Math.round(h * 0.2);
    font(c, ST.fWide, it.titleSize || 60, 900, 'expanded'); track(c, 0); c.fillStyle = it.color || ST.ink; c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    const ty = it.sub ? y + pad + (it.titleSize || 60) * 0.78 : 0 + (it.titleSize || 60) * 0.34;
    if (it.title) {
      const tw = typeText(c, it.title, x + pad, ty, it.type === 'card' && it.typeOn ? st.k : 1);
      if (it.icon) icon(c, it.icon, x + pad + tw + (it.titleSize || 60) * 0.55, ty - (it.titleSize || 60) * 0.33, (it.titleSize || 60) * 0.9, it.iconColor || ST.ink);
    }
    if (it.sub) { font(c, ST.fBody, it.subSize || 40, 600); c.fillStyle = ST.inkSoft; c.fillText(it.sub, x + pad, ty + (it.subSize || 40) * 1.55); }
    if (it.tag) {   // small corner stamp pill ("DONE ✓" style)
      const tg = it.tag, ts = 26; font(c, ST.fWide, ts, 800, 'condensed'); track(c, 1);
      const tw = c.measureText(tg.text).width + ts * 1.2, tx = x + w - tw * 0.75, tyy = y - ts * 0.7;
      c.save(); c.translate(tx + tw / 2, tyy + ts * 0.7); c.rotate(-0.12); const k = spring(st.tagK ?? 1, 0.4, 0.45); c.scale(k, k);
      rr(c, -tw / 2, -ts * 0.7, tw, ts * 1.4, ts * 0.35); c.fillStyle = tg.color ? ST[tg.color] || tg.color : ST.red; c.fill();
      c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(tg.text, 0, 1); c.restore(); track(c, 0);
    }
  }
  function typeText(c, text, x, y, k) {
    const n = Math.round(text.length * clamp(k, 0, 1)); c.fillText(text.slice(0, n), x, y); return c.measureText(text).width;
  }

  // headline (top-left kinetic text, words pop one by one; [word] = filled pill) [M] bible §4.2
  function drawHeadline(c, it, t) {
    const size = it.size || 64, lh = size * 1.18, maxW = it.maxW || 900;
    font(c, ST.fWide, size, 900, it.stretch || 'expanded'); track(c, it.track ?? 0);
    const toks = tokens(it.text), lines = layout(c, toks, maxW, size * 0.3);
    const per = it.per ?? 0.09; let i = 0;
    c.textBaseline = 'alphabetic'; c.textAlign = 'left';
    lines.forEach((ln, li) => {
      const y0 = li * lh;
      for (const tk of ln.toks) {
        const wt = (it.at || 0) + wtime(it.wordTimes, i, per), x = t - wt; i++;
        if (x < 0) continue;
        const k = spring(x, 0.32, 0.6), a = clamp(x / 0.1, 0, 1);
        c.save(); c.globalAlpha *= a; c.translate(tk.x, y0 + (1 - k) * size * 0.35);
        if (tk.k === 'pill') {
          const pc = it.pillColor ? (ST[it.pillColor] || it.pillColor) : ST.red;
          const pw = tk.wd + size * 0.3, sx = clamp(x / 0.22, 0, 1);
          rr(c, -size * 0.12, -size * 0.86, pw * E.out(sx), size * 1.06, size * 0.14); c.fillStyle = pc; c.fill();
          c.fillStyle = '#fff'; c.fillText(tk.w, size * 0.03, 0);
        } else {
          c.fillStyle = tk.k === 'acc' ? (it.accent ? ST[it.accent] || it.accent : ST.orange) : (it.color || ST.ink); c.fillText(tk.w, 0, 0);
        }
        c.restore();
      }
    });
    track(c, 0);
  }

  // big centred statement (dark boards): word-by-word, *accent* in yellow, optional second line
  function drawStatement(c, it, t) {
    const size = it.size || 150, maxW = it.maxW || 940;
    const rows = [{ text: it.text, size, w: 900 }]; if (it.line2) rows.push({ text: it.line2, size: it.size2 || size * 0.45, w: 800 });
    let words = [], yy = 0;
    const blocks = rows.map(r => { font(c, ST.fHero, r.size, r.w); track(c, -r.size * 0.035); const L = layout(c, tokens(r.text), maxW, r.size * 0.26); return { r, L }; });
    const totalH = blocks.reduce((s, b) => s + b.L.length * b.r.size * 1.05, 0) + (blocks.length - 1) * size * 0.25;
    yy = -totalH / 2;
    let i = 0;
    for (const b of blocks) {
      for (const ln of b.L) {
        yy += b.r.size * 0.86;
        for (const tk of ln.toks) words.push({ tk, x: tk.x - ln.wd / 2, y: yy, r: b.r, i: i++ });
        yy += b.r.size * 0.19;
      }
      yy += size * 0.25;
    }
    const per = it.per ?? 0.16;
    for (const wd of words) {
      const wt = (it.at || 0) + wtime(it.wordTimes, wd.i, per), x = t - wt;
      if (x < 0) continue;
      const k = spring(x, 0.34, 0.62);
      font(c, ST.fHero, wd.r.size, wd.r.w); track(c, -wd.r.size * 0.035); c.textAlign = 'left'; c.textBaseline = 'alphabetic';
      c.save(); c.globalAlpha *= clamp(x / 0.08, 0, 1); c.translate(wd.x, wd.y + (1 - k) * wd.r.size * 0.22);
      const sc = lerp(1.12, 1, k); c.scale(sc, sc);
      c.fillStyle = wd.tk.k === 'acc' ? (it.accent ? (ST[it.accent] || it.accent) : ST.yellow) : (it.color || '#FFFFFF'); c.fillText(wd.tk.w, 0, 0);
      if (wd.tk.k === 'strike') { c.fillRect(-4, -wd.r.size * 0.3, wd.tk.wd + 8, wd.r.size * 0.08); }
      c.restore();
    }
    track(c, 0);
  }

  // serif quote card, ~struck~ words get a line drawn through after `strikeAt`
  function drawQuote(c, it, t) {
    const size = it.size || 92; font(c, ST.fSerif, size, 400); c.font = `italic 400 ${size}px "${ST.fSerif}"`; track(c, -1);
    const L = layout(c, tokens(it.text), it.maxW || 880, size * 0.26); c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    const lh = size * 1.12, y0 = -(L.length * lh) / 2 + size * 0.8;
    let i = 0;
    L.forEach((ln, li) => { for (const tk of ln.toks) {
      const x = t - ((it.at || 0) + i++ * (it.per ?? 0.07)); if (x < 0) continue;
      c.save(); c.globalAlpha *= clamp(x / 0.25, 0, 1); c.fillStyle = it.color || '#2A211B';
      const px = tk.x - ln.wd / 2, py = y0 + li * lh + (1 - E.out(clamp(x / 0.35, 0, 1))) * 18;
      c.fillText(tk.w, px, py);
      if (tk.k === 'strike') { const sk = E.out(clamp((t - (it.strikeAt ?? (it.at || 0) + 1)) / 0.3, 0, 1)); c.fillRect(px - 4, py - size * 0.3, (tk.wd + 8) * sk, Math.max(3, size * 0.045)); }
      c.restore(); } });
    if (it.who) {   // speaker chip
      font(c, ST.fMono, 26, 600); track(c, 4); const tw = c.measureText(it.who).width + 60;
      const cx = -(it.maxW || 880) / 2, cy = y0 + L.length * lh + 40;
      softShadow(c, () => rr(c, cx, cy, tw, 52, 26), '#FFFDF9', [[0, 3, 8, 0.1]]);
      c.fillStyle = ST.orange; c.beginPath(); c.arc(cx + 24, cy + 26, 5, 0, 7); c.fill(); c.fillStyle = '#3A322C'; c.textBaseline = 'middle'; c.fillText(it.who, cx + 40, cy + 27);
    }
    track(c, 0);
  }

  // 2.5D blob mascot: glossy gradient body, face by mood, accessories, ground shadow, pill label
  function drawMascot(c, it, st, t) {
    const R = it.size || 150, col = it.color ? (ST[it.color] || it.color) : '#7B5CF0', mood = it.mood || 'happy';
    const bw = R * 1.0, bh = R * 1.08;
    // contact shadow on the ground: shrinks + fades with height [M] bible §3.3
    const hk = clamp(1 - st.h / 400, 0.35, 1);
    c.save(); c.globalAlpha *= 0.28 * hk; c.fillStyle = '#3B2A3A'; c.beginPath(); c.ellipse(0, bh * 0.98 - st.dy, bw * 0.82 * hk, R * 0.1 * hk, 0, 0, 7); c.fill(); c.restore();
    c.save(); c.translate(0, st.dy); c.scale(st.sx, st.sy);
    // accessories behind
    if (it.acc === 'horns' || it.acc === 'ears') {
      for (const sgn of [-1, 1]) { c.beginPath(); c.moveTo(sgn * bw * 0.42, -bh * 0.62); c.lineTo(sgn * bw * 0.62, -bh * 1.18); c.lineTo(sgn * bw * 0.72, -bh * 0.5); c.closePath(); c.fillStyle = shade(col, 0.78); c.fill(); }
    }
    if (it.acc === 'antenna') { c.strokeStyle = shade(col, 0.6); c.lineWidth = R * 0.05; c.beginPath(); c.moveTo(0, -bh * 0.9); c.quadraticCurveTo(R * 0.15, -bh * 1.25, R * 0.05, -bh * 1.35); c.stroke(); c.fillStyle = ST.yellow; c.beginPath(); c.arc(R * 0.05, -bh * 1.38, R * 0.1, 0, 7); c.fill(); }
    // body (superellipse-ish)
    c.beginPath();
    for (let i = 0; i <= 48; i++) { const a = i / 48 * Math.PI * 2, ca = Math.cos(a), sa = Math.sin(a);
      const px = Math.sign(ca) * Math.pow(Math.abs(ca), 0.78) * bw, py = Math.sign(sa) * Math.pow(Math.abs(sa), sa > 0 ? 0.7 : 0.9) * bh;
      i ? c.lineTo(px, py) : c.moveTo(px, py); }
    c.closePath();
    const g = c.createRadialGradient(-bw * 0.35, -bh * 0.45, R * 0.1, 0, 0, R * 1.35);
    g.addColorStop(0, shade(col, 1.28)); g.addColorStop(0.5, col); g.addColorStop(1, shade(col, 0.62)); c.fillStyle = g; c.fill();
    // specular highlight
    c.save(); c.globalAlpha *= 0.45; c.fillStyle = '#fff'; c.beginPath(); c.ellipse(-bw * 0.42, -bh * 0.55, R * 0.2, R * 0.11, -0.5, 0, 7); c.fill(); c.restore();
    // eyes
    const ey = -bh * 0.12, ex = bw * 0.34, er = R * 0.2, blink = (Math.sin(t * 1.3 + (it.seed || 1)) > 0.985) ? 0.15 : 1;
    const look = it.look || [0, 0];
    for (const sgn of [-1, 1]) {
      c.fillStyle = '#fff'; c.beginPath(); c.ellipse(sgn * ex, ey, er * 0.88, er * blink, 0, 0, 7); c.fill();
      c.fillStyle = '#1B1420'; c.beginPath(); c.arc(sgn * ex + look[0] * er * 0.35, ey + look[1] * er * 0.35 + er * 0.1, er * 0.42 * Math.max(blink, 0.3), 0, 7); c.fill();
      c.fillStyle = '#fff'; c.beginPath(); c.arc(sgn * ex + look[0] * er * 0.35 + er * 0.14, ey + er * 0.0, er * 0.12, 0, 7); c.fill();
      // brows by mood
      c.strokeStyle = '#1B1420'; c.lineWidth = R * 0.07; c.lineCap = 'round'; c.beginPath();
      const tilt = mood === 'angry' ? 0.32 : mood === 'sad' || mood === 'worried' ? -0.3 : mood === 'shock' ? -0.05 : 0.05;
      const by = ey - er * (mood === 'shock' ? 1.55 : 1.3);
      c.moveTo(sgn * (ex - er * 0.9), by + tilt * er * 0.9);   // inner end (towards the nose)
      c.lineTo(sgn * (ex + er * 0.7), by - tilt * er * 0.9); c.stroke();
    }
    // mouth
    const my = bh * 0.38, mw = R * 0.42;
    c.fillStyle = '#3A1020';
    if (mood === 'happy') { c.beginPath(); c.moveTo(-mw, my - R * 0.06); c.quadraticCurveTo(0, my + R * 0.42, mw, my - R * 0.06); c.closePath(); c.fill(); c.fillStyle = '#FF7A8A'; c.beginPath(); c.ellipse(0, my + R * 0.14, mw * 0.45, R * 0.07, 0, 0, 7); c.fill(); }
    else if (mood === 'angry' || mood === 'greedy') { c.beginPath(); c.moveTo(-mw, my - R * 0.08); c.lineTo(mw, my - R * 0.08); c.quadraticCurveTo(mw * 0.9, my + R * 0.34, 0, my + R * 0.36); c.quadraticCurveTo(-mw * 0.9, my + R * 0.34, -mw, my - R * 0.08); c.fill();
      c.fillStyle = '#fff'; for (let i = 0; i < 3; i++) { const tx = -mw * 0.6 + i * mw * 0.6; c.beginPath(); c.moveTo(tx - R * 0.07, my - R * 0.08); c.lineTo(tx + R * 0.07, my - R * 0.08); c.lineTo(tx, my + R * 0.06); c.fill(); } }
    else if (mood === 'sad' || mood === 'worried') { c.strokeStyle = '#3A1020'; c.lineWidth = R * 0.07; c.beginPath(); c.moveTo(-mw * 0.6, my + R * 0.14); c.quadraticCurveTo(0, my - R * 0.08, mw * 0.6, my + R * 0.14); c.stroke(); }
    else if (mood === 'shock') { c.beginPath(); c.ellipse(0, my + R * 0.08, R * 0.13, R * 0.18, 0, 0, 7); c.fill(); }
    else { c.strokeStyle = '#3A1020'; c.lineWidth = R * 0.07; c.beginPath(); c.moveTo(-mw * 0.5, my + R * 0.06); c.lineTo(mw * 0.5, my + R * 0.06); c.stroke(); }
    if (it.acc === 'glasses') { c.strokeStyle = '#1B1420'; c.lineWidth = R * 0.05; for (const sgn of [-1, 1]) { c.beginPath(); c.arc(sgn * ex, ey, er * 1.15, 0, 7); c.stroke(); } c.beginPath(); c.moveTo(-ex + er * 1.15, ey); c.lineTo(ex - er * 1.15, ey); c.stroke(); }
    if (it.acc === 'crown') { c.fillStyle = ST.yellow; c.beginPath(); const cy = -bh * 0.92; c.moveTo(-R * 0.4, cy); c.lineTo(-R * 0.45, cy - R * 0.4); c.lineTo(-R * 0.2, cy - R * 0.18); c.lineTo(0, cy - R * 0.48); c.lineTo(R * 0.2, cy - R * 0.18); c.lineTo(R * 0.45, cy - R * 0.4); c.lineTo(R * 0.4, cy); c.closePath(); c.fill(); }
    if (it.acc === 'coin') { coin(c, bw * 0.95, bh * 0.2, R * 0.32, 0); }
    c.restore();
    if (it.label) pillLabel(c, it.label, 0, bh * 1.32, it.labelColor, R / 150, st.k);
  }

  // condensed bold red label in a cream pill (follows its prop) [M] bible §4.3
  function pillLabel(c, text, x, y, color, s, k) {
    s = s || 1; const size = 64 * s; font(c, ST.fWide, size, 800, 'condensed'); track(c, 1.5 * s);
    const tw = c.measureText(text).width, pw = tw + size * 0.95, ph = size * 1.5;
    const kk = spring(clamp((k ?? 1) * 0.5 - 0.15, 0, 1) * 1.0, 0.35, 0.5);
    c.save(); c.translate(x, y + ph / 2); c.scale(kk, kk);
    softShadow(c, () => rr(c, -pw / 2, -ph / 2, pw, ph, ph / 2), ST.pillBg, [[0, 3, 8, 0.08], [0, 10, 24, 0.10]]);
    c.fillStyle = color ? (ST[color] || color) : ST.pillRed; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(text, 0, size * 0.06); c.restore(); track(c, 0);
  }

  function drawPerson(c, it, st, t) {
    const R = it.size || 70, shirt = it.shirt || ['#F2C94C', '#B8A2F0', '#F4B8A8', '#F4F1EA'][(it.seed || 0) % 4], skin = it.skin || '#E9B98F';
    const hk = clamp(1 - st.h / 300, 0.4, 1);
    c.save(); c.globalAlpha *= 0.22 * hk; c.fillStyle = '#3B2A2A'; c.beginPath(); c.ellipse(0, R * 1.62 - st.dy, R * 0.85 * hk, R * 0.12, 0, 0, 7); c.fill(); c.restore();
    c.save(); c.translate(0, st.dy); c.scale(st.sx, st.sy);
    // body
    const gb = c.createLinearGradient(-R, 0, R, 0); gb.addColorStop(0, shade(shirt, 1.12)); gb.addColorStop(1, shade(shirt, 0.82));
    rr(c, -R * 0.78, R * 0.52, R * 1.56, R * 1.1, R * 0.5); c.fillStyle = gb; c.fill();
    // head
    const gh = c.createRadialGradient(-R * 0.25, -R * 0.2, R * 0.1, 0, 0, R * 0.8); gh.addColorStop(0, shade(skin, 1.12)); gh.addColorStop(1, shade(skin, 0.86));
    c.fillStyle = gh; c.beginPath(); c.arc(0, 0, R * 0.62, 0, 7); c.fill();
    c.fillStyle = it.hair || '#2B211C'; c.beginPath(); c.arc(0, -R * 0.08, R * 0.63, Math.PI * 1.02, Math.PI * 1.98); c.closePath(); c.fill();
    c.fillStyle = '#1B1420'; for (const s of [-1, 1]) { c.beginPath(); c.arc(s * R * 0.22, R * 0.08, R * 0.07, 0, 7); c.fill(); }
    c.strokeStyle = '#7A3B2E'; c.lineWidth = R * 0.05; c.lineCap = 'round'; c.beginPath();
    if (it.mood === 'sad' || it.mood === 'worried') { c.moveTo(-R * 0.15, R * 0.36); c.quadraticCurveTo(0, R * 0.26, R * 0.15, R * 0.36); } else { c.moveTo(-R * 0.16, R * 0.28); c.quadraticCurveTo(0, R * 0.4, R * 0.16, R * 0.28); }
    c.stroke(); c.restore();
    if (it.label) pillLabel(c, it.label, 0, R * 1.85, it.labelColor, R / 150, st.k);
  }

  function coin(c, x, y, r, tilt) {
    const th = r * 0.22, ry = r * 0.38;
    c.fillStyle = '#B9821F'; c.beginPath(); c.ellipse(x, y + th, r, ry, 0, 0, Math.PI); c.lineTo(x - r, y); c.ellipse(x, y, r, ry, 0, Math.PI, 0, true); c.closePath(); c.fill();
    c.fillRect(x - r, y, r * 2, th);
    const g = c.createLinearGradient(x - r, y - ry, x + r, y + ry); g.addColorStop(0, '#FFE69A'); g.addColorStop(0.5, '#F5C842'); g.addColorStop(1, '#D9A02B');
    c.fillStyle = g; c.beginPath(); c.ellipse(x, y, r, ry, 0, 0, 7); c.fill();
    c.strokeStyle = 'rgba(160,110,20,0.6)'; c.lineWidth = r * 0.06; c.beginPath(); c.ellipse(x, y, r * 0.72, ry * 0.72, 0, 0, 7); c.stroke();
  }
  // coin stack: n coins drop one by one from it.at, every it.gap s
  function drawCoins(c, it, t) {
    const n = it.n || 6, r = it.r || 70, gap = it.gap || 0.12, th = r * 0.22;
    c.save(); c.globalAlpha *= 0.25; c.fillStyle = '#3B2A20'; c.beginPath(); c.ellipse(0, th + r * 0.1, r * 1.25, r * 0.3, 0, 0, 7); c.fill(); c.restore();
    for (let i = 0; i < n; i++) {
      const x = t - ((it.at || 0) + i * gap); if (x < 0) break;
      const st = state(Object.assign({}, it, { at: (it.at || 0) + i * gap, enter: 'drop', dur: 0.5, dropH: 380, idle: false }), t);
      coin(c, Math.sin(i * 1.7) * r * 0.06, -i * th + st.dy, r, 0);
    }
    if (it.label) pillLabel(c, it.label, 0, r * 0.75, it.labelColor, r / 110, 1);
  }
  function drawNote(c, it, st) {
    const w = it.w || 300, h = w * 0.46;
    softShadow(c, () => rr(c, -w / 2, -h / 2, w, h, h * 0.1), '#8ED1A2', [[0, 6, 16, 0.18]]);
    c.strokeStyle = '#3E8E5A'; c.lineWidth = 4; rr(c, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, h * 0.06); c.stroke();
    c.fillStyle = '#2E7A4A'; c.beginPath(); c.arc(0, 0, h * 0.3, 0, 7); c.fill(); icon(c, 'rupee', 0, 0, h * 0.5, '#E8F6EC');
    if (it.value) { font(c, ST.fHero, h * 0.22, 800); c.fillStyle = '#245F3A'; c.textAlign = 'right'; c.textBaseline = 'alphabetic'; c.fillText(it.value, w / 2 - 24, -h / 2 + h * 0.3); }
  }
  // boom barrier: grey pole + striped arm that lowers (angle keys) [M] v2 318 s
  function drawBarrier(c, it, t) {
    const hgt = it.h || 620, len = it.len || 560, pw = 44;
    const ang = keyed(it.angle, t, 'a', it.down ? 0 : -78, 'out') * Math.PI / 180;
    const g = c.createLinearGradient(-pw / 2, 0, pw / 2, 0); g.addColorStop(0, '#CFC8C0'); g.addColorStop(0.45, '#F2EEE9'); g.addColorStop(1, '#B9B1A8');
    rr(c, -pw / 2, -hgt, pw, hgt + 40, pw / 2); c.fillStyle = g; c.fill();
    const ah = 54, sx = it.dir === 'left' ? -1 : 1;
    c.save(); c.translate(0, -hgt * 0.82); c.scale(sx, 1); c.rotate(ang);   // a < 0 raises the arm, 0 = closed
    rr(c, -pw * 0.3, -ah / 2, len, ah, ah / 2); c.save(); c.clip(); c.fillStyle = '#fff'; c.fillRect(-pw, -ah, len + pw * 2, ah * 2);
    c.fillStyle = it.stripe || ST.red; for (let x = -pw; x < len + pw; x += 70) { c.beginPath(); c.moveTo(x, ah / 2); c.lineTo(x + 34, ah / 2); c.lineTo(x + 34 + ah, -ah / 2); c.lineTo(x + ah, -ah / 2); c.fill(); }
    c.restore(); c.restore();
    if (it.sign) {   // round sign on the pole top
      const r = 92; c.save(); c.translate(it.signX || 0, -hgt - r * 0.8);
      softShadow(c, () => { c.beginPath(); c.arc(0, 0, r, 0, 7); }, '#fff', [[0, 6, 14, 0.15]]);
      c.strokeStyle = ST.red; c.lineWidth = r * 0.16; c.beginPath(); c.arc(0, 0, r * 0.9, 0, 7); c.stroke();
      font(c, ST.fWide, r * 0.62, 900, 'semi-expanded'); c.fillStyle = ST.ink; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(it.sign, 0, r * 0.04); c.restore();
    }
  }
  function drawBars(c, it, t) {
    const vals = it.values || [40, 70, 100], labels = it.labels || [], n = vals.length, bw = it.bw || 140, gap = it.gap || 60, H0 = it.h || 520;
    const mx = Math.max(...vals), cols = it.colors || [ST.yellow, ST.orange, ST.red, ST.green];
    const x0 = -(n * bw + (n - 1) * gap) / 2;
    c.strokeStyle = 'rgba(20,19,24,0.25)'; c.lineWidth = 4; c.beginPath(); c.moveTo(x0 - 30, 0); c.lineTo(-x0 + 30, 0); c.stroke();
    for (let i = 0; i < n; i++) {
      const x = t - ((it.at || 0) + i * (it.stagger ?? 0.18)); if (x < 0) continue;
      const k = spring(x, 0.55, 0.55), hh = H0 * vals[i] / mx * k, bx = x0 + i * (bw + gap);
      const col = ST[cols[i % cols.length]] || cols[i % cols.length];
      const g = c.createLinearGradient(bx, 0, bx + bw, 0); g.addColorStop(0, shade(col, 1.1)); g.addColorStop(1, shade(col, 0.85));
      softShadow(c, () => rr(c, bx, -hh, bw, hh, 18), g, [[0, 8, 18, 0.12]]);
      font(c, ST.fHero, 50, 800); c.fillStyle = ST.ink; c.textAlign = 'center'; c.textBaseline = 'alphabetic';
      const v = Math.round(vals[i] * clamp(x / 0.6, 0, 1)); c.fillText((it.prefix || '') + v.toLocaleString('en-IN') + (it.suffix || ''), bx + bw / 2, -hh - 18);
      if (labels[i]) pillLabel(c, labels[i], bx + bw / 2, 22, null, 0.62, 1);
    }
  }
  // rupee maths card: rows reveal one by one, amounts tick, a rule and the result [M] bible §5.4
  function drawMath(c, it, t, st) {
    const rows = it.rows || [], w = it.w || 820, rh = it.rowH || 96, h = (rows.length + 1) * rh + 110 + (it.title ? 70 : 0);
    const dark = it.dark;
    softShadow(c, () => rr(c, -w / 2, -h / 2, w, h, 34), dark ? '#232838' : '#FFFFFF', [ST.shadowNear, ST.shadowFar]);
    let y = -h / 2 + 70; const pad = 56;
    if (it.title) { font(c, ST.fMono, 30, 600); track(c, 8); c.fillStyle = dark ? '#9AA3B8' : '#7A746E'; c.textAlign = 'left'; c.textBaseline = 'alphabetic'; c.fillText(it.title.toUpperCase(), -w / 2 + pad, y); track(c, 0); y += 70; }
    let total = 0, shownAll = true;
    rows.forEach((r, i) => {
      const x = t - ((it.at || 0) + (r.at ?? i * (it.stagger ?? 0.55))); if (x < 0) { shownAll = false; return; }
      const k = E.out(clamp(x / 0.35, 0, 1)), v = r.v * clamp(x / 0.5, 0, 1); total += r.v;
      c.save(); c.globalAlpha *= k; c.translate((1 - k) * 40, 0);
      font(c, ST.fBody, 44, 600); c.fillStyle = dark ? '#E7EAF2' : ST.ink; c.textAlign = 'left'; c.fillText(r.k, -w / 2 + pad, y + rh * 0.55);
      font(c, ST.fHero, 50, 800); c.textAlign = 'right'; c.fillStyle = r.v < 0 ? ST.red : (dark ? '#FFFFFF' : ST.ink);
      const shown = r.show != null ? String(r.show).replace('#', Math.abs(Math.round(v)).toLocaleString('en-IN')) : (r.v < 0 ? '− ₹' : '₹') + Math.abs(Math.round(v)).toLocaleString('en-IN');
      c.fillText(shown, w / 2 - pad, y + rh * 0.55); c.restore();
      y += rh;
    });
    const rt = (it.at || 0) + rows.length * (it.stagger ?? 0.55) + 0.2, x = t - rt;
    if (x > 0 && it.result !== false) {
      const k = E.out(clamp(x / 0.4, 0, 1));
      c.fillStyle = dark ? 'rgba(255,255,255,0.25)' : 'rgba(20,19,24,0.18)'; c.fillRect(-w / 2 + pad, y + 10, (w - pad * 2) * k, 4);
      const val = it.resultValue ?? total, kk = spring(x - 0.15, 0.4, 0.5);
      c.save(); c.translate(w / 2 - pad, y + rh * 0.95); c.scale(lerp(0.7, 1, kk), lerp(0.7, 1, kk));
      font(c, ST.fHero, 76, 900); c.textAlign = 'right'; c.fillStyle = it.resultColor ? (ST[it.resultColor] || it.resultColor) : ST.green;
      c.globalAlpha *= clamp((x - 0.15) / 0.15, 0, 1); c.fillText('₹' + Math.round(val * clamp((x - 0.15) / 0.6, 0, 1)).toLocaleString('en-IN'), 0, 0); c.restore();
      font(c, ST.fBody, 44, 700); c.textAlign = 'left'; c.fillStyle = dark ? '#E7EAF2' : ST.ink; c.globalAlpha *= clamp(x / 0.3, 0, 1); c.fillText(it.resultLabel || 'Bacha', -w / 2 + pad, y + rh * 0.95);
    }
  }
  function drawCompare(c, it, t) {
    const L = it.left || {}, R = it.right || {}, w = it.w || 440, h = it.h || 520, gap = it.gap || 40;
    [[L, -w - gap / 2, 0], [R, gap / 2, 1]].forEach(([col, x0, j]) => {
      const x = t - ((it.at || 0) + j * (it.stagger ?? 0.35)); if (x < 0) return;
      const k = spring(x, 0.45, 0.55);
      c.save(); c.translate(x0 + w / 2, (1 - k) * 60); c.globalAlpha *= clamp(x / 0.12, 0, 1);
      softShadow(c, () => rr(c, -w / 2, -h / 2, w, h, 30), '#FFFFFF', [ST.shadowNear, ST.shadowFar]);
      const hc = ST[col.color] || col.color || (j ? ST.green : ST.red);
      rr(c, -w / 2 + 30, -h / 2 + 30, w - 60, 80, 40); c.fillStyle = hc; c.fill();
      font(c, ST.fWide, 42, 800, 'condensed'); track(c, 2); c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(col.title || '', 0, -h / 2 + 72); track(c, 0);
      (col.rows || []).forEach((r, i) => {
        const xr = x - 0.25 - i * 0.22; if (xr < 0) return; const kk = E.out(clamp(xr / 0.3, 0, 1));
        c.save(); c.globalAlpha *= kk; const yy = -h / 2 + 170 + i * 84;
        icon(c, j ? 'check' : 'cross', -w / 2 + 62, yy, 40, hc);
        font(c, ST.fBody, 38, 600); c.fillStyle = ST.ink; c.textAlign = 'left'; c.fillText(r, -w / 2 + 100, yy + 2); c.restore();
      });
      c.restore();
    });
  }
  function drawArrow(c, it, t) {
    const p = it.path || [[0, 0], [300, -120], [520, 0]], k = E.io(clamp((t - (it.at || 0)) / (it.dur || 0.6), 0, 1));
    c.strokeStyle = it.color ? (ST[it.color] || it.color) : ST.ink; c.lineWidth = it.lw || 10; c.lineCap = 'round'; c.setLineDash(it.dash ? [22, 18] : []);
    const pts = []; for (let i = 0; i <= 40; i++) { const u = i / 40, a = (1 - u) * (1 - u), b = 2 * (1 - u) * u, d = u * u; pts.push([a * p[0][0] + b * p[1][0] + d * p[2][0], a * p[0][1] + b * p[1][1] + d * p[2][1]]); }
    const n = Math.max(1, Math.round(40 * k)); c.beginPath(); c.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i <= n; i++) c.lineTo(pts[i][0], pts[i][1]); c.stroke(); c.setLineDash([]);
    if (k > 0.05) { const a = pts[n], b = pts[Math.max(0, n - 3)], ang = Math.atan2(a[1] - b[1], a[0] - b[0]); c.save(); c.translate(a[0], a[1]); c.rotate(ang); c.beginPath(); c.moveTo(8, 0); c.lineTo(-26, -20); c.lineTo(-26, 20); c.closePath(); c.fillStyle = c.strokeStyle; c.fill(); c.restore(); }
  }
  function drawProgress(c, it, t) {
    const w = it.w || 760, h = it.h || 56, k = keyed(it.keys, t, 'v', it.v ?? 0.6, 'out');
    softShadow(c, () => rr(c, -w / 2, -h / 2, w, h, h / 2), '#FFFFFF', [[0, 4, 12, 0.1]]);
    rr(c, -w / 2 + 8, -h / 2 + 8, (w - 16) * clamp(k, 0.02, 1), h - 16, (h - 16) / 2); c.fillStyle = it.color ? (ST[it.color] || it.color) : ST.orange; c.fill();
    if (it.label) { font(c, ST.fMono, 28, 600); track(c, 6); c.fillStyle = '#6A645F'; c.textAlign = 'left'; c.textBaseline = 'alphabetic'; c.fillText(it.label, -w / 2, -h / 2 - 18); track(c, 0); }
  }
  function drawImage(c, it, st) {
    const im = img(it.src); if (!im.complete || !im.naturalWidth) return;
    const w = it.w || 420, h = w * im.naturalHeight / im.naturalWidth;
    const hk = clamp(1 - st.h / 400, 0.35, 1);
    if (it.shadow !== false) { c.save(); c.globalAlpha *= 0.26 * hk; c.fillStyle = '#3B2A2A'; c.beginPath(); c.ellipse(0, h / 2 - st.dy, w * 0.42 * hk, w * 0.06 * hk, 0, 0, 7); c.fill(); c.restore(); }
    c.save(); c.translate(0, st.dy); c.scale(st.sx, st.sy); c.drawImage(im, -w / 2, -h / 2, w, h); c.restore();
    if (it.label) pillLabel(c, it.label, 0, h / 2 + 24, it.labelColor, w / 420, st.k);
  }
  function drawPill(c, it, st) { pillLabel(c, it.text, 0, 0, it.color, it.scale || 1, st.k); }
  function drawText(c, it) {   // plain text label (world or screen)
    const size = it.size || 48; font(c, ST[it.font] || it.font || ST.fWide, size, it.weight || 800, it.stretch || 'normal'); track(c, it.track || 0);
    c.fillStyle = it.color ? (ST[it.color] || it.color) : ST.ink; c.textAlign = it.align || 'center'; c.textBaseline = 'middle'; c.fillText(it.text, 0, 0); track(c, 0);
  }
  function drawBlock(c, it) {   // simple 2.5D isometric block / building, e.g. a shop or pump
    const w = it.w || 260, d = it.d || 160, h = it.h || 180, col = ST[it.color] || it.color || '#F4F1EA';
    const iso = (x, y, z) => [(x - y) * 0.866, (x + y) * 0.5 - z];
    const P = (pts, f) => { c.beginPath(); pts.forEach((p, i) => { const q = iso(...p); i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1]); }); c.closePath(); c.fillStyle = f; c.fill(); };
    c.save(); c.globalAlpha *= 0.2; P([[-20, -20, 0], [w + 30, -20, 0], [w + 30, d + 30, 0], [-20, d + 30, 0]], '#3B2A2A'); c.restore();
    P([[0, d, 0], [w, d, 0], [w, d, h], [0, d, h]], shade(col, 0.86));
    P([[w, 0, 0], [w, d, 0], [w, d, h], [w, 0, h]], shade(col, 0.72));
    P([[0, 0, h], [w, 0, h], [w, d, h], [0, d, h]], shade(col, 1.06));
    if (it.roof) { const rc = ST[it.roof] || it.roof; P([[-10, -10, h], [w + 10, -10, h], [w + 10, d + 10, h], [-10, d + 10, h]], rc); P([[-10, d + 10, h], [w + 10, d + 10, h], [w + 10, d + 10, h - 26], [-10, d + 10, h - 26]], shade(rc, 0.8)); }
    if (it.label) pillLabel(c, it.label, iso(w / 2, d, 0)[0], iso(w / 2, d, 0)[1] + 30, it.labelColor, 0.7, 1);
  }

  // wide-tracked mono kicker line (above / below big statements) [M] pitch ~2x glyph width -> +0.30 em
  function drawKicker(c, it, t) {
    const x = t - (it.at || 0); if (x < 0) return;
    const size = it.size || 30; font(c, ST.fMono, size, 600); track(c, size * (it.trackEm ?? 0.3));
    const txt = (it.text || '').toUpperCase(), n = it.typeOn === false ? txt.length : Math.min(txt.length, Math.floor(x / (it.cps ? 1 / it.cps : 0.022)));
    c.globalAlpha *= clamp(x / 0.15, 0, 1); c.fillStyle = it.color ? (ST[it.color] || it.color) : 'rgba(255,255,255,0.78)'; c.textAlign = 'center'; c.textBaseline = 'middle';
    const full = c.measureText(txt).width; c.textAlign = 'left'; c.fillText(txt.slice(0, n), -full / 2 + size * 0.15, 0); track(c, 0);
  }
  // giant number that counts up: prefix + value + small unit ("₹15 LAKH", "100x") [M] cap ~13 % of frame height
  function drawNumber(c, it, t) {
    const x = t - (it.at || 0); if (x < 0) return;
    const size = it.size || 260, k = spring(x, 0.45, 0.6), cnt = E.out(clamp(x / (it.count ?? 0.7), 0, 1));
    const v = it.from != null ? lerp(it.from, it.value, cnt) : it.value * cnt;
    const txt = (it.prefix ?? '₹') + (it.decimals ? v.toFixed(it.decimals) : Math.round(v).toLocaleString('en-IN'));
    font(c, ST.fHero, size, 900); track(c, -size * 0.04); const tw = c.measureText(txt).width;
    let uw = 0; if (it.unit) { font(c, ST.fHero, size * 0.36, 900); track(c, 0); uw = c.measureText(it.unit).width + size * 0.06; }
    const fit = Math.min(1, (it.maxW || W * 0.86 / ZMAX) / Math.max(1, tw + uw));   // fit the frame even at the scene's deepest camera punch
    c.save(); c.globalAlpha *= clamp(x / 0.1, 0, 1); c.scale(lerp(1.25, 1, k) * fit, lerp(1.25, 1, k) * fit);
    font(c, ST.fHero, size, 900); track(c, -size * 0.04); c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    if (it.glow) { c.shadowColor = rgba(it.glow.startsWith('#') ? it.glow : ST[it.glow] || '#FDC83F', 0.6); c.shadowBlur = size * 0.25; }
    c.fillStyle = it.color ? (ST[it.color] || it.color) : '#FFFFFF';
    const smear = it.smear === false ? 0 : (1 - cnt) * size * 0.32;
    if (smear > 1) { const a0 = c.globalAlpha; for (let j = 1; j <= 5; j++) { c.globalAlpha = a0 * 0.16; c.fillText(txt, -(tw + uw) / 2 - smear * j / 5, size * 0.36); c.fillText(txt, -(tw + uw) / 2 + smear * j / 5, size * 0.36); } c.globalAlpha = a0; }
    c.fillText(txt, -(tw + uw) / 2, size * 0.36);
    if (it.unit) { font(c, ST.fHero, size * 0.36, 900); track(c, 0); c.fillText(it.unit, -(tw + uw) / 2 + tw + size * 0.06, size * 0.36); }
    c.restore(); track(c, 0);
  }
  // rotated outlined stamp that slams in ("NON-REFUNDABLE" style)
  function drawStamp(c, it, t) {
    const x = t - (it.at || 0); if (x < 0) return;
    const size = it.size || 46, k = E.out(clamp(x / 0.14, 0, 1)), sq = Math.exp(-x * 18) * Math.sin(x * 60) * 0.06;
    font(c, ST.fWide, size, 900, 'condensed'); track(c, size * 0.06); const tw = c.measureText(it.text).width + size * 0.9, th = size * 1.5;
    c.save(); c.rotate((it.rot ?? -8) * Math.PI / 180); c.scale(lerp(1.8, 1, k) + sq, lerp(1.8, 1, k) - sq); c.globalAlpha *= clamp(x / 0.06, 0, 1);
    const col = it.color ? (ST[it.color] || it.color) : ST.red;
    if (it.fill) { rr(c, -tw / 2, -th / 2, tw, th, size * 0.22); c.fillStyle = col; c.fill(); c.fillStyle = '#fff'; }
    else { c.strokeStyle = col; c.lineWidth = size * 0.09; rr(c, -tw / 2, -th / 2, tw, th, size * 0.22); c.stroke(); c.fillStyle = col; }
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(it.text, 0, size * 0.05); c.restore(); track(c, 0);
  }
  // 2.5D glass (cutting chai / juice / lassi): tapered glass, liquid gradient, rim light, rising steam
  function drawCup(c, it, st, t) {
    const s = (it.size || 220) / 220, top = 150 * s, bot = 104 * s, h = 210 * s, liq = it.liquid || '#C9772E';
    const hk = clamp(1 - st.h / 400, 0.35, 1);
    c.save(); c.globalAlpha *= 0.25 * hk; c.fillStyle = '#3B2A2A'; c.beginPath(); c.ellipse(0, h / 2 + 6 * s - st.dy, bot * 0.75 * hk, 14 * s * hk, 0, 0, 7); c.fill(); c.restore();
    c.save(); c.translate(0, st.dy); c.scale(st.sx, st.sy);
    const path = () => { c.beginPath(); c.moveTo(-top / 2, -h / 2); c.lineTo(top / 2, -h / 2); c.lineTo(bot / 2, h / 2); c.quadraticCurveTo(0, h / 2 + 10 * s, -bot / 2, h / 2); c.closePath(); };
    path(); c.fillStyle = 'rgba(255,255,255,0.55)'; c.fill();
    c.save(); path(); c.clip();
    const ly = -h / 2 + h * 0.2; const g = c.createLinearGradient(-top / 2, 0, top / 2, 0); g.addColorStop(0, shade(liq, 1.18)); g.addColorStop(0.55, liq); g.addColorStop(1, shade(liq, 0.7));
    c.fillStyle = g; c.fillRect(-top, ly, top * 2, h);
    c.fillStyle = shade(liq, 1.3); c.beginPath(); c.ellipse(0, ly, top * 0.5, 9 * s, 0, 0, 7); c.fill();
    for (let i = 0; i < 6; i++) { c.fillStyle = 'rgba(255,255,255,0.18)'; c.fillRect(-top / 2 + i * top / 6 + 4 * s, -h / 2, 5 * s, h); }   // ridges
    c.restore();
    c.strokeStyle = 'rgba(255,255,255,0.9)'; c.lineWidth = 4 * s; c.beginPath(); c.ellipse(0, -h / 2, top / 2, 10 * s, 0, 0, 7); c.stroke();
    c.strokeStyle = 'rgba(120,90,70,0.35)'; c.lineWidth = 2.5 * s; path(); c.stroke();
    if (it.steam !== false) {   // three wisps rising and swaying
      c.strokeStyle = 'rgba(150,140,135,0.45)'; c.lineWidth = 7 * s; c.lineCap = 'round';
      for (let k = 0; k < 3; k++) { const ph = (t * 0.6 + k / 3) % 1, x0 = (k - 1) * 34 * s; c.globalAlpha = 0.9 * Math.sin(Math.PI * ph);
        c.beginPath(); for (let j = 0; j <= 12; j++) { const u = j / 12, yy = -h / 2 - 20 * s - u * 120 * s - ph * 40 * s, xx = x0 + Math.sin(u * 5 + t * 2 + k) * 12 * s; j ? c.lineTo(xx, yy) : c.moveTo(xx, yy); } c.stroke(); }
      c.globalAlpha = 1;
    }
    c.restore();
    if (it.label) pillLabel(c, it.label, 0, h / 2 + 34 * s, it.labelColor, s * 0.9, st.k);
  }
  // phone mock-up with a big line of text on screen (payment / notification beats)
  function drawPhone(c, it, st) {
    const w = it.w || 360, h = w * 2.05, r = w * 0.16;
    softShadow(c, () => rr(c, -w / 2, -h / 2, w, h, r), '#15131A', [[0, 10, 30, 0.25]]);
    rr(c, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, r * 0.8); c.fillStyle = it.screen || '#FFFFFF'; c.fill();
    rr(c, -w * 0.14, -h / 2 + 22, w * 0.28, 22, 11); c.fillStyle = '#15131A'; c.fill();
    if (it.kicker) { font(c, ST.fMono, w * 0.055, 600); track(c, w * 0.012); c.fillStyle = '#7A746E'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(it.kicker.toUpperCase(), 0, -h * 0.2); track(c, 0); }
    if (it.text) { font(c, ST.fHero, w * 0.17, 900); c.fillStyle = it.textColor ? (ST[it.textColor] || it.textColor) : ST.ink; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(it.text, 0, -h * 0.08); }
    if (it.sub) { font(c, ST.fBody, w * 0.065, 600); c.fillStyle = '#6C6663'; c.fillText(it.sub, 0, h * 0.0); }
    if (it.button) { rr(c, -w * 0.36, h * 0.3, w * 0.72, w * 0.16, w * 0.08); c.fillStyle = ST[it.buttonColor] || ST.green; c.fill(); font(c, ST.fBody, w * 0.06, 700); c.fillStyle = '#fff'; c.fillText(it.button, 0, h * 0.3 + w * 0.085); }
    void st;
  }

  // ruled notebook paper on the tabletop [M]: paper #FFFCF6, rules every 90 px, pink margin at 130 px, tilt -0.8 deg,
  // handwritten lines appear left to right; "check" draws a tick, "circle" rings a word in red, "strike" crosses it
  function drawNotebook(c, it, t, st) {
    const w = it.w || (WIDE ? 1236 : 930), h = it.h || (WIDE ? 929 : 1300), x0 = -w / 2, y0 = -h / 2;
    const k = WIDE ? w / 1236 : 1.0;   // tall frames keep the measured 1080p ruling + text size so the writing stays readable
    c.save(); c.rotate((it.tilt ?? -0.8) * Math.PI / 180);
    softShadow(c, () => rr(c, x0, y0, w, h, 6 * k), ST.paper, [[0, 6, 16, 0.12], [0, 22, 48, 0.16]]);
    c.strokeStyle = ST.rule; c.lineWidth = 2.2 * k;
    for (let y = y0 + 96 * k; y < y0 + h - 20 * k; y += 90 * k) { c.beginPath(); c.moveTo(x0 + 8, y); c.lineTo(x0 + w - 8, y); c.stroke(); }
    c.strokeStyle = ST.margin; c.lineWidth = 2.6 * k; c.beginPath(); c.moveTo(x0 + 130 * k, y0 + 4); c.lineTo(x0 + 130 * k, y0 + h - 4); c.stroke();
    (it.lines || []).forEach((ln, i) => {
      const x = t - ((it.at || 0) + (ln.at ?? i * 0.9)); if (x < 0) return;
      const size = (ln.size || (i === 0 && it.title !== false ? 58 : 66)) * k, ly = y0 + 96 * k + (ln.row ?? (i === 0 ? 0 : i + 0.6)) * 90 * k - 18 * k;
      font(c, ST.fHand, size, 700); c.textAlign = 'left'; c.textBaseline = 'alphabetic';
      const col = { dark: ST.inkDark, red: ST.inkRed, blue: ST.inkBlue }[ln.color || 'dark'] || ln.color, lx = x0 + 170 * k;
      const tw = c.measureText(ln.text).width, rev = clamp(x / Math.max(0.35, ln.text.length * 0.035), 0, 1);
      c.save(); c.beginPath(); c.rect(lx - 10, ly - size * 1.2, (tw + 20) * rev, size * 1.6); c.clip(); c.fillStyle = col; c.fillText(ln.text, lx, ly); c.restore();
      const after = x - Math.max(0.35, ln.text.length * 0.035);
      if (ln.check && after > 0) {   // tick drawn in two strokes
        const q = clamp(after / 0.3, 0, 1), cx = lx + tw + 34 * k, cy = ly - size * 0.3; c.strokeStyle = col; c.lineWidth = 6 * k; c.lineCap = 'round'; c.beginPath();
        c.moveTo(cx - 16 * k, cy); const q1 = clamp(q * 2, 0, 1), q2 = clamp(q * 2 - 1, 0, 1); c.lineTo(cx - 16 * k + 14 * k * q1, cy + 14 * k * q1); if (q2 > 0) c.lineTo(cx - 2 * k + 28 * k * q2, cy + 14 * k - 34 * k * q2); c.stroke();
      }
      if (ln.circle && after > (ln.circleDelay ?? 0.3)) {   // red hand-drawn ring around a word (wobbly, overshoots its start)
        const q = E.out(clamp((after - (ln.circleDelay ?? 0.3)) / 0.5, 0, 1)), pre = ln.text.indexOf(ln.circle);
        const ox = pre >= 0 ? c.measureText(ln.text.slice(0, pre)).width : tw + 20 * k, cw = c.measureText(ln.circle).width;
        const cx = lx + ox + cw / 2, cy = ly - size * 0.32, rx = cw / 2 + 26 * k, ry = size * 0.62;
        c.strokeStyle = ST.inkRed; c.lineWidth = 5.5 * k; c.lineCap = 'round'; c.beginPath();
        for (let j = 0; j <= 60 * q; j++) { const a = -2.2 + j / 60 * Math.PI * 2.15, wob = 1 + 0.05 * Math.sin(j * 0.7); const px = cx + Math.cos(a) * rx * wob, py = cy + Math.sin(a) * ry * wob; j ? c.lineTo(px, py) : c.moveTo(px, py); }
        c.stroke();
      }
      if (ln.strike && after > 0.2) { const q = clamp((after - 0.2) / 0.25, 0, 1), pre = ln.text.indexOf(ln.strike), ox = c.measureText(ln.text.slice(0, Math.max(0, pre))).width, sw = c.measureText(ln.strike).width;
        c.strokeStyle = ST.inkRed; c.lineWidth = 5 * k; c.beginPath(); c.moveTo(lx + ox - 6, ly - size * 0.3); c.lineTo(lx + ox + (sw + 12) * q, ly - size * 0.34); c.stroke(); }
    });
    c.restore(); void st;
  }
  // white status pill with a coloured status dot + wide mono caps [M]: 649 x 64 px @1080p, 102 px from the left, 76 px up
  function drawStatusPill(c, it, st) {
    const k = it.scale || 1, size = 21 * k, txt = (it.text || '').toUpperCase();
    font(c, ST.fMono, size, 600); track(c, size * 0.32); const tw = c.measureText(txt).width, h = 64 * k, w = tw + 92 * k;
    const x0 = it.align === 'left' ? 0 : -w / 2;
    c.save(); c.scale(lerp(0.85, 1, st.k), lerp(0.85, 1, st.k));
    softShadow(c, () => rr(c, x0, -h / 2, w, h, h / 2), 'rgba(255,255,255,0.94)', [[0, 4, 14, 0.14]]);
    const dc = ST[it.dot] || it.dot || ST.orange; c.fillStyle = rgba(dc, 0.25); c.beginPath(); c.arc(x0 + 36 * k, 0, 12 * k * (1 + 0.25 * Math.sin((st.t || 0) * 4)), 0, 7); c.fill();
    c.fillStyle = dc; c.beginPath(); c.arc(x0 + 36 * k, 0, 7 * k, 0, 7); c.fill();
    c.fillStyle = '#2B2632'; c.textAlign = 'left'; c.textBaseline = 'middle'; c.fillText(txt, x0 + 60 * k, 1 * k); c.restore(); track(c, 0);
  }

  const DRAW = { statuspill: drawStatusPill, card: drawCard, mascot: drawMascot, person: drawPerson, note: drawNote, image: drawImage, pill: drawPill, text: drawText, phone: drawPhone, cup: drawCup };
  const DRAW_T = { notebook: drawNotebook, math: drawMath, kicker: drawKicker, number: drawNumber, stamp: drawStamp, headline: drawHeadline, statement: drawStatement, quote: drawQuote, coins: drawCoins, barrier: drawBarrier, bars: drawBars, compare: drawCompare, arrow: drawArrow, progress: drawProgress, block: drawBlock };

  function drawItem(c, it, t) {
    if (it.at != null && t < it.at - 0.001 && it.type !== 'barrier' && it.type !== 'block') return;
    const st = state(it, t); if (st.a <= 0.001) return;
    c.save(); c.translate((it.x || 0) + st.dx, (it.y || 0) + (DRAW[it.type] && (it.type === 'mascot' || it.type === 'person' || it.type === 'image' || it.type === 'cup') ? 0 : st.dy));
    c.globalAlpha *= st.a; if (st.rot || it.rot) c.rotate((st.rot || 0) + (it.rot || 0) * Math.PI / 180);
    const s = st.s * (it.scale && it.type !== 'pill' ? it.scale : 1); if (s !== 1) c.scale(s, s);
    if (it.type === 'card' && it.tag) st.tagK = t - (it.tag.at ?? (it.at || 0) + 0.5);
    st.t = t;
    if (DRAW[it.type]) DRAW[it.type](c, it, st, t); else if (DRAW_T[it.type]) DRAW_T[it.type](c, it, t, st);
    c.restore();
  }

  /* ---------------- camera ---------------- */
  // keys [{t, x, y, z}] + constant drift so the frame never rests [M] still share ~ bible §3.1
  function camAt(sc, t) {
    const k = sc.cam || [];
    let x = keyed(k, t, 'x', 540, 'cam'), y = keyed(k, t, 'y', 960, 'cam'), z = keyed(k, t, 'z', 1, 'cam');
    const u = t - sc.s, drift = sc.drift ?? 1;
    z *= 1 + 0.012 * u * drift;                                   // slow push-in
    x += Math.sin(u * 0.45 + sc.s) * 6 * drift; y += Math.cos(u * 0.37 + sc.s) * 5 * drift;   // handheld-ish float
    // 16:9: a left headline owns the left ~40 %, so slide the world column right [D]
    if (WIDE && sc.items && sc.items.some(it => it.type === 'headline' && it.space === 'screen' && (it.anchor || 'tl').includes('l'))) x -= (sc.wideShift ?? 300) / (z * BASEZ);
    return { x, y, z: z * BASEZ };
  }
  function camSpeed(sc, t) { const a = camAt(sc, t - 1 / 60), b = camAt(sc, t + 1 / 60); return Math.hypot(b.x - a.x, b.y - a.y) * b.z * 30 + Math.abs(b.z - a.z) * 3000; }

  let ZMAX = 1;   // deepest camera zoom of the scene being drawn (numbers size for it)
  function zmaxOf(sc) { if (sc._zmax == null) { const zs = (sc.cam || []).map(k => k.z ?? 1); sc._zmax = Math.max(1, ...zs, 1) * (1 + 0.012 * (sc.e - sc.s)) * BASEZ; } return sc._zmax; }
  const IS3D = it => it.type === 'character3d' || it.type === 'mascot3d' || it.type === 'glb3d';
  function drawScene(c, sc, t) {
    const cam = camAt(sc, t); ZMAX = zmaxOf(sc);
    surface(c, sc, t, cam);
    // true 3D characters / mascots / .glb: world position -> screen, rendered in one WebGL pass, then composited
    const list3d = [];
    for (const it of sc.items || []) {
      if (!IS3D(it) || (it.at != null && t < it.at - 0.001)) continue;
      const st = state(it, t); if (st.a <= 0.001) continue;
      const sx = CX + ((it.x || 0) - cam.x) * cam.z, sy = CY + ((it.y || 0) - cam.y) * cam.z, px = (it.size || 460) * st.s * cam.z * (it.scale || 1);
      list3d.push({ it, sx: sx + st.dx * cam.z, sy, px, alpha: st.a, lift: st.h * cam.z });
    }
    if (list3d.length && window.PD3D && PD3D_OK) c.drawImage(window.PD3D.items(sc._key, sc, list3d, t), 0, 0, W, H);
    c.save(); c.translate(CX, CY); c.scale(cam.z, cam.z); c.translate(-cam.x, -cam.y);
    for (const it of sc.items || []) if (it.space !== 'screen' && !it.anchor3d && !IS3D(it)) drawItem(c, it, t);
    for (const it of sc.items || []) if (IS3D(it) && it.label) {   // pill tag under a 3D character
      const st = state(it, t); if (st.a > 0.01) { c.save(); c.globalAlpha *= st.a; pillLabel(c, it.label, it.x || 0, (it.y || 0) + 26, it.labelColor, (it.size || 460) / 520, st.k); c.restore(); }
    }
    c.restore();
    if (sc._project) for (const it of sc.items || []) if (it.anchor3d) {   // 2D labels pinned to a point in the 3D diorama
      const [sx, sy] = sc._project(it.anchor3d); drawItem(c, Object.assign({}, it, { x: sx + (it.dx || 0), y: sy + (it.dy || 0) }), t);
    }
    if ((sc.surface === 'split_vs') && sc.badge !== false) vsBadge(c, sc, t, cam);
    for (const it of sc.items || []) if (it.space === 'screen') drawScreenItem(c, it, t);
  }
  function vsBadge(c, sc, t, cam) {   // [M] white disc r ~ 97 px @1080p on the split, soft drop shadow, "VS" in navy; sits on the split in world space
    const x = t - (sc.vsAt ?? sc.s + 0.25); if (x < 0) return;
    const k = Math.min(W, H) / 1080, r = 97 * k * (sc.badgeScale || 1) * cam.z / BASEZ, s = spring(x, 0.4, 0.45);
    const wx = sc.splitX ?? 540, wy = (sc.splitY ?? 960) * (sc.badgeY || 1);
    c.save(); c.translate(CX + (wx - cam.x) * cam.z, CY + (wy - cam.y) * cam.z); c.scale(s, s);
    softShadow(c, () => { c.beginPath(); c.arc(0, 0, r, 0, 7); }, ST.vsBadge, [[0, 8, 24, 0.28]]);
    font(c, ST.fHero, r * 0.78, 900); track(c, -r * 0.03); c.fillStyle = ST.boardNavy; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(sc.badgeText || 'VS', 0, r * 0.05); track(c, 0);
    c.restore();
  }
  function anchorXY(it) {   // screen anchors adapt to 9:16 / 16:9
    const m = it.margin ?? (WIDE ? 70 : 64), a = it.anchor || 'c';
    const ax = a.includes('l') ? m : a.includes('r') ? W - m : CX, ay = a.includes('t') ? m : a.includes('b') ? H - m : CY;
    return [ax + (it.dx || 0), ay + (it.dy || 0)];
  }
  function drawScreenItem(c, it, t) {
    const [x, y] = anchorXY(it); c.save(); c.translate(x, y); const it2 = Object.assign({}, it, { x: 0, y: 0 });
    if (it.type === 'headline' || it.type === 'statement' || it.type === 'quote') {
      let a = 1; if (it.out != null && t > it.out) a = 1 - clamp((t - it.out) / 0.25, 0, 1);
      if (a <= 0) { c.restore(); return; }
      c.save(); c.globalAlpha *= a; if (it.out != null && t > it.out) c.translate(0, -E.in(1 - a) * 40); DRAW_T[it.type](c, it2, t); c.restore();
    }
    else drawItem(c, it2, t);
    c.restore();
  }

  // wide-tracked small-caps subtitle line (bottom) [M] bible §4.4
  function subtitles(c, t) {
    for (const sb of S.subs || []) {
      if (t < sb.s || t > sb.e + 0.25) continue;
      const a = clamp((t - sb.s) / 0.2, 0, 1) * clamp((sb.e + 0.25 - t) / 0.25, 0, 1);
      const size = WIDE ? 34 : 34; font(c, ST.fMono, size, 600); track(c, size * 0.62);
      c.save(); c.globalAlpha = a * 0.92; c.fillStyle = sb.color || (sb.dark ? '#5D5864' : '#D9D3E6'); c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText(sb.text.toUpperCase(), CX + size * 0.31, H - (WIDE ? 150 : 260)); c.restore(); track(c, 0);
    }
  }
  // persistent money HUD, top-right (screen space): label + value that ticks to each key [M] bible §5.2
  function hud(c, t) {
    const h = S.hud; if (!h || t < (h.from ?? 0) || t > (h.to ?? 1e9)) return;
    const keys = h.keys || []; let v = keys.length ? keys[0].v : 0, prevV = v, kt = -9;
    for (const k of keys) { if (k.t <= t) { prevV = v; v = k.v; kt = k.t; } }
    const tick = clamp((t - kt) / 0.55, 0, 1), shown = Math.round(lerp(prevV, v, E.out(tick)));
    const a = clamp((t - (h.from ?? 0)) / 0.3, 0, 1) * clamp(((h.to ?? 1e9) - t) / 0.3, 0, 1);
    const w = WIDE ? 380 : 380, hh = 170, x = W - (WIDE ? 70 : 48) - w, y = WIDE ? 50 : 70;
    const bump = 1 + 0.06 * Math.sin(clamp((t - kt) / 0.3, 0, 1) * Math.PI);
    c.save(); c.globalAlpha = a; c.translate(x + w / 2, y + hh / 2); c.scale(bump, bump);
    softShadow(c, () => rr(c, -w / 2, -hh / 2, w, hh, 28), '#FCF9F4', [[0, 4, 10, 0.08], [0, 16, 34, 0.12]]);
    font(c, ST.fMono, 26, 600); track(c, 9); c.fillStyle = '#4E4A57'; c.textAlign = 'right'; c.textBaseline = 'alphabetic'; c.fillText((h.label || 'IN HAND').toUpperCase(), w / 2 - 30, -hh / 2 + 52); track(c, 0);
    const down = v < prevV && tick < 1, up = v > prevV && tick < 1;
    font(c, ST.fHero, 84, 900); track(c, -2); c.fillStyle = down ? ST.red : up ? ST.green : ST.navy;
    c.fillText((h.prefix ?? '₹') + shown.toLocaleString('en-IN'), w / 2 - 30, hh / 2 - 28); track(c, 0);
    c.restore();
  }

  /* ---------------- transitions + frame ---------------- */
  const buf = document.createElement('canvas'); buf.width = W; buf.height = H; const bc = buf.getContext('2d');
  const buf2 = document.createElement('canvas'); buf2.width = W; buf2.height = H; const b2 = buf2.getContext('2d');
  const acc = document.createElement('canvas'); acc.width = W; acc.height = H; const ac = acc.getContext('2d');
  const scenes = S.scenes || [];

  function sceneFrame(c, sc, t) {
    // camera motion blur for whips: average 5 sub-frames over a 180-degree shutter when the camera is fast
    const sp = camSpeed(sc, t);
    if (sp > 900 && S.motionBlur !== false) {
      // samples follow the smear length (~3 px apart) so whips blur smoothly instead of strobing
      const sh = 0.5 / 30, n = clamp(Math.ceil(sp * sh / 3), 6, 28);
      for (let i = 0; i < n; i++) {
        bc.setTransform(1, 0, 0, 1, 0, 0); drawScene(bc, sc, t - sh / 2 + sh * i / (n - 1));
        c.save(); c.globalAlpha = 1 / (i + 1); c.drawImage(buf, 0, 0); c.restore();
      }
    } else drawScene(c, sc, t);
  }

  function draw(t) {
    const cv = document.getElementById('stage'); const c = cv.getContext('2d');
    c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.fillStyle = ST.cream; c.fillRect(0, 0, W, H);
    let i = 0; for (let j = 0; j < scenes.length; j++) if (scenes[j].s <= t) i = j;
    const cur = scenes[i]; if (!cur) return;
    const prev = scenes[i - 1], tr = cur.in || 'cut', d = cur.inDur || 0.4, k = (t - cur.s) / d;
    if (prev && k < 1 && tr !== 'cut') {
      if (tr === 'whip') {   // previous scene slides out, next slides in, with blur [M] whip ~ 0.3-0.4 s
        const dir = cur.dir || 'left', e = E.io(clamp(k, 0, 1)), vx = dir === 'left' ? -1 : dir === 'right' ? 1 : 0, vy = dir === 'up' ? -1 : dir === 'down' ? 1 : 0;
        const n = 16, span = 0.5 / 30 / d;   // 180-degree shutter across the slide, 16 samples
        ac.setTransform(1, 0, 0, 1, 0, 0); ac.clearRect(0, 0, W, H);
        bc.setTransform(1, 0, 0, 1, 0, 0); drawScene(bc, prev, t); b2.setTransform(1, 0, 0, 1, 0, 0); drawScene(b2, cur, t);   // draw each scene once
        for (let j = 0; j < n; j++) {
          const ee = E.io(clamp(k + (j / (n - 1) - 0.5) * span, 0, 1));
          ac.save(); ac.globalAlpha = 1 / (j + 1);
          ac.drawImage(buf, vx * ee * W, vy * ee * H); ac.drawImage(buf2, vx * ee * W - vx * W, vy * ee * H - vy * H); ac.restore();
        }
        c.drawImage(acc, 0, 0);
        void e;
      } else if (tr === 'dissolve') {
        sceneFrame(c, cur, t); bc.setTransform(1, 0, 0, 1, 0, 0); drawScene(bc, prev, t);
        c.save(); c.globalAlpha = 1 - E.sine(clamp(k, 0, 1)); c.drawImage(buf, 0, 0); c.restore();
      } else if (tr === 'zoom') {   // push through: old scene scales up + fades, new scene settles from 0.92
        const e = E.io(clamp(k, 0, 1));
        c.save(); c.translate(CX, CY); c.scale(lerp(0.9, 1, e), lerp(0.9, 1, e)); c.translate(-CX, -CY); sceneFrame(c, cur, t); c.restore();
        bc.setTransform(1, 0, 0, 1, 0, 0); drawScene(bc, prev, t);
        c.save(); c.globalAlpha = 1 - e; c.translate(CX, CY); c.scale(1 + e * 0.6, 1 + e * 0.6); c.translate(-CX, -CY); c.drawImage(buf, 0, 0); c.restore();
      } else sceneFrame(c, cur, t);
    } else sceneFrame(c, cur, t);
    // flash frame on hard "impact" cuts into dark boards
    if (cur.flash && t - cur.s < 0.12) { c.save(); c.globalAlpha = 0.35 * (1 - (t - cur.s) / 0.12); c.fillStyle = '#fff'; c.fillRect(0, 0, W, H); c.restore(); }
    hud(c, t);
    subtitles(c, t);
  }

  window.PaisaStage = { draw };
  const FONTS = [`900 60px "${ST.fHero}"`, `800 60px "${ST.fHero}"`, `900 60px "${ST.fWide}"`, `800 60px "${ST.fWide}"`, `600 40px "${ST.fBody}"`, `700 40px "${ST.fBody}"`, `600 30px "${ST.fMono}"`, `italic 400 80px "${ST.fSerif}"`, `400 80px "${ST.fSerif}"`];
  FONTS.push(`700 60px "${ST.fHand}"`);
  scenes.forEach((sc, i) => { sc._key = 's' + i; (sc.items || []).forEach((it, j) => { it._id = 's' + i + 'i' + j; }); });
  const needs3d = scenes.some(sc => sc.surface === 'diorama3d' || (sc.items || []).some(IS3D));
  const ready3d = () => !needs3d ? Promise.resolve() : (window.PD3D && window.PD3D.ready ? window.PD3D.ready : new Promise(r => window.addEventListener('pd3d-ready', r, { once: true })))
    .then(() => { PD3D_OK = true; });
  const fontsReady = () => Promise.all([document.fonts ? Promise.all(FONTS.map(f => document.fonts.load(f, 'Aa₹'))) : 1, ready3d()]);
  window.addEventListener('hf-seek', e => {
    const imgsReady = Promise.all(Object.values(imgs).map(im => im.complete ? 1 : new Promise(r => { im.onload = im.onerror = r; })));
    if (e.detail && e.detail.waitUntil) e.detail.waitUntil(Promise.all([fontsReady(), imgsReady]).then(() => draw(e.detail.time)));
    draw(e.detail.time);
  });
  for (const sc of scenes) for (const it of sc.items || []) if (it.src) img(it.src);
  fontsReady().then(() => draw(window.__hfStartT || 0));
})();
