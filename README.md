# quanteraai.io

The public website of QuanteraAI Inc. Static HTML, CSS and JavaScript, published to GitHub Pages by `.github/workflows/pages.yml` on every push to `main`. The product itself runs at **https://app.quanteraai.io** (repository `quantera`, folder `quantera-web`).

## How the two sites fit together

| | quanteraai.io (this repo) | app.quanteraai.io |
|---|---|---|
| Purpose | Company, product, solutions, docs, contact | Sign-up, sign-in, the product, pricing, billing |
| Pricing | Links to `app.quanteraai.io/pricing` | Rendered from the API's plan catalog, the single source of every price |
| Legal | `terms.html` / `privacy.html` forward to the app; `data-deletion.html` stays here (Meta App Review checks it) | Official Terms, Privacy, Refunds, Support |
| Start Free / Get Started | `app.quanteraai.io/start`, which goes to sign-up or, if signed in, to the dashboard | Same |
| Contact Sales / Request a Demo | `demo.html` (Web3Forms) | Links to `quanteraai.io/demo.html` |

## Editing pages

Every page's header, footer, favicon and SEO tags (canonical URL, Open Graph, Twitter, JSON-LD on the homepage) come from **`tools/site.json`**, and a Content-Security-Policy with a hash for each inline script is computed per page.

```sh
python tools/build.py          # rewrite every page after changing tools/site.json or a page
python tools/build.py --check  # what CI runs: fails if a page is out of date
python tools/check_site.py     # broken links/anchors, one <h1> per page, SEO + CSP tags
```

- Change only the content between a page's `<nav class="navbar">` and `<footer class="footer">`. `build.py` owns everything else, and the publish workflow refuses a page that wasn't rebuilt.
- A new page must be added to `tools/site.json` → `pages`, otherwise the build fails.
- The navigation must match `quantera-web/src/lib/site.ts` in the app, so the two sites keep one menu. Change both together.
- Inline `<script>` blocks get a CSP hash automatically. Scripts loaded from another origin, or new `fetch` targets, must be added to `CSP_TEMPLATE` in `tools/build.py`.

## Design tokens

Brand blue `#2563EB` (dark mode `#3B82F6` here, `#60A5FA` in the app for contrast), logo dot `#B23A6E` / `#E8789F`, ink `#0F172A`, Inter. The app uses the same values in `quantera-web/src/app/globals.css` (`--brand`, `--brand-dot`).

## Privacy-conscious counters

`script.js` sends an event name (from a fixed list) to `https://api.quanteraai.io/analytics/beacon` for page views and Start Free / Sign In / inquiry clicks. No cookies, identifiers or page details are sent, and nothing is sent when the browser signals Do Not Track or Global Privacy Control. Operators see the totals in the app under Platform Console → Funnel.

## What gets published

`.github/workflows/pages.yml` refuses to publish if `tools/build.py --check` finds a page out of date. It publishes only the site itself: HTML, `styles.css`, `script.js`, images, `demo.mp4`, `robots.txt`, `sitemap.xml`, `CNAME` and `.well-known/`. Tooling and this README are not published.

## Uptime monitor

`.github/workflows/uptime.yml` runs `tools/uptime_check.py` every 5 minutes on GitHub Actions. It's free because this repository is public. It checks:

- the website;
- the app's sign-in page;
- the app's pricing page, which proves the app can reach the API;
- the API's health endpoint;
- that every HTTPS certificate has at least 14 days left.

A check counts as down only after failing 3 times, 20 seconds apart. When that happens, the workflow opens one issue labelled `uptime` that mentions @quantera-dev, so GitHub emails you. When everything is back up, it comments and closes the issue. To run it by hand: Actions → Uptime check → Run workflow.

Two things to know:

- GitHub can start scheduled runs a few minutes late.
- GitHub pauses scheduled workflows in a public repository after 60 days without a commit. It emails a warning first; any push, or re-enabling the workflow under Actions, resumes it.
