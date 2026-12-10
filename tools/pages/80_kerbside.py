"""/kerbside/: the KERBSIDE preset pack's landing page (10 Dec 2026), in the Pit board brand.

Body, CSS and images are generated in the LUT repo (product/kerbside/pitboard/build_v3_site.py) into tools/kerbside/
and site/images/kerbside/. Every before is the same photo after clean-up with colour and tone reset; every after is the
KERBSIDE look plus finishing. No price on this page: the buy links go to Gumroad, which always shows the live price.
"""
import html, json
from pathlib import Path

T = Path(__file__).resolve().parents[1]
DATA = json.loads((T / "kerbside/data.json").read_text())
URL = "https://davidslv.photography"

PATH = "/kerbside/"
NAV_NAME = "KERBSIDE"
TITLE = "KERBSIDE: Lightroom Presets for Car Photography | David Silva"
OG_TITLE = "KERBSIDE · Lightroom presets for car photos, before and after"
DESC = ("26 Lightroom presets for car photography, built around the light you shoot in. See every look "
        "before and after on real car meet photos. By David Silva.")
HERO_TITLE = "KERBSIDE"
GALLERY_NAME = "KERBSIDE presets: before and after on real car photos"
OG_IMAGE = "og-kerbside.jpg"
OG_ALT = "Black Porsche Boxster at sunset, edited with the KERBSIDE B02 Dusk Glow look"
PHOTOS = {}
SEQUENCE = []


def extra_jsonld(meta):
    lic = {"creator": {"@id": f"{URL}/#david"}, "creditText": "David Silva", "copyrightNotice": "© David Silva",
           "license": f"{URL}/terms/", "acquireLicensePage": f"{URL}/#contact"}
    imgs = [{"@type": "ImageObject", "contentUrl": URL + i["after"], "caption": i["alt"] + ", edited with KERBSIDE", **lic}
            for i in DATA["images"]]
    hero = {"@type": "ImageObject", "@id": f"{URL}{PATH}#hero", "contentUrl": URL + DATA["hero_url"],
            "caption": "Black Porsche Boxster at sunset, edited with the KERBSIDE B02 Dusk Glow look",
            "width": DATA["hero"]["w"], "height": DATA["hero"]["h"], **lic}
    return [hero, {"@id": f"{URL}{PATH}#page", "primaryImageOfPage": {"@id": f"{URL}{PATH}#hero"}}, {"@type": "ImageGallery", "@id": f"{URL}{PATH}#gallery", "name": GALLERY_NAME, "url": f"{URL}{PATH}",
             "about": {"@type": "CreativeWork", "name": "KERBSIDE", "description": "Lightroom presets for car photography by David Silva",
                       "creator": {"@id": f"{URL}/#david"}, "url": DATA["gumroad"]},
             "associatedMedia": imgs},
            {"@type": "FAQPage", "@id": f"{URL}{PATH}#faq", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in DATA["faq"]]}]


def sitemap_images():
    return [URL + i["after"] for i in DATA["images"]]


def render_page(meta, site):
    body = (T / "kerbside/body.html").read_text()
    css = (T / "fonts-barlow.css").read_text() + (T / "kerbside/kerbside.css").read_text()
    nav = "".join(f'<a href="{h}">{html.escape(n)}</a>' for n, h in site["nav"])
    top = ('<a class="skip" href="#g-day">Skip to the looks</a><div class="ks-top"><a class="home" href="/">David Silva</a>'
           '<nav aria-label="Main"><a href="/sunday/">Book</a><a href="/guides/">Guides</a><a href="/services/">Services</a>'
           f'<a href="{DATA["gumroad"]}">Get KERBSIDE</a></nav></div>')
    foot = (f'<footer class="ks-foot"><div class="wrap"><nav aria-label="Footer">{nav}</nav>'
            f'<p>All photographs © David Silva. Please ask before using them. <a href="/terms/">Terms of sale</a> · <a href="/privacy/">Privacy</a></p>'
            f'<p>{html.escape(site["legal"])}</p></div></footer>')
    js = """<script>
document.documentElement.classList.add('js');
(function(){var bg=document.querySelector('.hero .bg'),r=bg&&bg.querySelector('.cmp'),h=bg&&bg.querySelector('.handle');if(!r)return;
r.hidden=false;h.hidden=false;var set=function(){bg.style.setProperty('--x',r.value+'%')};r.addEventListener('input',set);set();})();
</script>"""
    return (f'<!doctype html>\n<html lang="en-GB">\n<head>\n{site["head"]}'
            f'<link rel="preload" as="font" type="font/woff2" href="/fonts/BarlowCondensed-800.woff2" crossorigin>\n'
            f'<style>{css}</style>\n</head>\n<body>\n{top}\n{body}\n{foot}\n{js}\n</body>\n</html>\n')
