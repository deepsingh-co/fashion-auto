"""Verify Page token + fetch IG business account id via Graph API. Tokens never printed."""
import json
import urllib.request
from pathlib import Path

CFG = Path(r"C:\fashion-auto\config.json")
cfg = json.loads(CFG.read_text(encoding="utf-8"))

page_id = cfg["fb_page_id"]
ptok = cfg["ig_access_token"]


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def summarize(r: dict) -> str:
    ig = r.get("instagram_business_account")
    out = {
        "page_name": r.get("name"),
        "page_token_valid": bool(r.get("access_token")),
        "ig_id": ig.get("id") if ig else None,
        "ig_username": ig.get("username") if ig else None,
    }
    if "error" in r:
        out["error"] = r["error"].get("message", "")[:120]
    return json.dumps(out)


try:
    r = get(f"https://graph.facebook.com/v26.0/{page_id}?fields=name,access_token,instagram_business_account{{id,username}}&access_token={ptok}")
    print(summarize(r))
    if r.get("access_token"):
        cfg["ig_access_token"] = r["access_token"]
    ig = r.get("instagram_business_account")
    if ig:
        cfg["ig_user_id"] = ig["id"]
        cfg["ig_username"] = ig.get("username")
        print("config updated: ig_user_id =", ig["id"], "| ig_username =", ig.get("username"))
    else:
        print("config: IG abhi linked nahi (ya propagation delay)")
    CFG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
except Exception as e:
    print("ERR:", e)
