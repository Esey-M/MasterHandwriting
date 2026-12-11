#!/usr/bin/env python3
"""Master Handwriting static site builder. Zero dependencies (Python 3.8+).

  python3 build.py            # builds the site into docs/
  python3 build.py --serve    # builds, then serves http://localhost:8000

GitHub Pages: Settings -> Pages -> Deploy from branch -> main /docs.

Content lives in:
  data/site.json            site settings (Etsy shop URL, Amazon tag, analytics)
  data/products.json        books + printables
  content/guides/*.html     articles: a JSON header, a line with ---, then HTML
Shortcodes inside guide HTML:
  [[product:id]]            one product card
  [[products:id1,id2]]      a row of product cards
  [[printable:file.pdf]]    a free printable download card
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs")
STATIC = os.path.join(ROOT, "static")
TODAY = dt.date.today().isoformat()

SITE = json.load(open(os.path.join(ROOT, "data", "site.json")))
PRODUCTS = json.load(open(os.path.join(ROOT, "data", "products.json")))["products"]
PBYID = {p["id"]: p for p in PRODUCTS}
WARNINGS = []

PRINTABLES = [
    {"file": "alphabet-tracing-a-z.pdf", "title": "Alphabet Tracing A to Z",
     "audience": "Ages 3-6", "pages": 5,
     "desc": "Every upper- and lowercase letter with a model to copy and dotted letters to trace."},
    {"file": "primary-handwriting-paper-k-2.pdf", "title": "Primary Handwriting Paper (K-2)",
     "audience": "Ages 4-7", "pages": 3,
     "desc": "Big 1-inch rows with a dashed midline: the classic paper for beginning writers."},
    {"file": "handwriting-paper-grades-3-5.pdf", "title": "Handwriting Paper (Grades 3-5)",
     "audience": "Ages 8-11", "pages": 3,
     "desc": "Medium rows with a midline for kids moving to smaller, neater writing."},
    {"file": "adult-handwriting-practice-paper.pdf", "title": "Adult Handwriting Practice Paper",
     "audience": "Teens & adults", "pages": 3,
     "desc": "Narrow guided rows that train consistent letter height at everyday writing size."},
    {"file": "cursive-slant-practice-paper.pdf", "title": "Cursive Paper with Slant Guides",
     "audience": "Teens & adults", "pages": 3,
     "desc": "Rows with light 55-degree slant lines so every downstroke leans the same way."},
]
PBYFILE = {p["file"]: p for p in PRINTABLES}

NAV = [("/guides/", "Guides"), ("/free-printables/", "Free printables"),
       ("/workbooks/", "Workbooks"), ("/about/", "About")]

PATHS = [  # "where do you want to start?" on the home page
    ("Preschool (3-5)", "Pre-writing and first letters", "/guides/how-to-teach-a-child-to-write-letters/"),
    ("Kids (5-7)", "Tracing to independent writing", "/guides/how-to-teach-a-child-to-write-letters/"),
    ("Kids (8-12)", "Fixing messy handwriting", "/guides/messy-handwriting-kids-8-12/"),
    ("Teens & adults", "Neater everyday print", "/guides/how-to-improve-handwriting-as-an-adult/"),
    ("Cursive", "Learn or relearn joined writing", "/guides/how-to-learn-cursive/"),
    ("Left-handed", "Smudge-free, comfortable writing", "/guides/left-handed-writing-tips/"),
]

e = html.escape


# ---------------------------------------------------------------- helpers
def url(path):
    return SITE["url"].rstrip("/") + path


def amazon_url(asin):
    u = f"https://www.amazon.com/dp/{asin}"
    return u + (f"?tag={SITE['amazon_tag']}" if SITE.get("amazon_tag") else "")


def product_link(p):
    if p["kind"] == "book":
        return amazon_url(p["asin"])
    if p.get("url"):
        return p["url"]
    if SITE.get("etsy_shop_url"):
        return SITE["etsy_shop_url"]
    WARNINGS.append(f"Etsy link missing for '{p['id']}' (set etsy_shop_url or the product url)")
    return "https://www.etsy.com/"


def cover_html(p):
    for ext in ("webp", "jpg", "jpeg", "png"):
        rel = f"img/covers/{p['id']}.{ext}"
        if os.path.exists(os.path.join(STATIC, rel)):
            return (f'<img class="cover-img" src="/assets/{rel}" alt="{e(p["title"])} cover" '
                    f'loading="lazy" width="300" height="388">')
    style = "cover-printable" if p["kind"] == "printable" else "cover-book"
    return (f'<div class="cover {style}" aria-hidden="true"><span class="cover-title">{e(p["title"])}</span>'
            f'<span class="cover-lines"></span><span class="cover-aud">{e(p["audience"])}</span></div>')


def product_card(p, compact=False):
    store = "Amazon paperback" if p["kind"] == "book" else "Etsy printable PDF"
    btn = "See it on Amazon" if p["kind"] == "book" else "Get the printable"
    return f"""<article class="pcard{' compact' if compact else ''}">
  <a href="{e(product_link(p))}" rel="sponsored noopener" target="_blank" class="pcard-cover">{cover_html(p)}</a>
  <div class="pcard-body">
    <p class="eyebrow">{e(store)} &middot; {e(p['audience'])}</p>
    <h3>{e(p['title'])}</h3>
    <p>{e(p['blurb'])}</p>
    <p class="meta">{e(p['pages'])}</p>
    <a class="btn" href="{e(product_link(p))}" rel="sponsored noopener" target="_blank">{btn} &rarr;</a>
  </div>
</article>"""


def printable_card(f):
    return f"""<article class="dl">
  <div class="dl-icon" aria-hidden="true">PDF</div>
  <div><h3>{e(f['title'])}</h3><p>{e(f['desc'])}</p>
  <p class="meta">{e(f['audience'])} &middot; {f['pages']} pages &middot; US Letter</p></div>
  <a class="btn btn-alt" href="/assets/printables/{f['file']}" download>Free download</a>
</article>"""


def shortcodes(body):
    def one(m):
        kind, arg = m.group(1), m.group(2).strip()
        if kind == "product":
            return product_card(PBYID[arg])
        if kind == "products":
            return '<div class="pgrid">' + "".join(product_card(PBYID[i.strip()], True) for i in arg.split(",")) + "</div>"
        if kind == "printable":
            return printable_card(PBYFILE[arg])
        raise ValueError(kind)
    return re.sub(r"\[\[(product|products|printable):([^\]]+)\]\]", one, body)


def ld(obj):
    return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'


ORG = {"@type": "Organization", "@id": url("/#org"), "name": SITE["name"], "url": url("/"),
       "logo": url("/assets/img/logo.svg"), "description": SITE["description"]}


# ---------------------------------------------------------------- layout
def layout(path, title, description, body, schema=(), og_type="website", full_title=None):
    t = full_title or f"{title} | {SITE['name']}"
    nav = "".join(f'<a href="{h}"{" aria-current=page" if path.startswith(h) else ""}>{l}</a>' for h, l in NAV)
    head_extra = ""
    if SITE.get("google_site_verification"):
        head_extra += f'<meta name="google-site-verification" content="{e(SITE["google_site_verification"])}">\n'
    if SITE.get("pinterest_verify"):
        head_extra += f'<meta name="p:domain_verify" content="{e(SITE["pinterest_verify"])}">\n'
    if SITE.get("goatcounter_code"):
        head_extra += (f'<script data-goatcounter="https://{e(SITE["goatcounter_code"])}.goatcounter.com/count" '
                       'async src="//gc.zgo.at/count.js"></script>\n')
    news = ""
    if SITE.get("newsletter_action"):
        news = f"""<section class="news"><div class="wrap">
