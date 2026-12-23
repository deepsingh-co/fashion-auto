# RePlace — Security Audit

| Field | Value |
| --- | --- |
| Audit date | 2026-12-23 |
| Scope | Entire repository: `apps/server/**` (FastAPI backend), `apps/web/**` (SPA), `skills/*/config.json`, `scripts/*`, `.gitignore`, `.env.example` |
| Method | Manual threat review of every module + automated white-box verification (`scripts/verify_security.py`, 30 checks) executed in an isolated temporary sandbox |
| Result | **30/30 checks PASS** (exit code 0) |
| Auditor | Build/verification pass performed by the implementing agent; independent third-party penetration testing has not been performed |

Command used:

```bash
python scripts/verify_security.py
```

The verifier points `REPLACE_DATA_DIR` / `REPLACE_VIDEOS_DIR` at a fresh temp folder,
sets `REPLACE_DISABLE_SCHEDULER=1`, clears Google/Meta credentials to test fixtures, and
deletes the sandbox on exit. It never reads or writes the operator's real `data/` or
`videos/`.

---

## 1. Executive summary

RePlace is a localhost-only, single-operator (or shared-PC multi-user) studio that holds
high-value credentials: each user's Gemini API key, YouTube refresh tokens, Meta Page
tokens, SMTP passwords and Telegram bot tokens. The audit confirms that:

- **No credential is stored in plaintext.** All secrets and PKCE verifiers are encrypted
  with AES-256-GCM using a random 256-bit master key outside the database.
- **Every OAuth flow uses Authorization Code + PKCE (S256)** with a single-use, hashed,
  provider-bound, 10-minute state token. Login and social-connection scopes/states are
  separate.
- **Sessions and mutations are hardened**: HttpOnly SameSite=Lax server-side sessions with
  hashed tokens; CSRF token + Origin + fetch-metadata checks on every mutating route.
- **Browser surface is locked down**: strict `'self'`-only CSP with no inline scripts,
  styles, handlers or `javascript:` URLs; X-Frame-Options DENY; nosniff; no-referrer;
  Permissions-Policy; API docs disabled; raw API/HTML never contains secrets.
- **Injection classes are covered**: parameterised SQL, SSRF guard on reference URLs,
  canonical path traversal guard on media, spreadsheet formula neutralisation in the
  tracker, and HTML escaping in the frontend.
- **No fake authentication or demo data exists**: fresh databases are empty and the
  route table contains no demo/fake/bypass endpoints.
- **Abuse resistance**: per-IP sliding-window rate limits with `Retry-After` across
  OAuth, Gemini, project creation and general API buckets.

No critical or high-severity findings remain open. Residual risks are operational and
documented in §7.

---

## 2. Verification results (30/30 PASS)

### Static guardrails (4)

| Check | Result | Evidence |
| --- | --- | --- |
| Zero purple/indigo/violet tokens (UI, skills, renderer) | PASS | 12 files scanned (`apps/web/**` html/css/js/svg, `skills/*/config.json`, `renderer.py`). Detector self-tested against known purple hexes (`#6D28D9`, `#800080`, `#7c3aed`, `#4f46e5`, `#6366f1`) and known allowed palette (`#DC2626`, `#D97706`, `#FAF7F2`, `#18181B`, `#2563EB`, `#64748B`). HSV hue band 232°–326° with saturation/value thresholds plus word list (`purple, indigo, violet, magenta, fuchsia, lavender, plum, orchid, amethyst`) and hsl band check. |
| No inline scripts, styles or handlers (strict CSP compatibility) | PASS | `index.html` has no `<style`, inline `<script>`, `on*=` attributes, `style=` attributes, `javascript:` or iframes. JS files contain no generated `style=` attributes, inline handlers or `javascript:` URLs. |
| No demo, fake or bypass routes | PASS | 43 routes enumerated; none match `demo|fake|bypass|mock|seed|impersonat`; `/docs`, `/redoc`, `/openapi.json` absent; source has no demo login/bypass code. |
| Zero demo data in a fresh database | PASS | Fresh sandbox DB has 0 rows in all 10 tables (`users, sessions, oauth_states, secrets, projects, versions, connections, schedules, publish_queue, notifications`). |

