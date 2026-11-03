"""Instagram connection checks - verifies token never exposes it."""
import requests

from . import config as C


def check() -> dict:
    """Debug token + page + IG linkage + publish quota. Prints no token."""
    cfg = C.load()
    token = cfg["ig_access_token"]
    api = cfg.get("ig_api_version", "v23.0")
    app_id = cfg.get("app_id") or ""
    out = {}

    params = {"input_token": token, "access_token": token}
    if app_id:
        params["appsecret_proof"] = ""
    r = requests.get(
        f"https://graph.facebook.com/{api}/debug_token",
        params={"input_token": token, "access_token": token},
        timeout=30,
    )
    d = r.json().get("data", {})
    out["token_type"] = d.get("type")
    out["expires"] = d.get("expires_at")  # 0 or None = never
    out["never_expiring"] = d.get("expires_at") in (None, 0)
    out["scopes"] = d.get("scopes", [])
    out["valid"] = bool(d.get("is_valid"))

    # Page linkage
    r = requests.get(
        f"https://graph.facebook.com/{api}/me/accounts",
        params={"access_token": token, "fields": "name,id,instagram_business_account"},
        timeout=30,
    )
    pages = r.json().get("data", [])
    out["pages"] = [
        {"id": p.get("id"), "name": p.get("name"),
         "ig_linked": bool((p.get("instagram_business_account") or {}).get("id"))}
        for p in pages
    ]

    # Publish quota
    r = requests.get(
        f"https://graph.facebook.com/{api}/{cfg['ig_user_id']}/content_publishing_limit",
        params={"access_token": token, "fields": "quota_total,quota_usage"},
        timeout=30,
    )
    q = (r.json().get("data") or [{}])[0] if isinstance(r.json().get("data"), list) else (r.json().get("data") or {})
    out["posts_today"] = q.get("quota_usage")
    out["posts_limit"] = q.get("quota_total")

    return out