<h2>Get a new free practice sheet every week</h2>
<p>One email a week: one printable, one tip. Unsubscribe anytime.</p>
<form action="{e(SITE['newsletter_action'])}" method="post" target="_blank">
<label class="sr" for="em">Email</label><input id="em" type="email" name="email" required placeholder="you@example.com">
<button class="btn" type="submit">Send me sheets</button></form></div></section>"""
    schemas = "\n".join(ld({"@context": "https://schema.org", **s}) for s in schema)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{url(path)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{e(SITE['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{url(path)}">
<meta property="og:image" content="{url('/assets/img/og.png')}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/img/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/css/site.css?v={TODAY}">
{head_extra}{schemas}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap top-in">
<a class="logo" href="/"><img src="/assets/img/logo.svg" alt="" width="34" height="34"><span>Master<b>Handwriting</b></span></a>
<nav aria-label="Main">{nav}</nav>
</div></header>
<main id="main">
{body}
</main>
{news}
<footer class="foot"><div class="wrap foot-in">
<div><p class="logo-sm">Master<b>Handwriting</b></p><p>{e(SITE['tagline'])}</p></div>
<div><p><strong>Learn</strong></p><a href="/guides/">All guides</a><a href="/free-printables/">Free printables</a><a href="/workbooks/">Workbooks</a></div>
<div><p><strong>Site</strong></p><a href="/about/">About</a><a href="/privacy/">Privacy &amp; disclosure</a><a href="/sitemap.xml">Sitemap</a></div>
</div><p class="wrap fine">&copy; {dt.date.today().year} {e(SITE['name'])}. As an Amazon Associate we earn from qualifying purchases. Some links go to our own books on Amazon and printables on Etsy.</p></footer>
</body>
</html>
"""


def write(path, content):
    fp = os.path.join(OUT, path.lstrip("/"))
    if path.endswith("/"):
        fp = os.path.join(fp, "index.html")
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8") as fh:
        fh.write(content)


# ---------------------------------------------------------------- content
def load_guides():
    guides = []
    gdir = os.path.join(ROOT, "content", "guides")
    for fn in sorted(os.listdir(gdir)):
        if not fn.endswith(".html"):
            continue
        raw = open(os.path.join(gdir, fn), encoding="utf-8").read()
        head, body = raw.split("\n---\n", 1)
        meta = json.loads(head)
        meta["slug"] = fn[:-5]
        meta["path"] = f"/guides/{meta['slug']}/"
        meta["body"] = body
        words = len(re.sub(r"<[^>]+>", " ", body).split())
        meta["minutes"] = max(3, round(words / 220))
        meta.setdefault("updated", meta["date"])
        guides.append(meta)
    guides.sort(key=lambda g: (g.get("order", 99), g["title"]))
    return guides


def guide_card(g):
    return f"""<a class="gcard" href="{g['path']}">
<p class="eyebrow">{e(g['category'])} &middot; {g['minutes']} min read</p>
<h3>{e(g['title'])}</h3><p>{e(g['description'])}</p></a>"""


