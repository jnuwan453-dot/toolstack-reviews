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
"""Composite hook heroes for tool pages using generic category photos.
Real logo pill + verified free/price hook from the page's own facts +
pricing-checked date from the page. Background = its category image,
darkened. No invented facts."""
import re, os, html, glob, json, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

MASTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '')
GENERIC = ('tax-', 'cat-', 'guide-')
FONTS = ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
         '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf']

def font(sz):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()

def txt(s):
    return html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', s))).strip()

def short_price(val):
    monthly = [float(x.replace(',', '')) for x in re.findall(r'\$([\d,]+(?:\.\d+)?)\s*(?:/month|/user/month|/seat/month|/member/month|/channel/month|/person/month|/agent/month|per (?:user|member|seat)/month|/month billed)', val, re.I)]
    monthly = [x for x in monthly if x >= 1]
    if monthly:
        amt = min(monthly)
        return f"FROM ${amt:g}/MO"
    m = re.search(r'\$\s?[\d,]+(?:\.\d+)?', val)
    if m and float(m.group(0).replace('$', '').replace(',', '')) < 1:
        return None
    if not m:
        return None
    amt = m.group(0).replace(' ', '')
    tail = val[m.end():m.end()+40].lower()
    if re.match(r'\s*(/year|per year|/yr)', tail):
        per = '/YR'
    elif re.match(r'\s*(/month|per month|/mo\b|/user|/seat|/member|/channel|/collaborator)', tail) or 'month' in tail[:25]:
        per = '/MO'
    else:
        per = ''
    return f'FROM {amt}{per}'

def checked_date(s):
    m = re.search(r'[Pp]ricing checked[^<.]*?(\d{1,2} \w+ 2026|\w+ 2026)', txt(s))
    if m:
        return m.group(1)
    m = re.search(r'Last updated:?\s*(?:<time[^>]*>)?([^<·]+)', s)
    return txt(m.group(1)) if m else ''

def build(path):
    s = open(path, encoding='utf-8').read()
    slug = os.path.basename(path)[:-5]
    hm = re.search(r'<figure class="tool-shot"><img src="\.\./images/([^"]+)"', s)
    if not hm or not os.path.basename(hm.group(1)).startswith(GENERIC):
        return None
    bg_path = MASTER + 'images/' + hm.group(1)
    h1 = txt(re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S).group(1))
    facts = {txt(a): txt(b) for a, b in re.findall(
        r'fact-label">([^<]+)</span><span class="fact-value">(.*?)</span>', s, re.S)}
    free = facts.get('Free plan', '')
    has_free = bool(free) and not re.match(r'(no\b|none|not\b|paid only)', free, re.I) and not re.search(r'trial only|one-time trial|see the vendor|free credit to start|limited free use', free, re.I)
    price = short_price(facts.get('Starting paid price', ''))
    if has_free and price:
        hook = f'FREE PLAN · {price}'
    elif has_free:
        hook = 'FREE PLAN'
    elif price:
        hook = price
    else:
        hook = 'PRICING, PROS & CONS'
    category = facts.get('Category', '')
    date = checked_date(s)
    logo_m = re.search(r'tool-hero-logo"><img src="\.\./images/logos/([^"]+)"', s)
    # canvas
    bg = Image.open(bg_path).convert('RGB').resize((1600, 900))
    bg = bg.filter(ImageFilter.GaussianBlur(16))
    bg = ImageEnhance.Brightness(bg).enhance(0.42)
    d = ImageDraw.Draw(bg, 'RGBA')
    d.rectangle([0, 0, 1600, 900], fill=(8, 12, 32, 120))
    # logo pill top-left
    x, y = 72, 64
    if logo_m and not logo_m.group(1).endswith('.svg'):
        try:
            logo = Image.open(MASTER + 'images/logos/' + logo_m.group(1)).convert('RGBA')
            logo.thumbnail((360, 110))
            pw, ph = logo.width + 44, max(logo.height + 36, 92)
            d.rounded_rectangle([x, y, x + pw, y + ph], 24, fill=(255, 255, 255, 245))
            bg.paste(logo, (x + 22, y + (ph - logo.height) // 2), logo)
            y += ph + 36
        except Exception:
            pass
    # kicker
    kick = ('TOOLSTACK REVIEWS' + (f' · {category.upper()}' if category else ''))[:64]
    d.text((76, y), kick, font=font(30), fill=(251, 191, 36))
    y += 58
    # hook, wrap to 2 lines max
    words, lines, cur = hook.split(), [], ''
    for w in words:
        if d.textlength((cur + ' ' + w).strip(), font=font(104)) > 1380 and cur:
            lines.append(cur); cur = w
        else:
            cur = (cur + ' ' + w).strip()
    lines.append(cur)
    for ln in lines[:2]:
        d.text((72, y), ln, font=font(104), fill=(255, 255, 255))
        y += 118
    # name + date
    sub = h1 + (f' · Pricing checked {date}' if date and price else '')
    d.text((76, y + 6), sub[:78], font=font(38), fill=(219, 234, 254))
    out = f'images/{slug}-hero.webp'
    bg.save(MASTER + out, 'WEBP', quality=86, method=6)
    for w in (480, 800):
        bg.resize((w, w * 9 // 16), Image.LANCZOS).save(
            MASTER + f'images/{slug}-hero-{w}w.webp', 'WEBP', quality=85, method=6)
    return out

if __name__ == '__main__':
    targets = sys.argv[1:] or sorted(glob.glob(MASTER + 'tools/*.html'))
    hero_map = {}
    if os.path.exists('/tmp/hero_map.json'):
        hero_map = json.load(open('/tmp/hero_map.json'))
    for t in targets:
        p = t if os.path.isabs(t) else MASTER + t
        r = build(p)
        if r:
            hero_map[os.path.basename(p)[:-5]] = r
            print(os.path.basename(p), '->', r)
    json.dump(hero_map, open('/tmp/hero_map.json', 'w'), indent=1)
    print('total heroes', len(hero_map))
