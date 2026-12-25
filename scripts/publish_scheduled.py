#!/usr/bin/env python3
"""Publish scheduled articles for thetoolstackreviews.com — INSERT MODE.

Reads queue/queue.json. Payloads live in queue/toolstack-queue.zip:
each day folder holds the article file, card.html (the hub card) and
anchor.txt (the href of the hub card to insert after).

APPROVAL GATE (added 2026-12-04, permanent fix): an entry publishes
only when its "approved" field is exactly true — set only after Nuwan
has seen that article and OK'd it for scheduling. A missing, false or
any other value means NOT approved (fail-closed): the entry is logged
as "SKIPPED (not approved)" and left untouched. An article Nuwan has
OK'd for scheduling publishes automatically on its date
with no further asking. KILL SWITCH: if a file named HOLD exists in
queue/, nothing publishes at all and the run exits 0.

Per-article isolation (2026-12-25): one due article failing the
pre-publish guard (or any per-entry error) is HELD — left queued,
fully rolled back (article/images/sitemap/hub/category), reported —
and the day's other article still publishes. Exit 2 means "state
saved, but article(s) held" (workflow commits the good publish, then
fails the run so 04:35 verification sees it); exit 1 remains
catastrophic (nothing committed, next run retries).

For every approved entry whose date is today or earlier
(Asia/Colombo) and whose status is queued:
  - article copied to its guides/ or comparisons/ path
  - hero image copied to images/, with its -480w/-800w responsive
    variants (srcset, added 2026-12-19; see scripts/srcset_variants.py)
  - article URL appended to the CURRENT sitemap.xml (never replaced,
    so tools/pages added later are never dropped)
  - card inserted into the CURRENT hub page after the anchor card
  - optional edits.json find/replace pairs applied to the hub
  - CATEGORY CARD (added 2026-12-06, Nuwan's category rule): if the
    entry also has a "category_hub" (a categories/*.html page) AND its
    day folder carries a card2.html (the same card with ../ path
    prefixes), card2 is inserted into that category page's
    "Guides & Reviews" grid, immediately after the line containing
    id="cat-guides". Skipped if the guide link is already on the page;
    fails loudly if the marker line is missing, so a category page
    that loses its grid can never silently swallow a card.
  - entry marked published in queue/queue.json
Fails loudly (exit 1) if an anchor or edit target is missing, so the
workflow run fails and GitHub notifies the owner instead of silently
corrupting a page. Idempotent. For testing, set PUBLISH_DATE=YYYY-MM-DD.

FEED + FUTURE-LINK GUARD (added 2026-12-21, Batch B permanent fixes):
every run rebuilds feed.xml from the local sitemap/articles
(scripts/build_feed.py --local logic: guides + comparisons, newest
first, channel link = homepage), re-links any plain-text anchor in
queue/future-links.json whose target article is now in the sitemap,
then link-checks every sitemap page: a live page linking a
guides//comparisons/ article that is NOT in the sitemap (a future,
unpublished article -> live 404) fails the run (exit 1) so the bad
state is never committed.

HOMEPAGE LATEST (added 2026-12-17, permanent fix): the homepage
"Latest reviews & guides" grid used to be hand-written cards that went
stale every day. Every run of this script now rebuilds that grid from
the six newest published queue entries (by published_on), reusing the
existing card markup for entries already on the homepage and building
cards from the article's own title/description/hero image for new
ones. It runs even when nothing is due, so the homepage can never sit
stale after a publish.
"""
import html, json, os, posixpath, re, shutil, sys, urllib.request, zipfile
from datetime import date, datetime
from pathlib import Path
try:
    from zoneinfo import ZoneInfo
    def today_local() -> date:
        return datetime.now(ZoneInfo("Asia/Colombo")).date()
except Exception:
    from datetime import timedelta, timezone
    def today_local() -> date:
        return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
