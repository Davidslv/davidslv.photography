"""Build davidslv.photography into site/ from David's full-resolution files on the NAS.

  tools/run.sh          # images + HTML for every page (needs the NAS mounted)
  tools/run.sh --html   # HTML only, reuse site/images

Design: proposal F, locked by David on 10 Oct 2026 (source in ~/projects/photography/web/concepts).
Pages are rendered here as static HTML, so search engines and link previews see everything without
running JavaScript. The only script is the drift on photo pairs.

Images: AVIF with a JPEG fallback, 640/1200/2400 px wide, never upscaled. Every JPEG carries IPTC/XMP
creator, credit and copyright; each page has schema.org data so Google Images can show the credit.

Pages live in tools/pages/*.py. Each defines PHOTOS, SEQUENCE and the page's own text.
"""
import hashlib
import html
import importlib.util
import json
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
IMG = SITE / "images"
URL = "https://davidslv.photography"
NAME, EMAIL, IG = "David Silva", "hello@davidslv.photography", "https://www.instagram.com/davidslv.photography/"
PORTRAIT = Path(__file__).resolve().parent / "assets/david-silva-portrait.jpg"
WIDTHS = (640, 1200)  # plus the cap below
CAP_COLUMN, CAP_WIDE = 1600, 2000  # David, 10 Oct 2026: keep web copies too small for a quality large print
E = html.escape
SERIES = [("London", "/london/"), ("Sunday", "/sunday/"), ("McLaren", "/mclaren/"), ("Ericeira", "/ericeira/"), ("Blackbushe", "/blackbushe/"), ("Sicily", "/sicily/"), ("Cayman", "/cayman/")]
NAV = SERIES + [("Services", "/services/"), ("Guides", "/guides/"), ("KERBSIDE presets", "/kerbside/"), ("About", "/#about"), ("Contact", "/#contact")]   # flat list: footer and the Cayman page menu


def load_pages():
    pages = []
    for f in sorted((ROOT / "tools/pages").glob("*.py")):
        spec = importlib.util.spec_from_file_location(f.stem, f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        pages.append(mod)
    return pages


PAGES = load_pages()
PHOTOS = {k: v for p in PAGES for k, v in p.PHOTOS.items()}


# ---------- images ----------
def load(key):
    ph = PHOTOS[key]
    if ph.get("grade") == "altore" or str(ph["src"]).upper().endswith(".NEF"):  # NEF: the camera's own render inside the raw
        sys.path.insert(0, str(ROOT / "tools/grades"))
        from altore import develop
        im = Image.fromarray((np.clip(develop(ph["src"], 3000), 0, 1) * 255 + .5).astype(np.uint8))
    else:
        im = ImageOps.exif_transpose(Image.open(ph["src"])).convert("RGB")
    if ph.get("rotate"):  # degrees, counter-clockwise; small angles level a horizon, cropping to the same aspect
        import math
        w, h = im.size
        t = math.radians(abs(ph["rotate"]) % 180)
        c, sn = abs(math.cos(t)), abs(math.sin(t))
        a = ph.get("aspect", w / h)  # a wider aspect keeps more width after levelling
        hh = min(w / (a * c + sn), h / (a * sn + c))
        im = im.rotate(ph["rotate"], resample=Image.BICUBIC)
        cw, ch = round(hh * a), round(hh)
        im = im.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch))
    if ph.get("crop"):  # fractions of width/height: (left, top, right, bottom)
        l, t, r, b = ph["crop"]
        im = im.crop((round(l * im.width), round(t * im.height), round(r * im.width), round(b * im.height)))
    if ph.get("grade") == "papaya":
        sys.path.insert(0, str(ROOT / "tools/grades"))
        from papaya import grade
        im = grade(im, keep=ph.get("keep", 0.45), red=ph.get("red", 0))
    elif ph.get("grade") == "atlantic":
        sys.path.insert(0, str(ROOT / "tools/grades"))
        from atlantic import grade as atlantic
        im = atlantic(im, ev=ph.get("ev", 0.0), shadows=ph.get("shadows", 0.0))
    elif ph.get("grade") == "altore":
        sys.path.insert(0, str(ROOT / "tools/grades"))
        from altore import grade as altore
        im = altore(np.asarray(im, np.float32) / 255, ph.get("look", "gentle"), ev=ph.get("ev", 0.0))
    elif ph.get("grade") == "cine":
        sys.path.insert(0, str(ROOT / "tools/grades"))
        from atlantic import cine
        im = cine(im, ev=ph.get("ev", 0.0), shadows=ph.get("shadows", 0.0))
    if ph.get("lift"):
        a = np.asarray(im, np.float32) / 255
        lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * 2 ** ph["lift"]
        s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.clip(lin, 0, 1) ** (1 / 2.4) - 0.055)
        im = Image.fromarray((np.clip(s, 0, 1) * 255 + .5).astype(np.uint8))
    return im


def slug(key):
    words = "".join(c if c.isalnum() else " " for c in PHOTOS[key]["alt"].lower()).split()[:6]
    return f"{key}-" + "-".join(words)


def cap(key):
    wide = any(s[0] in ("hero", "wide") and key in s[1:] for page in PAGES for s in page.SEQUENCE)
    return CAP_WIDE if wide else CAP_COLUMN


