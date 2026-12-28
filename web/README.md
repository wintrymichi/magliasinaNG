# Website

The project website, at **https://wintrymichi.ch**. The domain is hosted at orcwebhosting.ch (cPanel, LiteSpeed; its DNS servers are ns1/ns2.orcwebhosting.ch and the same server handles the domain's mail), not on GitHub Pages. [`.github/workflows/pages.yml`](../.github/workflows/pages.yml) uploads `web/` there over FTPS on every push to `main` that touches `web/`, with the secrets `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD` (and optionally `FTP_DIR`; the site folder on the FTP is `wintrymichi.ch`, not `public_html` or `www`). All links are relative.

| File | What it is |
|---|---|
| `index.html` | the home page: the 3D journey, Ticino, what is new in the latest version, the roadmap |
| `home3d.js`, `model/` | the 3D model behind the first part of the home page (WebGL 2, no library): it opens on the whole canton (`canton.bin`: relief, lakes, motorway, towns, the 22 races), goes down to the Malcantone, takes it apart and builds it again (outline, ground, roads, houses, woods), then drives from Magliaso to Pura at night. `POSES` holds the camera and the layers of each `.stage` of `index.html`. The data are the released level's own, thinned out by `tools/make_model.py`; `canton.bin` is made by `tools/make_canton.py` from the two base zips of the Ticino release and the border in `tools/ticino_border.json`; a browser without WebGL 2 gets pictures. After a new release rerun the tool if the ground, the houses or the trees changed, and raise `V` in `home3d.js` and the `?v=` of the preload |
| `demo.html`, `demo.js`, `demo/` | the browser demo: 800 m of the Via Cantonale in Magliaso to drive in (WebGL 2, no library), with traffic, a speed camera, keyboard, touch and gamepad. Scene and textures are cut from the released level by `tools/make_demo.py` (the car is `tools/demo_car.py`); nothing is loaded before "Start driving". After a new release rerun the tool if Magliaso changed, and raise `V` in `demo.js` and the `?v=` in `demo.html` |
| `showcase.html`, `map.html`, `gallery.html`, `how-its-made.html`, `download.html` | one page per part of the site (trailer and community video; the map, its numbers and the drives; the screenshots; how it is made and the known limits; install, requirements and support). Old one-page links (`/#map`, `/#install`...) are sent to them by a script in the head of `index.html` |
| `style.css` | the one style sheet of every page; no build step, no framework |
| `sitemap.xml`, `robots.txt` | the pages and their language addresses (`?lang=xx`) for search engines; update `lastmod` when a page changes |
| `privacy.html` | the privacy policy (nFADP / GDPR): hosting, Google Analytics, cookies, rights |
| `consent.js` | Google Analytics and the cookie banner, in the nine languages (no ads since 2026-12-25). GA4 `G-9TX18W9YN3` is on by default: gtag.js is loaded unless the visitor rejected it; the consent mode in every page's head keeps its cookies off in the EEA, UK and CH until "Accept". The banner shows in European time zones; "Cookie settings" links reopen it |
| `fonts/` | Archivo and IBM Plex Mono (OFL), self-hosted so that no page contacts Google Fonts |
| `map.svg` | the map of the playable area, drawn by `tools/make_map.py` from `area.polygon()` and the OpenStreetMap extract in `beamng/dati/` |
| `img/` | in-game screenshots from `beamng/verifica/screenshots/`, resized by `tools/make_images.py` |
| `CNAME` | the domain, `wintrymichi.ch` (left from a GitHub Pages plan; not uploaded) |

To preview it locally: `python -m http.server -d web` and open http://localhost:8000.

After new screenshots or a new release, rerun the two scripts and update the version, the zip size and the numbers in `index.html`.

Every page has the same head (title, description, canonical, hreflang links to `?lang=xx` for the 9 languages, Open Graph), the same header (`nav.pages` with `aria-current` on its own link, and `.tools` with Download, Instagram, Discord and the language picker), a "Keep exploring" block (`nav.next`) with the other pages, and the same footer. The page's `<html data-page="...">` names its translated title and description (`meta.<page>.title` / `.description` in `i18n/*.json`). `tools/check_i18n.py` reads every page.

A new page needs the gtag snippet (consent mode) and `consent.js` in its head (copy them from `index.html`), a footer link to `privacy.html` and "Cookie settings", and its file name in the copy step of `pages.yml`, which copies only the files it lists, and an entry in `sitemap.xml`.