ROOT = Path(__file__).resolve().parent.parent
QUEUE_DIR = ROOT / "queue"
QUEUE_JSON = QUEUE_DIR / "queue.json"
QUEUE_ZIP = QUEUE_DIR / "toolstack-queue.zip"
HOLD_FILE = QUEUE_DIR / "HOLD"
WORK = QUEUE_DIR / "_work"
SITE = "https://thetoolstackreviews.com"

IMAGE_EXTS = ("webp", "jpg", "jpeg", "png")

def resolve_payload_image(images_dir: Path, image_name: str,
                          article_text: str = ""):
    """Find an entry's hero image in the extracted payload.

    The name in queue.json is the name the queue was written with;
    the payload may carry the same image under a different extension
    (the queue still said .jpg after the payload moved to .webp).
    An exact match wins. Otherwise a single same-stem file across
    the usual image extensions wins; if several match, the one the
    article itself references wins. Returns None if nothing fits.
    """
    exact = images_dir / image_name
    if exact.exists():
        return exact
    stem = image_name.rsplit(".", 1)[0]
    found = [images_dir / f"{stem}.{ext}" for ext in IMAGE_EXTS]
    found = [p for p in found if p.exists()]
    if len(found) == 1:
        return found[0]
    if len(found) > 1 and article_text:
        referenced = [p for p in found
                      if f"images/{p.name}" in article_text]
        if len(referenced) == 1:
            return referenced[0]
    return None

def webp_width(path: Path):
    """Pixel width of a WebP file from its header (no Pillow needed).

    Handles the VP8 (lossy), VP8L (lossless) and VP8X (extended)
    chunk layouts. Returns None for anything it cannot read, so
    callers can fall back instead of guessing wrong.
    """
    try:
        data = path.read_bytes()[:64]
    except OSError:
        return None
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    chunk = data[12:16]
    if chunk == b"VP8X":
        return int.from_bytes(data[24:27], "little") + 1
    if chunk == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1
    if chunk == b"VP8 ":
        return int.from_bytes(data[26:28], "little") & 0x3FFF
    return None


def srcset_attrs(img_name: str, sizes: str) -> str:
    """srcset/sizes attributes for a card image, or "" if the
    -480w/-800w variants (see scripts/srcset_variants.py) are not
    on disk — a card must never point at a variant that would 404."""
    stem = img_name.rsplit(".", 1)[0]
    variants = [ROOT / "images" / f"{stem}-{w}w.webp" for w in (480, 800)]
    if not all(p.exists() for p in variants):
        return ""
    width = webp_width(ROOT / "images" / img_name) or 1600
    return (
        f' srcset="images/{stem}-480w.webp 480w, '
        f'images/{stem}-800w.webp 800w, images/{img_name} {width}w"'
        f' sizes="{sizes}"')


ONESIGNAL_APP_ID = "108c26e9-43e4-4669-af7b-4e314b6247fd"
# Prompt delay (approved 2026-12-19): official OneSignal Web SDK v16
# promptOptions slidedown delay — auto-prompt from the 2nd pageview,
# after a 20s wait. Init options apply to Custom Code Setup; a
# dashboard-configured (Typical Site) prompt keeps its dashboard delay.
ONESIGNAL_INIT = (
    'OneSignal.init({\n'
    f'      appId: "{ONESIGNAL_APP_ID}",\n'
    '      promptOptions: { slidedown: { prompts: [{ type: "push", '
    'autoPrompt: true, delay: { pageViews: 2, timeDelay: 20 } }] } },\n'
    '    });')
ONESIGNAL_SNIPPET = (
    '<script src="https://cdn.onesignal.com/sdks/web/v16/'
    'OneSignalSDK.page.js" defer></script>\n'
    '<script>\n'
    '  window.OneSignalDeferred = window.OneSignalDeferred || [];\n'
    '  OneSignalDeferred.push(async function(OneSignal) {\n'
    f'    await {ONESIGNAL_INIT}\n'
    '  });\n</script>\n')