def hashed(path):
    """Rename a written file to include a short content hash, so it can be cached for a year (immutable)."""
    path = Path(path)
    h = hashlib.sha1(path.read_bytes()).hexdigest()[:10]
    new = path.with_name(f"{path.stem}.{h}{path.suffix}")
    path.replace(new)
    return new.name


def export_one(key):
    im = load(key)
    out, names = [], {}
    for target in WIDTHS + (cap(key),):
        w = min(target, im.width)
        if out and w == out[-1]:
            break
        v = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        base = IMG / f"{slug(key)}-{w}"
        v.save(f"{base}.jpg", quality=82, optimize=True, progressive=True)
        v.save(f"{base}.avif", quality=60, speed=6)
        out.append(w)
        names[w] = {"jpg": str(base) + ".jpg", "avif": str(base) + ".avif"}
    return key, im.width, im.height, out, names


def tag_jpegs(files):
    """Embed creator, credit and copyright in these JPEGs (IPTC + XMP), the fields Google Images reads."""
    year = date.today().year
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-P",
                    f"-XMP-dc:Creator={NAME}", f"-IPTC:By-line={NAME}",
                    f"-XMP-photoshop:Credit={NAME}", f"-IPTC:Credit={NAME}",
                    f"-XMP-dc:Rights=© {year} {NAME}. All rights reserved.", f"-IPTC:CopyrightNotice=© {year} {NAME}",
                    f"-EXIF:Copyright=© {year} {NAME}", f"-XMP-xmpRights:WebStatement={URL}/#contact",
                    f"-XMP-plus:LicensorURL={URL}/#contact", *map(str, files)], check=True)


def og_image(key, out, top_frac=0.22):
    im = load(key)
    w, h = im.size
    th = round(w * 630 / 1200)
    top = int((h - th) * top_frac)
    im.crop((0, top, w, top + th)).resize((1200, 630), Image.LANCZOS).save(SITE / out, quality=84, optimize=True)


# ---------- HTML pieces ----------
def src(key, meta, w, fmt):
    return "/images/" + meta[key][3][str(w)][fmt]


def picture(key, meta, sizes, eager=False):
    w, h, ws, _ = meta[key]
    avif = ", ".join(f"{src(key, meta, x, 'avif')} {x}w" for x in ws)
    jpg = ", ".join(f"{src(key, meta, x, 'jpg')} {x}w" for x in ws)
    load_attr = 'fetchpriority="high" decoding="async"' if eager else 'loading="lazy" decoding="async"'
    return (f'<picture><source type="image/avif" srcset="{avif}" sizes="{sizes}">'
            f'<img src="{src(key, meta, ws[0], "jpg")}" srcset="{jpg}" sizes="{sizes}" '
            f'width="{w}" height="{h}" alt="{E(PHOTOS[key]["alt"])}" {load_attr}></picture>')


def fig(key, meta, sizes):
    ph = PHOTOS[key]
    bits = []
    if ph.get("show_time"):
        bits.append(f'<time class="t" datetime="{ph["taken"]}">{ph["taken"][11:16]}</time>')
    if ph.get("cap"):
        bits.append(f"<span>{E(ph['cap'])}</span>")
    fc = f'<figcaption class="lbl">{"".join(bits)}</figcaption>' if bits else ""
    return f"<figure>{picture(key, meta, sizes)}{fc}</figure>"


PRINT_SIZES = {
    "left": "(max-width:720px) 100vw, min(66vw, 900px)", "right": "(max-width:720px) 100vw, min(52vw, 720px)",
    "right-small": "(max-width:720px) 78vw, min(37vw, 480px)", "centre": "(max-width:720px) 100vw, min(48vw, 640px)",
    "centre-large": "(max-width:720px) 100vw, min(61vw, 820px)", "centre-small": "(max-width:720px) 78vw, min(31vw, 420px)",
}
PAIR_SIZES = "(max-width:720px) 46vw, min(44vw, 560px)"


def sequence_html(page, meta):
    out = []
    for s in page.SEQUENCE:
        k = s[0]
        if k == "hero":
            out.append(f'<section class="hero">{picture(s[1], meta, "100vw", eager=True)}'
                       f'<div class="words"><p class="lbl">{E(page.HERO_LABEL)}</p><h1>{E(page.HERO_TITLE)}</h1>{getattr(page, "HERO_EXTRA", "")}</div></section>'
                       '<main id="work">')
        elif k == "part":
            out.append(f'<section class="block part"><p class="lbl">{s[1]}</p><h2>{E(s[2])}</h2>{f'<p class="sub">{E(s[3])}</p>' if s[3] else ''}</section>')
        elif k == "html":   # a page's own block, e.g. the book offer between parts on /sunday/
            out.append(s[1])
        elif k == "line":
            out.append(f'<section class="block line"><p>{E(s[1])}</p></section>')
        elif k == "wide":
            out.append(f'<section class="block wide">{fig(s[1], meta, "100vw")}</section>')
        elif k == "print":
            out.append(f'<section class="block"><div class="print {s[2]}">{fig(s[1], meta, PRINT_SIZES[s[2]])}</div></section>')
        elif k == "pair":
            land = meta[s[1]][0] > meta[s[1]][1]
            out.append(f'<section class="block pair{" landscape" if land else ""}">'
                       f'{fig(s[1], meta, PAIR_SIZES)}{fig(s[2], meta, PAIR_SIZES)}</section>')
    out.append("</main>")
    return "\n".join(out)


