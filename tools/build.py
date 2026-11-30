#!/usr/bin/env python3
"""Build step for lampbotics.com (stdlib only, idempotent).

Reads config/site.json (GA4 ID, promo, packages) and partials/*.html, then
rewrites in place, for every page listed in PAGES:
  * the whole <head> (title, description, canonical, Open Graph, Twitter,
    JSON-LD, Google Analytics)
  * <!-- NAV -->...<!-- /NAV --> and <!-- FOOTER -->...<!-- /FOOTER -->
  * <!-- BUILD:name attr="..." -->...<!-- /BUILD:name --> blocks
and regenerates sitemap.xml.

Usage: python3 tools/build.py        (deploy.sh runs it automatically)
"""
import datetime
import json
import math
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://lampbotics.com"
ASSET_V = "2026113002"
OG_IMG = f"{SITE}/assets/images/og-share-2026-12.png"
OG_ALT = ("LampBotics AI: custom kids' videos, browser games and short video for organizations, "
          "made by AI agents and guided by people.")

CFG = json.loads((ROOT / "config/site.json").read_text())
PROMO = CFG.get("promo") or {}
PROMO_ON = bool(PROMO.get("enabled")) and 0 < float(PROMO.get("percentOff") or 0) < 100
PCT = int(PROMO.get("percentOff") or 0)
PACKAGES = CFG["packages"]
GA_ID = (CFG.get("ga4MeasurementId") or "").strip()
if GA_ID and not re.fullmatch(r"G-[A-Z0-9]{4,16}", GA_ID):
    sys.exit(f"config/site.json: ga4MeasurementId {GA_ID!r} doesn't look like a GA4 ID (G-XXXXXXX)")

DOORS = {
    "christian": {"label": "Christian families & churches", "tag": "Christian families", "path": "/christian-families",
                  "who": "your family, Sunday school, VBS or church"},
    "families": {"label": "Families & educators", "tag": "Families & educators", "path": "/families",
                 "who": "your family, co-op or class"},
    "business": {"label": "Businesses & nonprofits", "tag": "Organizations", "path": "/business",
                 "who": "your business or nonprofit"},
}


def in_door(k, door):
    return door == "all" or door in k["doors"]

# file -> (canonical path or None for noindex, title, description, schema kind)
PAGES = {
    "index.html": ("/", "LampBotics AI | Custom kids' videos, games & short video, made by AI agents",
        "Done-for-you media from our AI studio: seasons of custom kids' learning videos and browser games "
        "for churches, families and educators, and short video for organizations.", "home"),
    "christian-families.html": ("/christian-families", "Bible & faith videos for Christian families, Sunday schools and VBS | LampBotics AI",
        "Seasons of short faith-based learning videos and simple browser games for Christian families, "
        "Sunday schools, VBS and co-ops. Broadly Christian, clear prices.", "christian"),
    "families.html": ("/families", "Custom learning video seasons for families, co-ops and classes | LampBotics AI",
        "Custom seasons of short learning videos and simple browser games for parent groups, homeschool "
        "co-ops and classes, on any topic you teach. Fixed scope, clear prices.", "families"),
    "business.html": ("/business", "Short videos for businesses & nonprofits | LampBotics AI",
        "Done-for-you seasons of Reels and Shorts, monthly video plans and podcasts for businesses and "
        "nonprofits that want to be seen without learning AI tools.", "business"),
    "start.html": ("/start", "Start a project | LampBotics AI",
        "Tell us what you'd like to build. Chat with Lumi, our intake assistant, or use a simple form, "
        "and a person on our team will follow up.", "page"),
    "about.html": ("/about", "About LampBotics AI | Autonomous media studios, guided by people",
        "LampBotics AI runs autonomous media studios: AI agents make kids' shows, podcasts, apps and games, "
        "and now custom media for families and organizations.", "page"),
    "how-we-work.html": ("/how-we-work", "How We Work | LampBotics AI",
        "How LampBotics AI works: AI agents research, draft and check their work, and people set the "
        "direction and stay in charge. Our principles for responsible AI media.", "page"),
    "contact.html": ("/contact", "Contact LampBotics AI | Families, organizations & partners",
        "Get in touch with LampBotics AI about a custom video or game, short video for your organization, "
        "or partnering. Email lampbotics@gmail.com.", "page"),
    "privacy.html": ("/privacy", "Privacy | LampBotics AI",
        "What LampBotics AI collects when you ask about a project, how the intake chat works, and how to "
        "have your information deleted.", "page"),
    "products/faithtime/index.html": ("/products/faithtime/", "FaithTime: AI-presented daily devotionals | LampBotics AI",
        "FaithTime shares short, AI-presented daily devotional videos on Instagram and TikTok: "
        "a moment of hope and reflection that pauses the scroll.", "page"),
    "products/lamppath/index.html": ("/products/lamppath/", "LampPath: an AI companion for Christian devotion | LampBotics AI",
        "LampPath is a gentle AI companion for Christian devotion: daily reflections and prayer "
        "prompts that support your own discernment, at a contemplative pace.", "page"),
    "projects/synthetic-history/index.html": ("/projects/synthetic-history/", "Synthetic History Podcast | LampBotics AI",
        "A podcast made by AI agents that explores history's what-ifs: deep dives into real "
        "events and counterfactual scenarios, from the LampBotics AI lab.", "page"),
    "projects/mirage-alley/index.html": ("/projects/mirage-alley/", "The Mirage Alley Podcast | LampBotics AI",
        "Original short fiction made by AI agents: atmospheric stories that blur the line "
        "between real and imagined. A podcast from the LampBotics AI lab.", "page"),
    "projects/lamptales/index.html": ("/projects/lamptales/", "LampTales: AI storytelling experiments | LampBotics AI",
        "Narrative experiments from the LampBotics AI lab, exploring the boundaries of "
        "AI-generated storytelling and narrative structure.", "page"),
    "404.html": (None, "Page not found | LampBotics AI",
        "This page could not be found. Head back to LampBotics AI for custom kids' videos, games and short video.", "page"),
}

