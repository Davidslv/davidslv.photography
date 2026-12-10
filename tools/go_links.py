"""Tagged short links: davidslv.photography/go/<name>/?s=<source> logs one anonymous click (same site-stats Worker,
path /go/<name>/, ref = the source tag) and forwards to the shop. Not indexed, not in the sitemap. 8 Dec 2026.

    tools/.venv/bin/python tools/go_links.py      # writes site/go/*/index.html

Use them in DMs, Stories, the bio and emails, e.g. /go/book/?s=dm, /go/kerbside/?s=fieldguide, /go/hardcover/?s=story.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINKS = {
    "book": "https://davidslv.gumroad.com/l/it-started-on-a-sunday",
    "hardcover": "https://buy.stripe.com/cNiaEQdKGgzY93LcjJb3q00",
    "kerbside": "https://davidslv.photography/kerbside/",   # the landing page, not Gumroad (10 Dec 2026)
    "last-roll": "https://davidslv.gumroad.com/l/last-roll",
}

PAGE = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>David Silva</title>
<link rel="canonical" href="{dest}"><meta http-equiv="refresh" content="2;url={dest}"></head>
<body style="font-family:system-ui,sans-serif;background:#f4f1ea;color:#1b1916;padding:24px">
<p>Taking you there… <a href="{dest}">continue</a></p>
<script>
(() => {{
  const dest = {dest_js};
  const go = () => location.replace(dest);
  try {{
    const q = new URLSearchParams(location.search);
    const skip = navigator.webdriver || navigator.globalPrivacyControl || navigator.doNotTrack === "1"
      || !/(^|\\.)davidslv\\.photography$/.test(location.hostname) || localStorage.getItem("dsp_notrack") === "1";
    if (!skip) {{
      const pv = (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36)).replace(/-/g, "").slice(0, 32);
      const w = innerWidth, device = w < 720 ? "phone" : matchMedia("(pointer: coarse)").matches ? "tablet" : "desktop";
      let ref = (q.get("s") || q.get("utm_source") || "").slice(0, 40);
      if (!ref && document.referrer) {{ try {{ ref = new URL(document.referrer).hostname.replace(/^www\\./, ""); }} catch (e) {{}} }}
      const body = JSON.stringify({{ pv, seq: 1, path: location.pathname, ref, device, vw: w, scroll: 100, ended: 1, secs: 0,
        last_photo: null, photos: {{}}, clicks: {{ ["go:{name}"]: 1 }} }});
      navigator.sendBeacon("https://site-stats.davidslv-london.workers.dev/e", new Blob([body], {{ type: "text/plain" }}));
    }}
  }} catch (e) {{}}
  setTimeout(go, 150);
}})();
</script></body></html>
"""

for name, dest in LINKS.items():
    d = ROOT / "site/go" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(PAGE.format(dest=dest, dest_js=repr(dest).replace("'", '"'), name=name))
    print(f"/go/{name}/ -> {dest}")
