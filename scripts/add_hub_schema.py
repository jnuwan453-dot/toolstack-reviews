#!/usr/bin/env python3
"""Add WebPage + BreadcrumbList JSON-LD to ToolStack hub/utility pages.

- Targets the 15 root pages that had no JSON-LD at the 2026-12-03 audit.
- Inserts two schema blocks immediately before </head>: a WebPage block
  (name/description taken from each page's own live title/meta) and a
  BreadcrumbList (Home -> page), matching the site's existing conventions
  (categories.html carries BreadcrumbList; homepage carries WebSite).
- No ratings, no Review schema — the site is research-based.
- Idempotent: a page whose WebPage @id is already present is skipped.
Prints one line per file.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://thetoolstackreviews.com"

# filename -> (breadcrumb name, WebPage name, description from the page's own meta)
PAGES = {
    "tools.html": ("Tools Directory", "Tools Directory — ToolStack Reviews",
        "Search and filter the ToolStack Reviews directory of AI tools, automation platforms, and SaaS software — with free-plan and free-trial tags for every entry."),
    "best-tools.html": ("Best Tools Guides", "Best Tools Guides — ToolStack Reviews",
        "The best-of guides on the ToolStack Reviews launch list: AI writing tools, image and video generators, freelancer tools, and genuinely useful free AI tools."),
    "comparisons.html": ("Comparisons", "Comparisons — ToolStack Reviews",
        "Head-to-head comparisons on the ToolStack Reviews launch list: ChatGPT vs Claude, Zapier vs Make, Jasper vs Copy.ai, Notion vs ClickUp, Grammarly vs ProWritingAid and more."),
    "tool-finder.html": ("Tool Finder Quiz", "Tool Finder Quiz — ToolStack Reviews",
        "Answer four questions — the job, your team size, your budget, and whether you need automation — and get a short, honest tool shortlist."),
    "cost-calculator.html": ("True Cost Calculator", "True Cost Calculator — ToolStack Reviews",
        "Estimate the real first-year cost of a SaaS subscription: per-seat pricing, add-ons, usage overages, onboarding, and the annual-billing difference."),
    "deals.html": ("Deals & Free Tiers", "Deals & Free Tiers — ToolStack Reviews",
        "Tools with genuinely free plans, plus practical ways small businesses cut SaaS costs: annual billing, free-tier stacking, and startup programs."),
    "shop.html": ("Shop", "Shop — Digital AI Guides | ToolStack Reviews",
        "Practical, research-based PDF guides from ToolStack Reviews: AI starter stacks for small and local businesses, with verified pricing. Secure checkout by Payhip."),
    "about.html": ("About", "About — ToolStack Reviews",
        "What ToolStack Reviews is, who it is for, and how it works."),
    "review-methodology.html": ("Review Methodology", "Review Methodology — ToolStack Reviews",
        "How ToolStack Reviews selects, researches, assesses, and updates its reviews."),
    "contact.html": ("Contact", "Contact — ToolStack Reviews",
        "How to contact ToolStack Reviews."),
    "affiliate-disclosure.html": ("Affiliate Disclosure", "Affiliate Disclosure — ToolStack Reviews",
        "How ToolStack Reviews earns money from affiliate links, and why verdicts are never bought."),
    "privacy.html": ("Privacy Policy", "Privacy Policy — ToolStack Reviews",
        "Privacy Policy for ToolStack Reviews."),
    "terms.html": ("Terms of Use", "Terms of Use — ToolStack Reviews",
        "Terms of Use for ToolStack Reviews."),
    "submit.html": ("Submit a Tool", "Submit a Tool — ToolStack Reviews",
        "Built an AI tool, automation platform, or SaaS product? Submit it to ToolStack Reviews for a research-based listing."),
    "advertise.html": ("Advertise / Feature Your Tool", "Advertise / Feature Your Tool — ToolStack Reviews",
        "Want more visibility for your AI tool? Ask about featured placements on ToolStack Reviews — always labelled Sponsored, and never tied to our reviews or rankings."),
}

TEMPLATE = """
<script type="application/ld+json">
{{
  "@context": "https://schema.org",
  "@type": "WebPage",
  "@id": "{url}",
  "url": "{url}",
  "name": "{name}",
  "description": "{desc}",
  "isPartOf": {{
    "@type": "WebSite",
    "name": "ToolStack Reviews",
    "url": "{site}/"
  }}
}}
</script>
<script type="application/ld+json">
{{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {{"@type": "ListItem", "position": 1, "name": "Home", "item": "{site}/"}},
    {{"@type": "ListItem", "position": 2, "name": "{crumb}", "item": "{url}"}}
  ]
}}
</script>
"""


def main():
    changed = skipped = failed = 0
    for fname, (crumb, name, desc) in sorted(PAGES.items()):
        path = os.path.join(ROOT, fname)
        if not os.path.exists(path):
            print(f"FAIL (missing file): {fname}")
            failed += 1
            continue
        with open(path, encoding="utf-8") as f:
            html = f.read()
        url = f"{SITE}/{fname}"
        if f'"@id": "{url}"' in html:
            print(f"skip (schema already): {fname}")
            skipped += 1
            continue
        idx = html.lower().find("</head>")
        if idx == -1:
            print(f"FAIL (no </head>): {fname}")
            failed += 1
            continue
        block = TEMPLATE.format(url=url, name=name, desc=desc, crumb=crumb, site=SITE)
        html = html[:idx] + block + html[idx:]
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"inserted: {fname}")
        changed += 1
    print(f"done: {changed} changed, {skipped} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