def build_guide(g, guides):
    body = shortcodes(g["body"])
    # table of contents from <h2 id="...">
    toc = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    toc_html = ""
    if len(toc) >= 3:
        toc_html = '<nav class="toc" aria-label="On this page"><p>On this page</p><ol>' + "".join(
            f'<li><a href="#{i}">{t}</a></li>' for i, t in toc) + "</ol></nav>"
    faq_html = ""
    if g.get("faq"):
        faq_html = '<section class="faq"><h2 id="faq">Frequently asked questions</h2>' + "".join(
            f"<details><summary>{e(f['q'])}</summary><p>{e(f['a'])}</p></details>" for f in g["faq"]) + "</section>"
    rel_products = "".join(product_card(PBYID[i], True) for i in g.get("products", [])[:2])
    related = [x for x in guides if x["slug"] in g.get("related", [])][:3]
    rel_html = ""
    if related:
        rel_html = '<section class="related"><h2>Keep reading</h2><div class="ggrid">' + "".join(
            guide_card(x) for x in related) + "</div></section>"
    upd = dt.date.fromisoformat(g["updated"]).strftime("%B %-d, %Y")
    page = f"""<article class="post wrap">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/guides/">Guides</a> / <span>{e(g['category'])}</span></nav>
<header class="post-head">
<p class="eyebrow">{e(g['category'])} &middot; {g['minutes']} min read</p>
<h1>{e(g['title'])}</h1>
<p class="lede">{e(g['description'])}</p>
<p class="byline">By the {e(SITE['name'])} team &middot; Updated <time datetime="{g['updated']}">{upd}</time></p>
</header>
<aside class="answer"><p class="answer-k">Quick answer</p><p>{g['quick_answer']}</p></aside>
<div class="post-grid">
<div class="prose">{toc_html}{body}{faq_html}</div>
<aside class="side">{('<p class="side-h">Practice with</p>' + rel_products) if rel_products else ''}
<div class="side-free"><p class="side-h">Free printables</p><p>Lined paper, slant guides and A-Z tracing. No signup.</p>
<a class="btn btn-alt" href="/free-printables/">Download free</a></div></aside>
</div>
{rel_html}
</article>"""
    schema = [
        {"@type": "Article", "headline": g["title"], "description": g["description"],
         "datePublished": g["date"], "dateModified": g["updated"], "mainEntityOfPage": url(g["path"]),
         "author": {"@type": "Organization", "name": SITE["name"], "url": url("/about/")},
         "publisher": ORG, "image": url("/assets/img/og.png")},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": url("/")},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": url("/guides/")},
            {"@type": "ListItem", "position": 3, "name": g["title"], "item": url(g["path"])}]},
    ]
    if g.get("faq"):
        schema.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
            for f in g["faq"]]})
    write(g["path"], layout(g["path"], g["title"], g["description"], page, schema, og_type="article",
                            full_title=g.get("seo_title")))


def build_home(guides):
    paths = "".join(f'<a class="path" href="{h}"><strong>{e(a)}</strong><span>{e(b)}</span></a>' for a, b, h in PATHS)
    books = [p for p in PRODUCTS if p["kind"] == "book" and p["group"] == "handwriting"]
    etsy = [p for p in PRODUCTS if p["kind"] == "printable" and p["group"] == "handwriting" and p["id"] != "etsy-handwriting-bundle"]
    bundle = PBYID.get("etsy-handwriting-bundle")
    shop = SITE.get("etsy_shop_url") or "/workbooks/"
    body = f"""<section class="hero"><div class="wrap hero-in">
<div><p class="eyebrow">Handwriting help for every age</p>
<h1>Better handwriting,<br><span class="ink">one line at a time.</span></h1>
<p class="lede">Clear, step-by-step guides for print, cursive and left-handed writing, free printable practice paper,
and workbooks for preschoolers through adults.</p>
<p class="hero-cta"><a class="btn" href="/guides/">Start with a guide</a><a class="btn btn-alt" href="/free-printables/">Free printables</a></p></div>
<div class="hero-sheet" aria-hidden="true"><span class="hl">Practice makes</span><span class="hl tr">Practice makes</span><span class="hl tr">progress.</span></div>
</div></section>
<section class="wrap block"><h2>Where do you want to start?</h2><div class="paths">{paths}</div></section>
<section class="wrap block" id="shop"><div class="row-h"><h2>Printable workbooks on Etsy</h2><a href="{shop}" target="_blank" rel="noopener">Visit the Etsy shop &rarr;</a></div>
<p>Instant download, US Letter + A4. Print as often as you like, or use them in GoodNotes.</p>
{product_card(bundle) if bundle else ''}
<div class="pgrid">{''.join(product_card(p, True) for p in etsy)}</div></section>
<section class="band"><div class="wrap block"><div class="row-h"><h2>Paperback workbooks on Amazon</h2><a href="/workbooks/">Compare all workbooks &rarr;</a></div>
<p>Bound, ready-to-use workbooks for preschoolers through adults.</p>
<div class="pgrid">{''.join(product_card(p, True) for p in books)}</div></div></section>
<section class="wrap block"><div class="row-h"><h2>Popular guides</h2><a href="/guides/">All guides &rarr;</a></div>
<div class="ggrid">{''.join(guide_card(g) for g in guides[:6])}</div></section>
<section class="wrap block"><div class="row-h"><h2>Free printable practice sheets</h2><a href="/free-printables/">See all &rarr;</a></div>
<p>Print as many as you like. No email required.</p>
<div class="dls">{''.join(printable_card(f) for f in PRINTABLES[:3])}</div></section>
"""
    schema = [{**ORG}, {"@type": "WebSite", "name": SITE["name"], "url": url("/"), "publisher": {"@id": url("/#org")}}]
    write("/", layout("/", SITE["name"], SITE["description"], body, schema,
                      full_title=f"{SITE['name']}: Handwriting Guides, Free Practice Sheets & Workbooks"))