def ensure_article_hooks(article_text: str, article_rel: str) -> str:
    """Keep every published article on the site-wide hooks, whatever the
    payload was built with: delayed OneSignal prompt and share.js
    (which carries the GA4 visit_tool click event). Idempotent."""
    text = article_text.replace(
        "110c26e9-43e4-4669-af7b-4e314b6247fd", ONESIGNAL_APP_ID)
    if "OneSignal.init" in text:
        if "timeDelay" not in text:
            text = re.sub(r'OneSignal\.init\(\{.*?\}\);', ONESIGNAL_INIT,
                          text, count=1, flags=re.S)
    elif "OneSignalSDK.page.js" in text:
        init_script = (
            '<script>\n'
            '  window.OneSignalDeferred = window.OneSignalDeferred || [];\n'
            '  OneSignalDeferred.push(async function(OneSignal) {\n'
            f'    await {ONESIGNAL_INIT}\n'
            '  });\n</script>\n')
        text = re.sub(
            r'(<script src="https://cdn\.onesignal\.com/sdks/web/v16/'
            r'OneSignalSDK\.page\.js" defer></script>\n)',
            r'\1' + init_script, text, count=1)
    elif "</head>" in text:
        text = text.replace("</head>", ONESIGNAL_SNIPPET + "</head>", 1)
    if "</body>" in text and "share.js" not in text:
        depth = article_rel.count("/")
        prefix = "../" * depth
        text = text.replace(
            "</body>",
            f'<script src="{prefix}share.js" defer></script>\n</body>', 1)
    return text


