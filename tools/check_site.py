"""Static checks for quanteraai.io (2026-12-05).

    python tools/check_site.py          structure + every internal link and anchor
    python tools/check_site.py --live   also request every app.quanteraai.io link

Fails (exit 1) on: a broken internal link or #anchor, a page without exactly
one <h1>, a missing canonical / description / Open Graph / CSP tag, the old
demo.quanteraai.io address, or the old "QuanteraAI LLC" name.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE_HOSTS = {"quanteraai.io", "www.quanteraai.io"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.h1 = 0
        self.meta: dict[str, str] = {}
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag in ("a", "link") and a.get("href"):
            if tag == "link" and a.get("rel") == "canonical":
                self.canonical = a["href"]
            elif tag == "a":
                self.links.append(a["href"])
        if tag in ("script", "img", "source") and a.get("src"):
            self.links.append(a["src"])
        if tag == "meta":
            key = a.get("name") or a.get("property") or a.get("http-equiv")
            if key:
                self.meta[key] = a.get("content", "")


def parse(path: Path) -> Page:
    page = Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


def resolve(source: Path, href: str) -> tuple[Path | None, str]:
    url, fragment = urldefrag(href)
    parsed = urlparse(url)
    if parsed.scheme in ("mailto", "tel"):
        return None, ""
    if parsed.scheme and parsed.netloc not in SITE_HOSTS:
        return None, ""
    path = parsed.path if parsed.scheme else url
    if not path:
        return source, fragment
    target = (ROOT / path.lstrip("/")) if path.startswith("/") else (source.parent / path)
    if target.is_dir() or path.endswith("/"):
        target = target / "index.html"
    return target.resolve(), fragment


def main(argv: list[str]) -> int:
    pages = sorted(p for p in ROOT.rglob("*.html") if ".git" not in p.parts and "tools" not in p.parts)
    parsed = {p.resolve(): parse(p) for p in pages}
    problems: list[str] = []
    app_links: set[str] = set()
    for path in pages:
        page = parsed[path.resolve()]
        name = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        forwarder = "http-equiv=\"refresh\"" in text
        if "demo.quanteraai.io" in text:
            problems.append(f"{name}: still links to demo.quanteraai.io")
        if "QuanteraAI LLC" in text:
            problems.append(f"{name}: says QuanteraAI LLC")
        if page.h1 != 1:
            problems.append(f"{name}: {page.h1} <h1> elements (want exactly 1)")
        for required in ("description", "Content-Security-Policy"):
            if required not in page.meta:
                problems.append(f"{name}: missing meta {required}")
        if not page.canonical:
            problems.append(f"{name}: missing canonical link")
        if not forwarder and "og:title" not in page.meta:
            problems.append(f"{name}: missing Open Graph tags")
        for href in page.links:
            if href.startswith("https://app.quanteraai.io"):
                app_links.add(urldefrag(href)[0])
                continue
            target, fragment = resolve(path, href)
            if target is None:
                continue
            if not target.exists():
                problems.append(f"{name}: broken link {href}")
                continue
            if fragment and target.suffix == ".html" and fragment not in parsed[target].ids:
                problems.append(f"{name}: link {href} — no #{fragment} on that page")
    for required in ("robots.txt", "sitemap.xml", "favicon.svg", "og-image.png", ".well-known/security.txt", "CNAME"):
        if not (ROOT / required).exists():
            problems.append(f"missing {required}")
    if "--live" in argv:
        for url in sorted(app_links):
            request = urllib.request.Request(url, method="GET", headers={"User-Agent": "quanteraai-site-check"})
            try:
                class NoRedirect(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self, *args, **kwargs):
                        return None
                opener = urllib.request.build_opener(NoRedirect)
                status = opener.open(request, timeout=20).status
            except urllib.error.HTTPError as error:
                status = error.code
            except Exception as error:  # noqa: BLE001
                status = f"error {error}"
            if not (isinstance(status, int) and status < 400):
                problems.append(f"app link {url} answered {status}")
    print(f"checked {len(pages)} pages, {sum(len(p.links) for p in parsed.values())} links, "
          f"{len(app_links)} distinct app links")
    for problem in problems:
        print("  ✗", problem)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
