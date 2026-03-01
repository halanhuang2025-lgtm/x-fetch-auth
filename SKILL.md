---
name: x-fetch-auth
description: Fetch authenticated X (Twitter) content using Chrome browser cookies — including threads, replies, image-only tweets, and login-gated posts. Use when x-tweet-fetcher fails or returns incomplete content, or when reply/thread content is needed. Auto-detects Chrome profile with X logged in; no manual steps required.
---

# x-fetch-auth

Fetch X (Twitter) pages using your existing Chrome login session.  
Handles threads, image posts, and any content that requires authentication.

## Requirements

```bash
pip install patchright yt-dlp
patchright install chromium
```

## Usage

```bash
# Basic fetch
python x-fetch-auth.py --url "https://x.com/user/status/xxx"

# With screenshot
python x-fetch-auth.py --url "..." --screenshot /tmp/out.png

# JSON output
python x-fetch-auth.py --url "..." --json

# Specify Chrome profile manually
python x-fetch-auth.py --url "..." --profile "Profile 2"

# Refresh cookies (when session expires)
python x-fetch-auth.py --refresh-cookies
```

## How It Works

1. Extracts cookies from your local Chrome install via `yt-dlp`
2. Auto-detects which Chrome profile has X logged in
3. Launches headless Chromium with cookies injected
4. Extracts tweet text, authors, and media image URLs
5. Returns structured output (or JSON with `--json`)

Cookie file is cached at `/tmp/x_auth_cookies.txt` and reused across calls.

## Image Content

When a tweet contains images with text (e.g. carousels, infographics):

```bash
python x-fetch-auth.py --url "..." --json | python -c "
import json,sys
d=json.load(sys.stdin)
for img in d['images']: print(img)
"
```

Then pass the image URL to your OCR/vision tool to extract the text.

## Priority

Use **x-tweet-fetcher** first for single tweets (no browser, faster).  
Switch to **x-fetch-auth** when:
- Content requires login (threads, replies, restricted posts)
- Tweet contains images with text content
- x-tweet-fetcher returns an error or empty result
