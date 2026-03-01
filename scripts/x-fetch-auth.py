#!/usr/bin/env python3
"""
x-fetch-auth — Fetch authenticated X (Twitter) content via browser cookies.

Automatically extracts cookies from your local Chrome/Chromium install,
launches a headless browser session, and returns tweet text + image URLs.

Usage:
  python x-fetch-auth.py --url "https://x.com/user/status/xxx"
  python x-fetch-auth.py --url "..." --screenshot /tmp/out.png
  python x-fetch-auth.py --url "..." --json
  python x-fetch-auth.py --refresh-cookies [--profile "Profile 2"]

Requirements:
  pip install patchright yt-dlp
  patchright install chromium
"""

import sys
import json
import argparse
import subprocess
import tempfile
from pathlib import Path

# Cookie file lives in a temp-like location, refreshed on demand
DEFAULT_COOKIES_FILE = Path(tempfile.gettempdir()) / "x_auth_cookies.txt"


def find_chrome_profile(preferred: str = None) -> str:
    """Auto-detect the Chrome profile that has X logged in."""
    import sqlite3, shutil

    base = Path.home() / "Library/Application Support/Google/Chrome"
    if not base.exists():
        # Linux
        base = Path.home() / ".config/google-chrome"

    best = (preferred or "Default")

    if preferred:
        return preferred

    # Find profile with most X cookies
    best_count = 0
    for profile_dir in base.iterdir():
        cookies_db = profile_dir / "Cookies"
        if not cookies_db.exists():
            continue
        tmp = Path(tempfile.gettempdir()) / f"_probe_{profile_dir.name}.db"
        try:
            shutil.copy2(cookies_db, tmp)
            conn = sqlite3.connect(tmp)
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM cookies WHERE (host_key LIKE '%twitter.com%' OR host_key LIKE '%.x.com%') AND name='auth_token'"
            )
            count = cur.fetchone()[0]
            conn.close()
            tmp.unlink(missing_ok=True)
            if count > best_count:
                best_count = count
                best = profile_dir.name
        except Exception:
            pass

    return best


def refresh_cookies(cookies_file: Path, profile: str = None):
    """Extract cookies from Chrome using yt-dlp."""
    profile = profile or find_chrome_profile()
    print(f"Extracting cookies from Chrome profile: {profile}", file=sys.stderr)

    result = subprocess.run(
        [
            "yt-dlp",
            "--cookies-from-browser", f"chrome:{profile}",
            "--cookies", str(cookies_file),
            "--skip-download",
            "https://x.com",
        ],
        capture_output=True, text=True,
    )

    if not cookies_file.exists():
        print(f"Cookie extraction failed:\n{result.stderr[:400]}", file=sys.stderr)
        sys.exit(1)

    # Verify auth_token was captured
    with open(cookies_file) as f:
        content = f.read()
    if "auth_token" not in content:
        print("Warning: auth_token not found. You may not be logged in to X in that Chrome profile.", file=sys.stderr)
    else:
        print("✅ Cookies extracted successfully", file=sys.stderr)


def load_cookies(cookies_file: Path, profile: str = None) -> list:
    """Load cookies as Playwright-compatible dicts."""
    if not cookies_file.exists():
        refresh_cookies(cookies_file, profile)

    cookies = {}
    with open(cookies_file) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.strip().split("\t")
            if len(parts) < 7:
                continue
            domain, _, _, _, _, name, value = parts[:7]
            if "x.com" in domain or "twitter.com" in domain:
                cookies[name] = (domain, value)

    return [
        {
            "name": name,
            "value": value,
            "domain": domain if domain.startswith(".") else "." + domain,
            "path": "/",
            "secure": True,
        }
        for name, (domain, value) in cookies.items()
    ]


def fetch_page(url: str, screenshot_path: str = None, cookies_file: Path = None, profile: str = None) -> dict:
    """Fetch an X page with authenticated cookies, return structured data."""
    try:
        from patchright.sync_api import sync_playwright
    except ImportError:
        print("patchright not installed. Run: pip install patchright && patchright install chromium", file=sys.stderr)
        sys.exit(1)

    cookies_file = cookies_file or DEFAULT_COOKIES_FILE
    pw_cookies = load_cookies(cookies_file, profile)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        ctx.add_cookies(pw_cookies)
        page = ctx.new_page()

        page.goto(url, timeout=30000, wait_until="load")

        try:
            page.wait_for_selector('[data-testid="tweetText"]', timeout=12000)
        except Exception:
            pass
        page.wait_for_timeout(3000)

        # Extract tweets
        tweets = []
        seen = set()
        for el in page.query_selector_all('[data-testid="tweetText"]'):
            author = page.evaluate(
                """el => {
                    let a = el.closest('article');
                    if (!a) return '';
                    let u = a.querySelector('[data-testid="User-Name"]');
                    return u ? u.innerText.split('\\n')[0] : '';
                }""",
                el,
            )
            text = el.inner_text()
            key = text[:60]
            if key not in seen:
                seen.add(key)
                tweets.append({"author": author, "text": text})

        # Extract media image URLs
        images = page.evaluate(
            """() => Array.from(document.querySelectorAll('img'))
                .map(i => i.src)
                .filter(s => s.includes('pbs.twimg.com/media'))"""
        )

        if screenshot_path:
            page.screenshot(path=screenshot_path)

        title = page.title()
        final_url = page.url
        browser.close()

    return {
        "url": final_url,
        "title": title,
        "tweets": tweets,
        "images": list(dict.fromkeys(images)),  # dedupe
    }


def main():
    parser = argparse.ArgumentParser(
        description="Fetch authenticated X (Twitter) content via Chrome cookies"
    )
    parser.add_argument("--url", help="X page URL to fetch")
    parser.add_argument("--screenshot", help="Save screenshot to this path")
    parser.add_argument("--profile", help="Chrome profile name (e.g. 'Default', 'Profile 2')")
    parser.add_argument("--cookies-file", help="Path to cookies.txt file", default=str(DEFAULT_COOKIES_FILE))
    parser.add_argument("--refresh-cookies", action="store_true", help="Re-extract cookies from Chrome")
    parser.add_argument("--json", action="store_true", dest="json_out", help="Output as JSON")
    args = parser.parse_args()

    cookies_file = Path(args.cookies_file)

    if args.refresh_cookies:
        refresh_cookies(cookies_file, args.profile)
        return

    if not args.url:
        parser.print_help()
        sys.exit(1)

    result = fetch_page(args.url, args.screenshot, cookies_file, args.profile)

    if args.json_out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f"📌 {result['title']}\n")
    for i, t in enumerate(result["tweets"]):
        print(f"[{i+1}] {t['author']}")
        print(f"    {t['text'][:500]}\n")

    if result["images"]:
        print(f"🖼️  Images ({len(result['images'])}):")
        for img in result["images"]:
            print(f"   {img}")


if __name__ == "__main__":
    main()
