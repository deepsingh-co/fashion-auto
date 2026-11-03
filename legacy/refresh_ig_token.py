"""
Long-lived token exchange for the StyleShop IG/FB automation run.
- Refreshes the 60-day user token (needs short-lived user token in config)
- Then fetches a never-expiring Page access token from /me/accounts
- Updates config.json in place

Run:  python C:\fashion-auto\refresh_ig_token.py
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

CONFIG = Path(r"C:\fashion-auto\config.json")
APP_ID = "1656372015948192"
GRAPH = "https://graph.facebook.com/v26.0"


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> int:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    app_secret = cfg.get("app_secret", "")
    if not app_secret or app_secret.startswith("YAHAN"):
        print("config.json me 'app_secret' bharna zaroori hai:")
        print("  developers.facebook.com -> app 'Fashion Reels' -> Settings > Basic -> App Secret")
        print("  (token/secret chat me paste mat karo — sirf config.json me rakho)")
        return 1

    user_token = cfg.get("fb_user_token", "")
    if not user_token:
        print("config.json me 'fb_user_token' nahi hai — Graph API Explorer se naya token generate karo")
        return 1

    # 1) short-lived -> 60-day user token
    exchange = get(
        f"{GRAPH}/oauth/access_token?"
        + urllib.parse.urlencode(
            {
                "grant_type": "fb_exchange_token",
                "client_id": APP_ID,
                "client_secret": app_secret,
                "fb_exchange_token": user_token,
            }
        )
    )
    long_user_token = exchange.get("access_token", "")
    if not long_user_token:
        print("Exchange fail ho gaya, jald se jald record rakho:", exchange)
        return 1
    print(f"60-day user token mil gaya ({len(long_user_token)} chars)")
    cfg["fb_user_token"] = long_user_token

    # 2) /me/accounts -> page token (60-day user token se nikla page token expire nahi hota)
    pages = get(
        f"{GRAPH}/me/accounts?fields="
        + urllib.parse.quote("id,name,access_token,instagram_business_account{id,username}")
        + f"&access_token={long_user_token}"
    )
    data = pages.get("data", [])
    if not data:
        print("Koi Page nahi mila:", pages)
        return 1

    page = next((p for p in data if p.get("id") == cfg.get("fb_page_id")), data[0])
    cfg["fb_page_id"] = page["id"]
    cfg["fb_page_name"] = page.get("name", "")

    ig = page.get("instagram_business_account")
    if ig:
        cfg["ig_user_id"] = ig["id"]
        if ig.get("username"):
            cfg["ig_username"] = ig["username"]
        print(f"IG account LINKED: id={ig['id']} username=@{ig.get('username')}")
    else:
        print("Instagram abhi bhi linked NAHI — 'Connect a Facebook page' phir check karo")

    if page.get("access_token"):
        cfg["ig_access_token"] = page["access_token"]
        print(f"Page token saved ({len(page['access_token'])} chars)")

    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print("config.json updated — tokens chat me kahin console nahi hue")
    return 0


if __name__ == "__main__":
    sys.exit(main())
