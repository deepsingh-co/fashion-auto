"""Verify the system-user token stored in config.json (safe: prints no token)."""
import datetime
import json
import urllib.parse
import urllib.request
from pathlib import Path

cfg = json.loads(Path(r"C:\fashion-auto\config.json").read_text(encoding="utf-8"))
tok = cfg["ig_access_token"]
APP_ID = "1656372015948192"
app_token = f"{APP_ID}|{cfg['app_secret']}"
G = "https://graph.facebook.com/v26.0"


def fetch(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


# 1) debug_token
url = f"{G}/debug_token?" + urllib.parse.urlencode({"input_token": tok, "access_token": app_token})
d = fetch(url)["data"]
exp = d.get("expires_at", 0)
exp_str = "NEVER" if exp == 0 else datetime.datetime.fromtimestamp(
    exp, datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M IST")
print(json.dumps({
    "is_valid": d.get("is_valid"),
    "type": d.get("type"),
    "user_id": d.get("user_id"),
    "expires": exp_str,
    "scopes": d.get("scopes"),
}, indent=2))

# 2) page access + IG link via this token
try:
    r = fetch(f"{G}/{cfg['fb_page_id']}?fields=name,access_token&access_token={tok}")
    print("page fetch:", json.dumps({k: (v[:6] + "..." if k == "access_token" else v) for k, v in r.items()}))
except Exception as e:
    print("page fetch ERR:", str(e)[:200])

try:
    r = fetch(f"{G}/{cfg['fb_page_id']}?fields=instagram_business_account{{id,username}}&access_token={tok}")
    print("ig link:", json.dumps(r))
except Exception as e:
    print("ig link ERR:", str(e)[:200])
