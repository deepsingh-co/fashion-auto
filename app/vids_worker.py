"""Google Vids AI-clip generator - Playwright automation (browser automation engine).

Flow (learned end-to-end in Vids UI):
  1. Open vids.google.com, click "Blank video" tile          -> editor
  2. Click aria-label "Generate an AI video clip"            -> side panel
  3. Click prompt textbox, insert prompt text
  4. Click aria-label "Generate"                              -> progress %
  5. Wait until %%100 + "Insert" button                        -> click Insert
  6. Reload, read <video> currentSrc, download bytes via
     context.request (carries cookies, bypasses CORS)          -> save mp4

Requires ONE manual Google login in the persistent browser profile
(first run). Session then persists across runs.
"""
import asyncio
import time
from pathlib import Path
from urllib.parse import urlparse

from . import config as C

PROFILE_DIR = str(C.ROOT / ".browser_profile")
VIDS_URL = "https://vids.google.com/"


async def generate_clip(prompt: str, out_path: Path, headless: bool = False,
                        timeout_min: int = 35) -> dict:
    from playwright.async_api import async_playwright

    out_path = Path(out_path)
    out_path.parent.mkdir(exist_ok=True)

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE_DIR,
            headless=headless,
            viewport={"width": 1440, "height": 920},
            args=["--auth-server-allowlist="],  # smooth downloads
        )
        try:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            C.log("[vids] opening vidhome...")
            await page.goto(VIDS_URL, wait_until="domcontentloaded")

            if "accounts.google.com" in page.url:
                if headless:
                    raise RuntimeError("GOOGLE_LOGIN_REQUIRED")
                C.log("[vids] Google login page dikhi - browser window me LOGIN karo...")
                # Stay on page; user logs in manually in the visible window
                for _ in range(300):
                    await asyncio.sleep(2)
                    if "accounts.google.com" not in page.url:
                        break
                else:
                    raise RuntimeError("GOOGLE_LOGIN_TIMEOUT")
                await page.goto(VIDS_URL, wait_until="domcontentloaded")

            # --- Step 1: new blank doc ---
            C.log("[vids] naya Blank video khola ja raha...")
            await page.goto("https://docs.google.com/videos/?usp=vids_alc", wait_until="domcontentloaded")
            await page.wait_for_timeout(2500)
            blank = page.get_by_text("Blank video", exact=True).first
            try:
                await blank.click(timeout=15000)
            except Exception:
                raise RuntimeError("BLANK_TILE_NOT_FOUND")
            await page.wait_for_url("**/videos/d/**/edit**", timeout=45000)
            doc_url = page.url.split("?")[0]
            C.log(f"[vids] doc open: {doc_url}")

            # --- Step 2: AI video clip panel ---
            await page.get_by_role("button", name="Generate an AI video clip").click(timeout=30000)
            await page.wait_for_timeout(2000)
            C.log("[vids] AI video clip panel open")

            # --- Step 3: prompt typing ---
            prompt_box = page.locator(
                'div[contenteditable="true"][role="textbox"][aria-label^="Describe your video"]'
            )
            await prompt_box.click(timeout=30000)
            await page.keyboard.insert_text(prompt)
            C.log(f"[vids] prompt typed: {len(prompt)} chars")
            await page.wait_for_timeout(1200)

            # --- Step 4: Generate ---
            await page.locator('button[aria-label="Generate"]').click(timeout=15000)
            C.log("[vids] GENERATE clicked, progress wait shuru...")
            await page.wait_for_timeout(4000)

            # --- Step 5: progress poll till 100% + Insert ---
            deadline = time.time() + timeout_min * 60
            while time.time() < deadline:
                if await page.locator('button:has-text("Insert")').count() > 0:
                    C.log("[vids] 100% - Insert button ready")
                    break
                try:
                    pct_el = page.locator("span,a,div").filter(has_text="%%").all()
                except Exception:
                    pct_el = []
                await asyncio.sleep(20)
            else:
                raise RuntimeError("GENERATION_TIMEOUT")

            await page.locator('button:has-text("Insert")').first.click(timeout=20000)
            C.log("[vids] Insert clicked - clip scene me add ho gaya")
            await page.wait_for_timeout(4000)

            # --- Step 6: video src + download ---
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_timeout(6000)
            video = page.locator("video[videoWidth]").first
            for attempt in range(20):
                if await video.count() > 0:
                    src = await video.get_attribute("src") or await video.evaluate("v => v.currentSrc")
                    if src and src.startswith("http"):
                        break
                await asyncio.sleep(2)
            else:
                raise RuntimeError("VIDEO_SRC_NOT_FOUND")

            C.log(f"[vids] video src mile ({urlparse(src).netloc}) - download (cookies ke saath)...")
            resp = await ctx.request.get(src, headers={"Referer": "https://docs.google.com/"})
            if not resp.ok:
                raise RuntimeError(f"VIDEO_DOWNLOAD_HTTP_{resp.status}")
            body = await resp.body()
            out_path.write_bytes(body)
            C.log(f"[vids] saved: {out_path} ({len(body)//1024} KB)")
            return {"status": "ok", "file": str(out_path), "doc_url": doc_url,
                    "bytes": len(body), "src": src}

        finally:
            await ctx.close()


def generate_blocking(prompt: str, out_path: Path, **kw) -> dict:
    """Sync wrapper for FastAPI thread-executor calls."""
    return asyncio.run(generate_clip(prompt, out_path, **kw))
