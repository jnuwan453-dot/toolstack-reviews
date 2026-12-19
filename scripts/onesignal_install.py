#!/usr/bin/env python3
"""Inject/repair the OneSignal web-push SDK snippet in every HTML page
(idempotent) and write OneSignalSDKWorker.js at the site root. Usage:
  python3 onesignal_install.py <site_root> <app_id>

The snippet carries the approved prompt delay (2026-12-19): official
OneSignal Web SDK v16 promptOptions slidedown delay — auto-prompt from
the 2nd pageview after a 20s wait. Init options apply to Custom Code
Setup; a dashboard-configured (Typical Site) prompt keeps its
dashboard delay instead. Pages that already have the SDK script but
no init call (or a wrong appId, or an init without the delay) are
repaired, not skipped.
"""
import os, re, sys

root, app_id = sys.argv[1], sys.argv[2]
INIT = (
    'OneSignal.init({\n'
    f'      appId: "{app_id}",\n'
    '      promptOptions: { slidedown: { prompts: [{ type: "push", '
    'autoPrompt: true, delay: { pageViews: 2, timeDelay: 20 } }] } },\n'
    '    });')
INIT_SCRIPT = (
    '<script>\n'
    '  window.OneSignalDeferred = window.OneSignalDeferred || [];\n'
    '  OneSignalDeferred.push(async function(OneSignal) {\n'
    f'    await {INIT}\n'
    '  });\n</script>\n')
SNIPPET = (
    '<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>\n'
    + INIT_SCRIPT)
WORKER = 'importScripts("https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js");\n'

changed = skipped = 0
for dirpath, _dirs, files in os.walk(root):
    if ".git" in dirpath or "queue" in dirpath:
        continue
    for fn in files:
        if not fn.endswith(".html"):
            continue
        path = os.path.join(dirpath, fn)
        with open(path, encoding="utf-8", errors="ignore") as f:
            html = f.read()
        original = html
        # Wrong appId seen in the wild (110c... for 108c...): normalise.
        html = re.sub(r'OneSignal\.init\(\{\s*appId: "[^"]+"',
                      f'OneSignal.init({{ appId: "{app_id}"', html, count=1)
        if "OneSignal.init" in html:
            if "timeDelay" not in html:
                html = re.sub(r'OneSignal\.init\(\{.*?\}\);', INIT, html,
                              count=1, flags=re.S)
        elif "OneSignalSDK.page.js" in html:
            html = re.sub(
                r'(<script src="https://cdn\.onesignal\.com/sdks/web/v16/'
                r'OneSignalSDK\.page\.js" defer></script>\n)',
                r'\1' + INIT_SCRIPT, html, count=1)
        elif "</head>" in html:
            html = html.replace("</head>", SNIPPET + "</head>", 1)
        if html != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            changed += 1
        else:
            skipped += 1

with open(os.path.join(root, "OneSignalSDKWorker.js"), "w", encoding="utf-8") as f:
    f.write(WORKER)
print(f"injected/repaired: {changed}, skipped: {skipped}, worker file written")
