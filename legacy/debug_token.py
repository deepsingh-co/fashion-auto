"""Debug v4: exact expiry date + page token validity + accounts via page token."""
import datetime
import json
import urllib.parse
import urllib.request
from pathlib import Path

cfg = json.loads(Path(r"C:\fashion-auto\config.json").read_text(encoding="utf-8"))
tok = cfg["fb_user_token"]
APP_ID = "1656372015948192"
APP_SECRET = cfg["app_secret"]
app_token = f"{APP_ID}|{APP_SECRET}"
G = "https://graph.facebook.com/v26.0"


def fetch(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


# 1) exact expiry
url = f"{G}/debug_token?" + urllib.parse.urlencode({"input_token": tok, "access_token": app_token})
d = json.loads(json.dumps(fetch(url)))["data"]
exp = d.get("expires_at", 0)
if exp:
    print("user token expires:", datetime.datetime.fromtimestamp(exp).isoformat(), "IST~",
          datetime.datetime.fromtimestamp(exp, datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M"))
else:
    print("user token expires: NEVER")

# 2) page token validity + IG link via page token directly
page_id = cfg["fb_page_id"]
ptok = cfg["ig_access_token"]
try:
    r = fetch(f"{G}/{page_id}?fields=name,instagram_business_account{{id,username}}&access_token={ptok}")
    print("page token check:", json.dumps({k: (v.get("username") if isinstance(v, dict) and k == "instagram_business_account" else v) for k, v in r.items()}))
except Exception as e:
    print("page token check ERR:", str(e)[:200])
