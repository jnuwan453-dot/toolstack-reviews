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

For every approved entry whose date is today or earlier
(Asia/Colombo) and whose status is queued:
  - article copied to its guides/ or comparisons/ path
  - hero image copied to images/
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
"""
import json, os, shutil, sys, zipfile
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

def publish_entry(e, work: Path) -> None:
    folder = work / e["folder"]
    # article + hero image
    dst = ROOT / e["article"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(folder / e["article_file"], dst)
    article_text = dst.read_text(encoding="utf-8", errors="ignore")
    img_src = resolve_payload_image(work / "images", e["image"],
                                    article_text)
    if img_src is not None:
        img_dst = ROOT / "images" / img_src.name
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(img_src, img_dst)
    else:
        print(f"WARNING: hero image missing from payload: {e['image']}")
    # sitemap: append the URL if absent
    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    if e["article"] not in sm:
        entry = f'  <url><loc>{SITE}/{e["article"]}</loc><priority>0.7</priority></url>'
        if "</urlset>" not in sm:
            raise RuntimeError("sitemap.xml has no </urlset> to append before")
        sm = sm.replace("</urlset>", entry + "\n</urlset>")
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
        print("Nothing due. No changes.")
        return 0
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    with zipfile.ZipFile(QUEUE_ZIP) as z:
        z.extractall(WORK)
    try:
        for e in due:
            publish_entry(e, WORK)
            e["status"] = "published"
            e["published_on"] = today.isoformat()
            print(f"Published: {e['article']} (due {e['date']})")
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    QUEUE_JSON.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    return 0

if __name__ == "__main__":
    sys.exit(main())
