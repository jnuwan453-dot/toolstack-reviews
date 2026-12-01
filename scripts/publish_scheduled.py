#!/usr/bin/env python3
"""Publish scheduled articles for thetoolstackreviews.com.
Reads queue/queue.json. Payloads live in queue/toolstack-queue.zip.
Each entry whose date is today or earlier (Asia/Colombo) and whose
status is queued gets published: article copied to its guides/ or
comparisons/ path, staged cumulative sitemap.xml replaces the root
sitemap.xml, staged hub page replaces the root hub page, hero image
copied to images/, entry marked published in queue/queue.json.
Idempotent. For testing, set PUBLISH_DATE=YYYY-MM-DD.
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
WORK = QUEUE_DIR / "_work"
def main() -> int:
    override = os.environ.get("PUBLISH_DATE")
    today = date.fromisoformat(override) if override else today_local()
    print(f"Publish check for Colombo date: {today.isoformat()}")
    entries = json.loads(QUEUE_JSON.read_text(encoding="utf-8"))
    due = [e for e in entries if e.get("status") == "queued" and e["date"] <= today.isoformat()]
    if not due:
        print("Nothing due. No changes.")
        return 0
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    with zipfile.ZipFile(QUEUE_ZIP) as z:
        z.extractall(WORK)
    changed = False
    for e in due:
        folder = WORK / e["folder"]
        src = folder / e["article_file"]
        dst = ROOT / e["article"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
        shutil.copy(folder / "sitemap.xml", ROOT / "sitemap.xml")
        shutil.copy(folder / e["hub"], ROOT / e["hub"])
        img_src = WORK / "images" / e["image"]
        img_dst = ROOT / "images" / e["image"]
        img_dst.parent.mkdir(parents=True, exist_ok=True)
        if img_src.exists():
            shutil.copy(img_src, img_dst)
        else:
            print(f"WARNING: hero image missing from payload: {e['image']}")
        e["status"] = "published"
        e["published_on"] = today.isoformat()
        changed = True
        print(f"Published: {e['article']} (due {e['date']})")
    if changed:
        QUEUE_JSON.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(WORK, ignore_errors=True)
    return 0
if __name__ == "__main__":
    sys.exit(main())
