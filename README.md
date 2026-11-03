# Daily Fashion Reel Automation 👗🤖

Roz apni reseller shop ke kapdon ke AI model videos banao aur **YouTube Shorts + Instagram Reels** pe automatic post kar do. Ek baar setup, fir PC on rakhna bas. 🏃‍♂️💨

## Kaise kaam karta hai

```
Task Scheduler (daily 11AM + 7PM)
   └─> main.py
        ├─ boys/girls outfit catalog se pick karo
        ├─ Gemini Omni Flash se 9:16 video banao (audio ke saath!)
        ├─ (optional) 2 scenes stitch karke 15-30 sec banao
        ├─ YouTube Shorts upload (OAuth)
        └─ Instagram Reels upload (local file se direct!)
```

⚠️ **Note:** Google ne Veo models Gemini API se October 2026 tak shut down kar diye hain. Ab `gemini-omni-1.1-flash` use hota hai — same/API key + better quality (9:16 native + reference image support).

## Setup Steps

### 1) Python + deps
```bash
cd C:\fashion-auto
pip install -r requirements.txt
```
Python nahi hai to https://python.org se install karo (Add to PATH ✅). ffmpeg bhi install kar lo (clips stitch karne ke liye) — `winget install ffmpeg` ya https://ffmpeg.org

### 2) config.json bharna
- `gemini_api_key`: https://aistudio.google.com/apikey se (billing enabled hona chahiye)
- Rest neeche dekho 👇

### 3) YouTube One-time setup
1. https://console.cloud.google.com → project banao
2. APIs & Services → **YouTube Data API v3** enable karo
3. OAuth consent screen → External → apna Gmail test user me add karo
4. Credentials → OAuth Client ID → **Desktop App** → Client ID + Secret `config.json` me dalo
5. Terminal:
```bash
python youtube_setup.py
```
Browser login → code paste karo → `yt_refresh_token` automatically save ho jayega ✅

### 4) Instagram token
1. Folo: https://developers.facebook.com → app banao (Business type)
2. Permissions chahiye: `instagram_basic`, `instagram_content_publish`, `pages_show_list`
3. Graph API Explorer (https://developers.facebook.com/tools/explorer) se token generate karo
   - Page select karo jo Insta business account se linked hai
4. Long-lived token visit karo & use the Page access token (60 din expire hota hai - calendar me note rakho 📅)
5. `config.json` me `ig_user_id` (Insta professional ID) + `ig_access_token` (Page token) dalo

### 5) Testing (pehle draft me dekho!)
```bash
python main.py --draft   # sirf video banegi, post nahi hoga
python main.py --draft --image meri_kurti.jpg   # apne kapdon ki photo reference
```
`videos/` folder me clip dikhegi. Pasand aaye to:
```bash
python main.py   # asli posting shuru
```

### 6) Daily schedule (Windows Task Scheduler)
Admin PowerShell me:
```powershell
$act = New-ScheduledTaskAction -Execute "python.exe" -Argument "C:\fashion-auto\main.py"
$t1  = New-ScheduledTaskTrigger -Daily -At "11:00"
$t2  = New-ScheduledTaskTrigger -Daily -At "19:00"
Register-ScheduledTask -TaskName "FashionAutoreels" -Action $act -Trigger $t1,$t2
```
Main girls/boys alternate karta hai: subah girls, shaam boys (random outfits) 💃🕺

## Ideas / Extend
- `catalog.json` me apne actual kapde + textile details dalo
- `--image` flag se apne real product photos use karo (model usko pehenega!)
- `main.py` me HOOKS list edit karke apne hooks/CAPTIONS edit karo
- per-daan data: `posted.json`
- Errors: `logs/errors.log`

## Limits yaad rakho
- Instagram: 100 posts/24h (aap 2/day to easily handle 🥲)
- Token har 60 din me refresh karna IG pe
- Videos/dataset quota: Gemini API billing dekhte rahna
