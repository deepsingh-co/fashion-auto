"""App configuration - loads/saves config.json (local only, NEVER committed)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
STATE_PATH = ROOT / "state.json"
VIDEOS_DIR = ROOT / "videos"
ASSETS_DIR = ROOT / "assets"
LOGS_DIR = ROOT / "logs"

_VIDEOS_DIR_DEFAULT = VIDEOS_DIR


def load() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save(cfg: dict) -> None:
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def load_state() -> dict:
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"posted": [], "jobs": []}


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def log(msg: str) -> None:
    """Append to logs/dashboard.log (never raises)."""
    try:
        LOGS_DIR.mkdir(exist_ok=True)
        from datetime import datetime
        line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n"
        with open(LOGS_DIR / "dashboard.log", "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass
