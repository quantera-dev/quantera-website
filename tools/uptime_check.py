"""Uptime check for QuanteraAI (2026-12-05) — run by .github/workflows/uptime.yml
every 5 minutes on GitHub Actions (free for this public repository).

Checks, each retried 3 times 20 s apart before counting as down:
  quanteraai.io            200 and the brand name on the page
  app.quanteraai.io/login  200
  app.quanteraai.io/pricing 200 and plan names — the page is rendered from the
                           API's plan catalog, so this proves web -> API works
  api.quanteraai.io/healthz 200 and {"status": "ok"}
  HTTPS certificates of all three hosts valid for at least 14 more days

Prints a Markdown report and writes `status=up|down` plus the report to
$GITHUB_OUTPUT for the workflow, which opens or closes the alert issue.
Standard library only.
"""

from __future__ import annotations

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

# A manual run with "test alert" adds one check that always fails, to prove
# the alert issue (and its email) works end to end.
if os.environ.get("UPTIME_TEST_ALERT") == "1":
    CHECKS.append(("Test alert (deliberate failure from a manual run)",
                   page_check("https://quanteraai.io/uptime-test-page-that-does-not-exist", ["x"])))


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


def main() -> int:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows, down = [], []
    for name, check in CHECKS:
        problem = attempt(check)
        rows.append(f"| {name} | {'✅ up' if problem is None else '❌ ' + problem} |")
        if problem is not None:
            down.append(name)
    report = "\n".join([f"Checked {now} from GitHub Actions ({TRIES} tries, {PAUSE}s apart).", "",
                        "| Check | Result |", "|---|---|", *rows])
    print(report)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"status={'down' if down else 'up'}\n")
            f.write(f"failed={', '.join(down)}\n")
            f.write("report<<QUANTERA_REPORT_EOF\n" + report + "\nQUANTERA_REPORT_EOF\n")
    return 0  # the workflow decides what to do; a failed check isn't a failed job


if __name__ == "__main__":
    sys.exit(main())
