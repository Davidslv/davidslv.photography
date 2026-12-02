"""Private photo-audit pages: site/audits/<slug>-<5 hex>/index.html, one per business.

Unlisted: noindex, nofollow, not in the sitemap, not linked from the site. The 5-character id makes the URL
hard to guess. Ids are kept in tools/audits_ids.json so a page keeps its address when rebuilt.
Images are crops of the business's own public photos (Google, website, Instagram), taken 2 Dec 2026, used only
to show the ideas. Source screenshots: davidslv-photography-studio/outreach/2026-12-02-prospects/img.
Tone: polite and humble. Lead with what they do well; ideas are suggestions, not corrections. No price.
The system version is studio-portal issue #85.

  ~/projects/LUT/.venv/bin/python tools/audits.py
"""
import html, json, secrets
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "audits"
IDS = Path(__file__).with_name("audits_ids.json")
SRC = Path.home() / "projects/davidslv-photography-studio/outreach/2026-12-02-prospects/img"
SANS = "/System/Library/Fonts/HelveticaNeue.ttc"
DATE = "2 December 2026"

AUDITS = [
    dict(
        slug="fgtw-motors", name="FGTW Motors", greeting="Hi there,",
        intro="My name is David, and I'm an automotive photographer based nearby in North Cheam. I came across your work while looking at local studios, and I really enjoyed reading your reviews. I've put together a few small ideas that I hope might be useful. Please take them as suggestions only. You know your business far better than I do.",
        quotes=[("Fantastic job with a paint correction and ceramic coating.", "Andy Bentley, Google"),
                ("He kindly explains how he did the work.", "Google review summary"),
                ("The guys did amazing job, I am so happy with the result.", "Kristýna, Google")],
        good=["Your customers trust you: 5.0 from 98 reviews, and many mention how you explain the work.",
              "Your studio looks great, and the hex lighting makes your work instantly recognisable.",
              "You post regularly and reply to every review. That consistency is rare."],
        fixes=[
            ("fgtw-instagram.jpg", (1074, 160, 1363, 546), "Let the finish speak for itself",
             "The text panels are clear, but on a post like this one they sit over the lights you've just smoked. You might try keeping the photo clean and moving the words into the caption, so the work is the first thing people see."),
            ("fgtw-instagram.jpg", (494, 160, 735, 400), "A little more distance",
             "Phones use a wide lens, so close up the hex lights curve and the car can look slightly stretched. Stepping back a few metres and zooming to 2x keeps the car's real shape and makes the studio feel even bigger."),
            ("fgtw-google.png", (2, 40, 272, 166), "One finished car in daylight",
             "Most of your photos are under the studio lights, which suit the work in progress. For paint correction and ceramic, one finished car outside in soft daylight could show the result the way your customers will see it on the road."),
        ],
        offer=["One finished job from before to after, in the studio and outside in daylight.",
               "Before/after pairs ready for Instagram and your Google profile.",
               "Short vertical videos of the process for Reels."],
    ),
    dict(
        slug="crazy-car-detailing", name="Crazy Car Detailing", greeting="Hi Sergio,",
        intro="My name is David, and I'm an automotive photographer just up the road in North Cheam. I was reading your Google reviews and one really stood out: a customer was so happy with the finish that he brought his second car in the next day. I've put together a few small ideas that I hope might help your photos show that same finish. Please take them as suggestions only.",
        quotes=[("Sergio was a pleasure to talk to, and Milan, who worked on the car, was great to deal with.", "Joseph, Google"),
                ("It was that good a finish I took my other car in on the Sunday to get the same treatment.", "Stuart May, Google"),
                ("Amazing finish, great customer service and reasonable price.", "Google review summary")],
        good=["A perfect 5.0 from 51 reviews, with people naming you and Milan personally.",
              "You post a finished car almost every week, so people can see you're busy.",
              "Customers come back and bring their other cars. That says everything about the work."],
        fixes=[
            ("crazy-eclass.png", None, "A little more distance",
             "Phones use a wide lens, so close up a car can look slightly stretched (the E-Class bonnet here looks a touch longer than it really is). Stepping back three or four metres and zooming to 2x keeps the car's real proportions."),
            ("crazy-instagram-grid.jpg", (528, 30, 724, 290), "Let the shine do the talking",
             "If you crouch to about headlight height and angle the car away from the fence, the background gets calmer and the car looks more planted. Catching the sky in a freshly polished panel is a lovely way to show the finish."),
            ("@web", None, "Something you may not know about",
             "When I tapped 'Website' on your Google profile, the browser showed a security warning and then a blank page. It looks like the certificate belongs to your web host rather than your own domain. It's usually a quick fix for your host, and it means people who find you on Google can see your site."),
        ],
        instagram=True,
        offer=["Ten finished cars at your unit, photographed in about three hours.",
               "Before/after pairs of one correction or coating job.",
               "Photos ready for Instagram, Google and your website."],
    ),
    dict(
        slug="sv-wraps", name="SV Wraps", greeting="Hi Chris,",
        intro="My name is David, and I'm an automotive photographer a few minutes away in North Cheam. I've been looking through your work and reading your reviews, and it's clear how much you care about people's cars. I've put together a few small ideas that I hope might be useful. Please take them as suggestions only.",
        quotes=[("They are professional and care about people's cars.", "Michael Collinson, Google"),
                ("Wrapped my car Satin Black with dechromes. Chris and his team offered an excellent service.", "Hasham, Google"),
                ("Chris is the top man!", "Asuna Yuuki, Google")],
        good=["Your portfolio is full of standout cars: the C63S in Sunflower Yellow, the Aventador, the 488.",
              "The green CLK in front of the glass building is a brilliant photo. The setting makes the colour.",
              "Customers mention you by name and say you care. That trust is hard to build."],
        fixes=[
            ("sv-instagram.jpg", (784, 547, 1073, 784), "A calm background for the finished wrap",
             "The satin finish on this X6 M looks great, though the air-con units and shutter pull the eye a little. A short drive to a clean wall or open space, like the one behind your green CLK, could let the wrap stand on its own."),
            ("sv-instagram.jpg", (204, 547, 493, 784), "Follow the reveal",
             "The red cover is a lovely tease. You might try posting the same angle uncovered straight after, or as the second slide, so people get the before and after in one place."),
            ("sv-google.png", (7, 40, 295, 178), "Your first photo on Google",
             "Your Google profile opens on a car indoors under strip lights. One of your best finished wraps, outside and in full colour, could make a stronger first impression for someone choosing who to call."),
        ],
        offer=["One colour change from covered to revealed, with the finished car somewhere that suits the colour.",
               "Stills that sit alongside your existing video work.",
               "Before/after pairs for Instagram and Google."],
    ),
]