def publish_entry(e, work: Path) -> None:
    folder = work / e["folder"]
    # article + hero image
    dst = ROOT / e["article"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(folder / e["article_file"], dst)
    article_text = dst.read_text(encoding="utf-8", errors="ignore")
    hooked = ensure_article_hooks(article_text, e["article"])
    if hooked != article_text:
        dst.write_text(hooked, encoding="utf-8")
        article_text = hooked
    img_src = resolve_payload_image(work / "images", e["image"],
                                    article_text)
    if img_src is not None:
        img_dst = ROOT / "images" / img_src.name
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(img_src, img_dst)
        # Responsive variants travel with the hero: the article and its
        # cards carry srcset pointing at -480w/-800w files, so they must
        # land in images/ in the same publish or they would 404.
        stem = img_src.name.rsplit(".", 1)[0]
        for variant_width in (480, 800):
            variant = work / "images" / f"{stem}-{variant_width}w.webp"
            if variant.exists():
                shutil.copy(variant, ROOT / "images" / variant.name)
            else:
                print(f"WARNING: hero variant missing from payload: "
                      f"{variant.name}")
        # 1200x630 padded og variant travels too (2026-12-24 audit fix):
        # og:image points at it, so it must land in the same publish.
        og_variant = work / "images" / f"{stem}-og-1200x630.webp"
        if og_variant.exists():
            shutil.copy(og_variant, ROOT / "images" / og_variant.name)
    else:
        print(f"WARNING: hero image missing from payload: {e['image']}")
    # PRE-PUBLISH GUARD (2026-12-24 audit permanent fix): fail closed
    # before sitemap/hub changes if the article head or references carry
    # any audited defect class (duplicate attrs/meta, missing canonical/
    # og/twitter, broken refs, og:image not real 1200x630, UK spelling).
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import prepublish_guard
    guard_problems = prepublish_guard.validate_html(
        article_text, e["article"], SITE, ROOT)
    if guard_problems:
        raise RuntimeError(
            "pre-publish guard failed for " + e["article"] + ": "
            + "; ".join(guard_problems))
    # sitemap: append the URL if absent, always with an evidence-based
    # lastmod (the entry's publish date). Hub/category/homepage lastmod
    # moves to the same date because this publish changes those pages.
    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    # Image sitemap (added 2026-12-19): declare the image namespace and
    # carry each article's og:image as <image:image> in its <url> entry.
    if 'xmlns:image=' not in sm:
        sm = sm.replace(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
            1)
    og = re.search(r'property="og:image" content="([^"]+)"', article_text)
    image_tag = (f'<image:image><image:loc>{html.escape(og.group(1))}'
                 f'</image:loc></image:image>') if og else ""
    if e["article"] not in sm:
        entry = (f'  <url><loc>{SITE}/{e["article"]}</loc>'
                 f'<lastmod>{e["date"]}</lastmod><priority>0.7</priority>'
                 f'{image_tag}</url>')
        if "</urlset>" not in sm:
            raise RuntimeError("sitemap.xml has no </urlset> to append before")
        sm = sm.replace("</urlset>", entry + "\n</urlset>")
    elif image_tag:
        # Already listed (re-run): add the image if the entry lacks one.
        pat = re.compile(r'(<url>\s*<loc>' + re.escape(f'{SITE}/{e["article"]}')
                         + r'</loc>.*?)(</url>)', re.S)
        m = pat.search(sm)
        if m and "<image:image>" not in m.group(1):
            sm = sm[:m.start()] + m.group(1) + image_tag + m.group(2) \
                + sm[m.end():]
    def bump_lastmod(sm_text, rel):
        loc = f"{SITE}/" if rel == "index.html" else f"{SITE}/{rel}"
        pat = re.compile(r'(<url><loc>' + re.escape(loc) + r'</loc>)'
                         r'(<lastmod>\d{4}-\d{2}-\d{2}</lastmod>)?')
        if pat.search(sm_text):
            return pat.sub(lambda m: m.group(1) + f'<lastmod>{e["date"]}</lastmod>',
                           sm_text, count=1)
        return sm_text
    for rel in [e["hub"], e.get("category_hub"), "index.html"]:
        if rel:
            sm = bump_lastmod(sm, rel)
    sm_path.write_text(sm, encoding="utf-8")
    # hub: insert the card after the anchor card, if not already present
    hub_path = ROOT / e["hub"]
    hub = hub_path.read_text(encoding="utf-8")
    if f'href="{e["article"]}"' not in hub:
        card = (folder / "card.html").read_text(encoding="utf-8").strip("\n")
        anchor = (folder / "anchor.txt").read_text(encoding="utf-8").strip()
        lines = hub.split("\n")
        idx = [i for i, l in enumerate(lines)
               if f'href="{anchor}"' in l and "hub-card" in l]
        if len(idx) != 1:
            raise RuntimeError(
                f'anchor card {anchor} found {len(idx)} times in {e["hub"]} '
                f'— refusing to guess; hub left unchanged')
        lines.insert(idx[0] + 1, card)
        hub = "\n".join(lines)
        edits_file = folder / "edits.json"
        if edits_file.exists():
            for find, repl in json.loads(edits_file.read_text(encoding="utf-8")):
                if find not in hub:
                    raise RuntimeError(
                        f"edit target not found in {e['hub']}: {find[:60]}")
                hub = hub.replace(find, repl, 1)
        hub_path.write_text(hub, encoding="utf-8")
    # category hub: if the entry names one and the pack carries card2.html,
    # insert the card into the category page's Guides & Reviews grid,
    # immediately after the id="cat-guides" marker line
    category_hub = e.get("category_hub")
    card2_file = folder / "card2.html"
    if category_hub and card2_file.exists():
        cat_path = ROOT / category_hub
        cat_html = cat_path.read_text(encoding="utf-8")
        if f'href="../{e["article"]}"' not in cat_html:
            card2 = card2_file.read_text(encoding="utf-8").strip("\n")
            lines = cat_html.split("\n")
            idx = [i for i, l in enumerate(lines) if 'id="cat-guides"' in l]
            if len(idx) != 1:
                raise RuntimeError(
                    f'cat-guides marker found {len(idx)} times in '
                    f'{category_hub} — refusing to guess; '
                    f'category page left unchanged')
            lines.insert(idx[0] + 1, card2)
            cat_path.write_text("\n".join(lines), encoding="utf-8")

def card_kind(article: str) -> str:
    if article.startswith("comparisons/"):
        return "Comparison"
    if article.rsplit("/", 1)[-1].endswith("-review.html"):
        return "Review"
    return "Guide"

def build_latest_card(e) -> str:
    """Build a homepage Latest card from the article's own metadata."""
    text = (ROOT / e["article"]).read_text(encoding="utf-8", errors="ignore")
    def meta(pattern):
        m = re.search(pattern, text)
        return html.unescape(m.group(1)).strip() if m else ""
    title = meta(r'<meta property="og:title" content="([^"]*)"')
    title = re.sub(r"\s*[—-]\s*ToolStack Reviews$", "", title)
    desc = meta(r'<meta name="description" content="([^"]*)"')
    if not title or not desc:
        raise RuntimeError(
            f"cannot build homepage card for {e['article']}: "
            "missing og:title or meta description")
    img = resolve_payload_image(ROOT / "images", e["image"], text)
    img_name = img.name if img is not None else e["image"]
    kind = card_kind(e["article"])
    when = date.fromisoformat(e.get("published_on") or e["date"])
    label = f"{kind} · {when.day} {when.strftime('%b %Y')}"
    link_text = {"Review": "Read the review →",
                 "Comparison": "Read the comparison →"}.get(
                     kind, "Read the guide →")
    esc = lambda s: html.escape(s, quote=True)
    return (
        f'  <div class="card has-img"><img class="card-img" '
        f'src="images/{img_name}"'
        f'{srcset_attrs(img_name, "(max-width: 700px) 92vw, 346px")}'
        f' style="aspect-ratio:16/9" '
        f'alt="{esc(kind + " cover: " + title)}" width="800" height="600" '
        f'loading="lazy"><div class="card-body">'
        f'<p class="card-label">{label}</p><h3>{esc(title)}</h3>'
        f'<p>{esc(desc)}</p>'
        f'<a class="card-link" href="{e["article"]}">{link_text}</a>'
        f'</div></div>')

def refresh_homepage_latest(entries) -> None:
    """Rebuild the homepage Latest grid from the newest published entries."""
    published = [(i, e) for i, e in enumerate(entries)
                 if e.get("status") == "published" and e.get("published_on")]
    published.sort(key=lambda t: (t[1]["published_on"], t[0]), reverse=True)
    newest = [e for _, e in published[:6]]
    if not newest:
        return
    index_path = ROOT / "index.html"
    page = index_path.read_text(encoding="utf-8")
    head = page.find("<h2>Latest reviews &amp; guides</h2>")
    grid_open = page.find('<div class="grid">', head)
    grid_close = page.find("\n</div>", grid_open)
    if head == -1 or grid_open == -1 or grid_close == -1:
        raise RuntimeError(
            "homepage Latest grid not found — refusing to guess; "
            "index.html left unchanged")
    old_grid = page[grid_open:grid_close]
    existing = {}
    for line in old_grid.split("\n"):
        m = re.search(r'class="card-link" href="([^"]+)"', line)
        if m and 'class="card has-img"' in line:
            existing[m.group(1)] = line
    cards = [existing.get(e["article"]) or build_latest_card(e)
             for e in newest]
    new_page = (page[:grid_open] + '<div class="grid">\n'
                + "\n".join(cards) + page[grid_close:])
    if new_page != page:
        index_path.write_text(new_page, encoding="utf-8")
        print("Homepage Latest refreshed: "
              + ", ".join(e["article"] for e in newest))
    else:
        print("Homepage Latest already current.")


FUTURE_LINKS_JSON = QUEUE_DIR / "future-links.json"

def sitemap_pages() -> set:
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    return {(u.replace(SITE + "/", "") or "index.html")
            for u in re.findall(r"<loc>(" + re.escape(SITE) + r"/[^<]*)</loc>", sm)}

def _resolve_link(source_rel: str, href: str):
    if href.startswith(SITE + "/"):
        return href.replace(SITE + "/", "").split("#")[0].split("?")[0]
    if href.startswith(("http://", "https://", "#", "mailto:", "tel:",
                        "javascript:")):
        return None
    return posixpath.normpath(posixpath.join(
        posixpath.dirname(source_rel), href.split("#")[0].split("?")[0]))

def check_future_links() -> list:
    """Live (sitemap) pages must never link a non-sitemap guide or
    comparison: that target is a future article and the link 404s
    until its publish date (19 such links found 2026-12-21)."""
    pages = sitemap_pages()
    problems = []
    for rel in sorted(pages):
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for href in re.findall(r'<a\b[^>]*href="([^"]+)"', text, re.I):
            target = _resolve_link(rel, href)
            if (target and (target.startswith("guides/")
                            or target.startswith("comparisons/"))
                    and target not in pages):
                problems.append(f"{rel} -> {target}")
    return problems

def restore_future_links() -> None:
    """Re-link plain-text anchors recorded in queue/future-links.json
    once their target article is in the sitemap (its publish day).
    Only text outside tags and outside existing <a>...</a> is touched,
    at most the recorded number of occurrences per anchor."""
    if not FUTURE_LINKS_JSON.exists():
        return
    entries = json.loads(FUTURE_LINKS_JSON.read_text(encoding="utf-8"))
    pages = sitemap_pages()
    # group duplicates: same source/target/anchor recorded N times
    grouped = {}
    for e in entries:
        key = (e["source"], e["target"], e["anchor"])
        grouped[key] = grouped.get(key, 0) + 1
    for (source, target, anchor), count in sorted(grouped.items()):
        if target not in pages:
            continue
        path = ROOT / source
        if not path.exists():
            print(f"WARNING: future-link source missing: {source}")
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r'<a\b[^>]*href="[^"]*' + re.escape(posixpath.basename(target))
                     + r'"[^>]*>' + re.escape(anchor) + r'</a>', text):
            continue  # already restored on an earlier run
        rel_href = posixpath.relpath(target, posixpath.dirname(source) or ".")
        remaining = count
        # split keeping existing anchors and tags untouched
        parts = re.split(r"(<a\b.*?</a>|<[^>]+>)", text, flags=re.S | re.I)
        for i, part in enumerate(parts):
            if remaining <= 0:
                break
            if part.startswith("<"):
                continue
            hits = part.count(anchor)
            if hits:
                take = min(hits, remaining)
                parts[i] = part.replace(
                    anchor, f'<a href="{rel_href}">{anchor}</a>', take)
                remaining -= take
        new_text = "".join(parts)
        if new_text != text:
            path.write_text(new_text, encoding="utf-8")
            print(f"Restored future link: {source} -> {target} "
                  f"({count - remaining}x '{anchor}')")
        elif remaining:
            print(f"WARNING: anchor not found to restore in {source}: "
                  f"'{anchor}' -> {target}")

