#!/usr/bin/env python3
"""Rule 99: signup-card panel must be gradient+logo+HTML text, never a cropped hook-image strip.
Run from site root; replaces any 150px object-fit:cover strip inside the signup card."""
import os,re,glob,html,hashlib
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRIP=re.compile(r'<div style="margin-bottom:16px"><img [^>]*?style="width:100%;height:150px;object-fit:cover[^>]*></div>')
PALETTES={
 'ai-video-audio-content':[('#1e1b4b','#6d28d9','#db2777','#f5d0fe'),('#082f49','#0369a1','#f97316','#bae6fd'),('#3b0764','#9333ea','#ec4899','#f5d0fe')],
 'marketing-seo-growth':[('#082f49','#0369a1','#f97316','#bae6fd'),('#052e16','#15803d','#f59e0b','#bbf7d0'),('#1e3a8a','#2563eb','#06b6d4','#bfdbfe')],
 'ai-coding-web-app-builders':[('#052e16','#065f46','#0f766e','#a7f3d0'),('#111827','#374151','#22c55e','#d1fae5'),('#0f172a','#1d4ed8','#38bdf8','#bfdbfe')],
 'business-workflow-automation':[('#451a03','#b45309','#f59e0b','#fde68a'),('#1e1b4b','#4338ca','#06b6d4','#c7d2fe'),('#052e16','#047857','#84cc16','#d9f99d')],
 'productivity-workspace':[('#312e81','#6366f1','#a855f7','#e0e7ff'),('#082f49','#0891b2','#2dd4bf','#a5f3fc'),('#500724','#be185d','#fb7185','#fecdd3')],
 'startup-ai-tools':[('#052e16','#16a34a','#eab308','#dcfce7'),('#1e3a8a','#3b82f6','#f97316','#dbeafe'),('#3b0764','#7c3aed','#f59e0b','#ede9fe')],
 'ai-dance-photo-animation':[('#500724','#db2777','#a855f7','#fbcfe8'),('#3b0764','#9333ea','#f472b6','#f5d0fe')],
 'reviews-comparisons':[('#111827','#4f46e5','#f59e0b','#e0e7ff'),('#082f49','#0e7490','#f97316','#cffafe')],
}
HOOKS={
 'ai-video-audio-content':['Create with {n}.','Make it move.','Edit. Generate. Publish.','Your next video starts here.'],
 'marketing-seo-growth':['Grow with {n}.','Reach more customers.','Turn clicks into customers.','Market smarter, not harder.'],
 'ai-coding-web-app-builders':['Ship code faster.','Build with {n}.','From idea to app.','Code less. Ship more.'],
 'business-workflow-automation':['Automate the busywork.','Workflows that run themselves.','Save hours every week.','Put {n} to work.'],
 'productivity-workspace':['Get more done.','Organize work with {n}.','Focus on the real work.','Your workspace, upgraded.'],
 'startup-ai-tools':['Build lean. Grow fast.','Start with {n}.','Small team. Big output.','Launch without overspending.'],
 'ai-dance-photo-animation':['Your photo. Your move.','Animate it with {n}.','Make photos dance.'],
 'reviews-comparisons':['Pick your winner.','Compare before you pay.','Two tools. One decision.'],
}
def clean(t): return html.unescape(re.sub(r'\s+',' ',t)).strip()
def page_info(path,text):
    slug=os.path.basename(path)[:-5]
    title=clean(re.search(r'<title>(.*?)</title>',text,re.S).group(1)) if re.search(r'<title>(.*?)</title>',text,re.S) else slug
    name=re.split(r'[:-|]',title)[0].strip()
    name=re.sub(r'\s+(Review|Pricing).*$','',name).strip() or slug.replace('-',' ').title()
    cats=re.findall(r'categories/([a-z0-9-]+)\.html',text)
    cat=cats[0] if cats else 'reviews-comparisons'
    return slug,name,cat
def logo_for(path,slug):
    for ext in ('png','jpg','svg','webp'):
        if os.path.exists(os.path.join(ROOT,'images','logos',f'{slug}.{ext}')):
            return f'../images/logos/{slug}.{ext}'
    return '../favicon.svg'
def panel(path,text):
    slug,name,cat=page_info(path,text)
    h=int(hashlib.md5(slug.encode()).hexdigest(),16)
    pals=PALETTES.get(cat,PALETTES['reviews-comparisons']); a,b,c,soft=pals[h%len(pals)]
    hooks=HOOKS.get(cat,HOOKS['reviews-comparisons']); hook=hooks[h%len(hooks)].format(n=name)
    if path.startswith('comparisons/'):
        hook='Pick your winner.'; label=f'{name.upper()} ON TOOLSTACK REVIEWS'
    elif path.startswith('guides/'):
        label='GUIDE ON TOOLSTACK REVIEWS'
        if len(name)<=34: hook=name if name.endswith('.') else name+'.'
    else:
        label=f'{name.upper()} ON TOOLSTACK REVIEWS'
    logo=logo_for(path,slug) if path.startswith('tools/') else '../favicon.svg'
    alt=f'{name} logo' if path.startswith('tools/') and 'favicon' not in logo else 'ToolStack Reviews'
    return (f'<div style="margin-bottom:16px;background:linear-gradient(120deg,{a},{b} 60%,{c});border-radius:12px;min-height:150px;display:flex;align-items:center;gap:18px;padding:22px;box-sizing:border-box;overflow:visible">'
      f'<span style="background:#fff;border-radius:16px;padding:12px;display:inline-flex;flex:0 0 auto"><img src="{logo}" alt="{html.escape(alt)}" width="64" height="64" loading="lazy" decoding="async" style="width:64px;height:64px;object-fit:contain;display:block"></span>'
      f'<span style="min-width:0"><span style="display:block;font-size:30px;font-weight:900;line-height:1.15;color:#fff">{html.escape(hook)}</span>'
      f'<span style="display:block;margin-top:6px;font-size:13px;font-weight:800;letter-spacing:.08em;color:{soft}">{html.escape(label)}</span></span></div>')
def main():
    changed=[]
    for path in sorted(glob.glob(os.path.join(ROOT,'tools','*.html'))+glob.glob(os.path.join(ROOT,'guides','*.html'))+glob.glob(os.path.join(ROOT,'comparisons','*.html'))+glob.glob(os.path.join(ROOT,'_future','guides','*.html'))+glob.glob(os.path.join(ROOT,'_future','comparisons','*.html'))):
        text=open(path,errors='ignore').read()
        if STRIP.search(text):
            rel=os.path.relpath(path,ROOT)
            new=STRIP.sub(lambda m: panel(rel.replace('_future/',''),text),text)
            open(path,'w').write(new); changed.append(rel)
    print(len(changed)); print('\n'.join(changed))
if __name__=='__main__': main()