def person(meta):
    return {"@type": "Person", "@id": f"{URL}/#david", "name": NAME, "url": f"{URL}/",
            "jobTitle": "Photographer and software engineer", "image": f"{URL}/images/{meta['_portrait']}", "email": f"mailto:{EMAIL}",
            "address": {"@type": "PostalAddress", "addressLocality": "London", "addressCountry": "GB"},
            "sameAs": [IG]}


def image_objects(page, meta):
    out = []
    for s in page.SEQUENCE:
        for key in [x for x in s[1:] if isinstance(x, str) and x in PHOTOS]:
            w, h, ws, _ = meta[key]
            ph = PHOTOS[key]
            o = {"@type": "ImageObject", "@id": f"{URL}{page.PATH}#photo-{key}",
                 "contentUrl": URL + src(key, meta, ws[-1], "jpg"), "width": ws[-1], "height": round(h * ws[-1] / w),
                 "caption": f"{ph['cap']}. {ph['alt']}" if ph.get("cap") else ph["alt"],
                 "creator": {"@id": f"{URL}/#david"}, "creditText": NAME, "copyrightNotice": f"© {NAME}",
                 "copyrightHolder": {"@id": f"{URL}/#david"}, "license": f"{URL}/#contact",
                 "acquireLicensePage": f"{URL}/#contact"}
            if ph.get("taken"):
                o["dateCreated"] = ph["taken"]
            out.append(o)
    return out


def jsonld(page, meta):
    site = {"@type": "WebSite", "@id": f"{URL}/#site", "url": f"{URL}/", "name": f"{NAME} Photography",
            "publisher": {"@id": f"{URL}/#david"}, "inLanguage": "en-GB"}
    graph = [person(meta), site]
    if not page.SEQUENCE:   # a page without photos, e.g. /services/
        graph.append({"@type": "WebPage", "@id": f"{URL}{page.PATH}#page", "url": f"{URL}{page.PATH}", "name": page.HERO_TITLE,
                      "description": page.DESC, "inLanguage": "en-GB", "isPartOf": {"@id": f"{URL}/#site"},
                      "author": {"@id": f"{URL}/#david"}})
        graph += getattr(page, "extra_jsonld", lambda meta: [])(meta)
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{URL}/"},
            {"@type": "ListItem", "position": 2, "name": page.NAV_NAME, "item": f"{URL}{page.PATH}"}]})
        return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    hero = page.SEQUENCE[0][1]
    gallery = {"@type": "ImageGallery", "name": page.GALLERY_NAME, "associatedMedia": image_objects(page, meta)}
    node = {"@type": "CollectionPage", "@id": f"{URL}{page.PATH}#page", "url": f"{URL}{page.PATH}", "name": page.HERO_TITLE,
            "headline": page.HERO_TITLE, "description": page.DESC, "inLanguage": "en-GB", "isPartOf": {"@id": f"{URL}/#site"},
            "author": {"@id": f"{URL}/#david"}, "primaryImageOfPage": {"@id": f"{URL}{page.PATH}#photo-{hero}"},
            "dateModified": datetime.now().astimezone().isoformat(timespec="seconds")}
    if page.PATH == "/":
        # The home page is David's own profile: Google's ProfilePage, with the gallery as part of it.
        node.update({"@type": ["ProfilePage", "CollectionPage"], "mainEntity": {"@id": f"{URL}/#david"}, "hasPart": gallery})
    else:
        node["mainEntity"] = gallery
    graph.append(node)
    graph += getattr(page, "extra_jsonld", lambda meta: [])(meta)
    if page.PATH != "/":
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Photography", "item": f"{URL}/"},
            {"@type": "ListItem", "position": 2, "name": page.NAV_NAME, "item": f"{URL}{page.PATH}"}]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)


# Cloudflare Web Analytics (cookieless, no personal data, so no consent banner; 14 Oct 2026). The token is public by design.
CF_BEACON = """<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token": "e5049d2f041d46859a41276d44ddba33"}'></script>"""
# Our own anonymous reading stats (tools/track.js -> site-stats Worker -> D1 site-events), 14 Oct 2026.
CF_BEACON += "<script>" + (ROOT / "tools/track.js").read_text() + "</script>"


def head_tags(page, meta):
    """Everything in <head> a search engine or link preview reads: title, description, canonical, Open Graph, icons, JSON-LD."""
    og_alt = getattr(page, "OG_ALT", None) or PHOTOS[page.SEQUENCE[0][1]]["alt"]
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(page.TITLE)}</title>
<meta name="description" content="{E(page.DESC)}">
<link rel="canonical" href="{URL}{page.PATH}">
<meta name="author" content="{NAME}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="theme-color" content="#efece6">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME} Photography">
<meta property="og:locale" content="en_GB">
<meta property="og:url" content="{URL}{page.PATH}">
<meta property="og:title" content="{E(page.OG_TITLE)}">
<meta property="og:description" content="{E(page.DESC)}">
<meta property="og:image" content="{URL}/{page.OG_IMAGE}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{E(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preload" as="font" type="font/woff2" href="/fonts/Newsreader-normal-300.woff2" crossorigin>
<link rel="preload" as="font" type="font/woff2" href="/fonts/PublicSans-normal-400.woff2" crossorigin>
<script type="application/ld+json">{jsonld(page, meta)}</script>
<script type="speculationrules">{{"prerender": [{{"where": {{"and": [{{"href_matches": "/*"}}, {{"not": {{"href_matches": "/images/*"}}}}]}}, "eagerness": "moderate"}}]}}</script>{CF_BEACON}
"""


def head(page, meta):
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    preload = ""
    if page.SEQUENCE:
        hero = page.SEQUENCE[0][1]
        preload = (f'<link rel="preload" as="image" type="image/avif" imagesrcset="'
                   f'{", ".join(f"{src(hero, meta, x, 'avif')} {x}w" for x in meta[hero][2])}" imagesizes="100vw" fetchpriority="high">\n')
    return f"""<!doctype html>