### Encryption at rest (2)

| Check | Result | Evidence |
| --- | --- | --- |
| AES-256-GCM round-trip + tamper / wrong-key rejection | PASS | Master key is 32 bytes. Ciphertext format `v1.<b64url>`; random nonce per encryption (same plaintext encrypts differently). Flipping a bit in the tag, nonce, or ciphertext body, encrypting under a foreign key, and malformed inputs (`plain-text`, bad base64, short blob, `None`) all raise `CryptoError`. |
| Master key hygiene (0600 creation, git-ignored, no route) | PASS | Key file created in `data/.master.key` inside the data dir; `key_file_permissions_ok()` true (POSIX enforces `0600`; Windows applies restrictive ACL + hidden attribute); `.gitignore` covers `data/`, `videos/`, `.env`, `.venv/`; no route contains `master` or `.key`. |

### OAuth, PKCE and state (3)

| Check | Result | Evidence |
| --- | --- | --- |
| PKCE S256 challenge + exact scopes | PASS | Verifier 86 chars (within RFC 7636 43–128); challenge equals unpadded base64url(SHA-256(verifier)), 43 chars, no `+`/`/`/`=`. Login scopes exactly `openid email profile`; YouTube scopes exactly `youtube.upload` + `youtube.readonly`; Meta scopes exactly `instagram_basic`, `instagram_content_publish`, `pages_show_list`. Auth URL carries `code_challenge_method=S256`. |
| OAuth state hashed at rest and single-use | PASS | Raw state never appears in the `oauth_states` table; lookup is by SHA-256 hash; PKCE verifier stored encrypted (`v1.…`, plaintext absent). First consume returns user/verifier/redirect; second consume raises `OAuthStateError` ("already used"); row is gone. |
| State provider binding, 10-minute TTL, malformed input | PASS | Swapping provider raises ("provider") and the mismatched attempt still burns the state (replay of correct provider then fails). Back-dated expiry raises "expired". Created TTL measured 590–610 s. Empty, oversized (300 chars) and unknown states rejected. |

### Input and output guards (4)

| Check | Result | Evidence |
| --- | --- | --- |
| SSRF guard blocks private / loopback / metadata / non-HTTPS URLs | PASS | 18 malicious URLs rejected: plain HTTP, `localhost`, `localhost:443`, `127.0.0.1`, `10.0.0.5`, `172.16.0.1`, `192.168.1.10`, `169.254.169.254`, `100.64.0.1`, `0.0.0.0`, `[::1]`, `[::ffff:127.0.0.1]`, userinfo, non-443 port, `.local`, `.internal`, `ftp://`, empty. Public literal `https://1.1.1.1/` and `https://8.8.8.8/page?q=1` accepted. Runtime redirects are re-validated per hop by `fetch_reference` (manual redirect loop, max 3, no auto-redirect). |
| Path traversal guard stays inside `videos/` | PASS | 9 attempts rejected (`../outside.mp4`, nested `../../`, `..`, `.`, absolute `/etc/passwd`, sibling-of-base absolute, deep escapes, `..` after skill, skill dir `..`). Canonical `resolve()` + `is_relative_to(base)` enforced; valid nested path accepted. |
| Excel formula-injection neutralisation + workbook reload | PASS | `sanitize_excel_value` prefixes `'` for values starting with `= + - @ \t \r \n` or leading spaces before triggers; strips NUL/control chars; leaves normal strings and integers unchanged. Real `tracker.log_content_row` with hostile title/SEO/tags/headline writes header + 1 row; reloaded via openpyxl: zero cells with `data_type == 'f'`, no cell string starts with a raw trigger, every hostile value begins with `'`. Unit covers `=HYPERLINK`, DDE `=cmd|…`, `+1+1`, `-2+3`, `@SUM`, tab/CR/LF-leading payloads, and space-prefixed payloads. |
| Per-IP rate limiter triggers with `Retry-After` | PASS | 4th hit in 60 s window under a 3-hit limit raises `RateLimitError` with `retry_after ≥ 1`; other IPs and other buckets are isolated; `api.py` wires `oauth`, `api`, `gemini` middleware buckets plus `project_create`, `google_login`, `gemini_verify`, `connect_start`, `oauth_callback` and returns 429 + `Retry-After`. |

