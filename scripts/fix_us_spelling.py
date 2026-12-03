#!/usr/bin/env python3
"""Convert British spellings to US spellings in all site HTML files.

Word-boundary, case-preserving replacements of a curated word list.
Only .html files are touched. 'analyses' (plural noun) is deliberately
NOT in the map — it is spelled the same in US English.
Prints a per-file report and totals.
"""
import os
import re
import sys

MAP = {
    "licence": "license", "licences": "licenses",
    "colour": "color", "colours": "colors", "coloured": "colored",
    "colouring": "coloring",
    "organise": "organize", "organised": "organized",
    "organises": "organizes", "organising": "organizing",
    "organisation": "organization", "organisations": "organizations",
    "behaviour": "behavior", "behaviours": "behaviors",
    "programme": "program", "programmes": "programs",
    "centre": "center", "centres": "centers",
    "summarise": "summarize", "summarised": "summarized",
    "summarises": "summarizes", "summarising": "summarizing",
    "analyse": "analyze", "analysed": "analyzed", "analysing": "analyzing",
    "labelled": "labeled", "labelling": "labeling",
    "catalogue": "catalog", "catalogues": "catalogs",
    "monetised": "monetized", "monetising": "monetizing",
    "personalised": "personalized",
    "specialises": "specializes", "specialised": "specialized",
    "standardising": "standardizing",
    "prioritise": "prioritize",
    "favour": "favor", "labour": "labor",
    "customisation": "customization", "localisation": "localization",
    "optimisation": "optimization", "personalisation": "personalization",
    "centralised": "centralized", "digitising": "digitizing",
    "localising": "localizing", "robotising": "robotizing",
}

PAT = re.compile(r"\b(" + "|".join(sorted(MAP, key=len, reverse=True)) + r")\b",
                 re.IGNORECASE)


def convert(word: str) -> str:
    us = MAP[word.lower()]
    if word.isupper():
        return us.upper()
    if word[:1].isupper():
        return us.capitalize()
    return us


def main(root: str) -> int:
    total = 0
    changed_files = 0
    for dirpath, dirnames, filenames in os.walk(root):
        if ".git" in dirpath:
            continue
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in sorted(filenames):
            if not name.endswith(".html"):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as fh:
                html = fh.read()
            new, n = PAT.subn(lambda m: convert(m.group(0)), html)
            if n:
                changed_files += 1
                total += n
                print(f"{os.path.relpath(path, root)}: {n}")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(new)
    print(f"TOTAL: {total} replacements in {changed_files} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
