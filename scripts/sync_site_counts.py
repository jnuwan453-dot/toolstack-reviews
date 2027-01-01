#!/usr/bin/env python3
"""Derive ToolStack counts + sitemap from actual files (2026-12-25).
Run after adding/removing a tool page, before pushing:
  python3 scripts/sync_site_counts.py
Updates 'N tools' / free-plan claims in count pages and appends any
missing tool/guide/path page to sitemap.xml (never drops a URL)."""
import re, json, html as htmlmod
from pathlib import Path
root = Path(__file__).resolve().parent.parent
tools = sorted((root / "tools").glob("*.html"))
actual = len(tools)
finder = root / "free-plan-finder.html"
rows = re.findall(r'data-status="(yes|no|nc)"', finder.read_text(errors="ignore"))
free = rows.count("yes")
guides = len(list((root / "guides").glob("*.html")))
print(f"tools={actual} free={free} guides={guides} finder_rows={len(rows)}")
if len(rows) != actual:
    print("WARNING: finder rows != tool pages - add the missing row(s) by hand, "
          "then re-run. Counts below still synced to actual tool pages.")
for name in ["index.html", "best-tools.html", "compare-tools.html",
             "free-plan-finder.html", "llms.txt"]:
    p = root / name
    if not p.is_file(): continue
    s = p.read_text(errors="ignore"); o = s
    # narrow patterns only: total-count claims, never priced/free subsets
    s = re.sub(r"\d+ tools in the directory", f"{actual} tools in the directory", s)
    s = re.sub(r"\d+ reviewed tools", f"{actual} reviewed tools", s)
    s = re.sub(r"\d+ published tool reviews", f"{actual} published tool reviews", s)
    s = re.sub(r"Search \d+ tools", f"Search {actual} tools", s)
    s = re.sub(r"Showing all \d+ tools", f"Showing all {actual} tools", s)
    s = re.sub(r"of \d+ tools\.", f"of {actual} tools.", s)
    s = re.sub(r"\d+ Tools Checked", f"{actual} Tools Checked", s)
    s = re.sub(r"\d+ Tools \|", f"{actual} Tools |", s)
    s = re.sub(r"<b>\d+</b> tools checked", f"<b>{actual}</b> tools checked", s)
    s = re.sub(r"\d+ state a free plan", f"{free} state a free plan", s)
    s = re.sub(r"\d+ have a free plan", f"{free} have a free plan", s)
    s = re.sub(r"(<span data-tool-count>)\d+(</span>)", rf"\g<1>{actual}\g<2>", s)
    s = re.sub(r"\d+ guides &amp; reviews live", f"{guides} guides &amp; reviews live", s)
    if s != o:
        p.write_text(s); print("synced", name)
# Total-count claim can appear on any page (path pages carried a stale
# "209 reviewed tools" card, Page Guard failed 2026-12-30). Sweep every
# HTML file for that exact total-claim pattern only.
for p in root.rglob("*.html"):
    if "_queue" in p.parts or "queue" in p.parts: continue
    s = p.read_text(errors="ignore")
    s2 = re.sub(r"\d+ reviewed tools", f"{actual} reviewed tools", s)
    if s2 != s:
        p.write_text(s2); print("synced reviewed-tools claim", p.relative_to(root))
sm = root / "sitemap.xml"
s = sm.read_text(errors="ignore")
added = []
for folder in ["tools", "guides", "paths", "stacks", "categories"]:
    d = root / folder
    if not d.is_dir(): continue
    for f in sorted(d.glob("*.html")):
        url = f"https://thetoolstackreviews.com/{folder}/{f.name}"
        if url not in s and "noindex" not in f.read_text(errors="ignore"):
            added.append(url)
if added:
    block = "".join(f"  <url><loc>{u}</loc></url>\n" for u in added)
    s = s.replace("</urlset>", block + "</urlset>")
    sm.write_text(s); print("sitemap added", added)

# --- Search data + directory completeness (2027-01-01 hero v7) ---
finder_html = finder.read_text(errors="ignore")
search_rows = []
for m in re.finditer(r'<tr data-status="(yes|no|nc)" data-cat="([^"]*)"[^>]*><td><a href="tools/([^"]+)\.html">([^<]+)</a></td><td>[^<]*</td><td[^>]*>[^<]*</td><td>([^<]*)</td></tr>', finder_html):
    status, cat, slug, name, price = m.groups()
    logo = f"images/logos/{slug}.png"
    if not (root / logo).is_file(): logo = ""
    free = {"yes": "Yes", "no": "No", "nc": "Not counted"}[status]
    search_rows.append([htmlmod.unescape(name), slug, htmlmod.unescape(cat), htmlmod.unescape(price), free, logo])
search_rows.sort(key=lambda r: r[0].lower())
(root / "tools-search.json").write_text(json.dumps(search_rows, separators=(",", ":")))
print(f"tools-search.json rows={len(search_rows)}")
# Append any tool missing from tools.html directory array
tp = root / "tools.html"; ts = tp.read_text(errors="ignore")
have = set(re.findall(r'page:"tools/([^"]+)\.html"', ts))
missing = [r for r in search_rows if r[1] not in have]
if missing:
    entries = []
    for name, slug, cat, price, free, logo in missing:
        page = (root / "tools" / f"{slug}.html").read_text(errors="ignore")
        dm = re.search(r'<meta name="description" content="([^"]*)"', page)
        desc = htmlmod.unescape(dm.group(1)) if dm else f"{name} pricing and free limits checked."
        urls = [u for u in re.findall(r'href="(https://[^"]+)"', page)
                if not any(x in u for x in ("thetoolstackreviews.com","googletagmanager","onesignal","youtube.com/@","x.com/janakagx5n","pinterest.com/Toolstack"))]
        url = urls[0] if urls else f"tools/{slug}.html"
        hero = f"images/{slug}-hero-320w.webp"
        media = f'photo:"{hero}"' if (root/hero).is_file() else (f'logo:"{logo}"' if logo else f'logo:"favicon.svg"')
        tag = "Free plan" if free == "Yes" else "No free plan"
        entries.append("  {name:%s, slug:%s, cat:%s, tag:%s, desc:%s, url:%s, %s, page:%s, reviewed:true}," % (
            json.dumps(name), json.dumps(slug), json.dumps(cat), json.dumps(tag),
            json.dumps(desc), json.dumps(url), media, json.dumps(f"tools/{slug}.html")))
    ts = ts.replace("\n];\nvar grid", "\n" + "\n".join(entries) + "\n];\nvar grid", 1)
    tp.write_text(ts); print(f"tools.html appended {len(missing)} directory entries")
print("done")
