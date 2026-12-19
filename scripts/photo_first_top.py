#!/usr/bin/env python3
"""Photo-first top (rules 92-94): move the existing distinct hook hero
figure before the slim H1 band. Title/meta/H1 text/schema untouched;
each page keeps its own hero image, alt text and band gradient."""
import re, sys

def transform(s):
    if 'photo-first-hero' in s:
        return s, 'already'
    band = re.search(r'<div class="page-hero band"[^>]*>', s)
    fig = re.search(r'<!-- visual-first-top -->\s*<figure class="tool-shot".*?</figure>', s, re.S)
    if not band or not fig or fig.start() < band.start():
        return s, 'skip-no-band-or-fig'
    figure = fig.group(0)
    # hero is now the LCP image: eager + high priority, no lazy
    figure = figure.replace(' loading="lazy"', '')
    if 'fetchpriority' not in figure:
        figure = figure.replace('<img ', '<img fetchpriority="high" ', 1)
    # remove figure from prose
    s = s[:fig.start()] + s[fig.end():]
    band = re.search(r'<div class="page-hero band"[^>]*>', s)
    # slim the H1 band padding, keep its own gradient/colours
    tag = band.group(0)
    newtag = re.sub(r'padding:\s*\d+px 0 \d+px', 'padding:16px 0 14px', tag)
    s = s[:band.start()] + newtag + s[band.end():]
    band = re.search(r'<div class="page-hero band"[^>]*>', s)
    hero_block = ('<div class="container photo-first-hero" style="padding-top:18px">'
                  + figure + '</div>\n')
    s = s[:band.start()] + hero_block + s[band.start():]
    return s, 'done'

if __name__ == '__main__':
    for path in sys.argv[1:]:
        s = open(path, encoding='utf-8').read()
        out, status = transform(s)
        if out != s:
            open(path, 'w', encoding='utf-8').write(out)
        print(status, path)