def build_guides_index(guides):
    cats = []
    for g in guides:
        if g["category"] not in cats:
            cats.append(g["category"])
    sections = "".join(
        f'<section class="block"><h2>{e(c)}</h2><div class="ggrid">'
        + "".join(guide_card(g) for g in guides if g["category"] == c) + "</div></section>" for c in cats)
    body = f"""<div class="wrap"><header class="page-head"><h1>Handwriting guides</h1>
<p class="lede">Practical, step-by-step help for neater print, cursive and left-handed writing, for kids, teens and adults.</p></header>
{sections}</div>"""
    schema = [{"@type": "CollectionPage", "name": "Handwriting guides", "url": url("/guides/"),
               "hasPart": [{"@type": "Article", "headline": g["title"], "url": url(g["path"])} for g in guides]}]
    write("/guides/", layout("/guides/", "Handwriting guides", "Step-by-step handwriting guides for kids, teens and adults: print, cursive, pencil grip and left-handed writing.", body, schema))


def build_workbooks():
    hw_books = [p for p in PRODUCTS if p["kind"] == "book" and p["group"] == "handwriting"]
    hw_print = [p for p in PRODUCTS if p["kind"] == "printable" and p["group"] == "handwriting"]
    more = [p for p in PRODUCTS if p["group"] == "more"]
    pick = """<table class="pick"><thead><tr><th>Who is writing?</th><th>Paperback (Amazon)</th><th>Printable (Etsy)</th></tr></thead><tbody>
<tr><td>Preschool, 3-5</td><td>Ready for School in 100 Days</td><td>Kindergarten Readiness Pack</td></tr>
<tr><td>Kids, 5-7</td><td>Handwriting Workbook for Kids 5-7</td><td>My First Handwriting Book</td></tr>
<tr><td>Kids, 8-12</td><td>Print Handwriting Practice 8-12</td><td>&ndash;</td></tr>
<tr><td>Teens, cursive</td><td>Cursive Workbook for Teens</td><td>Cursive Handwriting Workbook</td></tr>
<tr><td>Adults, neater print</td><td>&ndash;</td><td>Handwriting for Adults, Penmanship for Adults</td></tr>
<tr><td>Adults, cursive</td><td>Cursive Workbook for Adults</td><td>Cursive Practice Sheets (100 pages)</td></tr>
<tr><td>Left-handed</td><td>&ndash;</td><td>Left-Handed Handwriting</td></tr>
<tr><td>Lettering</td><td>&ndash;</td><td>Calligraphy Workbook</td></tr></tbody></table>"""
    body = f"""<div class="wrap"><header class="page-head"><h1>Handwriting workbooks</h1>
<p class="lede">Paperback workbooks on Amazon and instant-download printables on Etsy, made by the team behind this site.</p></header>
<section class="block"><h2>Which one is right for you?</h2>{pick}
<p class="meta">Paperback or printable? Paperbacks are bound and ready to go. Printables are cheaper, download instantly, and you can reprint pages as often as you need, which is great for siblings and classrooms.</p></section>
<section class="block"><h2>Paperback workbooks</h2><div class="pgrid">{''.join(product_card(p, True) for p in hw_books)}</div></section>
<section class="block"><h2>Printable practice sheets</h2><div class="pgrid">{''.join(product_card(p, True) for p in hw_print)}</div></section>
<section class="block"><h2>More books from our studio</h2><div class="pgrid">{''.join(product_card(p, True) for p in more)}</div></section></div>"""
    schema = [{"@type": "ItemList", "name": "Handwriting workbooks", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "item": {
            "@type": "Book", "name": p["full_title"], "bookFormat": "https://schema.org/Paperback",
            "author": {"@type": "Person", "name": "Mesmer Mesmer"}, "url": amazon_url(p["asin"]),
            "audience": {"@type": "Audience", "audienceType": p["audience"]}}}
        for i, p in enumerate(hw_books)]}]
    write("/workbooks/", layout("/workbooks/", "Handwriting workbooks for kids, teens & adults",
                                "Handwriting and cursive workbooks for preschoolers, kids, teens and adults, as paperbacks on Amazon or printable PDFs.", body, schema))


