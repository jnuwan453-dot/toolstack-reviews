#!/usr/bin/env python3
"""
build_feed.py — Generate the ToolStack Reviews RSS 2.0 feed (feed.xml).

Source of truth: the sitemap. Default mode fetches the LIVE sitemap
(https://thetoolstackreviews.com/sitemap.xml) and each article page;
--local mode reads sitemap.xml and the article files from this checkout
instead (used by publish_scheduled.py, so a just-published article is in
the feed in the same commit, before it is live). Every URL under
/guides/ and /comparisons/ is included; headline and publish date come from
the page's own Article JSON-LD, description from its meta description and the
hero image from og:image — so the feed can never drift from the live site.

Output: valid RSS 2.0, newest first, all published guides+comparisons
(--max N caps it), channel link = homepage, with media:content image.
Articles publish in the ~04:30 Asia/Colombo slot; that time is used with the
page's datePublished date. Stdlib only — runs in GitHub Actions.

Usage:
    python3 build_feed.py [--out feed.xml] [--sitemap URL] [--max N] [--local]
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, time, timezone, timedelta
from email.utils import format_datetime
from xml.etree import ElementTree as ET
from xml.dom import minidom

SITE = "https://thetoolstackreviews.com"
FEED_URL = SITE + "/feed.xml"
CHANNEL_TITLE = "ToolStack Reviews"
CHANNEL_DESC = "Honest AI tool reviews, comparisons and practical guides — real pricing, no hype."
COLOMBO = timezone(timedelta(hours=5, minutes=30))
PUBLISH_TIME = time(4, 30)  # ToolStack daily publish slot, Asia/Colombo
UA = {"User-Agent": "ToolStack-FeedBuilder/1.0 (+https://thetoolstackreviews.com/)"}

ET.register_namespace("atom", "http://www.w3.org/2005/Atom")
ET.register_namespace("media", "http://search.yahoo.com/mrss/")
ET.register_namespace("dc", "http://purl.org/dc/elements/1.1/")

import html as _html
def _para_texts(html_text):
    out=[]
    for raw in re.findall(r"<p[^>]*>(.*?)</p>", html_text, re.S|re.I):
        t=re.sub(r"<[^>]+>"," ",raw)
        t=_html.unescape(t)
        t=re.sub(r"\s+"," ",t).strip()
        if len(t)>=60 and "Founder & Editor" not in t and not t.startswith("Updated "): out.append(t)
    return out

def feed_description(meta_desc, paras):
    desc=re.sub(r"\s+"," ",_html.unescape(meta_desc or "")).strip()
    for p in paras:
        if len(desc)>=300: break
        if p.lower()[:60] in desc.lower(): continue
        desc=(desc+" "+p).strip() if desc else p
    if len(desc)>450:
        cut=desc[:450].rsplit(" ",1)[0].rstrip(" ,;:")
        if len(cut)>=300: desc=cut
    return desc

def head_info(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.headers.get("Content-Length"), r.headers.get_content_type()
    except Exception:
        return None, None



def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")


def meta(html, key):
    m = re.search(r'<meta[^>]+(?:property|name)="' + re.escape(key) + r'"[^>]+content="(.*?)"', html, re.S)
    if not m:
        m = re.search(r'<meta[^>]+content="(.*?)"[^>]+(?:property|name)="' + re.escape(key) + r'"', html, re.S)
    return m.group(1).strip() if m else ""


def article_jsonld(html):
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(block)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "Article":
                return it
    return {}


def build(out="feed.xml", sitemap_url=SITE + "/sitemap.xml",
          max_items=0, local=False, root=None):
    """Build the feed. local=True reads sitemap/articles/images from the
    checkout at `root` (default: parent of scripts/); otherwise fetches
    the live site. Returns the item count."""
    if local:
        root = root or os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        with open(os.path.join(root, "sitemap.xml"), encoding="utf-8") as f:
            sitemap = f.read()
    else:
        root = None
        sitemap = fetch(sitemap_url)
    urls = [u for u in re.findall(r"<loc>(.*?)</loc>", sitemap)
            if "/guides/" in u or "/comparisons/" in u]
    print(f"sitemap guides+comparisons: {len(urls)}")

    items = []
    for url in urls:
        if local:
            rel = url.replace(SITE + "/", "")
            try:
                with open(os.path.join(root, rel), encoding="utf-8",
                          errors="ignore") as f:
                    html = f.read()
            except Exception as e:
                print(f"WARN local read failed {rel}: {e}", file=sys.stderr)
                continue
        else:
            try:
                html = fetch(url)
            except Exception as e:
                print(f"WARN fetch failed {url}: {e}", file=sys.stderr)
                continue
        ld = article_jsonld(html)
        headline = ld.get("headline") or meta(html, "og:title") or url
        date_str = ld.get("datePublished") or ld.get("dateModified") or ""
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
            pub = datetime.combine(d, PUBLISH_TIME, tzinfo=COLOMBO)
        except Exception:
            pub = datetime.now(COLOMBO)
        desc = feed_description(meta(html, "description") or meta(html, "og:description"), _para_texts(html))
        img = meta(html, "og:image")
        items.append({"url": url, "title": headline, "desc": desc, "img": img, "pub": pub})

    items.sort(key=lambda x: x["pub"], reverse=True)
    if max_items:
        items = items[:max_items]

    rss = ET.Element("rss", {"version": "2.0"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = CHANNEL_TITLE
    ET.SubElement(ch, "link").text = SITE + "/"
    ET.SubElement(ch, "description").text = CHANNEL_DESC
    ET.SubElement(ch, "language").text = "en-us"
    ET.SubElement(ch, "{http://www.w3.org/2005/Atom}link",
                  {"href": FEED_URL, "rel": "self", "type": "application/rss+xml"})
    if items:
        ET.SubElement(ch, "lastBuildDate").text = format_datetime(items[0]["pub"])
    for it in items:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = it["title"]
        ET.SubElement(item, "link").text = it["url"]
        guid = ET.SubElement(item, "guid", {"isPermaLink": "true"})
        guid.text = it["url"]
        ET.SubElement(item, "pubDate").text = format_datetime(it["pub"])
        ET.SubElement(item, "{http://purl.org/dc/elements/1.1/}creator").text = "Nuwan Janaka"
        ET.SubElement(item, "description").text = it["desc"]
        if it["img"]:
            ET.SubElement(item, "{http://search.yahoo.com/mrss/}content",
                          {"url": it["img"], "medium": "image"})
            length, ctype = None, None
            if local and it["img"].startswith(SITE + "/"):
                img_path = os.path.join(root, it["img"].replace(SITE + "/", ""))
                if os.path.exists(img_path):
                    length = os.path.getsize(img_path)
            if length is None and not local:
                length, ctype = head_info(it["img"])
            if not (ctype and ctype.startswith("image/")):
                ext = it["img"].rsplit(".", 1)[-1].lower().split("?")[0]
                ctype = {"webp": "image/webp", "png": "image/png",
                         "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "image/jpeg")
            ET.SubElement(item, "enclosure",
                          {"url": it["img"], "length": str(length or 0), "type": ctype})

    xml = ET.tostring(rss, encoding="utf-8", xml_declaration=True)
    pretty = minidom.parseString(xml).toprettyxml(indent="  ", encoding="utf-8")
    with open(out, "wb") as f:
        f.write(pretty)
    print(f"wrote {out}: {len(items)} items")
    return len(items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="feed.xml")
    ap.add_argument("--sitemap", default=SITE + "/sitemap.xml")
    ap.add_argument("--max", type=int, default=0,
                    help="cap item count (0 = all published)")
    ap.add_argument("--local", action="store_true",
                    help="read sitemap/articles from this checkout")
    args = ap.parse_args()
    build(out=args.out, sitemap_url=args.sitemap,
          max_items=args.max, local=args.local)
    return 0


if __name__ == "__main__":
    sys.exit(main())
