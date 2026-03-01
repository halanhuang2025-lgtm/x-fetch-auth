# x-fetch-auth

An [OpenClaw](https://openclaw.ai) skill for fetching authenticated X (Twitter) content using your local Chrome browser cookies.

## What it does

- Fetches threads, replies, and login-gated X posts
- Extracts tweet text, authors, and image URLs
- Auto-detects which Chrome profile has X logged in
- No API keys required — uses your existing browser session

## Requirements

```bash
pip install patchright yt-dlp
patchright install chromium
```

## Usage

```bash
# Fetch a thread or tweet
python scripts/x-fetch-auth.py --url "https://x.com/user/status/xxx"

# JSON output
python scripts/x-fetch-auth.py --url "..." --json

# Screenshot
python scripts/x-fetch-auth.py --url "..." --screenshot /tmp/out.png

# Refresh cookies (when session expires)
python scripts/x-fetch-auth.py --refresh-cookies
```

## Install as OpenClaw Skill

```bash
clawhub install x-fetch-auth
```

Or copy `x-fetch-auth.skill` into your workspace's `skills/` directory.

## How It Works

1. Extracts cookies from Chrome via `yt-dlp --cookies-from-browser`
2. Auto-detects the Chrome profile with an active X session
3. Launches headless Chromium (via `patchright`) with cookies injected
4. Parses tweet text, authors, and media image URLs from the page DOM

## Priority

Use `x-tweet-fetcher` first for single public tweets (faster, no browser needed).  
Use `x-fetch-auth` when threads/replies/images or login-gated content is required.

## License

MIT
