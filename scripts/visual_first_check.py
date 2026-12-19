#!/usr/bin/env python3
# Visual-first standard (master rules 35/36/89/92/93, approved 2026-12-19):
# every new guide/comparison/tool page: slim H1 band with breadcrumb, hook
# hero image FIRST, one intro line, compact meta (updated/pricing-checked/
# disclosure link), Key Takeaways <=3 short bullets, pill TOC, disclosure box
# below pills (guides/comparisons). Title/meta/H1 matched honestly to real
# search words (pricing/alternatives/worth-it where true), title <=65 chars,
# meta <=160. Tool pages with only a generic category photo get a composite
# hook hero (real logo + verified free/price hook + checked date) via
# tool_hook_heroes.py. Run visual_first_check.py before scheduling.
import re, os, glob, json, html, sys
MASTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '')
def check(patterns):
    bad = []
    files = []
    for p in patterns:
        files += sorted(glob.glob(MASTER + p))
    for f in files:
        s = open(f, encoding='utf-8').read()
        rel = os.path.relpath(f, MASTER)
        if 'visual-first-top' not in s and 'melius-hero' not in s:
            bad.append((rel, 'no visual-first marker')); continue
        if s.count('Key Takeaways') != 1:
            bad.append((rel, f"KT count {s.count('Key Takeaways')}"))
        ids = re.findall(r'\bid="([^"]+)"', s)
        dup = [i for i in set(ids) if ids.count(i) > 1]
        if dup:
            bad.append((rel, f'dup ids {dup[:3]}'))
        for a in re.findall(r'href="#([^"]+)"', s):
            if a not in ids:
                bad.append((rel, f'pill anchor missing #{a}'))
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
            try:
                json.loads(m.group(1))
            except Exception as e:
                bad.append((rel, f'jsonld {e}'))
        # internal links (relative .html / images)
        for href in re.findall(r'(?:href|src)="(\.\./[^"#]+)"', s):
            target = os.path.normpath(os.path.join(os.path.dirname(f), href.split('?')[0]))
            # queued guides may link to other queued guides present in master; all should exist
            if not os.path.exists(target):
                bad.append((rel, f'missing {href}'))
        for srcset in re.findall(r'srcset="([^"]+)"', s):
            for part in srcset.split(','):
                u = part.strip().split(' ')[0]
                if u.startswith('../') and not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(f), u))):
                    bad.append((rel, f'missing srcset {u}'))
        if re.search(r'\bwe tested\b|(?<!not a )(?<!not on )hands-on test(?!ing)', s, re.I):
            bad.append((rel, 'banned claim'))
        # top order: hero before KT, and photo-first hero before H1 band
        if s.find('tool-shot') > s.find('Key Takeaways'):
            bad.append((rel, 'hero after KT'))
        if 'photo-first-hero' in s and s.find('photo-first-hero') > s.find('<h1'):
            bad.append((rel, 'photo-first hero after H1'))
    print(f'checked {len(files)} files, problems {len(bad)}')
    for b in bad[:60]:
        print('BAD', b)
    return bad
if __name__ == '__main__':
    check(sys.argv[1:] or ['guides/*.html', 'comparisons/*.html', 'tools/*.html'])
