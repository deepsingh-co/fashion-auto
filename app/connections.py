"""Connection status checks - IG token + YouTube OAuth state."""
import requests

from . import config as C


def check() -> dict:
    """Returns IG + YouTube connection status. Prints no token."""
    cfg = C.load()
    out = {"instagram": {"connected": False}, "youtube": {"connected": False}}

    # Instagram
    token = cfg.get("ig_access_token")
    api = cfg.get("ig_api_version", "v23.0")
    if token:
        try:
            r = requests.get(
                f"https://graph.facebook.com/{api}/debug_token",
                params={"input_token": token, "access_token": token},
                timeout=20,
            )
            d = r.json().get("data", {})
            out["instagram"] = {
                "connected": bool(d.get("is_valid")),
                "type": d.get("type"),
                "never_expiring": d.get("expires_at") in (None, 0),
                "scopes": d.get("scopes", []),
                "username": cfg.get("ig_username"),
            }
        except Exception as e:
            out["instagram"]["error"] = str(e)

    # YouTube
    state = C.load_state()
    yt = state.get("youtube", {})
    out["youtube"] = {
        "connected": bool(yt.get("access_token")),
        "has_client_id": bool(cfg.get("youtube_client_id")),
        "channel": yt.get("channel_title"),
    }

    return out