### Live HTTP surface — FastAPI TestClient (16)

| Check | Result | Evidence |
| --- | --- | --- |
| Health endpoint responds without auth | PASS | `GET /api/health` → 200 `{status:"ok", app:"RePlace"}`. |
| Security headers (CSP, nosniff, DENY, no-referrer, Permissions-Policy) | PASS | Every response (HTML, JS, CSS, 401s, API JSON) includes CSP with `default-src 'self'`, `script-src 'self'`, `style-src 'self'`, `frame-ancestors 'none'`, `base-uri 'self'`, `form-action 'self'`, `object-src 'none'`, `connect-src 'self'`, and no `unsafe-inline`/`unsafe-eval`; `X-Content-Type-Options: nosniff`; `X-Frame-Options: DENY`; `Referrer-Policy: no-referrer`; Permissions-Policy with `camera=()` and `geolocation=()`; COOP same-origin. |
| API docs and schema are disabled | PASS | `/docs`, `/redoc`, `/openapi.json` → 404. |
| Protected API endpoints return 401 without session | PASS | 12 GET endpoints + unauthenticated `POST /api/auth/logout` and `/api/projects/1` → 401 with security headers present on the 401 responses. |
| Public config hides secrets; previews and static assets served | PASS | `/api/config/status` returns all three redirect URIs and no credentials; preview PNG 200; unknown preview 404; encoded traversal-ish filename 404. |
| Google login start: PKCE S256 + hashed single-use state, no session yet | PASS | 302 to `accounts.google.com` with S256, 43-char challenge, scope `openid email profile`, redirect URI, `prompt=select_account`; DB row provider `google_login`, `user_id` NULL, raw state absent; no `Set-Cookie` issued before Google confirms. |
| Attach session cookie for authenticated checks | PASS | Test harness sets `replace_session` to the server-issued raw token. |
| Session cookie flags + hashed session storage | PASS | `set_session_cookie` emits `HttpOnly`, `SameSite=Lax`, `Path=/`; raw token is not found in `sessions.token_hash` (only SHA-256 hex stored). |
| `/api/me` returns only non-secret account state | PASS | 200 with user email, matching CSRF token, `gemini.configured=false`, alert flags false, `Cache-Control: no-store`; no client secret in body. |
| Expired sessions are rejected and purged | PASS | Back-dated session → 401; row deleted from `sessions`. |
| 4 bundled skills with exact ids; system prompts stay server-side | PASS | Ordered ids exact; each has `aspect_ratio=9:16`, preview URL and `has_preview=true`; no `system_prompt` or `gemini_system_prompt` key in responses. |
| CSRF token + Origin enforced on mutating routes | PASS | `POST /api/projects`: missing CSRF → 403; wrong CSRF → 403; valid CSRF but missing Origin → 403; hostile Origin → 403; `Sec-Fetch-Site: cross-site` → 403; `DELETE` without CSRF → 403; valid CSRF + Origin reaches handler and is refused (400) for having no Gemini key; no project row created. |
| Gemini key / SMTP password / Telegram token encrypted and never echoed | PASS | Stored Gemini key, SMTP password and Telegram token all use `v1.` AES-GCM blobs; plaintext absent from DB dump and HTTP responses; `/api/me` shows `gemini.configured=true`; alerts endpoints show only `has_password`/`has_token`/`configured`; decrypt returns original values. |
| OAuth connection tokens encrypted and hidden from the browser | PASS | YouTube access+refresh tokens stored as `v1.` blob; `/api/connections` excludes access/refresh tokens and internal `token_enc`, while channel name/url/status are returned. |
| YouTube + Meta connect starts use PKCE S256 and exact scopes | PASS | Authenticated starts redirect to `accounts.google.com` (scope contains only youtube.upload + youtube.readonly, `access_type=offline`, `prompt=consent`, no `openid`) and `www.facebook.com` (comma-joined exact Meta scopes, S256), with hashed user-bound state rows for providers `youtube` and `meta`. |
| Per-user project isolation (404 on other users' projects) | PASS | A second user receives 404 for GET, revise, approve and DELETE on the first user's project; original row remains owned by the first user. |
| Logout requires CSRF + Origin and destroys the session | PASS | Missing/wrong CSRF → 403; valid CSRF + Origin → 200; session row deleted; next `/api/me` → 401. |

---

## 3. Threat model and controls

| Threat | Vector | Control | Verified by |
| --- | --- | --- | --- |
| Credential theft from disk / backups | Read `replace.db` | AES-256-GCM per-secret random nonce; master key outside DB, git-ignored, mode 0600 | AES tests, master key hygiene, secret encryption checks |
| Tampered ciphertext or swapped key | Modify DB blob | GCM authentication tag rejects any change; key-mismatch raises `CryptoError` | AES tamper tests |
| OAuth CSRF / login CSRF / code injection | Forged callback, login CSRF | PKCE S256, single-use hashed state with provider binding + 10-min TTL, state burned before checks | PKCE + state tests, connect start checks |
| Token replay / session fixation | Stolen cookie, replay | Opaque 256-bit tokens, only hash stored server-side, HttpOnly SameSite=Lax cookie, 72 h expiry with purge | Session flags/storage, expiry, logout tests |
| Cross-site request forgery | Malicious site POSTing to 127.0.0.1 | Origin allow-list + Sec-Fetch-Site check + per-session `X-CSRF-Token`, constant-time compare, JSON bodies | CSRF/Origin matrix test |
| XSS / script injection | Gemini/user strings in DOM | Strict CSP (`script-src 'self'`, no inline), `esc()` on all interpolations, no inline handlers/styles, no third-party scripts | Inline-code guard + CSP header test |
| Clickjacking | Framing local app | `X-Frame-Options: DENY` + CSP `frame-ancestors 'none'` | Header test |
| SSRF via reference URL | Internal endpoints/metadata | HTTPS-only, port 443, no credentials, DNS resolved and all answers public, manual redirect validation, content-type/size/time limits | SSRF guard test + code review |
| Arbitrary file read/write/delete | `..`, absolute paths, symlink escape | Canonical resolve + `is_relative_to(videos_dir)`, preview filename whitelist, DB stores validated relative paths | Traversal guard test + endpoint tests |
| SQL injection | API params | Parameterised queries everywhere; allow-listed column sets | Code review |
| Spreadsheet formula injection | Titles/SEO copied into xlsx | Neutralising apostrophe prefix + control-char stripping before every cell write; reload check | Excel guard test |
| Secret leakage via API/logs | Debug payloads, verbose errors | No serializers emit secrets; `/api/me` & alerts expose booleans only; generic error mapping; tokens never embedded in error strings | Live secret tests |
| Cross-user data access | Guessing project ids | Every query scoped by authenticated `user_id`; 404 on foreign resources | Cross-user isolation test |
| Brute force / abuse | OAuth/Gemini/API hammering | Per-IP + bucket 429 responses with `Retry-After`; Gemini verification rate limited separately | Rate limiter test + middleware review |
| Network exposure | Binding 0.0.0.0 | Uvicorn scripts bind `127.0.0.1`; Origin allow-list restricted to app origin/loopback; README states not to expose | Start scripts, origin helper, docs |
| Backdoor / fake login / seeded data | Supply chain of repo itself | Zero demo routes, zero seeded rows, no conditional bypass code | Route scan + fresh DB test |
| Token exfiltration from frontend | Malicious script / localStorage | No tokens/keys in JS storage; session cookie HttpOnly; Gemini key never returns to browser | `/api/me`, secret tests, frontend review |

---

## 4. Secrets inventory and handling

| Secret | Where it lives | Protection | Browser exposure |
| --- | --- | --- | --- |
| Gemini API key | `secrets` kind `gemini` | AES-256-GCM; live-verified; `meta.verified_at` only | `configured` boolean only |
| Google OAuth client secret | `.env` (server env) | Git-ignored; never returned; only `/api/config/status` booleans | None |
| Meta app secret | `.env` | Same | None |
| YouTube refresh token | `connections.token_enc` (provider `youtube`) | AES-256-GCM | None |
| Meta Page & user tokens | `connections.token_enc` (provider `meta`) | AES-256-GCM; not stored for ineligible accounts | None |
| PKCE verifier | `oauth_states.code_verifier_enc` | AES-256-GCM; row deleted on first consume | None |
| Session cookie token | Browser cookie + `sessions.token_hash` | `secrets.token_urlsafe(32)`; DB stores SHA-256 only; HttpOnly + SameSite=Lax (+ Secure opt-in) | Cookie only (JS cannot read) |
| CSRF token | `sessions.csrf_token`, delivered by `/api/me` | Per-session random; required as header on mutations | Yes (by design, same-origin) |
| SMTP password | `secrets` kind `smtp` | AES-256-GCM; blank on re-save preserves existing | `has_password` only |
| Telegram bot token | `secrets` kind `telegram` | AES-256-GCM | `has_token` only |
| Master key | `data/.master.key` | 32 random bytes, mode 0600 on POSIX, hidden ACL attempt on Windows, git-ignored, no route, no logs | None |

---

## 5. Security architecture highlights

1. **Two-layer auth separation** — login (identity) and connections (publishing) use distinct
   OAuth flows, scopes, redirect URIs, and provider-bound states. A stolen login cookie still cannot
   mint new scopes silently; connecting requires an explicit consent redirect.
2. **Defence in depth on mutations** — session + Origin + `Sec-Fetch-Site` + CSRF token. Even a
   browser bug that attaches cookies cross-origin cannot satisfy the custom header + Origin pair.
3. **Server-side secrets only** — all Gemini calls, OAuth token refreshes, uploads, SMTP and
   Telegram sends execute in backend modules. The frontend only sends the Gemini key once to
   `/api/gemini/key` over localhost and receives `{configured:true}`.
4. **Least-privilege outputs** — `public_skill()` strips system prompts; connection list whitelists
   meta keys; alerts payload returns configuration metadata without secrets; API docs disabled.
5. **Fail-closed parsing** — `CryptoError` maps to a generic reconnect message; unreadable blobs
   never fall back to plaintext; malformed OAuth state raises; unknown routes 404.
6. **Strict CSP-compatible frontend** — no inline event handlers means injected markup cannot rely
   on inline script execution; all interactive behaviour is bound by delegated listeners in local JS.
7. **Isolated verification** — `verify_security.py` configures temp data/videos directories and
   disables the scheduler before importing server modules, proving checks are reproducible and
   non-destructive.

---

## 6. Findings fixed during implementation

| Area | Issue found while building | Resolution |
| --- | --- | --- |
| Excel export | Naive writes of storyboard-derived names/SEO text could start with formula triggers | Central `sanitize_excel_value()` applied to every row value; hostile-value round-trip test added |
| OAuth state | A naive state would be stored raw and replayable | Store SHA-256 only; delete row first (burn-on-read); provider binding + TTL + constant-time compare; test coverage for mismatched provider, replay, expiry, oversized input |
| Reference URL fetching | Auto-followed redirects or DNS checks only at start could be abused | Manual redirect loop re-validating each hop, IP classification including CGNAT/IPv4-mapped IPv6, content-type/size/time caps |
| Tracker / media paths | Concatenating DB paths could escape `videos/` | Canonical `safe_resolve_under()` everywhere incl. delete and upload |
| Frontend copy/size icons | Inline `style=` sizing would violate strict CSP | Replaced with local CSS classes (`ico ico-sm`); inline-code guard in verifier |
| Alerts markup | Raw text mixed with `<code>` inside flex `.alert` broke wrapping (usability issue, not security) | Wrapped text in `<span>` with `flex:1; min-width:0` and verified visually |

---

## 7. Residual risks and operator guidance

These items are accepted for a v1 local-first app and documented for operators:

1. **Local machine compromise** — anyone with OS-level access to the user's files can read
   `data/.master.key` and `data/replace.db`. Full-disk encryption, OS login security and locking
   the PC are the operator's responsibility. Windows `chmod` semantics differ; the key is placed
   in the user profile, marked hidden, and ACL-restricted on a best-effort basis.
2. **Backups** — copying `replace.db` without `.master.key` makes secrets unrecoverable (by design);
   copying both together gives full access. Store backups encrypted.
3. **In-memory rate limiter** — counters reset on process restart and are per-process; sufficient
   for a single local server, not an edge DDoS shield.
4. **Localhost only** — do not port-forward or bind to `0.0.0.0`. If ever placed behind HTTPS via a
   reverse proxy, set `APP_BASE_URL` to the HTTPS origin and `COOKIE_SECURE=1`, and update all
   OAuth redirect URIs.
5. **Public previews** — `/api/skill-previews/<id>.png` and `/api/config/status` are intentionally
   public for the landing page; they expose only bundled cover art and configuration booleans.
   Direct local file access to `/api/...` project media requires a session.
6. **Third-party platform policies** — YouTube API quota/audit rules, OAuth app verification, Meta
   app review and token expiry (Meta long-lived tokens about 55–60 days) are outside RePlace's
   control; the app surfaces reconnect guidance on auth failures.
7. **External dependencies** — `requirements.txt` pins minimum versions (not hashes). Operators who
   need reproducible builds should use a lock/hash-pinned mirror and run `pip-audit` in their
   environment; no dependency-vulnerability scan was executed as part of this audit.
8. **No independent penetration test** — this audit combines code review and automated white-box
   checks. A third-party review is recommended before any distribution beyond personal/local use.
9. **Prompt injection via reference pages** — fetched page text is delimited as source material and
   the system prompt fixes output schema/limits; it cannot execute code or change server behaviour,
   but a hostile page could bias storyboard content. Review drafts before publishing.
10. **No encryption key rotation UI** — ciphertext carries a `v1.` prefix to allow future migration;
    rotating the master key currently requires re-entering credentials in the UI.

---

## 8. Operator security checklist

- [ ] Keep `.env`, `data/`, and `videos/` out of any git repository (already in `.gitignore`).
- [ ] Use a strong Windows/macOS/Linux account password and disk encryption.
- [ ] Back up `data/.master.key` together with `data/replace.db` in an encrypted location, or
      accept re-entering credentials after restore.
- [ ] Do not change the uvicorn host from `127.0.0.1`.
- [ ] Use Gmail/Workspace **App Passwords** (not the main account password) for SMTP.
- [ ] Reconnect YouTube/Instagram if the app reports an authorization expiry.
- [ ] Create a fresh Gemini key at `https://aistudio.google.com/apikey` if a key is ever exposed,
      then replace it from the Gemini chip in the app.
- [ ] Re-run `python scripts/verify_security.py` after modifying backend, frontend, skills or
      scripts.
- [ ] If sharing the PC, sign out (logout) or delete `data/` afterwards; sessions expire after 72 h.

---

## 9. Audit conclusion

The 30 automated checks cover every mandatory security requirement in the product brief —
encryption at rest, PKCE S256 + hashed single-use state, HttpOnly SameSite=Lax sessions, CSRF +
Origin protection on mutations, security headers and strict CSP, SSRF, path traversal, Excel
formula injection, rate limiting, localhost binding, secret non-exposure, per-user isolation and
absence of demo/bypass routes — and all pass. Combined with the manual code review in this
document, RePlace is assessed as **suitable for local, single-operator use** with the operational
guidance in §7–§8 applied.
