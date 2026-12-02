# Beyond the Stars

Source of the teaser website for **[beyondstars.space](https://beyondstars.space)**, an initiative by
Beyond Knowledge Technologies Sagl.

A single, static page: plain HTML, CSS and a few lines of JavaScript. No framework, no build step,
no third-party requests, no tracking, no cookies.

## Repository layout

| Path | Deployed | Purpose |
| --- | --- | --- |
| `index.html` | yes | The page |
| `404.html` | yes | "Page not found" page |
| `assets/css/site.css` | yes | All styles |
| `assets/js/site.js` | yes | Progressive enhancement: gentle scroll reveals, header state, slow sky parallax, mobile menu |
| `assets/fonts/` | yes | Self-hosted, subsetted WOFF2 fonts (Cormorant Garamond, Jost) |
| `assets/img/` | yes | Night-sky imagery (WebP + JPEG fallback) and the Open Graph preview image |
| `favicon.svg`, `favicon-32.png`, `apple-touch-icon.png`, `icon-*.png`, `site.webmanifest` | yes | Icons |
| `robots.txt`, `sitemap.xml`, `CNAME` | yes | Crawlers and custom domain |
| `.github/workflows/pages.yml` | – | GitHub Actions workflow that publishes **only** the files above |
| `tools/` | no | Scripts that generate the imagery and icons and check the site |
| `docs/licenses/` | no | Font licences |
| `CREDITS.md` | no | Sources and licences of fonts and imagery |

## Preview locally

```sh
python3 -m http.server 8000
# open http://localhost:8000
```

The page uses relative paths, so it also works from a GitHub project address
(`https://bktlabs.github.io/<repository>/`). `404.html` uses root-relative paths because GitHub
serves it at any missing URL; it is styled correctly on the final domain.

## Editing the text

All copy is in `index.html`, one section per `<section>` element, in reading order:
hero, `#vision`, `#beyond-one`, development, `#contact` (closing), then the footer.
Elements with the class `reveal` fade in as they are scrolled into view; remove the class to show an
element immediately. Remember to update the year in the footer copyright line.

## Regenerating assets (optional)

The committed images are final; these scripts are only needed to change them.

```sh
python3 -m venv .venv
.venv/bin/pip install numpy scipy pillow fonttools brotli playwright
.venv/bin/playwright install chromium

.venv/bin/python tools/generate_sky.py         # Milky Way images in assets/img/
.venv/bin/python tools/make_brand_assets.py    # favicon, touch icons, Open Graph image
.venv/bin/python tools/check_site.py --docs    # browser checks + docs/screenshots/
```

`tools/check_site.py` serves the site locally and checks it in headless Chromium at desktop
(1440×900) and mobile (390×844, 2×) sizes, with and without reduced motion: pure-black background,
black image boundaries, no horizontal overflow, no console errors or failed requests, all content
revealed, and a working mobile menu.

## Deployment

Every push to `main` is published by the GitHub Actions workflow in `.github/workflows/pages.yml`.
