#!/usr/bin/env python3
"""Responsive-image (srcset) variants for thetoolstackreviews.com.

Spec (approved sample, 2026-12-19): every hero/card image 1000px wide or
more gets two extra WebP variants next to the original:

    images/<name>-480w.webp   (480px wide, quality 85)
    images/<name>-800w.webp   (800px wide, quality 85)

The original file stays untouched as the largest srcset candidate and as
the plain `src` fallback, and og:image keeps pointing at the full-size
original. Logos, small images and Pinterest pin PNGs are excluded;
signup tiles are included.

Visual-first top (2026-12-19): hook hero first under the slim H1 band,
one intro line, Key Takeaways <=3, pill TOC, see scripts/visual_first_top.py.

Usage when building a new article/tool/guide:
  1. Save the 1600x900 hook as images/<slug>-hook.webp as usual.
  2. Run:  python3 scripts/srcset_variants.py images/<slug>-hook.webp
     (this writes the -480w/-800w variants beside it; add all three
     files to the queue zip under images/ for a queued article).
  3. Put srcset/sizes on the hero <img>, on every card that shows the
     image, and imagesrcset/imagesizes on the hero preload. The exact
     attribute strings are printed by:
         python3 scripts/srcset_variants.py --snippet images/<slug>-hook.webp
     Sizes by slot (measured display widths, 2026-12-19 sample):
       hero / tool profile : (max-width: 700px) 240px, 778px
       hub/homepage card   : (max-width: 700px) 160px, 346px
       150px strip banner  : (max-width: 700px) 240px, 1305px
       signup tile         : (max-width: 700px) 160px, 427px
  4. width/height stay as they are; heroes keep fetchpriority="high",
     below-the-fold cards keep loading="lazy".

`--all` regenerates variants for every eligible image under images/.
Requires Pillow (build-time only; the publish workflow does not run it).
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARIANT_WIDTHS = (480, 800)
QUALITY = 85
MIN_WIDTH = 1000

SIZES = {
    "hero": "(max-width: 700px) 240px, 778px",
    "card": "(max-width: 700px) 160px, 346px",
    "strip": "(max-width: 700px) 240px, 1305px",
    "tile": "(max-width: 700px) 160px, 427px",
}


def eligible(path: Path) -> bool:
    """Hero/card images only: no logos, no pin PNGs, nothing small."""
    parts = path.parts
    if "logos" in parts:
        return False
    if path.name.startswith("pin-") or path.name == "pinterest-profile.png":
        return False
    if path.suffix.lower() not in (".webp", ".jpg", ".jpeg", ".png"):
        return False
    if "-480w." in path.name or "-800w." in path.name:
        return False
    from PIL import Image

    with Image.open(path) as im:
        return im.size[0] >= MIN_WIDTH


def variant_paths(path: Path):
    return [path.with_name(f"{path.stem}-{w}w.webp") for w in VARIANT_WIDTHS]


def make_variants(path: Path):
    """Write the -480w/-800w WebP variants beside `path`. Returns them."""
    from PIL import Image

    out = []
    with Image.open(path) as im:
        im = im.convert("RGB")
        for width, dst in zip(VARIANT_WIDTHS, variant_paths(path)):
            height = round(im.size[1] * width / im.size[0])
            im.resize((width, height), Image.LANCZOS).save(
                dst, "WEBP", quality=QUALITY, method=6
            )
            out.append(dst)
    return out


def srcset_value(src: str, original_width: int) -> str:
    stem, _, _ = src.rpartition(".")
    return (
        f"{stem}-480w.webp 480w, {stem}-800w.webp 800w, "
        f"{src} {original_width}w"
    )


def snippet(src: str, original_width: int, slot: str = "hero") -> str:
    sizes = SIZES[slot]
    return (
        f'src="{src}" srcset="{srcset_value(src, original_width)}" '
        f'sizes="{sizes}"'
    )


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if "--all" in argv:
        targets = sorted(
            p for p in (ROOT / "images").rglob("*") if p.is_file() and eligible(p)
        )
    else:
        targets = [Path(a) if os.path.isabs(a) else ROOT / a for a in args]
    if not targets:
        print(__doc__)
        return 2
    from PIL import Image

    for path in targets:
        if "--snippet" in argv:
            with Image.open(path) as im:
                width = im.size[0]
            rel = path.relative_to(ROOT).as_posix()
            for slot in SIZES:
                print(f"{slot}: {snippet(rel, width, slot)}")
            continue
        if not eligible(path):
            print(f"skip (not eligible): {path}")
            continue
        for dst in make_variants(path):
            print(f"wrote {dst.relative_to(ROOT)} ({dst.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
