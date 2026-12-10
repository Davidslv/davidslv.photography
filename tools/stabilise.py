"""Run after tools/build.py (10 Dec 2026). Google only trusts sitemap lastmod when it is consistently accurate, and the
build stamps every page with today's date. This keeps dates honest:
- a page whose only change is the JSON-LD dateModified is restored to the committed version;
- in sitemap.xml, an unchanged page keeps its committed lastmod; a changed or new page gets today;
- URLs in the committed sitemap that this build doesn't write (pages built by other scripts, e.g. /audit/) are kept.
"""
import re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout

changed = [l for l in git("diff", "--name-only", "--", "site").split("\n") if l.endswith(".html")]
for f in changed:
    lines = [l for l in git("diff", "-U0", "--", f).split("\n") if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    if lines and all("dateModified" in l for l in lines):
        git("checkout", "--", f)
still = set(l for l in git("diff", "--name-only", "--", "site").split("\n") if l)
new_files = set(l for l in git("ls-files", "--others", "--exclude-standard", "--", "site").split("\n") if l.endswith("index.html"))

old = git("show", "HEAD:site/sitemap.xml")
old_urls = {m.group(1): m.group(0) for m in re.finditer(r"<url><loc>([^<]+)</loc>.*?</url>", old, re.S)}
old_mod = {u: (re.search(r"<lastmod>([^<]+)", b) or [None, None])[1] for u, b in old_urls.items()}
sm = ROOT / "site/sitemap.xml"; s = sm.read_text()


def file_of(u):
    p = u.split("davidslv.photography", 1)[1].strip("/")
    return f"site/{p}/index.html" if p else "site/index.html"


def fix(m):
    u, block = m.group(1), m.group(0)
    f = file_of(u)
    if f not in still and f not in new_files and old_mod.get(u):
        block = re.sub(r"<lastmod>[^<]+</lastmod>", f"<lastmod>{old_mod[u]}</lastmod>", block)
    return block


s = re.sub(r"<url><loc>([^<]+)</loc>.*?</url>", fix, s, flags=re.S)
have = set(re.findall(r"<url><loc>([^<]+)</loc>", s))
keep = [b for u, b in old_urls.items() if u not in have and (ROOT / file_of(u)).exists()]
if keep:
    s = s.replace("</urlset>", "\n".join(keep) + "\n</urlset>")
sm.write_text(s)
if git("diff", "--stat", "--", "site/sitemap.xml").strip() == "" or s == old:
    pass
print("restored", len(changed) - len(still & set(changed)), "date-only pages; kept", len(keep), "external URLs:", ", ".join(re.findall(r"<loc>([^<]+)", "".join(keep))))
