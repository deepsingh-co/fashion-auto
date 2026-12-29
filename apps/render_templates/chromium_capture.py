"""Frame-accurate Headless Chromium -> FFmpeg pipe capture helper.

Invoked in-process when `playwright` is installed in the active Python environment,
or as a subprocess using system Python (e.g., C:\\Python313\\python.exe) where
Playwright + Chromium are installed.
"""

from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def _start_static_server(root_dir: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(root_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def capture_to_mp4(
    template_name: str,
    scene_json_path: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int = 30,
    ffmpeg_bin: str = "ffmpeg",
    crf: int = 18,
    preset: str = "medium",
) -> dict:
    from playwright.sync_api import sync_playwright

    templates_dir = Path(__file__).resolve().parent
    data = json.loads(scene_json_path.read_text(encoding="utf-8"))
    duration = float(data.get("total_duration") or 10.0)
    total_frames = max(1, int(round(duration * fps)))

    # Keep layout identical between 1080p full and 720p draft by capturing at logical render size
    # and scaling smoothly in FFmpeg when output size differs.
    if width < height:
        cap_w, cap_h = (1080, 1920)
    elif width > height:
        cap_w, cap_h = (1920, 1080)
    else:
        cap_w, cap_h = (1080, 1080)

    # Serve templates_dir locally over 127.0.0.1 so ES modules (Three.js), fonts, and prop images load cleanly
    httpd, port = _start_static_server(templates_dir)
    url = f"http://127.0.0.1:{port}/{template_name}"

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "pipe:0",
    ]
    vf_parts = []
    if (cap_w, cap_h) != (width, height):
        vf_parts.append(f"scale={width}:{height}:flags=lanczos")
    vf_parts.append("scale=in_range=full:out_range=tv,format=yuv420p")
    ffmpeg_cmd += [
        "-vf", ",".join(vf_parts),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", str(crf),
        "-preset", preset,
        "-movflags", "+faststart",
        "-an",
        str(out_mp4),
    ]

    ff_proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    t0 = time.monotonic()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader-webgl",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                ],
            )
            page = browser.new_page(viewport={"width": cap_w, "height": cap_h}, device_scale_factor=1)
            page.goto(url, wait_until="load", timeout=30000)
            # Ensure data payload reflects the logical capture canvas dimensions
            payload = dict(data)
            payload["width"] = cap_w
            payload["height"] = cap_h
            # Wait for local fonts & optional async WebGL module init
            page.evaluate(
                """async (payload) => {
                    await document.fonts.ready;
                    if (window.__loadSceneData) {
                        await window.__loadSceneData(payload);
                    }
                    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                }""",
                payload,
            )

            cdp = page.context.new_cdp_session(page)
            assert ff_proc.stdin is not None
            for fi in range(total_frames):
                cur_t = fi / fps
                page.evaluate("(t) => window.__seekTo(t)", cur_t)
                shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90, "fromSurface": True})
                ff_proc.stdin.write(base64.b64decode(shot["data"]))
                if fi % 60 == 0 or fi == total_frames - 1:
                    print(f"[PROGRESS] {fi + 1}/{total_frames}", flush=True)

            browser.close()
        ff_proc.stdin.close()
        stderr = ff_proc.stderr.read().decode("utf-8", errors="replace") if ff_proc.stderr else ""
        ret = ff_proc.wait(timeout=120)
        if ret != 0 or not out_mp4.is_file():
            raise RuntimeError(f"FFmpeg pipe encode failed (code {ret}): {stderr[-400:]}")
    finally:
        httpd.shutdown()
        httpd.server_close()
        if ff_proc.poll() is None:
            ff_proc.kill()

    elapsed = round(time.monotonic() - t0, 2)
    return {
        "ok": True,
        "frames": total_frames,
        "duration": round(duration, 2),
        "elapsed_sec": elapsed,
        "size_bytes": out_mp4.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", required=True)
    parser.add_argument("--scene-json", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument("--preset", default="medium")
    args = parser.parse_args()

    res = capture_to_mp4(
        template_name=args.template,
        scene_json_path=Path(args.scene_json),
        out_mp4=Path(args.out),
        width=args.width,
        height=args.height,
        fps=args.fps,
        ffmpeg_bin=args.ffmpeg,
        crf=args.crf,
        preset=args.preset,
    )
    print(f"[RESULT] {json.dumps(res)}", flush=True)


if __name__ == "__main__":
    main()