<html lang="en-GB">
<head>
{head_tags(page, meta)}
{preload}<style>{css}</style>
</head>"""


def header(page):
    target, label = getattr(page, "SKIP", ("#work", "Skip to the photographs"))
    cls = f' class="{page.BODY_CLASS}"' if getattr(page, "BODY_CLASS", None) else ""
    return (f'<body{cls}>\n<a class="skip" href="{target}">{label}</a>\n'
            f'<header class="site"><a class="name" href="/">{NAME}</a>{main_nav(page.PATH)}</header>')


def main_nav(path):
    """Same menu on phones and desktop (David, 15 Oct 2026): Work opens the series, then Services, Book, Guides,
    Presets (KERBSIDE, 10 Dec 2026), About, Contact (Studio Kit removed 8 Dec 2026: not a service). On phones the items wrap onto a second line. No-JS <details>; site.js closes it on outside tap or Esc."""
    cur = ' aria-current="page"'
    series = "".join(f'<a href="{h}"{cur if h == path else ""}>{n}</a>' for n, h in SERIES)
    in_work = any(h == path for _, h in SERIES) and path != "/sunday/"
    return (f'<nav class="main" aria-label="Main"><details class="work"><summary{" class=cur" if in_work else ""}>Work</summary>'
            f'<div class="panel">{series}</div></details>'
            f'<a href="/services/"{cur if path == "/services/" else ""}>Services</a>'
            f'<a href="/sunday/"{cur if path == "/sunday/" else ""}>Book</a>'
            f'<a href="/guides/"{cur if path.startswith("/guides/") else ""}>Guides</a>'
            f'<a href="/kerbside/"{cur if path == "/kerbside/" else ""}>Presets</a>'
            f'<a href="/#about">About</a><a href="/#contact">Contact</a></nav>')


# Company disclosure required on every page (Trading Disclosures Regulations 2015, regs 24 and 25).
LEGAL = ("David Silva Photography is a trading name of CARERNOTES LTD, registered in England and Wales, "
         "company number 16928805. Registered office: 1st Floor 87/89 High Street, Hoddesdon, Herts, EN11 8TL.")


def footer():
    js = (ROOT / "tools/site.js").read_text()
    links = "".join(f'<a href="{h}">{n}</a>' for n, h in NAV)
    return (f'<footer><nav aria-label="Footer">{links}</nav><span>{NAME} · London</span><span>All photographs © {NAME}. Please ask before using them.</span><span><a href="/terms/">Terms of sale</a> · <a href="/privacy/">Privacy</a></span>'
            f'<span class="legal" style="width:100%;font-size:12px;line-height:1.6">{LEGAL}</span></footer>\n'
            f"<script>{js}</script>\n</body>\n</html>\n")


def render(page, meta):
    if hasattr(page, "render_page"):  # a page with its own design (e.g. /cayman/), still given the site's head tags and nav
        return page.render_page(meta, {"head": head_tags(page, meta), "nav": NAV, "name": NAME, "legal": LEGAL})
    if hasattr(page, "body"):  # a page laid out in its own module (the home page, /services/), on the shared head, menu and footer
        return "\n".join([head(page, meta), header(page), page.body(meta, sys.modules[__name__]), footer()])
    return "\n".join([head(page, meta), header(page), sequence_html(page, meta), page.after(meta), footer()])


# ---------- site files ----------
def privacy_page():
    """/privacy/: the privacy notice (text page, no photographs). Body in tools/privacy_body.html."""
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    out = SITE / "privacy" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Privacy · David Silva</title>
<meta name="description" content="What David Silva Photography keeps about you, why, for how long, and how to ask for it to be changed or deleted.">
<link rel="canonical" href="{URL}/privacy/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{CF_BEACON}
<style>{css}</style>
</head>
<body class="plain">
<header class="site"><a class="name" href="/">{NAME}</a>{main_nav("/privacy/")}</header>
{(ROOT / "tools/privacy_body.html").read_text()}
""" + footer())
    print("built", out.relative_to(ROOT))
    return f"<url><loc>{URL}/privacy/</loc><lastmod>{date.today().isoformat()}</lastmod></url>"