def rebuild_feed() -> None:
    """Rebuild feed.xml from local files (same commit as the publish,
    so the feed can never lag a day behind the articles)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_feed
    build_feed.build(out=str(ROOT / "feed.xml"), local=True, root=str(ROOT))

def finish_run() -> int:
    """Steps that run on every publish run, due or not: restore any
    now-live future links, rebuild the feed, then fail loudly if a
    live page still links an unpublished article."""
    restore_future_links()
    rebuild_feed()
    problems = check_future_links()
    if problems:
        print("FUTURE-LINK CHECK FAILED — live pages link unpublished "
              "articles (would 404):")
        for prob in problems:
            print(f"  {prob}")
        return 1
    print("Future-link check passed: no live page links a non-sitemap "
          "guide/comparison.")
    return 0

INDEXNOW_KEY = "28ac563217a84294b18e66f9dc3d2c58"

def ping_indexnow(urls) -> None:
    """Notify IndexNow (Bing/Yandex) about newly published URLs.

    Best-effort only: any failure is logged and swallowed so a ping
    problem can never break publishing. The key file
    (/<key>.txt at the site root) proves ownership.
    """
    if not urls:
        return
    try:
        payload = json.dumps({
            "host": "thetoolstackreviews.com",
            "key": INDEXNOW_KEY,
            "keyLocation": f"{SITE}/{INDEXNOW_KEY}.txt",
            "urlList": urls,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow", data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"IndexNow ping: HTTP {resp.status} for {len(urls)} URL(s)")
    except Exception as exc:  # never break publishing
        print(f"IndexNow ping failed (ignored): {exc}")


def main() -> int:
    override = os.environ.get("PUBLISH_DATE")
    today = date.fromisoformat(override) if override else today_local()
    print(f"Publish check for Colombo date: {today.isoformat()}")
    if HOLD_FILE.exists():
        print("PUBLISHING ON HOLD — queue/HOLD file present. Nothing published.")
        return 0
    entries = json.loads(QUEUE_JSON.read_text(encoding="utf-8"))
    for e in entries:
        if (e.get("status") == "queued" and e["date"] <= today.isoformat()
                and e.get("approved") is not True):
            print(f"SKIPPED (not approved): {e['article']} (due {e['date']})")
    due = [e for e in entries
           if e.get("status") == "queued" and e.get("approved") is True
           and e["date"] <= today.isoformat()]
    if not due:
        print("Nothing due.")
        refresh_homepage_latest(entries)
        return finish_run()
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    with zipfile.ZipFile(QUEUE_ZIP) as z:
        z.extractall(WORK)
    held = []  # (article, error) per-article isolation 2026-12-25
    published = []
    try:
        for e in due:
            # Snapshot everything publish_entry may touch, so a held
            # article rolls back completely and cannot block or
            # corrupt the day's other article.
            snap = {}
            for rel in ["sitemap.xml", e["hub"], e.get("category_hub")]:
                if rel and (ROOT / rel).exists():
                    snap[rel] = (ROOT / rel).read_bytes()
            dst = ROOT / e["article"]
            dst_before = dst.read_bytes() if dst.exists() else None
            images_before = ({p.name for p in (ROOT / "images").iterdir()}
                             if (ROOT / "images").is_dir() else set())
            try:
                publish_entry(e, WORK)
            except Exception as exc:
                for rel, data in snap.items():
                    (ROOT / rel).write_bytes(data)
                if dst_before is None:
                    if dst.exists():
                        dst.unlink()
                else:
                    dst.write_bytes(dst_before)
                if (ROOT / "images").is_dir():
                    for img in (ROOT / "images").iterdir():
                        if img.name not in images_before and img.is_file():
                            img.unlink()
                held.append((e["article"], str(exc)))
                print(f"HELD (not published): {e['article']} - {exc}")
                continue
            e["status"] = "published"
            e["published_on"] = today.isoformat()
            published.append(e)
            print(f"Published: {e['article']} (due {e['date']})")
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    QUEUE_JSON.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    refresh_homepage_latest(entries)
    rc = finish_run()
    if published:
        ping_indexnow([f"{SITE}/{e['article']}" for e in published]
                      + [f"{SITE}/", f"{SITE}/sitemap.xml"])
    if held:
        print(f"HELD {len(held)} article(s) this run: "
              + ", ".join(a for a, _ in held))
    # Exit 2 = state saved but article(s) held / future-link problem:
    # workflow commits the good publish, then fails the run so the
    # 04:35 verification sees it. Exit 1 stays catastrophic.
    return 2 if (held or rc != 0) else 0

if __name__ == "__main__":
    sys.exit(main())