ORG_ID = f"{SITE}/#org"
SAME_AS = [
    "https://www.youtube.com/@LampBoticsKids",
    "https://open.spotify.com/show/5mYUYc1UG6PDPk1sd6t3O1",
    "https://podcasts.apple.com/us/podcast/bots-save-america/id6832814172",
    "https://www.linkedin.com/company/lampbotics-ai/",
    "https://substack.com/@lampbotics",
]


# ---------------------------------------------------------------- pricing
def promo_price(p):
    return math.floor(p * (100 - PCT) / 100) if PROMO_ON else p


def money(n):
    return f"${n:,}"


def per(pkg, short=False):
    if pkg.get("per") == "month":
        return "/mo" if short else " per month"
    return ""


def price_html(pkg):
    if pkg["price"] is None:
        return '<p class="price"><strong class="price__now price__now--quote">Quoted per project</strong></p>'
    now = promo_price(pkg["price"])
    p = per(pkg, short=True)
    if PROMO_ON:
        return (f'<p class="price"><s class="price__was" aria-label="Regular price {money(pkg["price"])}{per(pkg)}">'
                f'{money(pkg["price"])}{p}</s> <strong class="price__now">{money(now)}<small>{p}</small></strong></p>')
    return f'<p class="price"><strong class="price__now">{money(now)}<small>{p}</small></strong></p>'


def promo_badge(_attrs=None):
    if not PROMO_ON:
        return ""
    return f'<span class="promo-badge">{escape(PROMO.get("label") or "Promo")}: {PCT}% off</span>'


def render_pricing(attrs):
    door = attrs.get("door", "all")
    pkgs = sorted(PACKAGES, key=lambda k: (0 if in_door(k, door) else 1))
    out = []
    if PROMO_ON:
        out.append(f'<p class="pricing__promo">{promo_badge()} '
                   f'<span>For our first clients. Prices below already include it.</span></p>')
    out.append('<div class="price-grid">')
    for k in pkgs:
        mine = in_door(k, door)
        home = door if door in k["doors"] else k["doors"][0]
        tag = " · ".join(DOORS[d]["tag"] for d in k["doors"])
        fam = "business" if "business" in k["doors"] else "families"
        items = "".join(f"<li>{escape(i)}</li>" for i in k["includes"])
        out.append(
            f'<article class="price-card price-card--{fam}{"" if mine else " price-card--other"}" id="pkg-{k["id"]}">'
            f'<span class="price-card__tag">{escape(tag)}</span>'
            f'<h3 class="price-card__name">{escape(k["name"])}</h3>'
            f'{price_html(k)}'
            f'<p class="price-card__summary">{escape(k["summary"])}</p>'
            f'<ul class="price-card__list">{items}</ul>'
            f'<a class="btn {"btn--primary" if mine else "btn--secondary"} btn--small" '
            f'href="/start?for={home}&amp;package={k["id"]}" aria-label="{"Get a quote for a" if k["price"] is None else "Get started with"} {escape(k["name"])}">'
            f'{"Get a quote" if k["price"] is None else "Get started"}</a>'
            f'</article>')
    out.append('</div>')
    out.append('<p class="pricing__note"><strong>Fixed scope, plainly stated.</strong> Before we start, we agree in '
               'writing on exactly what you get. Family seasons include 2 revision rounds per season; business videos '
               'include 1 revision round per video. Anything beyond that scope is quoted separately before any work '
               'begins. Browser games and podcasts are quoted case by case. We don\'t build custom apps.</p>')
    return "\n".join(out)


def render_promo_line(attrs):
    door = attrs.get("door", "all")
    priced = [k for k in PACKAGES if k["price"] is not None and in_door(k, door)]
    low = min(priced, key=lambda k: k["price"])
    if PROMO_ON:
        return (f'<span class="promo-line">Packages from <s>{money(low["price"])}</s> '
                f'<strong>{money(promo_price(low["price"]))}</strong> · {promo_badge()}</span>')
    return f'<span class="promo-line">Packages from <strong>{money(low["price"])}</strong></span>'


def render_package_options(_attrs):
    opts = ['<option value="">Not sure yet</option>']
    for k in PACKAGES:
        price = "quoted per project" if k["price"] is None else money(promo_price(k["price"])) + per(k, True)
        opts.append(f'<option value="{k["id"]}" data-doors="{" ".join(k["doors"])}">{escape(k["name"])} ({price})</option>')
    return "\n".join(opts)


def render_cta(attrs):
    door = attrs.get("door", "")
    if door in DOORS:
        d = DOORS[door]
        buttons = (f'<a href="/start?for={door}" class="btn btn--primary">Start your project</a>'
                   f'<a href="{d["path"]}#pricing" class="btn btn--secondary">See prices</a>')
        lede = (f"Tell Lumi, our intake assistant, what you have in mind for {d['who']}. It takes about five "
                "minutes, and a person on our team follows up.")
    else:
        buttons = ('<a href="/start?for=christian" class="btn btn--primary">For my church or Christian family</a>'
                   '<a href="/start?for=families" class="btn btn--secondary">For my family, co-op or class</a>'
                   '<a href="/start?for=business" class="btn btn--secondary">For my business or nonprofit</a>')
        lede = ("Seasons of custom kids' learning videos and browser games, or short video for your organization. "
                "Pick your door, tell us what you need, and a person on our team follows up.")
    return (f'<section class="section container cta-wrap" aria-labelledby="cta-title">'
            f'<div class="cta-banner" data-animate>'
            f'<div class="cta-banner__lamp" aria-hidden="true"><img src="/assets/images/favicon.svg" width="88" height="88" alt=""></div>'
            f'<div><h2 id="cta-title" class="cta-banner__title">Do you want to build something?</h2>'
            f'<p class="cta-banner__lede">{lede}</p>'
            f'<div class="btn-row">{buttons}</div></div></div></section>')


BLOCKS = {
    "pricing": render_pricing,
    "promo-line": render_promo_line,
    "promo-badge": promo_badge,
    "package-options": render_package_options,
    "cta": render_cta,
}


# ---------------------------------------------------------------- structured data
def offer(k):
    o = {"@type": "Offer", "name": k["name"], "description": k["summary"],
         "price": str(promo_price(k["price"])), "priceCurrency": "USD",
         "url": f"{SITE}{DOORS[k['doors'][0]]['path']}#pkg-{k['id']}"}
    if k.get("per") == "month":
        o["priceSpecification"] = {"@type": "UnitPriceSpecification", "price": str(promo_price(k["price"])),
                                   "priceCurrency": "USD", "unitCode": "MON", "referenceQuantity":
                                   {"@type": "QuantitativeValue", "value": 1, "unitCode": "MON"}}
    return o