def terms_page():
    """/terms/: terms of sale for the hardcover (text page, no photographs). Body in tools/terms_body.html."""
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    out = SITE / "terms" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Terms of sale · David Silva</title>
<meta name="description" content="Terms of sale for the hardcover of It Started on a Sunday: price, delivery, cancelling, faulty items and your details.">
<link rel="canonical" href="{URL}/terms/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{CF_BEACON}
<style>{css}</style>
</head>
<body class="plain">
<header class="site"><a class="name" href="/">{NAME}</a>{main_nav("/terms/")}</header>
{(ROOT / "tools/terms_body.html").read_text()}
""" + footer())
    print("built", out.relative_to(ROOT))
    return f"<url><loc>{URL}/terms/</loc><lastmod>{date.today().isoformat()}</lastmod></url>"


GUIDE_PDF_URL = "https://davidslv.gumroad.com/l/sell-your-photo-book"   # Gumroad link for the paid PDF of the guide; the PDF note is left out until it's set
GUIDE_TEMPLATE = Path.home() / "Documents/cinematic/car-meet-book/shop/guide/worker-template.js"


def write_guide(path, title, desc, img, body):
    """A free how-to page under /guides/: shared head, nav and footer; the body is the page's own HTML."""
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    out = SITE / path.strip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
                     "image": img, "url": URL + path, "inLanguage": "en-GB", "dateModified": datetime.now().astimezone().isoformat(timespec="seconds"),
                     "author": {"@type": "Person", "name": NAME, "url": URL + "/"},
                     "publisher": {"@type": "Person", "name": NAME, "url": URL + "/"}})
    out.write_text(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {NAME}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{URL}{path}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{img}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{ld}</script>
{CF_BEACON}
<style>{css}</style>
</head>
<body class="plain">
<header class="site"><a class="name" href="/">{NAME}</a>{main_nav(path)}</header>
{body}
""" + footer())
    print("built", out.relative_to(ROOT))
    return f"<url><loc>{URL}{path}</loc><lastmod>{date.today().isoformat()}</lastmod></url>"


def flat_guide_page():
    """/guides/flat-car-meet-photos/: guide A1 (22 Oct 2026). Body in tools/guide_flat_body.html."""
    return write_guide("/guides/flat-car-meet-photos/", "Why your car meet photos look flat (and the fix)",
                       "Grey UK mornings make car meet photos dark and flat. Why it happens, and a free six-step fix in "
                       "Lightroom, with before and after photos from real meets.",
                       f"{URL}/images/guide/a1/DSC_5226_after_D01.jpg", (ROOT / "tools/guide_flat_body.html").read_text())


def email_guide_page():
    """/guides/business-email-free/: guide B1 (24 Oct 2026). Body in tools/guide_email_body.html."""
    return write_guide("/guides/business-email-free/", "A business email on your own domain, free (Gmail + Cloudflare)",
                       "How to get hello@yourdomain for free: Cloudflare Email Routing forwards it to Gmail, and Gmail's "
                       "Send mail as replies from it. Step by step, with the problems I hit.",
                       f"{URL}/images/guide/b1/cards-og.jpg", (ROOT / "tools/guide_email_body.html").read_text())


def website_guide_page():
    """/guides/portfolio-website-free/: guide B2 (24 Oct 2026). Body in tools/guide_website_body.html."""
    return write_guide("/guides/portfolio-website-free/", "A photography portfolio website for £0 a month",
                       "How this photography site runs on GitHub Pages for £0 a month, on its own domain: the costs, the "
                       "steps, fast photos that stay yours, and what it can't do.",
                       f"{URL}/images/guide/b2/home.jpg", (ROOT / "tools/guide_website_body.html").read_text())


def mews_guide_page():
    """/guides/london-mews-challenge/: guide C1 (27 Nov 2026), 19 stops from the night drive. Body in tools/guide_mews_body.html."""
    return write_guide("/guides/london-mews-challenge/", "The London mews challenge",
                       "Nineteen London mews and red-brick streets to photograph your car, in three legs with Google Maps "
                       "links, and what I learned driving it at night.",
                       f"{URL}/images/guide/c1/og.jpg", (ROOT / "tools/guide_mews_body.html").read_text())


SEO_DIMS = ROOT / "site/images/guide/dims-seo.json"


def guide_figs(body):
    """Expands {{fig slug/STEM|alt|caption}} into a responsive figure (AVIF + JPEG, 800w and 1200w) for the Dec 2026 guides."""
    dims = json.loads(SEO_DIMS.read_text()) if SEO_DIMS.exists() else {}
    first = [True]
    def one(m):
        load = 'fetchpriority="high" decoding="async"' if first[0] else 'loading="lazy" decoding="async"'
        first[0] = False
        key, alt, cap = [s.strip() for s in m.group(1).split("|", 2)]
        w, h = dims.get(key, (1200, 799))
        b = f"/images/guide/{key}"
        sizes = "(min-width: 1040px) 960px, calc(100vw - 32px)"
        tall = ' style="max-width:560px;margin-left:auto;margin-right:auto"' if h > w else ""
        return (f'<figure class="fig"{tall}><picture><source type="image/avif" srcset="{b}-800w.avif 800w, {b}-1200w.avif 1200w" sizes="{sizes}">'
                f'<img src="{b}.jpg" srcset="{b}-800w.jpg 800w, {b}.jpg 1200w" sizes="{sizes}" width="{w}" height="{h}" alt="{alt}" {load}></picture>'
                f'<figcaption>{cap}</figcaption></figure>')
    return re.sub(r"\{\{fig (.+?)\}\}", one, body)


def locations_guide_page():
    """/guides/car-photography-locations-london/: guide #82 (7 Dec 2026). Body in tools/guide_locations_body.html."""
    return write_guide("/guides/car-photography-locations-london/", "Car photography locations in London: the best spots",
                       "The best car photo spots in London, with my own photos: Mayfair, Seven Dials, Covent Garden, the City, "
                       "Westminster and the mews. When to go, the settings I used, and the rules to know first.",
                       f"{URL}/images/guide/loc/DSC_0969.jpg", guide_figs((ROOT / "tools/guide_locations_body.html").read_text()))






def mews_checklist_page():
    """/guides/london-mews-challenge/checklist/: printable two-page checklist for the mews challenge. Body in tools/guide_mews_checklist_body.html."""
    return write_guide("/guides/london-mews-challenge/checklist/", "London mews challenge: printable checklist",
                       "A printable checklist for the London mews challenge: 19 stops with timings, rules, scoring and "
                       "general night camera settings.",
                       f"{URL}/images/guide/c1/og.jpg", (ROOT / "tools/guide_mews_checklist_body.html").read_text())


def studio_kit_page():
    """/studio-kit/: the Studio Kit sales page in the kit's own branding (Fraunces, Inter, ink and gradient). Template tools/studio_kit.html."""
    ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": "Studio Kit",
                     "description": "Step-by-step guides Claude Code follows with you to set up a creative business: domain, email, "
                                    "website, Google, mailing list, social posting and shop. 16 modules.",
                     "image": f"{URL}/images/studio-kit/og.jpg", "url": URL + "/studio-kit/",
                     "brand": {"@type": "Brand", "name": "Studio Kit"},
                     "creator": {"@type": "Person", "name": NAME, "url": URL + "/"}})
    html = (ROOT / "tools/studio_kit.html").read_text()
    for k, v in {"{{URL}}": URL, "{{LD}}": ld, "{{BEACON}}": CF_BEACON, "{{LEGAL}}": LEGAL}.items():
        html = html.replace(k, v)
    out = SITE / "studio-kit" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("built", out.relative_to(ROOT))
    return f"<url><loc>{URL}/studio-kit/</loc><lastmod>{date.today().isoformat()}</lastmod></url>"


