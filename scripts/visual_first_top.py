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
"""Visual-first top retrofit for ToolStack guides/comparisons/tools.
Master copy first; caller syncs to repo. No facts invented: intro/KT/meta
text is reused from the page itself; disclosure box retained below pills
(guides/comparisons) or shortened to linked label (tools, as Melius sample).
"""
import re, os, sys, html, glob, json

MASTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '')
PILL = ('padding:7px 14px;border:1px solid var(--border,#d8dee7);border-radius:999px;'
        'font-size:.9rem;font-weight:600;text-decoration:none;color:inherit;background:#fff')
PILL_CTA = ('padding:7px 14px;border-radius:999px;font-size:.9rem;font-weight:700;'
            'text-decoration:none;color:#fff;background:linear-gradient(90deg,#6d28d9,#0891b2)')

def txt(s):
    return html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', s))).strip()

def slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:60]

def first_sentence(t):
    parts = re.split(r'(?<=[.!?])\s+', t)
    return parts[0].strip(), ' '.join(parts[1:]).strip()

def pill_label(h):
    low = h.lower()
    for keys, lab in [(['worth it'], 'Worth it?'), (['pricing', 'cost', 'price'], 'Pricing'),
                      (['pros and cons'], 'Pros & cons'), (['best for', 'who should', 'who is'], 'Best for'),
                      (['frequently asked'], 'FAQ'), (['alternative'], 'Alternatives'),
                      (['verdict', 'bottom line'], 'Verdict'), (['head to head', 'side by side', 'feature by feature'], 'Head to head'),
                      (['quick picks', 'our picks'], 'Quick picks'), (['key features'], 'Key features'),
                      (['before you'], 'Before you pay'), (['what does', 'what is'], 'What it does'),
                      (['sources'], 'Sources')]:
        if any(k in low for k in keys):
            return lab
    return ' '.join(h.split()[:3]).rstrip(':--')

def extract_div(s, start):
    """Return (div_html, end_index) for div starting at start, nesting-aware."""
    depth = 0
    for m in re.finditer(r'<div\b[^>]*>|</div>', s[start:]):
        if m.group(0).startswith('</'):
            depth -= 1
            if depth == 0:
                end = start + m.end()
                return s[start:end], end
        else:
            depth += 1
    raise ValueError('unbalanced div')

