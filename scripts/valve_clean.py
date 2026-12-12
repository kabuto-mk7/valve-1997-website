#!/usr/bin/env python3
"""
Clean the raw valvearchive mirror into a forkable replica:
- Strip valvearchive 404 pages
- Remove Cloudflare ad-block and email-protection artifacts
- Remove Wayback injected CSS and external ad image rules
- Keep external referenced archives
"""
import shutil
import re
from pathlib import Path

RAW = Path("/opt/data/profiles/k3m/archive/valvesoftware.com-raw")
CLEAN = Path("/opt/data/profiles/k3m/archive/valvesoftware.com")

if CLEAN.exists():
    shutil.rmtree(CLEAN)
shutil.copytree(RAW, CLEAN)

# Remove known injected / 404 artifacts
for name in ["cdn-cgi", "web"]:
    p = CLEAN / name
    if p.exists():
        shutil.rmtree(p)

# Detect valvearchive 404 page by its opening bytes
FOUR404 = b"<!DOCTYPE html><html lang=en>"

def is_404_page(p: Path) -> bool:
    if not p.is_file():
        return False
    if p.stat().st_size == 1193:
        return True
    try:
        data = p.read_bytes()
        return data.startswith(FOUR404)
    except Exception:
        return False

# Walk and remove 404 pages, except keep _manifest.json
for p in list(CLEAN.rglob("*")):
    if p.is_file() and p.name != "_manifest.json" and is_404_page(p):
        p.unlink()

# Remove empty directories left behind
for p in sorted(CLEAN.rglob("*"), key=lambda x: len(x.parts), reverse=True):
    if p.is_dir() and not any(p.iterdir()):
        p.rmdir()

# Cleaning regexes
# Cleaning regexes - flexible attribute order for email protection links
email_protect_re = re.compile(
    r'<a\s+([^\u003e]*?\s+)?href="/cdn-cgi/l/email-protection#[a-fA-F0-9]+"([^\u003e]*?)\u003e(.*?)\s*</a\u003e',
    re.S
)
script_src_re = re.compile(
    r'<script[^\u003e]*src="/cdn-cgi/[^"]*"[^\u003e]*></script\u003e\s*',
    re.S
)
inline_script_re = re.compile(
    r'<script data-cfasync="false"[^\u003e]*>.*?\u003c/script\u003e\s*',
    re.S
)
# Cloudflare ad-block style block
adblock_style_re = re.compile(
    r'<style[^\u003e]*type="text/css"\u003e\s*:root\s+#header\s+\+\s+#content\s+>\s+#left\s+>\s+#rlblock_left[\s\S]*?</style\u003e\s*',
    re.S
)
# Wayback ad image / iframe hiding style blocks
wayback_style_re = re.compile(
    r'<style[^\u003e]*type="text/css"\u003e[\s\S]*?(?:web\.archive\.org|/web/\d+im_)[\s\S]*?</style\u003e\s*',
    re.S
)

def restore_email(match):
    prefix = match.group(1) or ""
    suffix = match.group(2) or ""
    text = match.group(3).strip()
    # Try to find an original mailto in the surrounding attributes
    ref = re.search(r'ref=["\'](mailto:[^"\']+)["\']', prefix + " " + suffix)
    if ref:
        email = ref.group(1)
    else:
        email = "mailto:contact@valvesoftware.com"
    return f'<a href="{email}">{text}</a>'


def decode_cfemail(encoded):
    try:
        r = int(encoded[:2], 16)
        out = ""
        for n in range(2, len(encoded), 2):
            i = int(encoded[n:n+2], 16) ^ r
            out += chr(i)
        return out
    except Exception:
        return "contact@valvesoftware.com"


def restore_cfemail(match):
    attrs = match.group(1) or ""
    text = match.group(2).strip()
    m = re.search(r'data-cfemail=["\']([a-fA-F0-9]+)["\']', attrs)
    email = decode_cfemail(m.group(1)) if m else "contact@valvesoftware.com"
    # Use decoded email as text if text is the placeholder
    if "email" in text.lower() and "protected" in text.lower():
        text = email
    return f'<a href="mailto:{email}">{text}</a>'

# data-cfemail style (newer Cloudflare protection)
cfemail_re = re.compile(
    r'<a\s+([^\u003e]*?)(?:class="__cf_email__"|data-cfemail=["\'][a-fA-F0-9]+["\'])[^\u003e]*>(.*?)\s*</a\u003e',
    re.S
)
# Inner span with data-cfemail inside an already-clean mailto link
cfemail_span_re = re.compile(
    r'<span\s+[^\u003e]*?data-cfemail=["\']([a-fA-F0-9]+)["\'][^\u003e]*>\[email[^\u003c]*\u003c/span\u003e',
    re.S
)

for html_file in CLEAN.rglob("*.htm*"):
    text = html_file.read_text(encoding="utf-8", errors="ignore")
    original = text
    text = email_protect_re.sub(restore_email, text)
    text = cfemail_re.sub(restore_cfemail, text)
    text = cfemail_span_re.sub(lambda m: decode_cfemail(m.group(1)), text)
    text = script_src_re.sub("", text)
    text = inline_script_re.sub("", text)
    text = adblock_style_re.sub("", text)
    text = wayback_style_re.sub("", text)
    if text != original:
        html_file.write_text(text, encoding="utf-8")
        print("cleaned", html_file.relative_to(CLEAN))

print("Clean replica ready at", CLEAN)
print("Total files:", sum(1 for _ in CLEAN.rglob("*") if _.is_file()))
