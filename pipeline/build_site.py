"""Assemble the static site from src/ and the processed data. usage: python3 -I pipeline/build_site.py"""
import json, os, re, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda *p: os.path.join(ROOT, *p)
years = sorted(int(os.path.basename(os.path.dirname(p))) for p in glob.glob(J("pace", "data", "*", "summary.json")))
luck = sorted(int(re.search(r"data_(\d{4})\.js$", p).group(1)) for p in glob.glob(J("src", "luck", "data_*.js")))
latest = years[-1]
os.makedirs(J("assets"), exist_ok=True)
nav = open(J("src", "nav.js")).read().replace("/*YEARS*/", ", ".join(map(str, years))).replace("/*LUCKYEARS*/", ", ".join(map(str, luck)))
open(J("assets", "nav.js"), "w").write(nav)
def navblock(depth, section, year):
    up = "../" * depth
    return (f'<link rel="stylesheet" href="{up}assets/nav.css">\n<div id="sitenav"></div>\n'
            f'<script>window.SITE_PAGE = {{ section: "{section}", year: {year} }};</script>\n<script src="{up}assets/nav.js"></script>')
def write(path, html):
    os.makedirs(os.path.dirname(J(path)), exist_ok=True); open(J(path), "w").write(html)
page = open(J("src", "pace.template.html")).read()
write("pace/index.html", page.replace("<!--SITENAV-->", navblock(1, "pace", latest)))
tpl, model = open(J("src", "luck", "app.template.html")).read(), open(J("src", "luck", "model.js")).read()
for y in luck:
    data = open(J("src", "luck", f"data_{y}.js")).read()
    write(f"luck/{y}/index.html", tpl.replace("/*DATA*/", data).replace("/*MODEL*/", model).replace("<!--SITENAV-->", navblock(2, "luck", y)))
if os.path.exists(J("src", "goat.template.html")):
    write("goat/index.html", open(J("src", "goat.template.html")).read().replace("<!--SITENAV-->", navblock(1, "goat", latest)))
redirect = lambda to, title: f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><meta http-equiv="refresh" content="0; url={to}"><link rel="canonical" href="{to}"></head><body><a href="{to}">{title}</a></body></html>\n'
write("index.html", redirect("pace/", "F1 stats"))
write("luck/index.html", redirect(f"{luck[-1]}/", "F1 bad luck standings"))
none = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>F1 bad luck standings</title>
<link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;900&display=swap" rel="stylesheet">
<style>:root{{color-scheme:light dark}}body{{margin:0;font:16px/1.5 "Titillium Web",system-ui,sans-serif;background:light-dark(#fff,#15151e);color:light-dark(#15151e,#f3f3f5)}}
main{{max-width:760px;margin:0 auto;padding:48px max(4vw,16px)}}h1{{font-weight:900;font-size:clamp(26px,4vw,40px);line-height:1.1;margin:0 0 12px}}a{{color:inherit}}</style></head><body>
{navblock(1, "luck", latest)}
<main><h1>No points &amp; luck page for <span id="y">this season</span> yet</h1>
<p>The bad-luck recount is built by hand from race reports, so it exists for {" and ".join(map(str, luck))} so far.</p>
<p><a id="pace" href="../pace/">See race pace for this season</a> or pick another season above.</p></main>
<script>const y = +location.hash.slice(1) || {latest}; document.getElementById("y").textContent = y; document.getElementById("pace").href = "../pace/#" + y; window.siteNavSetYear && window.siteNavSetYear(y);</script>
</body></html>
'''
write("luck/none.html", none)
print("built: years", years, "luck", luck)