def field_guide_page():
    """/field-guide/: sign-up page for the free Car Meet Field Guide and Quick Cards (lead magnet, 22 Oct 2026)."""
    return write_guide("/field-guide/", "The Car Meet Field Guide",
                       "A free 51-page printable field guide and 34 quick cards for your phone: how to plan a car meet, "
                       "read the light, the angles round every car, and the settings I use.",
                       f"{URL}/images/field-guide/guide-cover-1920w.jpg", (ROOT / "tools/field_guide_body.html").read_text())


def guide_page():
    """/guides/sell-your-photo-book/: free how-to (text page). Body in tools/guide_body.html."""
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    path = "/guides/sell-your-photo-book/"
    out = SITE / path.strip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    if GUIDE_TEMPLATE.exists():   # the Worker code readers download; kept in the shop repo
        (out.parent / "worker-template.js").write_text(GUIDE_TEMPLATE.read_text())
    body = (ROOT / "tools/guide_body.html").read_text()
    if GUIDE_PDF_URL:
        body = body.replace("GUMROAD_GUIDE_URL", GUIDE_PDF_URL)
    else:
        body = re.sub(r'<p class="pdfnote">.*?</p>\n', "", body, flags=re.S)
    title = "Sell your photo book from your own website"
    desc = ("A free step-by-step guide to selling a print-on-demand photo book from your own website with "
            "Stripe and Prodigi, with no shop platform and no monthly fee. Two routes: no code, or automatic orders.")
    img = f"{URL}/images/guide-og.jpg"
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
                     "image": img, "url": URL + path, "inLanguage": "en-GB", "dateModified": datetime.now().astimezone().isoformat(timespec="seconds"),
                     "author": {"@type": "Person", "name": NAME, "url": URL + "/"},
                     "publisher": {"@type": "Person", "name": NAME, "url": URL + "/"}})
    out.write_text(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {NAME}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{URL}{path}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{img}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{ld}</script>
{CF_BEACON}
<style>{css}</style>
</head>
<body class="plain">
<header class="site"><a class="name" href="/">{NAME}</a>{main_nav(path)}</header>
{body}
""" + footer())
    print("built", out.relative_to(ROOT))
    return f"<url><loc>{URL}{path}</loc><lastmod>{date.today().isoformat()}</lastmod></url>"


# The /guides/ cards. "shot": the image is a screenshot with text, shown whole above the text instead of cropped beside it.
# Each guide's date is the day it was first written; the index lists newest first.
GUIDES = [
    {"date": "2026-10-15", "path": "/guides/sell-your-photo-book/", "title": "Sell your photo book from your own website",
     "img": ("/images/guide-og.jpg", 1200, 630, "The printed hardcover of It Started on a Sunday on a marble counter."),
     "desc": "Print on demand with Stripe and Prodigi. No shop platform, no monthly fee, no stock at home. Two routes: no code, or automatic orders with the code ready to copy."},
    {"date": "2026-10-22", "path": "/guides/flat-car-meet-photos/", "title": "Why your car meet photos look flat (and the fix)",
     "img": ("/images/guide/a1/DSC_5226_after_D01.jpg", 1200, 799, "A red Ferrari Roma on gravel in front of trees, edited with the method in the guide."),
     "desc": "Grey UK mornings make dark, dull photos. Why it happens, and six steps in Lightroom to fix it, with before and after from real meets."},
    {"date": "2026-10-24T18:28", "path": "/guides/business-email-free/", "title": "A business email on your own domain, free",
     "img": ("/images/guide/b1/cards.jpg", 1200, 895, "My business cards on a wooden desk, the back printed with hello@davidslv.photography."),
     "desc": "hello@yourdomain in your normal Gmail, with Cloudflare Email Routing and Gmail's Send mail as. No Workspace bill."},
    {"date": "2026-10-24T18:34", "path": "/guides/portfolio-website-free/", "title": "A photography portfolio website for £0 a month",
     "img": ("/images/guide/b2/home.jpg", 1200, 750, "The home page of davidslv.photography."), "shot": True,
     "desc": "GitHub Pages on your own domain: the costs, the steps, fast photos that stay yours, and the catch."},
    {"date": "2026-12-07T10:00", "path": "/guides/car-photography-locations-london/", "title": "Car photography locations in London: the best spots", "checked": "December 2026",
     "img": ("/images/guide/loc/DSC_0969.jpg", 1200, 800, "A blue Mercedes estate under red lanterns in Chinatown before sunrise."),
     "desc": "Mayfair, Seven Dials, Covent Garden, the City and Westminster, with my own photos, the times I went and the settings I used."},
    {"date": "2026-11-27", "path": "/guides/london-mews-challenge/", "title": "The London mews challenge", "checked": "November 2026",
     "img": ("/images/guide/c1/DSC_0632.jpg", 1200, 798, "A dark blue Mercedes estate outside Jak's on Walton Street at night."),
     "desc": "Nineteen London mews and red-brick streets to photograph your car, in three legs with Google Maps links. What I learned driving it at night."},
]
GUIDES_PER_PAGE = 10


def guide_card(g):
    src_, w, h, alt = g["img"]
    return f"""<a class="gcard{' gshot' if g.get('shot') else ''}" href="{g['path']}">
<img src="{src_}" width="{w}" height="{h}" alt="{alt}" loading="lazy" decoding="async">
<span class="gtext"><span class="lbl">Free guide · last checked {g.get('checked', 'October 2026')}</span>
<span class="gtitle">{g['title']}</span>
<span class="gdesc">{g['desc']}</span>
<span class="gmore">Read the guide</span></span></a>"""


def guides_index_page():
    """/guides/: guide cards, newest first, GUIDES_PER_PAGE to a page (/guides/, /guides/page/2/, ...). Returns sitemap entries."""
    css = "".join((ROOT / f"tools/{f}").read_text() for f in ("fonts-local.css", "fonts-fallback.css", "site.css"))
    guides = sorted(GUIDES, key=lambda g: g["date"], reverse=True)
    pages = [guides[i:i + GUIDES_PER_PAGE] for i in range(0, len(guides), GUIDES_PER_PAGE)]
    page_path = lambda n: "/guides/" if n == 1 else f"/guides/page/{n}/"
    entries = []
    for n, chunk in enumerate(pages, 1):
        path = page_path(n)
        out = SITE / path.strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        title = "Guides" if n == 1 else f"Guides, page {n}"
        desc = "Free how-to guides from David Silva, a London photographer: editing car meet photos, the systems behind a photography business, and making and selling my own photo book."
        cards = "\n".join(guide_card(g) for g in chunk)
        # the first card's photo is the page's main image: load it straight away
        cards = cards.replace(' loading="lazy"', ' fetchpriority="high"', 1)
        pager = ""
        if len(pages) > 1:
            links = []
            if n > 1:
                links.append(f'<a rel="prev" href="{page_path(n - 1)}">Newer guides</a>')
            links.append('<span class="pnums">' + " ".join(
                f'<span aria-current="page">{k}</span>' if k == n else f'<a href="{page_path(k)}">{k}</a>'
                for k in range(1, len(pages) + 1)) + '</span>')
            if n < len(pages):
                links.append(f'<a rel="next" href="{page_path(n + 1)}">Older guides</a>')
            pager = f'<nav class="pager" aria-label="Guide pages">{"".join(links)}</nav>'
        head_links = "".join(
            [f'<link rel="prev" href="{URL}{page_path(n - 1)}">\n' if n > 1 else "",
             f'<link rel="next" href="{URL}{page_path(n + 1)}">\n' if n < len(pages) else ""])
        ld = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc,
                         "url": URL + path, "inLanguage": "en-GB",
                         "hasPart": [{"@type": "Article", "headline": g["title"], "url": URL + g["path"]} for g in chunk]})
        intro = ("""<h1>What I learned, written down</h1>
<p class="lead">Free how-to guides for photographers: editing car meet photos, the systems behind a photography business, and making and selling my own book. Plain steps, no jargon, checked against the real thing. Newest first.</p>"""
                 if n == 1 else f"<h1>Guides, page {n}</h1>")
        out.write_text(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {NAME}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{URL}{path}">
{head_links}<meta property="og:type" content="website">
<meta property="og:title" content="{title} · {NAME}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{URL}/images/guide-og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<script type="application/ld+json">{ld}</script>
{CF_BEACON}
<style>{css}</style>
</head>
<body class="plain">
<header class="site"><a class="name" href="/">{NAME}</a>{main_nav("/guides/")}</header>
<main id="work" class="terms-page guides">
<p class="lbl">Guides</p>
{intro}
{cards}
{pager}
</main>
""" + footer())
        print("built", out.relative_to(ROOT))
        entries.append(f"<url><loc>{URL}{path}</loc><lastmod>{date.today().isoformat()}</lastmod></url>")
    return entries


