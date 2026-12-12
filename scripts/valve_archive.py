#!/usr/bin/env python3
"""
Mirror the 1997-era valvesoftware.com archive from valvearchive.com,
using only stdlib (urllib). Includes recursive crawl and referenced external archives.
"""
import os
import re
import json
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter

BASE_URL = "https://valvearchive.com/Websites/valvesoftware.com/"
OUT_DIR = Path("/opt/data/profiles/k3m/archive/valvesoftware.com")
OUT_DIR.mkdir(parents=True, exist_ok=True)

CDX_URL = "http://web.archive.org/cdx/search/cdx"
LINK_RE = re.compile(r'(?:href|src|background)\s*=\s*["\']([^"\']+)["\']', re.I)
URL_RE = re.compile(r'url\(["\']?([^"\')]+)["\']?\)', re.I)
VALID_PATH_RE = re.compile(r'^[A-Za-z0-9_./\-~+%]+$')

DONE = set()
FAILED = {}


def fetch_url(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_cdx():
    params = {
        "url": "http://valvesoftware.com/*",
        "output": "json",
        "from": "1996",
        "to": "2001",
        "collapse": "urlkey",
        "limit": "10000",
    }
    qs = urllib.parse.urlencode(params)
    url = f"{CDX_URL}?{qs}"
    data = fetch_url(url, timeout=60)
    rows = json.loads(data.decode("utf-8", errors="ignore"))
    urls = [row[2] for row in rows[1:] if len(row) > 2]
    valid_paths = []
    invalid = []
    for u in urls:
        parsed = urllib.parse.urlparse(u)
        path = urllib.parse.unquote(parsed.path)
        if path.startswith("/") and VALID_PATH_RE.match(path):
            valid_paths.append(path)
        else:
            invalid.append(u)
    print(f"CDX: {len(urls)} raw, {len(valid_paths)} valid, {len(invalid)} invalid")
    if invalid:
        print("  invalid samples:", invalid[:10])
    return sorted(set(valid_paths))


def va_url_from_path(path):
    return f"https://valvearchive.com/Websites/valvesoftware.com{path}"


def rel_from_va(va_url):
    parsed = urllib.parse.urlparse(va_url)
    rel = urllib.parse.unquote(parsed.path)
    prefix = "/Websites/valvesoftware.com/"
    if rel.startswith(prefix):
        rel = rel[len(prefix):]
    if not rel:
        rel = "index.htm"
    # Directory indexes become index.htm inside the directory
    if rel.endswith("/"):
        rel = rel + "index.htm"
    return rel


def safe_path(rel):
    """Skip absolute Unix paths and anything that would write outside OUT_DIR."""
    rel = rel.lstrip("/")
    # Reject parent traversal and absolute-looking paths
    if ".." in rel.split("/") or rel.startswith("/"):
        return None
    return rel


def download(rel, va_url=None, skip_existing=True):
    rel = safe_path(rel)
    if rel is None:
        return rel, "SKIP_BAD_PATH"
    if skip_existing and rel in DONE:
        return rel, "exists"
    if va_url is None:
        va_url = va_url_from_path("/" + rel)
    local = OUT_DIR / rel
    # If a directory with the same name exists and we want to write a file,
    # skip (likely a directory index).
    if local.exists() and local.is_dir():
        # If the requested rel looks like a file under that dir, it was probably
        # supposed to be inside the dir; adjust if rel has no extension conflicts.
        return rel, "SKIP_DIR_COLLISION"
    # If a file exists at a path that should be a directory for this rel,
    # promote the file to <name>/index.htm
    rel_parts = rel.split("/")
    for i in range(1, len(rel_parts)):
        parent_rel = "/".join(rel_parts[:i])
        parent = OUT_DIR / parent_rel
        if parent.exists() and parent.is_file():
            # Promote to directory + index.htm
            data = parent.read_bytes()
            parent.unlink()
            (parent / "index.htm").parent.mkdir(parents=True, exist_ok=True)
            (parent / "index.htm").write_bytes(data)
    try:
        data = fetch_url(va_url)
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
        DONE.add(rel)
        return rel, len(data)
    except urllib.error.HTTPError as e:
        FAILED[va_url] = f"HTTP {e.code}"
        return rel, f"HTTP {e.code}"
    except Exception as e:
        FAILED[va_url] = str(e)
        return rel, f"ERR:{e}"


def download_all(paths, max_workers=1):
    # Sequential to avoid directory/file race conditions on Linux
    sorted_paths = sorted(paths, key=lambda p: (p.count("/"), p))
    for i, path in enumerate(sorted_paths, 1):
        if path == "/":
            rel, status = download("index.htm", va_url=BASE_URL)
        else:
            rel = path.lstrip("/")
            rel, status = download(rel)
        if i % 10 == 0 or i == len(sorted_paths):
            print(f"  {i}/{len(sorted_paths)} {rel}: {status}")


def extract_links(html):
    links = set()
    for m in LINK_RE.finditer(html):
        links.add(m.group(1))
    for m in URL_RE.finditer(html):
        links.add(m.group(1))
    return links


def resolve_link(link, base_rel):
    base_for_link = urllib.parse.urljoin(BASE_URL + base_rel, ".")
    full = urllib.parse.urljoin(base_for_link, link)
    parsed = urllib.parse.urlparse(full)
    if parsed.scheme not in ("http", "https"):
        return None, None
    full = full.split("#")[0]
    parsed = urllib.parse.urlparse(full)
    return parsed, full


def crawl():
    # Seed from all HTML files already downloaded, plus the core 1997 pages
    queue = sorted({
        p.relative_to(OUT_DIR).as_posix()
        for p in OUT_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in (".htm", ".html")
    } | {"square.htm", "about_valve.htm", "index.htm"})
    queue = [q for q in queue if (OUT_DIR / q).exists()]
    external = set()
    visited = set(queue)

    while queue:
        rel = queue.pop(0)
        local = OUT_DIR / rel
        if not local.exists():
            continue
        try:
            html = local.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for link in extract_links(html):
            parsed, full = resolve_link(link, rel)
            if parsed is None:
                continue
            if parsed.netloc in ("valvearchive.com", "www.valvearchive.com"):
                new_rel = rel_from_va(full)
                if not new_rel:
                    new_rel = "index.htm"
                if new_rel.lower().endswith((".htm", ".html")):
                    if new_rel not in visited:
                        visited.add(new_rel)
                        queue.append(new_rel)
                else:
                    download(new_rel)
            elif any(d in parsed.netloc for d in ("sierra.com", "sierrastudios.com", "half-life2.com")):
                external.add(full)
    return external


def mirror_externals(externals):
    print(f"Mirroring {len(externals)} external referenced pages...")
    for full in sorted(externals):
        parsed = urllib.parse.urlparse(full)
        va_url = f"https://valvearchive.com/Websites/{parsed.netloc}{parsed.path}"
        rel = f"_external/{parsed.netloc}{parsed.path}"
        download(rel, va_url=va_url)


def main():
    print("Fetching Wayback CDX list...")
    cdx_paths = fetch_cdx()

    print("Downloading CDX-known files from valvearchive...")
    download_all(cdx_paths)

    print("Recursively crawling HTML...")
    externals = crawl()

    if externals:
        mirror_externals(externals)

    all_files = [p.relative_to(OUT_DIR).as_posix() for p in OUT_DIR.rglob("*") if p.is_file()]
    manifest = {
        "source": BASE_URL,
        "cdx_count": len(cdx_paths),
        "downloaded": sorted(all_files),
        "failed": FAILED,
        "external_referenced": sorted(externals),
    }
    (OUT_DIR / "_manifest.json").write_text(json.dumps(manifest, indent=2))
    print("\n=== SUMMARY ===")
    print(f"Total files in mirror: {len(all_files)}")
    print(f"Failed downloads: {len(FAILED)}")
    if FAILED:
        print("Failures:")
        for url, err in list(FAILED.items())[:20]:
            print(f"  {url}: {err}")


if __name__ == "__main__":
    main()
