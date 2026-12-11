# Website

The project website, at **https://wintrymichi.ch**. The domain is hosted at orcwebhosting.ch (cPanel, LiteSpeed; its DNS servers are ns1/ns2.orcwebhosting.ch and the same server handles the domain's mail), not on GitHub Pages. [`.github/workflows/pages.yml`](../.github/workflows/pages.yml) uploads `web/` there over FTPS on every push to `main` that touches `web/`, with the secrets `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD` (and optionally `FTP_DIR`; the site folder on the FTP is `wintrymichi.ch`, not `public_html` or `www`). All links are relative.

| File | What it is |
|---|---|
| `index.html`, `style.css` | the page; no build step, no framework |
| `privacy.html` | the privacy policy (nFADP / GDPR): hosting, Google Analytics, Google AdSense, cookies, rights |
| `consent.js` | only the "Cookie settings" links: they reopen Google's consent banner (`googlefc.showRevocationMessage`). The banner itself is AdSense Privacy & messaging (IAB TCF certified), loaded by the AdSense script; every page's head sets consent mode (denied by default in the EEA, UK and CH, granted elsewhere) and loads gtag.js (`G-9TX18W9YN3`) and AdSense (`ca-pub-6167680812534151`) |
| `ads.txt` | AdSense's authorised seller line; must be served at the domain root |
| `fonts/` | Archivo and IBM Plex Mono (OFL), self-hosted so that no page contacts Google Fonts |
| `map.svg` | the map of the playable area, drawn by `tools/make_map.py` from `area.polygon()` and the OpenStreetMap extract in `beamng/dati/` |
| `img/` | in-game screenshots from `beamng/verifica/screenshots/`, resized by `tools/make_images.py` |
| `CNAME` | the domain, `wintrymichi.ch` (left from a GitHub Pages plan; not uploaded) |

To preview it locally: `python -m http.server -d web` and open http://localhost:8000.

After new screenshots or a new release, rerun the two scripts and update the version, the zip size and the numbers in `index.html`.

A new page needs the Google snippet (consent mode, gtag.js, AdSense) and `consent.js` in its head (copy them from `index.html`), a footer link to `privacy.html` and "Cookie settings", and its file name in the copy step of `pages.yml`, which copies only the files it lists.