def extras(meta):
    (SITE / "CNAME").write_text("davidslv.photography\n")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {URL}/sitemap.xml\n")
    urls = []
    for page in PAGES:
        imgs = "".join(f"<image:image><image:loc>{URL}{src(k, meta, meta[k][2][-1], 'jpg')}</image:loc></image:image>"
                       for s in page.SEQUENCE for k in s[1:] if isinstance(k, str) and k in PHOTOS)
        imgs += "".join(f"<image:image><image:loc>{u}</image:loc></image:image>" for u in getattr(page, "sitemap_images", lambda: [])())
        urls.append(f"<url><loc>{URL}{page.PATH}</loc><lastmod>{date.today().isoformat()}</lastmod>{imgs}</url>")
    urls.append(terms_page())
    urls.append(privacy_page())
    urls.append(guide_page())
    urls.append(flat_guide_page())
    urls.append(email_guide_page())
    urls.append(website_guide_page())
    urls.append(mews_guide_page())
    urls.append(mews_checklist_page())
    urls.append(locations_guide_page())
    # studio_kit_page() no longer built (8 Dec 2026, David: not a service)
    urls.append(field_guide_page())
    urls.extend(guides_index_page())
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(urls) + "\n</urlset>\n")
    (SITE / "site.webmanifest").write_text(json.dumps({
        "name": f"{NAME} Photography", "short_name": "David Silva", "start_url": "/", "display": "browser",
        "background_color": "#efece6", "theme_color": "#efece6",
        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=1))
    (SITE / ".nojekyll").write_text("")
    key = (ROOT / "tools/indexnow-key").read_text().strip()  # IndexNow: Bing, Yandex, Seznam, Naver (tools/indexnow.sh)
    (SITE / f"{key}.txt").write_text(key + "\n")
    (SITE / "404.html").write_text(f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Not found · {NAME}</title><meta name="robots" content="noindex"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#efece6;color:#1b1916;font:300 22px/1.4 Georgia,serif;text-align:center;padding:16px}}a{{color:inherit}}</style></head>
<body><p>This page isn’t here.<br><a href="/">Back to the photographs</a></p></body></html>
""")


def icons():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#1b1916"/>'
           '<text x="32" y="43" text-anchor="middle" font-family="Georgia, serif" font-size="30" fill="#efece6">DS</text></svg>')
    (SITE / "favicon.svg").write_text(svg)
    from PIL import ImageDraw, ImageFont
    font = "/System/Library/Fonts/Supplemental/Georgia.ttf"
    for name, n in (("favicon-32.png", 32), ("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)):
        im = Image.new("RGB", (n, n), (27, 25, 22))
        ImageDraw.Draw(im).text((n / 2, n * .53), "DS", font=ImageFont.truetype(font, int(n * .47)), fill=(239, 236, 230), anchor="mm")
        im.save(SITE / name)


if __name__ == "__main__":
    IMG.mkdir(parents=True, exist_ok=True)
    meta_file = ROOT / "tools/images.json"
    meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
    meta = {k: (tuple(v) if k in PHOTOS else v) for k, v in meta.items()}
    if "--html" not in sys.argv:
        todo = [k for k in PHOTOS if k not in meta or "--all" in sys.argv]
        with ProcessPoolExecutor(6) as ex:
            exported = list(ex.map(export_one, todo))
        portrait = IMG / "david-silva.jpg"
        Image.open(PORTRAIT).save(portrait, quality=86, optimize=True)
        assets = {}
        for page in PAGES:
            if hasattr(page, "assets"):
                assets.update(page.assets(IMG))
        new_jpgs = [n["jpg"] for *_, names in exported for n in names.values()] + [str(portrait)] + \
                   [n["jpg"] for sizes in assets.values() for n in sizes.values()]
        tag_jpegs(new_jpgs)  # before hashing, so the hash covers the final bytes
        for k, w, h, ws, names in exported:
            meta[k] = (w, h, ws, {str(x): {f: hashed(n) for f, n in v.items()} for x, v in names.items()})
        meta["_portrait"] = hashed(portrait)
        meta["_assets"] = {name: {str(w): {f: hashed(n) for f, n in v.items()} for w, v in sizes.items()}
                           for name, sizes in assets.items()}
        for page in [p for p in PAGES if p.SEQUENCE]:
            og_image(page.SEQUENCE[0][1], page.OG_IMAGE, getattr(page, "OG_TOP", 0.22))
        icons()
        meta_file.write_text(json.dumps(meta, indent=0))
    for page in PAGES:
        out = SITE / page.PATH.strip("/") / "index.html" if page.PATH != "/" else SITE / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(page, meta))
        print("built", out.relative_to(ROOT))
    extras(meta)