def service(door, name, desc, audience):
    priced = [k for k in PACKAGES if door in k["doors"] and k["price"] is not None]
    return {"@type": "Service", "@id": f"{SITE}{DOORS[door]['path']}#service", "name": name,
            "serviceType": "Custom media production", "description": desc,
            "provider": {"@id": ORG_ID}, "audience": {"@type": "Audience", "audienceType": audience},
            "hasOfferCatalog": {"@type": "OfferCatalog", "name": f"{name} packages",
                                "itemListElement": [offer(k) for k in priced]}}


SERVICES = {
    "christian": service("christian", "Faith-based learning video seasons for Christian families and churches",
                         "Seasons of short, broadly Christian learning videos and simple browser games for Christian "
                         "families, Sunday schools, VBS and faith-based co-ops, produced by AI agents with people in charge.",
                         "Christian families, Sunday schools, VBS programs and faith-based co-ops"),
    "families": service("families", "Learning video seasons for families and educators",
                        "Seasons of short custom learning videos and simple browser games for parent groups, homeschool "
                        "co-ops and classes, produced by AI agents with people in charge.",
                        "Parent groups, homeschool co-ops, classes and parents"),
    "business": service("business", "Short video and podcasts for businesses and nonprofits",
                        "Done-for-you seasons of Reels and Shorts, monthly video plans and podcasts for businesses "
                        "and nonprofits, produced by AI agents with people in charge.",
                        "Small businesses, local service businesses and nonprofits"),
}


def jsonld(kind, path, title):
    graph = []
    if kind == "home":
        graph += [
            {"@type": "Organization", "@id": ORG_ID, "name": "LampBotics AI", "legalName": "LampBotics LLC",
             "url": f"{SITE}/", "logo": f"{SITE}/assets/images/logo-512.png", "email": CFG["contactEmail"],
             "description": "Autonomous media studios guided by people: AI agents make kids' shows, podcasts, "
                            "apps and games, and custom media for families and organizations.",
             "sameAs": SAME_AS},
            {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": "LampBotics AI",
             "publisher": {"@id": ORG_ID}, "inLanguage": "en"},
            {"@type": "PodcastSeries", "name": "Bots Save America",
             "url": "https://podcasts.apple.com/us/podcast/bots-save-america/id6832814172",
             "publisher": {"@id": ORG_ID}},
            {"@type": "VideoGame", "name": "Bible Planet", "url": "https://bibleplanet.lampbotics.com/",
             "description": "Walk the first-century world of the book of Acts in an illustrated travel journal. "
                            "Free in your browser.",
             "gamePlatform": "Web browser", "inLanguage": ["en", "zh", "ja"],
             "image": f"{SITE}/assets/images/bibleplanet/jerusalem.webp",
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "publisher": {"@id": ORG_ID}},
            SERVICES["christian"], SERVICES["families"], SERVICES["business"],
        ]
    elif kind in SERVICES:
        graph += [{"@type": "Organization", "@id": ORG_ID, "name": "LampBotics AI", "url": f"{SITE}/"},
                  SERVICES[kind]]
    if path and path != "/":
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": title.split(" | ")[0], "item": SITE + path}]})
    return {"@context": "https://schema.org", "@graph": graph} if graph else None