def panel(lines, size=(800, 600)):
    p = Image.new("RGB", size, (255, 255, 255)); d = ImageDraw.Draw(p)
    d.rectangle((0, 0, size[0] - 1, 80), fill=(232, 232, 232))
    for i, c in enumerate([(236, 95, 87), (245, 190, 79), (98, 197, 85)]):
        d.ellipse((28 + 44 * i, 28, 56 + 44 * i, 56), fill=c)
    y = 130
    for txt, sz, bold, col in lines:
        f = ImageFont.truetype(SANS, sz, index=1 if bold else 0)
        d.text((48, y), txt, font=f, fill=col); y += sz + 34
    return p


def fix_image(src, box):
    if src == "@web":
        return panel([("crazycardetailing.co.uk", 44, True, (27, 25, 22)),
                      ("Your connection is not private", 50, True, (190, 40, 30)),
                      ("then a blank page: It works!", 42, False, (110, 104, 96))])
    im = Image.open(SRC / src).convert("RGB")
    if box:
        im = im.crop(box)
    return ImageOps.fit(im, (800, 600), Image.LANCZOS, centering=(0.5, 0.45))


def page(a):
    e = html.escape
    quotes = "".join(f'<blockquote>"{e(q)}"<cite>{e(w)}</cite></blockquote>' for q, w in a["quotes"])
    good = "".join(f"<li>{e(x)}</li>" for x in a["good"])
    fixes = "".join(
        f'<section class="fix"><figure><img src="img/fix-{i}.jpg" alt="" width="800" height="600" loading="lazy"></figure>'
        f'<div><span class="n">{i}</span><h3>{e(h)}</h3><p>{e(b)}</p></div></section>'
        for i, (_, _, h, b) in enumerate(a["fixes"], 1))
    offer = "".join(f"<li>{e(x)}</li>" for x in a["offer"])
    insta = INSTA if a.get("instagram") else ""
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>A few photo ideas for {e(a['name'])} · David Silva</title>
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="description" content="A few small photo ideas for {e(a['name'])}, made with your own photos.">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" as="font" type="font/woff2" href="/fonts/Newsreader-normal-300.woff2" crossorigin>
<style>
@font-face{{font-family:"Newsreader";font-weight:300 600;font-display:swap;src:url(/fonts/Newsreader-normal-300.woff2) format("woff2")}}
@font-face{{font-family:"Public Sans";font-weight:400 700;font-display:swap;src:url(/fonts/PublicSans-normal-400.woff2) format("woff2")}}
:root{{--paper:#efece6;--card:#fbfaf7;--ink:#1b1916;--body:#3b3832;--soft:#6b665c;--hair:#d9d4ca;--rust:#9c4a26;color-scheme:light}}
*{{box-sizing:border-box}}
html,body{{margin:0;background:var(--paper);color:var(--body)}}
body{{font:400 17px/1.65 "Public Sans",system-ui,sans-serif}}
.wrap{{max-width:860px;margin:0 auto;padding-block:48px 72px;padding-left:max(20px,env(safe-area-inset-left));padding-right:max(20px,env(safe-area-inset-right))}}
h1,h2,h3{{font-family:"Newsreader",Georgia,serif;color:var(--ink);font-weight:400;line-height:1.15;margin:0;text-wrap:balance}}
h1{{font-size:clamp(34px,6vw,52px)}} h2{{font-size:28px;margin:56px 0 18px}} h3{{font-size:24px;margin:6px 0 8px}}
.label{{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--rust);font-weight:600}}
.intro{{font-size:19px;color:var(--ink);max-width:62ch;margin:22px 0 0}}
blockquote{{margin:0 0 16px;padding-left:16px;border-left:3px solid var(--rust);font-family:"Newsreader",serif;font-size:21px;color:var(--ink)}}
cite{{display:block;font:14px "Public Sans",sans-serif;color:var(--soft);font-style:normal;margin-top:4px}}
.good{{margin:0;padding-left:20px}} .good li{{margin:8px 0}}
.note{{color:var(--soft);font-size:15px;margin:-6px 0 26px}}
.fix{{display:grid;grid-template-columns:1fr 1fr;gap:28px;align-items:center;margin:0 0 36px}}
.fix figure{{margin:0}} .fix img{{display:block;width:100%;height:auto;border-radius:6px}}
.n{{display:inline-grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--rust);color:#fff;font-weight:700;font-size:15px}}
.box{{background:var(--card);border:1px solid var(--hair);border-radius:10px;padding:26px 28px}}
.box ul{{margin:10px 0 0;padding-left:20px}} .box li{{margin:6px 0}}
.ask{{font-family:"Newsreader",serif;font-size:24px;color:var(--ink);margin:36px 0 12px;max-width:40ch}}
.contact{{font-size:16px}} .contact a{{color:var(--ink)}}
.sign{{margin-top:44px;padding-top:22px;border-top:1px solid var(--hair);font-size:14px;color:var(--soft)}}
.grids{{display:grid;grid-template-columns:1fr 1fr;gap:22px}} .grids figure{{margin:0}} .grids img{{display:block;width:100%;height:auto;border-radius:6px}}
.grids figcaption{{font-size:15px;color:var(--soft);margin-top:8px}} .grids b{{color:var(--ink)}}
.rhythm{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:22px}} .rhythm div{{background:var(--card);border:1px solid var(--hair);border-radius:10px;padding:16px;font-size:15px}}
.rhythm b{{display:block;font-family:"Newsreader",serif;font-weight:400;font-size:20px;color:var(--ink);margin-bottom:4px}}
.bio{{font-family:"Newsreader",serif;font-size:19px;color:var(--ink);margin:0}}
@media (max-width:640px){{.fix,.grids,.rhythm{{grid-template-columns:1fr;gap:14px}}}}
</style>
</head>
<body><main class="wrap">
<div class="label">A few photo ideas · {DATE}</div>
<h1>A few ideas for {e(a['name'])}</h1>
<p class="intro">{e(a['greeting'])}<br>{e(a['intro'])}</p>

<h2>What your customers say about you</h2>
{quotes}

<h2>What you're already doing well</h2>
<ul class="good">{good}</ul>

<h2>Three small ideas, using your own photos</h2>
<p class="note">Each one takes a few minutes and works with the phone you already have.</p>
{fixes}

{insta}
<h2>If you'd ever like a hand</h2>
<div class="box"><p>I'd be glad to help. A shoot with me would usually cover:</p><ul>{offer}</ul>
<p style="margin-bottom:0">You'd get the photos in a private online gallery, ready to post.</p></div>

<p class="ask">If it would be useful, I'd be happy to show you what one of your finished cars could look like, photographed by me. No pressure at all.</p>
<p class="contact">Just reply to my message, or email <a href="mailto:hello@davidslv.photography">hello@davidslv.photography</a>. You can see my work at <a href="https://davidslv.photography">davidslv.photography</a> and <a href="https://www.instagram.com/davidslv.photography/">@davidslv.photography</a>.</p>

<p class="sign">Thank you for taking the time to read this. David Silva, automotive photographer, North Cheam.<br>This page was made just for {e(a['name'])}. The photos on it are your own, from your public pages, and are only here to illustrate the ideas.</p>
</main></body></html>"""


INSTA = """
<h2>What your Instagram could look like</h2>
<p class="note">Just an idea, built from your own posts. The dashed squares are photos that don't exist yet.</p>
<div class="grids">
  <figure><img src="img/grid-today.jpg" alt="Your grid today" width="908" height="1208" loading="lazy"><figcaption><b>Today.</b> Every post is a finished car in the yard, filmed close on a wide lens. The work is good; the posts all look the same.</figcaption></figure>
  <figure><img src="img/grid-future.jpg" alt="A possible future grid" width="908" height="1208" loading="lazy"><figcaption><b>A possible future.</b> A simple rhythm that repeats: the process, the result, and the proof.</figcaption></figure>
</div>
<div class="rhythm">
  <div><b>The process</b>Snow foam, polishing, Milan at work. Your snow foam post is already the strongest thing in your grid.</div>
  <div><b>The result</b>The finished car, low and clean, and one before/after for every correction or ceramic job.</div>
  <div><b>The proof</b>Your 5.0 rating and your customers' own words, in your black and gold.</div>
</div>
<div class="box" style="margin-top:22px">
<p style="margin:0 0 8px"><b>A possible bio</b> (yours is already friendly; this just adds what people search for):</p>
<p class="bio">Paint correction, ceramic coating and detailing in Morden<br>5.0 from 51 Google reviews<br>Message us to book</p>
<p style="margin:12px 0 0"><b>Highlights:</b> Before &amp; After · Ceramic · Reviews · Prices</p>
</div>
"""


def main():
    ids = json.loads(IDS.read_text()) if IDS.exists() else {}
    for a in AUDITS:
        ids.setdefault(a["slug"], secrets.token_hex(3)[:5])
        d = SITE / f"{a['slug']}-{ids[a['slug']]}"
        (d / "img").mkdir(parents=True, exist_ok=True)
        for i, (src, box, _, _) in enumerate(a["fixes"], 1):
            fix_image(src, box).save(d / "img" / f"fix-{i}.jpg", quality=86)
        if a.get("instagram"):
            from audit_grid import build
            build(d / "img")
        (d / "index.html").write_text(page(a))
        print(f"http://localhost:8765/audits/{d.name}/")
    IDS.write_text(json.dumps(ids, indent=1) + "\n")


if __name__ == "__main__":
    main()
