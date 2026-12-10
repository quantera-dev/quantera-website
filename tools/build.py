"""Rebuilds the shared parts of every page on quanteraai.io (2026-12-05).

    python tools/build.py          rewrite the pages in place
    python tools/build.py --check  exit 1 if any page is out of date (CI)

From tools/site.json it writes, into each page:
  * the header (logo, navigation, Sign In / Start Free) and footer, identical
    everywhere and matching the app's public pages (app.quanteraai.io);
  * the SEO block before </head>: canonical URL, Open Graph and Twitter tags,
    theme colour, and on the homepage JSON-LD structured data;
  * a Content-Security-Policy <meta> that allows only the origins the site
    really uses, with a sha256 hash for each inline script (no 'unsafe-inline'
    for scripts);
  * the favicon link, and the company name ("QuanteraAI Inc.").
It also writes the two legal forwarders (terms.html, privacy.html → the
official documents in the app), sitemap.xml and robots.txt.

Page content between header and footer is never touched. Idempotent: running
it twice changes nothing the second time.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "tools" / "site.json").read_text(encoding="utf-8"))
SITE = CONFIG["site_url"]
APP = CONFIG["app_url"]
ESC = lambda value: html.escape(str(value), quote=True)  # noqa: E731

MARK = ('<svg class="brand-mark" viewBox="0 0 40 40" width="28" height="28" fill="none" '
        'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        '<circle cx="20" cy="20" r="7" stroke="currentColor" stroke-width="2.5"/>'
        '<circle cx="20" cy="20" r="14" stroke="currentColor" stroke-width="1.75" stroke-opacity="0.45"/>'
        '<circle class="brand-mark-dot" cx="20" cy="20" r="3"/></svg>')


def is_active(item: dict, path: str) -> bool:
    return any(path == m or (m.endswith("/") and path.startswith(m)) for m in item["match"])


def render_nav(path: str) -> str:
    items = []
    for item in CONFIG["nav"]:
        current = ' aria-current="page"' if is_active(item, path) else ""
        cls = "nav-link active" if current else "nav-link"
        items.append(f'<li><a href="{ESC(item["href"])}" class="{cls}"{current}>{ESC(item["label"])}</a></li>')
    return (
        '<nav class="navbar" aria-label="Main">\n'
        '        <div class="container">\n'
        f'            <a class="nav-brand" href="/" aria-label="{ESC(CONFIG["brand"])} home">{MARK}'
        f'<span class="brand-name">{ESC(CONFIG["brand"])}</span></a>\n'
        '            <ul class="nav-menu" id="nav-menu">\n'
        + "".join(f"                {i}\n" for i in items) +
        '                <li class="nav-actions">'
        f'<a href="{APP}/login" class="nav-link nav-signin" data-beacon="sign_in_click">Sign In</a>'
        f'<a href="{APP}/start" class="btn btn-primary btn-nav" data-beacon="start_free_click">Start Free</a></li>\n'
        '            </ul>\n'
        '            <button class="hamburger" type="button" aria-label="Open menu" aria-expanded="false" '
        'aria-controls="nav-menu"><span></span><span></span><span></span></button>\n'
        '        </div>\n'
        '    </nav>'
    )


def render_footer() -> str:
    columns = []
    for column in CONFIG["footer"]:
        links = "".join(f'<li><a href="{ESC(href)}">{ESC(label)}</a></li>' for label, href in column["links"])
        columns.append(f'<div class="footer-column"><h4>{ESC(column["title"])}</h4><ul>{links}</ul></div>')
    year = CONFIG.get("copyright_year", date.today().year)  # fixed, so --check is stable across New Year
    return (
        '<footer class="footer">\n'
        '        <div class="container">\n'
        '            <div class="footer-content">\n'
        '                <div class="footer-brand">\n'
        f'                    <a class="footer-logo" href="/" aria-label="{ESC(CONFIG["brand"])} home">{MARK}'
        f'<span>{ESC(CONFIG["brand"])}</span></a>\n'
        f'                    <p>{ESC(CONFIG["tagline"])}</p>\n'
        f'                    <p><a class="footer-email" href="mailto:{ESC(CONFIG["email"])}">{ESC(CONFIG["email"])}</a></p>\n'
        f'                    <p class="footer-cta"><a href="{APP}/start" class="btn btn-primary" data-beacon="start_free_click">Start Free</a>'
        f'<a href="{APP}/login" class="footer-signin" data-beacon="sign_in_click">Sign In</a></p>\n'
        '                </div>\n'
        f'                <nav class="footer-links" aria-label="Footer">{"".join(columns)}</nav>\n'
        '            </div>\n'
        '            <div class="footer-bottom">\n'
        f'                <p>&copy; {year} {ESC(CONFIG["company"])} All rights reserved. · '
        f'<a href="{ESC(CONFIG["linkedin"])}" rel="noopener" target="_blank">LinkedIn</a></p>\n'
        '            </div>\n'
        '        </div>\n'
        '    </footer>'
    )


def jsonld() -> str:
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "@id": f"{SITE}/#organization", "name": CONFIG["company"],
             "alternateName": CONFIG["brand"], "url": f"{SITE}/", "logo": f"{SITE}/favicon.svg",
             "email": CONFIG["email"], "sameAs": [CONFIG["linkedin"]],
             "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": CONFIG["email"],
                              "url": f"{APP}/support"}},
            {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": CONFIG["brand"],
             "publisher": {"@id": f"{SITE}/#organization"}},
            {"@type": "SoftwareApplication", "name": CONFIG["brand"], "url": APP,
             "applicationCategory": "SecurityApplication", "operatingSystem": "Web",
             "description": "Finds quantum-vulnerable cryptography in source code, builds a Cryptographic Bill of "
                            "Materials, and generates and verifies post-quantum migrations (ML-KEM, ML-DSA) for "
                            "supported patterns.",
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD", "url": f"{APP}/pricing",
                        "description": "Free plan — see the pricing page for paid plans."},
             "publisher": {"@id": f"{SITE}/#organization"}},
        ],
    }
    return f'<script type="application/ld+json">{json.dumps(graph, separators=(",", ":"))}</script>'


def seo_block(page: dict, title: str, description: str) -> str:
    url = SITE + page["path"] if page["path"] != "/" else f"{SITE}/"
    kind = page.get("type", "website")
    tags = [
        f'<link rel="canonical" href="{ESC(url)}">',
        '<meta name="theme-color" content="#2563EB">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:site_name" content="{ESC(CONFIG["brand"])}">',
        f'<meta property="og:title" content="{ESC(title)}">',
        f'<meta property="og:description" content="{ESC(description)}">',
        f'<meta property="og:url" content="{ESC(url)}">',
        f'<meta property="og:image" content="{ESC(CONFIG["og_image"])}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{ESC(title)}">',
        f'<meta name="twitter:description" content="{ESC(description)}">',
        f'<meta name="twitter:image" content="{ESC(CONFIG["og_image"])}">',
    ]
    if page["path"] == "/":
        tags.append(jsonld())
    return "<!-- seo:start -->\n    " + "\n    ".join(tags) + "\n    <!-- seo:end -->\n"


CSP_TEMPLATE = (
    "default-src 'self'; script-src 'self' {hashes}; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; media-src 'self'; "
    "connect-src 'self' https://api.web3forms.com https://api.quanteraai.io; "
    "form-action 'self' https://api.web3forms.com https://app.quanteraai.io; base-uri 'self'; object-src 'none'"
)
INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>(.*?)</script>", re.S)


def with_csp(document: str) -> str:
    document = re.sub(r'\s*<meta http-equiv="Content-Security-Policy"[^>]*>', "", document)
    hashes = sorted({"'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'"
                     for body in INLINE_SCRIPT.findall(document)})
    meta = f'<meta http-equiv="Content-Security-Policy" content="{CSP_TEMPLATE.format(hashes=" ".join(hashes))}">'
    viewport = re.search(r'<meta name="viewport"[^>]*>', document)
    assert viewport, "page has no viewport meta"
    return document[:viewport.end()] + "\n    " + meta + document[viewport.end():]


def set_title_and_description(document: str, page: dict) -> tuple[str, str, str]:
    if "title" in page:
        document = re.sub(r"<title>.*?</title>", f"<title>{ESC(page['title'])}</title>", document, count=1, flags=re.S)
    if "description" in page:
        document = re.sub(r'<meta name="description" content="[^"]*">',
                          f'<meta name="description" content="{ESC(page["description"])}">', document, count=1)
    title = html.unescape(re.search(r"<title>(.*?)</title>", document, re.S).group(1).strip())
    match = re.search(r'<meta name="description" content="([^"]*)">', document)
    description = html.unescape(match.group(1)) if match else CONFIG["tagline"]
    return document, title, description


def build_page(relative: str, page: dict) -> str:
    source = ROOT / relative
    document = source.read_text(encoding="utf-8")
    document = re.sub(r'<nav class="navbar".*?</nav>', lambda _: render_nav(page["path"]), document, count=1, flags=re.S)
    document = re.sub(r'<footer class="footer">.*?</footer>', lambda _: render_footer(), document, count=1, flags=re.S)
    document = re.sub(r'<link rel="icon"[^>]*>', '<link rel="icon" type="image/svg+xml" href="/favicon.svg">', document,
                      count=1)
    document = document.replace("QuanteraAI LLC", CONFIG["company"])
    document = document.replace("https://demo.quanteraai.io/", f"{APP}/start")
    document = re.sub(r'<script src="(?:/)?script\.js"( defer)?></script>', '<script src="/script.js" defer></script>',
                      document)
    document, title, description = set_title_and_description(document, page)
    document = re.sub(r"\s*<!-- seo:start -->.*?<!-- seo:end -->\n", "\n", document, flags=re.S)
    document = document.replace("</head>", "    " + seo_block(page, title, description) + "</head>", 1)
    beacon = page.get("beacon")
    document = re.sub(r"<body[^>]*>", f'<body data-beacon="{beacon}">' if beacon else "<body>", document, count=1)
    return with_csp(document)


def build_forwarder(relative: str, page: dict) -> str:
    target = page["redirect"]
    title = page["title"]
    name = title.split(" | ")[0]
    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="{ESC(CONFIG['company'])}'s official {ESC(name)} is published at {ESC(target)}.">
    <meta name="robots" content="noindex, follow">
    <meta http-equiv="refresh" content="0; url={ESC(target)}">
    <title>{ESC(title)}</title>
    <link rel="canonical" href="{ESC(target)}">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/styles.css">
</head>
<body>
    <nav class="navbar"></nav>

    <section class="page-header">
        <div class="container">
            <h1>{ESC(name)}</h1>
            <p class="page-lede">{ESC(CONFIG['company'])}'s official {ESC(name)} now lives with the product, next to
            the Refund Policy and Support. Taking you there…</p>
            <p style="margin-top: 1.5rem;"><a class="btn btn-primary" href="{ESC(target)}">Read the {ESC(name)}</a></p>
        </div>
    </section>

    <footer class="footer"></footer>
    <script src="/script.js" defer></script>
</body>
</html>
"""
    (ROOT / relative).write_text(body, encoding="utf-8")
    return build_page(relative, {**page, "path": page["path"]})


