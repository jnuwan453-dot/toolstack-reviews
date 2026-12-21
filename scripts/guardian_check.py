#!/usr/bin/env python3
"""Guardian check: reads the live sitemap.xml, verifies every URL
returns HTTP 200, each page's og:image / first images load, and no
live page links a guides//comparisons/ article that is not in the
sitemap (a future article — the link would 404; Batch B, 2026-12-21).
Prints a Markdown report of failures; exits 1 when problems found.
Set SITE to the site origin."""
import os, posixpath, re, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
SITE = os.environ.get("SITE", "").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (GuardianCheck)"}
def fetch(url, method="GET", limit=None):
    # Retry transient server/network errors (e.g. a one-off 503 from
    # GitHub Pages) so a momentary blip does not fail the whole check
    # and raise a false alarm. Real failures (404 etc.) return at once,
    # and a page that stays down still fails after the retries.
    status, body = None, b""
    for attempt, delay in enumerate((0, 3, 8)):
        if delay:
            time.sleep(delay)
        req = urllib.request.Request(url, headers=UA, method=method)
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read(limit) if limit else r.read()
                return r.status, body
        except urllib.error.HTTPError as e:
            status, body = e.code, b""
            if not (500 <= e.code < 600):
                return status, body
        except Exception as e:
            status, body = f"ERROR: {e}", b""
    return status, body
SITEMAP_PAGES = set()
def future_link_problems(url, html):
    source = url.replace(SITE + "/", "") or "index.html"
    problems = []
    for href in re.findall(r'<a\b[^>]*href="([^"]+)"', html, re.I):
        if href.startswith(SITE + "/"):
            target = href.replace(SITE + "/", "").split("#")[0].split("?")[0]
        elif href.startswith(("http://", "https://", "#", "mailto:", "tel:", "javascript:")):
            continue
        else:
            target = posixpath.normpath(posixpath.join(
                posixpath.dirname(source), href.split("#")[0].split("?")[0]))
        if (target.startswith("guides/") or target.startswith("comparisons/")) \
                and target not in SITEMAP_PAGES:
            problems.append(f"links unpublished article {target} (future 404)")
    return problems
def check_page(url):
    problems = []
    status, body = fetch(url, limit=400000)
    if status != 200:
        problems.append(f"page returns {status}")
        return problems
    html = body.decode("utf-8", "ignore")
    problems.extend(future_link_problems(url, html))
    imgs = set()
    m = re.search(r'og:image"\s+content="([^"]+)"', html)
    if m:
        imgs.add(m.group(1))
    for src in re.findall(r'<img[^>]+src="([^"]+)"', html)[:3]:
        if src.startswith("http"):
            imgs.add(src)
        elif src.startswith("/"):
            imgs.add(SITE + src)
    for img in imgs:
        s, _ = fetch(img, method="HEAD")
        if s != 200:
            s2, _ = fetch(img, method="GET", limit=1000)
            if s2 != 200:
                problems.append(f"image {img} returns {s2}")
    return problems
def main():
    if not SITE:
        print("SITE env var not set")
        return 2
    status, body = fetch(f"{SITE}/sitemap.xml")
    if status != 200:
        print(f"## Guardian check FAILED for {SITE}\n\n- sitemap.xml returns {status}")
        return 1
    urls = re.findall(r"<loc>([^<]+)</loc>", body.decode("utf-8", "ignore"))
    SITEMAP_PAGES.update((u.replace(SITE + "/", "") or "index.html") for u in urls)
    print(f"Checking {len(urls)} sitemap URLs on {SITE} ...")
    failures = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for url, problems in zip(urls, ex.map(check_page, urls)):
            if problems:
                failures[url] = problems
    s, _ = fetch(SITE + "/")
    if s != 200:
        failures[SITE + "/"] = [f"homepage returns {s}"]
    if failures:
        print(f"\n## Guardian check FAILED for {SITE}\n")
        for url, problems in failures.items():
            for p in problems:
                print(f"- {url} — {p}")
        return 1
    print(f"All {len(urls)} pages and their images are healthy.")
    return 0
if __name__ == "__main__":
    sys.exit(main())