def retrofit(path, hero_map=None):
    """hero_map: slug -> new hero rel path (images/...) for composite tools."""
    sec = path.split('/')[-2]
    name = os.path.basename(path)
    s = open(path, encoding='utf-8').read()
    orig = s
    if 'visual-first-top' in s:
        return None, 'already done'
    # ---- band ----
    bm = re.search(r'<div class="page-hero band"><div class="container[^"]*">|<section class="tool-hero"><div class="container">', s)
    if not bm:
        return None, 'no page-hero band'
    # intro + byline inside band
    band_end = s.find('</div></div>', bm.end())
    # tools band has extra nested divs; find section start instead
    if bm.group(0).startswith('<section'):
        sec_start = s.find('</section>', bm.end()) + len('</section>')
    else:
        sec_start = s.find('<section', bm.end())
    band = s[bm.start():sec_start]
    h1m = re.search(r'<h1[^>]*>(.*?)</h1>', band, re.S)
    if not h1m:
        return None, 'no h1 in band'
    h1 = txt(h1m.group(1))
    intro_m = re.search(r'</h1>\s*<p(?![^>]*class="byline")[^>]*>(.*?)</p>', band, re.S) or re.search(r'<p class="tagline">(.*?)</p>', band, re.S)
    intro_full = txt(intro_m.group(1)) if intro_m else ''
    byline = 'By <a href="../author.html">Nuwan Janaka</a> · Founder &amp; Editor' if 'byline' in band else ''
    logo_m = re.search(r'<div class="tool-hero-logo">.*?</div>', band, re.S)
    new_hero = (hero_map or {}).get(name[:-5])
    crumb = {'guides': ('../best-tools.html', 'Guides'),
             'comparisons': ('../comparisons.html', 'Comparisons'),
             'tools': ('../tools.html', 'Tools Directory')}[sec]
    logo_html = ''
    if logo_m and not new_hero:
        logo_html = logo_m.group(0)
    if sec == 'tools':
        new_band = (f'<div class="page-hero band" style="padding:20px 0 18px"><div class="container page-hero-flex" style="gap:18px">'
                    f'<div class="page-hero-text">'
                    f'<nav class="breadcrumb" aria-label="Breadcrumb" style="margin:0;color:#c9d6ea">'
                    f'<a href="../index.html">Home</a> &rsaquo; <a href="{crumb[0]}">{crumb[1]}</a></nav>'
                    f'<h1 style="margin:6px 0 0">{html.escape(h1)}</h1></div>{logo_html}</div></div>\n')
    else:
        new_band = (f'<div class="page-hero band" style="padding:20px 0 18px"><div class="container">'
                    f'<nav class="breadcrumb" aria-label="Breadcrumb" style="margin:0;color:#c9d6ea">'
                    f'<a href="../index.html">Home</a> &rsaquo; <a href="{crumb[0]}">{crumb[1]}</a></nav>'
                    f'<h1 style="margin:6px 0 0">{html.escape(h1)}</h1></div></div>\n')
    s = s[:bm.start()] + new_band + s[sec_start:]

    # ---- capture top pieces in prose ----
    # hero img: figure.tool-shot or img.card-img (first occurrence)
    hero_html = None
    fm = re.search(r'<figure class="tool-shot"[^>]*>.*?</figure>', s, re.S)
    im = re.search(r'<img class="card-img"[^>]*>', s)
    if fm and (not im or fm.start() < im.start()):
        hero_html, hs, he = fm.group(0), fm.start(), fm.end()
    elif im:
        hero_html, hs, he = im.group(0), im.start(), im.end()
    if not hero_html:
        return None, 'no hero image'
    s = s[:hs] + '<!--HERO-SLOT-->' + s[he:]

    # breadcrumb / last-updated / disclosure (first occurrences, top area)
    updated = ''
    um = re.search(r'<p class="last-updated">(.*?)</p>', s, re.S)
    if um:
        updated = txt(um.group(1))
        s = s[:um.start()] + s[um.end():]
    s = re.sub(r'<nav class="breadcrumb" aria-label="Breadcrumb">.*?</nav>', '', s, count=1, flags=re.S)
    disclosure = ''
    dm = re.search(r'<div class="disclosure(?:-box)?">', s)
    if dm and dm.start() < s.find('<!--HERO-SLOT-->') + 4000:
        disclosure, dend = extract_div(s, dm.start())
        s = s[:dm.start()] + s[dend:]

    # ---- Key Takeaways ----
    kt_html = ''
    quick_table = ''
    if sec == 'tools':
        km = re.search(r'<h2[^>]*>Key Takeaways</h2>\s*<div class="facts-row key-takeaways">', s)
        if not km:
            return None, 'no tool facts row'
        facts_div, fend = extract_div(s, s.find('<div class="facts-row', km.start()))
        facts = [(txt(a), b) for a, b in re.findall(
            r'fact-label">([^<]+)</span><span class="fact-value">(.*?)</span>', facts_div, re.S)]
        fdict = {k: txt(v) for k, v in facts}
        official = ''
        for k, v in facts:
            if k.startswith('Official'):
                am = re.search(r'href="([^"]+)"', v)
                if am:
                    official = am.group(1)
        bullets = []
        if 'Free plan' in fdict:
            bullets.append(f"<li><strong>Free plan:</strong> {html.escape(fdict['Free plan'])}</li>")
        if 'Starting paid price' in fdict:
            bullets.append(f"<li><strong>Paid:</strong> {html.escape(fdict['Starting paid price'])}</li>")
        if 'Category' in fdict:
            bullets.append(f"<li><strong>Category:</strong> {html.escape(fdict['Category'])}</li>")
        for k, v in fdict.items():
            if len(bullets) < 3 and k not in ('Free plan', 'Starting paid price', 'Category') and not k.startswith('Official'):
                bullets.append(f"<li><strong>{html.escape(k)}:</strong> {html.escape(v)}</li>")
        kt_html = ('<div class="key-takeaways" style="margin:0 0 18px">\n<h2>Key Takeaways</h2>\n<ul>\n'
                   + '\n'.join(bullets[:3]) + '\n</ul>\n</div>')
        s = s[:km.start()] + '<!--KT-SLOT-->' + s[fend:]
        cta = (official, f'Visit {h1} &rarr;') if official else None
    else:
        km = re.search(r'<div class="key-takeaways">', s)
        if not km:
            return None, 'no key takeaways'
        kt_div, kend = extract_div(s, km.start())
        if 'quick-picks' in kt_div:
            # comparisons / best-of: bullets from table rows, table kept below pills
            rows = re.findall(r'<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td>', kt_div, re.S)
            bullets = []
            for tool, bestfor, price, free in rows[:3]:
                bullets.append(f"<li><strong>{html.escape(txt(tool))}</strong>, {html.escape(txt(price))} · Free plan: {html.escape(txt(free))}</li>")
            intro_p = re.search(r'<p class="section-intro">(.*?)</p>', kt_div, re.S)
            table_m = re.search(r'<table class="quick-picks">.*?</table>', kt_div, re.S)
            quick_table = ('<h2>Quick picks at a glance</h2>\n'
                           + (f'<p class="section-intro">{intro_p.group(1)}</p>\n' if intro_p else '')
                           + (table_m.group(0) if table_m else ''))
            kt_html = ('<div class="key-takeaways" style="margin:0 0 18px">\n<h2>Key Takeaways</h2>\n<ul>\n'
                       + '\n'.join(bullets) + '\n</ul>\n</div>')
        else:
            kt_html = kt_div.replace('<div class="key-takeaways">',
                                     '<div class="key-takeaways" style="margin:0 0 18px">', 1)
        s = s[:km.start()] + '<!--KT-SLOT-->' + s[kend:]
        cta = None
    # guides with quick-picks before KT (best-of): table block stays in body;
    # it will sit below the new top because KT/hero move up. Nothing to do.

    # ---- hero html normalise ----
    if new_hero:
        alt = f"Illustration for {h1} on ToolStack Reviews, with its real logo and pricing hook."
        hero_html = (f'<figure class="tool-shot" style="margin:0"><img src="../{new_hero}" '
                     f'srcset="../{new_hero[:-5]}-480w.webp 480w, ../{new_hero[:-5]}-800w.webp 800w, ../{new_hero} 1600w" '
                     f'sizes="(max-width: 700px) 240px, 778px" alt="{html.escape(alt)}" '
                     f'width="1600" height="900" fetchpriority="high"></figure>')
        # og:image + preload + signup strip -> new hero
        s = re.sub(r'(<meta property="og:image" content="https://thetoolstackreviews\.com/)[^"]+(")',
                   r'\g<1>' + new_hero + r'\g<2>', s, count=1)
        s = re.sub(r'<link rel="preload" as="image"[^>]*>',
                   f'<link rel="preload" as="image" href="../{new_hero}" fetchpriority="high" '
                   f'imagesrcset="../{new_hero[:-5]}-480w.webp 480w, ../{new_hero[:-5]}-800w.webp 800w, ../{new_hero} 1600w" '
                   f'imagesizes="(max-width: 700px) 240px, 778px">', s, count=1)
        # signup strip: first remaining 1305px-sizes img
        s = re.sub(r'(<img src=")[^"]+(" srcset=")[^"]+(" sizes="\(max-width: 700px\) 240px, 1305px")',
                   r'\g<1>../' + new_hero + r'\g<2>../' + new_hero[:-5] + '-480w.webp 480w, ../' + new_hero[:-5] +
                   '-800w.webp 800w, ../' + new_hero + ' 1600w' + r'\g<3>', s, count=1)
    else:
        if hero_html.startswith('<img'):
            hero_html = f'<figure class="tool-shot" style="margin:0">{hero_html}</figure>'
            hero_html = hero_html.replace('class="card-img" ', '')
            hero_html = re.sub(r'\s*style="[^"]*"', '', hero_html)
        else:
            hero_html = re.sub(r'<figure class="tool-shot"[^>]*>', '<figure class="tool-shot" style="margin:0">', hero_html, count=1)
        hero_html = hero_html.replace('sizes="(max-width: 700px) 160px, 346px"',
                                      'sizes="(max-width: 700px) 240px, 778px"')
        if 'fetchpriority' not in hero_html:
            hero_html = hero_html.replace('<img ', '<img fetchpriority="high" ', 1)

    # ---- intro / meta ----
    intro1, intro_rest = first_sentence(intro_full) if intro_full else ('', '')
    if len(intro_full.split()) <= 24:
        intro1, intro_rest = intro_full, ''
    meta_bits = []
    if updated:
        # shorten: "Last updated: 19 December 2026 · Pricing checked ..." -> keep facts, drop label
        u = updated.replace('Last updated: ', 'Updated ')
        u = u.replace("Pricing checked against the vendor's site on this date", 'Pricing checked on the updated date')
        u = u.replace("Pricing checked against the vendor's site on ", 'Pricing checked ')
        meta_bits.append(html.escape(u))
    if byline:
        meta_bits.append(byline)
    if sec == 'tools':
        meta_bits.append('Research-based profile')
    meta_bits.append('<a href="../affiliate-disclosure.html">Affiliate disclosure</a>')
    meta_line = ' · '.join(meta_bits)

    # ---- pills from H2s after KT slot ----
    pills = []
    seen = set()
    body_after = s[s.find('<!--KT-SLOT-->'):]
    for hm in re.finditer(r'<h2([^>]*)>(.*?)</h2>', body_after, re.S):
        htext = txt(hm.group(2))
        if htext.lower() in ('key takeaways',) or 'quick picks' in htext.lower() or 'our picks' in htext.lower():
            continue
        lab = pill_label(htext)
        if lab in seen:
            continue
        seen.add(lab)
        idm = re.search(r'id="([^"]+)"', hm.group(1))
        hid = idm.group(1) if idm else slug(htext)
        pills.append((lab, hid, htext))
        if len(pills) >= 4:
            break
    # add ids where missing (slug match, handles nested tags/entities)
    for lab, hid, htext in pills:
        if re.search(r'id="%s"' % re.escape(hid), s):
            continue
        for hm2 in re.finditer(r'<h2([^>]*)>(.*?)</h2>', s, re.S):
            if slug(txt(hm2.group(2))) == hid and 'id=' not in hm2.group(1):
                s = s[:hm2.start()] + f'<h2 id="{hid}"{hm2.group(1)}>' + hm2.group(2) + '</h2>' + s[hm2.end():]
                break
    pill_html = '<nav aria-label="On this page" style="display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px">\n'
    for lab, hid, _ in pills:
        pill_html += f'<a href="#{hid}" style="{PILL}">{html.escape(lab)}</a>\n'
    if cta:
        pill_html += f'<a href="{cta[0]}" target="_blank" rel="noopener nofollow sponsored" style="{PILL_CTA}">{cta[1]}</a>\n'
    pill_html += '</nav>'

    # best-of guides: quick-picks <section> sits before hero/KT; park it below top
    parked = ''
    qm = re.search(r'<section[^>]*><div class="container">\s*<h2[^>]*>(?:Quick picks|Our picks) at a glance</h2>.*?</table>\s*</div></section>', s, re.S)
    if qm and qm.start() < s.find('<!--HERO-SLOT-->') and qm.start() < s.find('<!--KT-SLOT-->'):
        parked = qm.group(0)
        # unwrap section, keep heading+intro+table
        inner = re.sub(r'^<section[^>]*><div class="container">\s*', '', parked)
        inner = re.sub(r'\s*</div></section>$', '', inner)
        parked = inner + '\n'
        s = s[:qm.start()] + s[qm.end():]
    # ---- assemble top: hero, intro, meta, KT, pills, disclosure, quick table, intro rest ----
    top = '<!-- visual-first-top -->\n' + hero_html + '\n'
    if intro1:
        top += f'<p style="font-size:1.18rem;line-height:1.55;margin:16px 0 8px">{html.escape(intro1)}</p>\n'
    top += f'<p class="last-updated" style="margin:0 0 18px">{meta_line}</p>\n'
    top += kt_html + '\n' + pill_html + '\n'
    if sec != 'tools' and disclosure:
        top += disclosure + '\n'
    if quick_table:
        top += quick_table + '\n'
    if parked:
        top += parked
    if intro_rest:
        top += f'<p>{html.escape(intro_rest)}</p>\n'

    # place top at prose start: replace hero slot if it is before KT slot, else KT slot;
    # remove the other slot
    hs, ks = s.find('<!--HERO-SLOT-->'), s.find('<!--KT-SLOT-->')
    first, second = min(hs, ks), max(hs, ks)
    s = s[:second] + s[second + len('<!--HERO-SLOT-->'):] if s[second:].startswith('<!--HERO-SLOT-->') \
        else s[:second] + s[second + len('<!--KT-SLOT-->'):]
    slot_len = len('<!--HERO-SLOT-->') if s[first:].startswith('<!--HERO-SLOT-->') else len('<!--KT-SLOT-->')
    s = s[:first] + top + s[first + slot_len:]
    # clean empty prose wrappers left by best-of guides (quick picks section):
    # remove a now-empty <h2>Quick picks at a glance</h2> duplicate if quick_table added and another exists later
    if quick_table and s.count('Quick picks at a glance') > 1:
        # remove the later heading+intro+table duplicate? keep table in body instead:
        pass
    if s == orig:
        return None, 'no change'
    return s, 'ok'

if __name__ == '__main__':
    hero_map = {}
    if os.path.exists('/tmp/hero_map.json'):
        hero_map = json.load(open('/tmp/hero_map.json'))
    dry = '--dry' in sys.argv
    patterns = [a for a in sys.argv[1:] if not a.startswith('--')]
    files = []
    for p in patterns:
        files += sorted(glob.glob(MASTER + p))
    done, skipped = [], []
    for f in files:
        try:
            out, why = retrofit(f, hero_map)
        except Exception as e:
            out, why = None, f'ERROR {e}'
        if out:
            done.append(os.path.relpath(f, MASTER))
            if not dry:
                open(f, 'w', encoding='utf-8').write(out)
        else:
            skipped.append((os.path.relpath(f, MASTER), why))
    print(f'done {len(done)} skipped {len(skipped)} dry={dry}')
    for x in skipped:
        print('SKIP', x)
    json.dump({'done': done, 'skipped': skipped}, open('/tmp/retrofit-report.json', 'w'), indent=1)