def sitemap() -> str:
    today = date.today().isoformat()
    urls = []
    for page in CONFIG["pages"].values():
        if "redirect" in page:
            continue
        loc = f"{SITE}/" if page["path"] == "/" else SITE + page["path"]
        urls.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod><priority>{page.get('priority', '0.5')}</priority></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls) + "\n</urlset>\n")


ROBOTS = f"""User-agent: *
Allow: /

Sitemap: {SITE}/sitemap.xml
"""


def main(argv: list[str]) -> int:
    check = "--check" in argv
    outputs: dict[str, str] = {}
    for relative, page in CONFIG["pages"].items():
        outputs[relative] = build_forwarder(relative, page) if "redirect" in page and not check else (
            build_page(relative, page))
    outputs["sitemap.xml"] = sitemap()
    outputs["robots.txt"] = ROBOTS
    missing = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html")
               if ".git" not in p.parts and "tools" not in p.parts and p.relative_to(ROOT).as_posix() not in CONFIG["pages"]]
    if missing:
        print("pages missing from tools/site.json:", ", ".join(missing))
        return 1
    stale = []
    for relative, content in outputs.items():
        target = ROOT / relative
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if relative == "sitemap.xml" and current is not None:
            current = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{date.today().isoformat()}</lastmod>", current)
        if current != content:
            stale.append(relative)
            if not check:
                target.write_text(content, encoding="utf-8", newline="\n")
    if check:
        if stale:
            print("out of date:", ", ".join(stale))
            return 1
        print("all pages up to date")
        return 0
    print(f"rebuilt {len(stale)} file(s): {', '.join(stale) if stale else 'nothing changed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
