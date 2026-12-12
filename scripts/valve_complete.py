#!/usr/bin/env python3
"""
Completion pass: scan the cleaned replica for missing local links and try
to fetch them from valvearchive.com. This catches pages/assets that exist
but were not discovered by the initial crawl.
"""
import re
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path("/opt/data/profiles/k3m/archive/valvesoftware.com")
BASE = "https://valvearchive.com/Websites/valvesoftware.com/"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()

def main():
    missing = set()
    for f in ROOT.rglob("*.htm*"):
        html = f.read_text(errors="ignore")
        for m in re.finditer(r'(?:href|src|background)="([^"]+)"', html):
            link = m.group(1)
            if link.startswith(("http://", "https://", "mailto:", "javascript:", "#")):
                continue
            if link.startswith("/"):
                link = link[1:]
            target = (f.parent / link).resolve()
            try:
                target.relative_to(ROOT.resolve())
            except ValueError:
                continue
            if not target.exists():
                missing.add(link.lstrip("/"))

    print(f"Trying to fetch {len(missing)} missing local targets...")
    fetched = 0
    failed = []
    for rel in sorted(missing):
        local = ROOT / rel
        url = BASE + rel
        try:
            data = fetch(url)
            local.parent.mkdir(parents=True, exist_ok=True)
            local.write_bytes(data)
            print(f"  + {rel}: {len(data)}")
            fetched += 1
        except urllib.error.HTTPError as e:
            if e.code == 404:
                failed.append((rel, "404"))
            else:
                failed.append((rel, f"HTTP {e.code}"))
        except Exception as e:
            failed.append((rel, str(e)))
    print(f"Fetched {fetched}, failed {len(failed)}")
    if failed:
        print("Failed (genuinely absent from valvearchive):")
        for rel, err in failed:
            print(f"  {rel}: {err}")

if __name__ == "__main__":
    main()