def build_printables():
    body = f"""<div class="wrap"><header class="page-head"><h1>Free handwriting printables</h1>
<p class="lede">Free handwriting paper and tracing sheets. Print at home or for your classroom. No email, no signup.</p></header>
<div class="dls">{''.join(printable_card(f) for f in PRINTABLES)}</div>
<section class="block prose"><h2 id="which-paper">Which paper should I print?</h2>
<p>Match the row height to the writer. <strong>Ages 4-7</strong> need big rows (about 1 inch) because their motor control is still developing.
<strong>Ages 8-11</strong> do best on medium rows. <strong>Teens and adults</strong> should practise at roughly the size they actually write, which is the narrow paper.
If you are learning cursive, use the <strong>slant guide</strong> paper so every letter leans the same way. Read more in our guide to
<a href="/guides/handwriting-paper-explained/">handwriting paper types</a>.</p>
<h2 id="want-more">Want a full program?</h2>
<p>These sheets are blank practice paper and a tracing set. For structured, day-by-day lessons, see the <a href="/workbooks/">workbooks</a>.</p>
<p>Free for personal and classroom use. Please link to this page rather than re-uploading the files.</p></section></div>"""
    schema = [{"@type": "CollectionPage", "name": "Free handwriting printables", "url": url("/free-printables/"),
               "hasPart": [{"@type": "DigitalDocument", "name": f["title"], "description": f["desc"],
                            "encodingFormat": "application/pdf", "url": url(f"/assets/printables/{f['file']}")}
                           for f in PRINTABLES]}]
    write("/free-printables/", layout("/free-printables/", "Free handwriting printables (PDF)",
                                      "Free printable handwriting paper and alphabet tracing sheets: primary K-2, grades 3-5, adult practice paper and cursive slant paper. No signup.", body, schema))


