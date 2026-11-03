"""One-time YouTube OAuth setup - refresh token nikalne ke liye.

Step 1: Google Cloud Console (console.cloud.google.com)
  - Project banao -> APIs & Services -> Enable "YouTube Data API v3"
  - OAuth consent screen: External, users me apna Gmail add karo (test mode chalega)
  - Credentials -> Create OAuth client ID -> Desktop App
  - Client ID + Secret config.json me dalo
Step 2: python youtube_setup.py
Step 3: Browser me login karo, code copy karke paste karo.
Step 4: config.json me yt_refresh_token auto save ho jayega.
"""
import json
import urllib.parse

import requests
from pathlib import Path

BASE = Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"

client_id = CFG["youtube_client_id"]
client_secret = CFG["youtube_client_secret"]
assert "YAHAN" not in client_id, "Pehle config.json me youtube_client_id/secret dalo!"

params = {
    "client_id": client_id,
    "redirect_uri": REDIRECT,
    "response_type": "code",
    "scope": SCOPE,
    "access_type": "offline",
    "prompt": "consent",
}
print("1) Ye URL browser me kholo:\n\n" + AUTH_URL + "?" + urllib.parse.urlencode(params))
code = input("\n2) Login karke jo code mila wo yahan paste karo: ").strip()

r = requests.post(TOKEN_URL, data={
    "code": code,
    "client_id": client_id,
    "client_secret": client_secret,
    "redirect_uri": REDIRECT,
    "grant_type": "authorization_code",
})
j = r.json()
if "refresh_token" not in j:
    print("ERROR:", j)
    raise SystemExit(1)

CFG["yt_refresh_token"] = j["refresh_token"]
(BASE / "config.json").write_text(json.dumps(CFG, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nDONE! refresh token config.json me save ho gaya. Ab main.py chala sakte ho.")
