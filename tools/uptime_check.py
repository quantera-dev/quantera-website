"""Uptime check for QuanteraAI (2026-12-05) — run by .github/workflows/uptime.yml
every 5 minutes on GitHub Actions (free for this public repository).

Checks, each retried 3 times 20 s apart before counting as down:
  quanteraai.io            200 and the brand name on the page
  app.quanteraai.io/login  200
  app.quanteraai.io/pricing 200 and plan names — the page is rendered from the
                           API's plan catalog, so this proves web -> API works
  api.quanteraai.io/healthz 200 and {"status": "ok"}
  HTTPS certificates of all three hosts valid for at least 14 more days

Prints a Markdown report. With --json FILE it writes {"results": [...]} for the
workflow to send to Platform Console → Uptime (POST /platform/uptime/report).
With --state FILE it remembers the last status between runs and sets
`alert=true` in $GITHUB_OUTPUT only when an outage STARTS — the workflow then
fails that one run, so GitHub emails the repository owner privately even if
the whole server is down. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

UA = "QuanteraAI-uptime-check/1.0 (+https://quanteraai.io)"
TRIES, PAUSE = 3, 20
CERT_MIN_DAYS = 14


def fetch(url: str) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""


def page_check(url: str, must_contain: list[str]):
    def run() -> str | None:
        status, body = fetch(url)
        if status != 200:
            return f"HTTP {status}"
        missing = [text for text in must_contain if text not in body]
        return f"page loaded but is missing {missing}" if missing else None
    return run


def health_check(url: str):
    def run() -> str | None:
        status, body = fetch(url)
        if status != 200:
            return f"HTTP {status}"
        try:
            return None if json.loads(body).get("status") == "ok" else f"unexpected body {body[:80]!r}"
        except ValueError:
            return f"not JSON: {body[:80]!r}"
    return run


def cert_check(host: str):
    def run() -> str | None:
        context = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=15) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                expires = ssl.cert_time_to_seconds(tls.getpeercert()["notAfter"])
        days = (expires - time.time()) / 86400
        return None if days >= CERT_MIN_DAYS else f"certificate expires in {days:.1f} days"
    return run


CHECKS = [
    ("Website (quanteraai.io)", page_check("https://quanteraai.io/", ["QuanteraAI"])),
    ("App sign-in (app.quanteraai.io/login)", page_check("https://app.quanteraai.io/login", ["QuanteraAI"])),
    ("App pricing via API (app.quanteraai.io/pricing)",
     page_check("https://app.quanteraai.io/pricing", ["Developer", "Professional", "Business"])),
    ("API health (api.quanteraai.io/healthz)", health_check("https://api.quanteraai.io/healthz")),
    ("HTTPS certificate: quanteraai.io", cert_check("quanteraai.io")),
    ("HTTPS certificate: app.quanteraai.io", cert_check("app.quanteraai.io")),
    ("HTTPS certificate: api.quanteraai.io", cert_check("api.quanteraai.io")),
]


def attempt(check) -> str | None:
    problem = None
    for n in range(TRIES):
        try:
            problem = check()
        except Exception as error:  # noqa: BLE001 — any failure to connect is "down"
            problem = f"{type(error).__name__}: {error}"
        if problem is None:
            return None
        if n < TRIES - 1:
            time.sleep(PAUSE)
    return problem


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", help="write the results here for the Uptime report")
    parser.add_argument("--state", help="file that remembers the previous status between runs")
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows, down, results = [], [], []
    for name, check in CHECKS:
        problem = attempt(check)
        rows.append(f"| {name} | {'✅ up' if problem is None else '❌ ' + problem} |")
        results.append({"name": name, "ok": problem is None, "detail": (problem or "up")[:290]})
        if problem is not None:
            down.append(name)
    status = "down" if down else "up"
    report = "\n".join([f"Checked {now} from GitHub Actions ({TRIES} tries, {PAUSE}s apart).", "",
                        "| Check | Result |", "|---|---|", *rows])
    print(report)

    previous = None
    if args.state and os.path.exists(args.state):
        with open(args.state, encoding="utf-8") as f:
            previous = f.read().strip() or None
    alert = status == "down" and previous != "down"
    if args.state:
        os.makedirs(os.path.dirname(os.path.abspath(args.state)), exist_ok=True)
        with open(args.state, "w", encoding="utf-8") as f:
            f.write(status)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"results": results}, f)
    print(f"\nstatus={status} previous={previous} alert={str(alert).lower()}")

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"status={status}\n")
            f.write(f"alert={str(alert).lower()}\n")
            f.write(f"failed={', '.join(down)}\n")
    return 0  # the workflow decides what to do; a failed check isn't a failed job


if __name__ == "__main__":
    sys.exit(main())