# ---------------------------------------------------------------- head
def head(file, path, title, desc, kind):
    a = lambda s: escape(s, quote=True)
    L = ['<meta charset="UTF-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
         f'<title>{escape(title, quote=False)}</title>',
         f'<meta name="description" content="{a(desc)}">']
    if path is None:
        L.append('<meta name="robots" content="noindex">')
    else:
        L.append(f'<link rel="canonical" href="{SITE + path}">')
    L += ['<meta name="theme-color" content="#fff9ed">', '<meta name="author" content="LampBotics LLC">']
    if path is not None:
        L += ['',
              '<meta property="og:site_name" content="LampBotics AI">',
              '<meta property="og:locale" content="en_US">',
              '<meta property="og:type" content="website">',
              f'<meta property="og:url" content="{SITE + path}">',
              f'<meta property="og:title" content="{a(title)}">',
              f'<meta property="og:description" content="{a(desc)}">',
              f'<meta property="og:image" content="{OG_IMG}">',
              '<meta property="og:image:type" content="image/png">',
              '<meta property="og:image:width" content="1200">',
              '<meta property="og:image:height" content="630">',
              f'<meta property="og:image:alt" content="{a(OG_ALT)}">',
              '<meta name="twitter:card" content="summary_large_image">',
              f'<meta name="twitter:title" content="{a(title)}">',
              f'<meta name="twitter:description" content="{a(desc)}">',
              f'<meta name="twitter:image" content="{OG_IMG}">',
              f'<meta name="twitter:image:alt" content="{a(OG_ALT)}">']
    L += ['',
          '<link rel="preconnect" href="https://fonts.googleapis.com">',
          '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
          '<link href="https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,500;0,600;1,500;1,600&family=Nunito:wght@500;700;800;900&display=swap" rel="stylesheet">',
          f'<link rel="stylesheet" href="/assets/css/styles.css?v={ASSET_V}">',
          '<link rel="icon" type="image/svg+xml" href="/assets/images/favicon.svg">',
          '<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">']
    ld = jsonld(kind, path, title)
    if ld:
        L += ['', '<script type="application/ld+json">',
              json.dumps(ld, indent=2, ensure_ascii=False).replace("</", "<\\/"), '</script>']
    if GA_ID:
        L += ['', '<!-- Google Analytics: set ga4MeasurementId in config/site.json -->',
              f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>',
              "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
              f"gtag('js',new Date());gtag('config','{GA_ID}');</script>"]
    body = "\n".join(("  " + "\n  ".join(x.splitlines())) if x else "" for x in L)
    return "<head>\n" + body + "\n</head>"


# ---------------------------------------------------------------- main
BLOCK_RE = re.compile(r'<!-- BUILD:([a-z-]+)((?: [a-z]+="[^"]*")*) -->.*?<!-- /BUILD:\1 -->', re.S)
ATTR_RE = re.compile(r'([a-z]+)="([^"]*)"')


def fill_block(m):
    name, attrs = m.group(1), dict(ATTR_RE.findall(m.group(2)))
    if name not in BLOCKS:
        sys.exit(f"unknown build block {name}")
    return f"<!-- BUILD:{name}{m.group(2)} -->{BLOCKS[name](attrs)}<!-- /BUILD:{name} -->"


def mark_active(nav, path):
    if not path or path == "/":
        return nav
    return nav.replace(f'href="{path}" class="nav__link"',
                       f'href="{path}" class="nav__link nav__link--active" aria-current="page"')


def main():
    nav = (ROOT / "partials/nav.html").read_text().rstrip("\n")
    footer = (ROOT / "partials/footer.html").read_text().rstrip("\n")
    for file, (path, title, desc, kind) in PAGES.items():
        assert len(desc) <= 170, (file, len(desc))
        p = ROOT / file
        s = p.read_text()
        s, n = re.subn(r"<head>.*?</head>", lambda m: head(file, path, title, desc, kind), s, count=1, flags=re.S)
        assert n == 1, f"{file}: no <head>"
        s, n = re.subn(r"<!-- NAV -->.*?<!-- /NAV -->", lambda m: f"<!-- NAV -->\n{mark_active(nav, path)}\n  <!-- /NAV -->", s, flags=re.S)
        assert n == 1, f"{file}: NAV markers"
        s, n = re.subn(r"<!-- FOOTER -->.*?<!-- /FOOTER -->", lambda m: f"<!-- FOOTER -->\n{footer}\n  <!-- /FOOTER -->", s, flags=re.S)
        assert n == 1, f"{file}: FOOTER markers"
        s = BLOCK_RE.sub(fill_block, s)
        s = re.sub(r'(/assets/js/[a-z]+\.js)\?v=\d+', rf'\1?v={ASSET_V}', s)
        p.write_text(s)
    today = datetime.date.today().isoformat()
    urls = "".join(f"  <url>\n    <loc>{SITE}{v[0]}</loc>\n    <lastmod>{today}</lastmod>\n  </url>\n"
                   for v in PAGES.values() if v[0])
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{urls}</urlset>\n")
    print(f"built {len(PAGES)} pages · promo {'on ' + str(PCT) + '%' if PROMO_ON else 'off'} · "
          f"GA {'on ' + GA_ID if GA_ID else 'off (no ID set)'}")


if __name__ == "__main__":
    main()