def build_static_pages():
    contact = f'<p>Questions or ideas for a guide? Email <a href="mailto:{e(SITE["contact_email"])}">{e(SITE["contact_email"])}</a>.</p>' if SITE.get("contact_email") else ""
    about = f"""<div class="wrap prose narrow"><header class="page-head"><h1>About Master Handwriting</h1></header>
<p>Master Handwriting is a small independent studio that makes handwriting practice materials: paperback workbooks published under the name Mesmer, and printable practice sheets.</p>
<p>This site is where we explain the method behind them. Every guide here is written to be useful on its own, whether or not you ever buy anything from us, and the practice paper on the <a href="/free-printables/">free printables</a> page is free to print.</p>
<h2>What we believe about handwriting</h2>
<ul><li><strong>Short, daily practice beats long, occasional practice.</strong> Ten focused minutes a day changes handwriting faster than an hour on a weekend.</li>
<li><strong>Fix the cause, not the symptom.</strong> Most messy writing comes down to a few things: grip, letter formation, sizing, spacing and slant.</li>
<li><strong>Practise real writing.</strong> Drills build the shapes; copying sentences, notes and quotes makes them stick.</li></ul>
<h2>Our products</h2><p>We sell <a href="/workbooks/">workbooks</a> on Amazon and printables on Etsy. When a guide mentions one of them, we say so.</p>
{contact}</div>"""
    write("/about/", layout("/about/", "About", "Who makes Master Handwriting and how we approach handwriting practice.", about,
                            [{"@type": "AboutPage", "url": url("/about/"), "about": ORG}]))
    privacy = """<div class="wrap prose narrow"><header class="page-head"><h1>Privacy &amp; disclosure</h1></header>
<h2>Disclosure</h2><p>We make and sell the workbooks and printables featured on this site. Product links go to Amazon or Etsy, and we earn money when you buy. As an Amazon Associate we earn from qualifying purchases.</p>
<h2>Privacy</h2><p>This site has no accounts, no comments and stores no personal data. We may use privacy-friendly, cookie-free analytics to count page views. If you sign up for our email list, your address is held by our email provider and used only to send the emails you asked for; you can unsubscribe at any time.</p>
<h2>Free printables</h2><p>Free for personal and classroom use. Please do not resell or re-host the files; link to the free printables page instead.</p></div>"""
    write("/privacy/", layout("/privacy/", "Privacy & disclosure", "Privacy policy and affiliate disclosure for Master Handwriting.", privacy))
    nf = """<div class="wrap prose narrow"><header class="page-head"><h1>Page not found</h1></header>
<p>That page has wandered off the line. Try the <a href="/guides/">guides</a>, the <a href="/free-printables/">free printables</a> or the <a href="/">home page</a>.</p></div>"""
    write("/404.html", layout("/404.html", "Page not found", "Page not found.", nf))


def build_meta_files(guides):
    pages = ["/", "/guides/", "/free-printables/", "/workbooks/", "/about/", "/privacy/"]
    items = [(p, TODAY) for p in pages] + [(g["path"], g["updated"]) for g in guides]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"<url><loc>{url(p)}</loc><lastmod>{d}</lastmod></url>\n" for p, d in items) + "</urlset>\n"
    write("/sitemap.xml", sm)
    write("/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {url('/sitemap.xml')}\n")
    write("/CNAME", SITE["domain"] + "\n")
    write("/.nojekyll", "")
    # llms.txt: a plain map of the site for AI assistants (GEO)
    lines = [f"# {SITE['name']}", "", f"> {SITE['description']}", "",
             "Master Handwriting publishes free handwriting guides and printable practice paper, and sells handwriting workbooks "
             "(paperbacks on Amazon under the author name Mesmer, and printable PDFs on Etsy).", "", "## Guides"]
    lines += [f"- [{g['title']}]({url(g['path'])}): {g['description']}" for g in guides]
    lines += ["", "## Free printables"]
    lines += [f"- [{f['title']}]({url('/assets/printables/' + f['file'])}): {f['desc']} ({f['audience']})" for f in PRINTABLES]
    lines += ["", "## Workbooks"]
    lines += [f"- [{p['full_title']}]({product_link(p)}): {p['blurb']} Audience: {p['audience']}."
              for p in PRODUCTS if p["group"] == "handwriting"]
    write("/llms.txt", "\n".join(lines) + "\n")


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(STATIC, os.path.join(OUT, "assets"))
    guides = load_guides()
    for g in guides:
        build_guide(g, guides)
    build_home(guides)
    build_guides_index(guides)
    build_workbooks()
    build_printables()
    build_static_pages()
    build_meta_files(guides)
    print(f"Built {len(guides)} guides into docs/")
    for w in sorted(set(WARNINGS)):
        print("WARNING:", w)
    if "--serve" in sys.argv:
        import http.server
        import functools
        h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
        print("Serving http://localhost:8000")
        http.server.ThreadingHTTPServer(("", 8000), h).serve_forever()


if __name__ == "__main__":
    main()
