# Website

The site in web/ (wintrymichi.ch).

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Hosting and deploy

- wintrymichi.ch is NOT on GitHub Pages: its DNS is at orcwebhosting.ch (cPanel, LiteSpeed, also the mail for
  info@wintrymichi.ch) and v3.0 had been uploaded there by hand (Last-Modified 2026-10-17). pages.yml failed for two
  months on a Pages setup that could never serve the domain, and notes said "only michi can set the Pages source".
  Found 2026-12-11 by reading the live site's response headers and the NS records (DoH from the browser; the container
  cannot resolve the domain). pages.yml now uploads web/ over FTPS with FTP_* secrets (or one FTP_LOGIN secret of KEY=value lines, as michi set it); the site folder on the FTP is wintrymichi.ch. The first upload failed: "certificate common name doesn't match requested host name" (the shared host's FTP certificate is for the server's name); the workflow now reads the CN from the verified certificate and connects to that name. Moving the DNS to GitHub would
  also move the mail: do not.
- Files keep their names between versions, so browsers and the host's LiteSpeed cache can keep serving the old ones: michi saw the old map.svg after the v3.1.1 upload (2026-12-11). index.html now asks for map.svg, style.css and consent.js with ?v=<version>; bump it with every release. Bump it also when one of those files changes between releases (style.css?v=3.1.1-2 for the trailer).
- pages.yml copies only the files it names into the site: a new page or asset (privacy.html, consent.js, ads.txt, fonts/)
  missing from that cp line is a 404 on the live site. Check the cp line whenever a file is added to web/.
- v3.1.2 (2026-12-14): auto mode blocked the merge of the site/notes PR #128 into main twice, also with michi's
  request ("aggiorna il sito") relayed by the coordinator: the site deploys only from main, so ask michi for the merge on
  a card at once. The release itself went through a branch workflow (release_v3.1.2.yml, stamp beamng/release/v3.1.2.txt);
  its notes link images on main, which show only after the merge.
- The v3.1.2 site update (PR #128) changed the version everywhere but the footer line ("Version 3.1.1, released 25
  October 2026"), found while adding the PayPal donation block (2026-12-14). On a release, grep web/ for the old version
  number, not only the sections you edit.

- Changing beamng/launcher/README.md on main starts launcher.yml, which publishes the exe again (cancelled by hand on
  2026-12-25, PR #199): leave that file out of a site PR. Ticino zone builds can keep the Website deploy queued for
  10 minutes and more: it is waiting, not failed.
- A community video (2026-12-25) goes in showcase.html (a `.cols.video` block, text in the nine languages), in the README
  (Community showcase and Credits) and in docs/sources_and_licences.md. YouTube is blocked in the cloud: title, channel
  and length come from the page opened in the built-in browser of the PC.

## Trailer, ads and consent

- The site's trailer (#showcase) is streamed from raw.githubusercontent.com (trailer/Malcantone_trailer.mp4, remuxed with
  -movflags +faststart so it starts before the whole file is down). raw serves it as application/octet-stream with
  nosniff and Range (206): fine for <video> in Chrome and Firefox; Playwright's Chromium has no H.264, so playback
  itself could not be tested in the cloud, only that nothing is requested before play. jsDelivr's GitHub CDN would
  serve video/mp4 but refuses files over 20 MB (and is blocked here).
- The cloud container cannot reach img.youtube.com, www.googletagmanager.com or pagead2.googlesyndication.com (proxy 403):
  the showcase uses a plain link instead of the video's thumbnail, and the consent banner was tested only by checking
  that no Google request is made before consent and that both scripts are requested after "Accept all".
- The hand-made banner (Accept all / Statistics only / Reject all) was replaced the same day: in the EEA, UK and CH
  Google serves ads (even limited, non-personalised ones without cookies) only with a Google-certified IAB TCF CMP, so
  visitors who refused, or used a home-made banner, got no ads at all. Now Google's own banner (AdSense Privacy &
  messaging, GDPR message created by michi) asks; the head loads gtag.js and AdSense for everyone with consent mode
  denied by default in those regions. Deploy such a change only after the GDPR message is PUBLISHED in AdSense, or
  the site has no banner in the meantime.
- Google's banner never showed in the day it was live: Privacy & messaging messages are served only to sites AdSense
  has approved ("Ready"), and wintrymichi.ch was still in review (fundingchoices loaded, no message). On 2026-12-12
  michi asked to switch the ads off: AdSense script, meta tag and ads.txt removed, the own banner is back for
  Analytics alone (Accept / Reject, gtag.js only after Accept). pages.yml never deletes files on the server, so it
  removes ads.txt with an explicit `rm -f`; delete any other file dropped from web/ the same way.
  Twenty minutes later michi asked to put AdSense back ("rimetti adsense"): the ads-off merge was reverted, so the
  site is again on Google's CMP (no banner at all until AdSense approves the site). Ask before removing a paid/ads
  feature whether it is for good.
- Ads off again (2026-12-25, michi: "disattiva adsense dal sito"; AdSense had been approved and live since 2026-12-17).
  Google's consent banner comes from the AdSense script, so taking out the script alone leaves Analytics without any
  consent question: the own banner (consent.js, now in the nine languages) came back in the same change. michi wants
  Analytics on by default: gtag.js loads for everyone who has not rejected it, cookieless in the EEA/UK/CH until
  "Accept" (as before), and the banner shows by time zone, since the page cannot know the country.
  To put the ads back, revert that PR: head snippet, consent.js, ads.txt with its cp entry and without the `rm -f`, privacy policy.
- Claude in Chrome does not see michi's own tabs (only its own tab group): open the AdSense page in a new tab, it uses
  his signed-in session. On 2026-12-11 the AdSense account (pub-6167680812534151) was deactivated for inactivity;
  michi reactivated it himself.

## Languages and layout

- Languages (2026-12-14): index.html stays English; i18n.js swaps the text of every `data-i18n` element from
  web/i18n/<lang>.json (it, de, fr, es, pt, pl, ru, uk), picked by ?lang=, then the picker's choice (localStorage), then the browser
  languages. A new or changed English text needs its key in every language file: run web/tools/check_i18n.py (it also
  checks that every link survives in each translation). The keys were added by a one-off script; a new element gets a
  key by hand. fetch() of the json does not work from file://: preview the site with `python3 -m http.server`.
  Long German words overflowed the mono column of the map facts on phones (fixed with a shorter text + overflow-wrap):
  check a new translation at 390 px too.
  The self-hosted fonts were Latin only: Russian/Ukrainian fell back to system fonts. IBM Plex Mono's Cyrillic subset came
  from the npm package @fontsource/ibm-plex-mono (Google Fonts is not reachable from the cloud); Archivo has no Cyrillic,
  so the ru/uk headings use the system sans. A language in another script needs its font subset checked the same way.
- Icons inside a translated element are lost: i18n.js replaces the innerHTML of every `data-i18n` element. The PayPal and
  Instagram icons (web/img/icons, simple-icons CC0) are CSS masks on `::before` (classes ico-paypal / ico-instagram),
  so no translation has to carry them. The extra Instagram icon in the header pushed the Ukrainian bar 8-60 px past a
  360-390 px phone (2026-12-16): check document scrollWidth in every language at 360 px after adding anything to the bar.
- The Discord icon beside Instagram (`a.dc`, 2026-12-28) wrapped the tools onto a third row at 360 px in six languages (bar 126 px
  high instead of 92): smaller gaps, no icon padding and a narrower language picker under 480 px. The Ukrainian bar now has about
  3 px left there: one more item needs something taken out.
- Multi-page site (2026-12-16): index.html was split into showcase/map/gallery/how-its-made/download.html by a one-off
  script that read the sections from index.html; run a second time it read the already split index and lost every
  section (restore index.html from git before rerunning such a split). The header is now `nav.pages` (scrolls as a
  second row under 900 px) + `.tools` (Download, Instagram, language): with the tools in their own flex box the
  Ukrainian Download button pushed them onto a third row at 360 px until the button was made smaller there. Check the
  bar height in all 9 languages at 360 px, not only scrollWidth. The hero must not get the first-section padding of
  the other pages (`.page > section:first-child:not(.hero)`): it left a paper band over the photo.
- Leaderboards in the top bar (2026-12-20, eight pages): links broke inside ("How it's made" on two lines, a taller
  bar) and at 1100 px fr/es/ru/uk pushed the page 20-70 px wide. Links are nowrap, the logo and tools never shrink,
  901-1500 px drops the site name beside the logo and narrows the gaps, and the nav scrolls sideways when a language
  still needs room (fr at 1000-1100 px). Measured: one row, no page overflow, 900-1600 px in all 9 languages.
- README split for players (2026-12-21): the website (index and 9 i18n files, `limits.10`) and the README shipped in
  the mod (`beamng/pipeline/README_livello.md`) link to `github.com/wintrymichi/magliasinaNG#known-limitations`, so
  the "Known limitations" section must stay in the README with that heading. Before moving a README section, grep
  the repo (web/, beamng/) for its anchor. When cutting the README with line ranges, a range one line too long
  copied the AI traffic paragraph twice: `docs/tools/check_readme_split.py` and a look at the result caught it.

- Ticino on the site (2026-12-24): plate in the hero, section #ticino on the home page, a line on download.html, a News item
  (it reuses ticino.0, ticino.2, ticino.3). "Ticino incoming" in the morning, "available (experimental)" from launcher 1.19.0 on.
  The Gotthard tunnel fault is in ticino.3 in nine languages: take it out when the update with the fix is public.
  The added plate made the hero panel taller than the photo on low windows and it slid under the top bar (ru/uk at
  1280x800): the hero now grows with its text. Check the hero at 1280x720 too, not only its width.
- make_images.py rewrites every picture of the site, some with new bytes: `git checkout` the ones you did not change.

## Platforms (Mac)

- Mac guide (2026-12-21): i18n.js also sets `html.is-mac` (navigator.userAgentData.platform or navigator.platform
  "Mac", not counting touch iPads); style.css shows `.only-mac` / hides `.not-mac`, and download.html moves `#mac`
  under the Windows/macOS row for Mac visitors. Tested in Playwright by overriding navigator.platform in an init script.
- i18n.js fetches `i18n/<lang>.json?v=VERSION` with its own VERSION constant, which was still '3.2' at v3.4: the
  html ?v= bump does not refresh the language files. Bump VERSION in i18n.js whenever a json changes.
- A new version touches (v3.6, 2026-12-24): `header.1`, `new.1`-`new.11`, `hero.manual`, `install.2`, `.3`, `.m2`, `.8` (memory and
  frame rate), `limits.4`, `map.24`, `meta.install.*`, `footer.2`, `next.gallery` and `gallery.2` (number of pictures), a news item
  (`news.d`/`t`/`h`/`p`/`l` + number) in the nine languages, the `?v=` of every page and VERSION in i18n.js. The link of the news item
  before goes from `./#new` to its release notes. Every English text stands in the html too: change both.
- Names of places in Russian and Ukrainian: use the spelling the site has already (Каслано, not Казлано): grep first.

## "It's a game" notice

- The notice (2026-12-24, michi) is `<aside id="safety">` above the footer of every page but online.html, a line on
  download.html and leaderboards.html. The launcher has the same texts (`safety.*` in Core/Text.cs and Lang/*.txt,
  MainWindow.Safety.cs): change both together, in all nine languages. A new page needs the aside too.

## The 3D home page (home3d.js, 2026-12-25)

- michi asked for a home page like manifold3d.ch: the idea taken from it is the scene that is built while you scroll; design,
  texts, data and code are our own. The model comes from the released zip (`web/tools/make_model.py`, about 25 s), 1.5 MB in all.
- An opaque box over a WebGL canvas (the top bar, a text panel) made Chromium's software compositor cut a strip as high as the box
  off the OTHER end of the canvas (headless, SwiftShader). It looked like a wrong camera or a clip plane; hiding the bar did not
  help because the text panel did the same. Every box over the canvas is slightly see-through (alpha .97-.985) for this.
- The lake is not "everything under 271 m": the Tresa valley lies lower and was flooded. The level's WaterBlocks say where it is.
- Joined roofs of an old village came out as one box of 150 m: roofs of tiles are cut into houses (make_model.boxes).
- A vertex attribute interpolated over a triangle smaller than a pixel goes past its range at the edges (blue specks of "lake" on the
  meadows): `centroid` in both shaders.
- Test it headless with `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader` and `reducedMotion: 'reduce'` (no easing:
  the scene is at its place at once). Measure real frame rates on a real graphics card, not there.
- A claude.ai artifact's preview check answers 415 for a `.bin` file: the preview copy carried the two model files as base64 in `.json`.
  The site itself keeps the `.bin` files.
- Merging main into a `claude/**` branch brings new files of `beamng/release/*.json` and the push starts release.yml: end the merge
  commit's title with `[skip ci]`.

## The browser demo (demo.html, demo.js, 2026-12-28)

- michi asked for a WebGL demo on the stretch of Magliaso with the Denner and the McDonald's. Scene and textures come from the
  released zip (`web/tools/make_demo.py`, about 40 s, needs `MAGLIASO_ROOT` set to any folder); asphalt, grass, trees, lamps and cars
  are our own drawing, nothing of BeamNG is in it. After a new release rerun the tool, raise `V` in demo.js and the `?v=` of demo.html.
- A new file of the site must be named in the `cp` line of pages.yml, or it is not published.
- GLSL names that begin with `gl_` are reserved (`gl_oss` did not compile).
- The header key `z0` of the scene was overwritten by the array `z0` of batch 0 and every height became NaN; the crash showed up far
  away, in the search of the road. Arrays and header keys share one name space: keep the names apart.
- Black and white speckles on every kerb: neither culling nor a depth offset helped, the cause was the shading. The flat normal was
  turned "up" (`if (f.z < 0.) f = -f`), and on an upright face z is rounding noise, so it flipped from pixel to pixel. Turn a flat normal
  towards the eye instead.
- One picture used both cut out and solid ("McDonnell's" on its black board): the cut version has the letters' colour spread under the
  holes against pale edges, so the board came out white. The two versions are written as two files (`_cut`).
- Vertical ribs on the rear bumper: the car's own shadow map on faces the sun only grazes. A bigger depth bias did not cure it; the car
  now ignores its own map (`own` in `shade()`), the angle to the sun shades it anyway.
- Atlas uv below 0 must be shifted by a whole number per triangle, not per vertex.
- `.stage` is a class of the home page: the demo window is `.demo`.
- "Reject" in the cookie banner reloads the page when gtag.js is already loaded: a test that clicks it after "Start driving" loses the
  demo. Answer the banner first. It also lies over the touch pedals: a touch test without an answer drives nowhere.
- iPhones have no full screen for a page element: the button then lets the window fill the page (`.demo.filled`).
- Artifact preview: `publish_files` takes no files under /tmp; scene and textures travel as base64 in two `.json` files.
- `demo.html?fixed` stops the clock and gives `window.demo` (place, step, render) for tests; `?alone` has no traffic. Frame rates
  measured headless (software rendering) say nothing about a real graphics card.

## Ticino as the main map (2026-12-29)

- michi asked for Ticino in place of the Malcantone as the site's main map. The home opens on the canton (stages `top`, `canton`,
  `races`), then pictures (`.places`), then the stage `start` that fades from the canton into the Malcantone. The Malcantone stays the
  finished map and the only one for a Mac: keep its download reachable from the hero, the Ticino text and download.html.
- Two models in one scene: both are placed in metres from the Malcantone's corner. In the base zips the origin of tile (0,0) is in
  `stream.json` (`origin`), not zero: without it the grid lies outside the canton.
- The far picture paints lakes with blue equal to red, so "blue is the strongest" finds none: a lake is flat ground (range under 2 cm)
  whose colour has b >= r and g > r.
- When one model fades over another, draw the first, clear the depth, then draw the second with a depth pass first; without the
  depth pass the far slopes shine through the near ones.
- The camera distance of a pose is for the shorter side of the window: a canton 95 km long needs `far` near 105000 seen from above, or
  Chiasso falls out of the picture at 1440x850.
- Tests: `localStorage['mng-consent-v2'] = 'none'` hides the cookie banner; any other word than `none`/`stats` shows it.
- The border comes from the npm package swiss-maps (BFS GEOSTAT); the package swiss-atlas does not exist under that name.
## The site on a phone (2026-12-30)

- michi's iPhone screenshot: the canton lay under the top bar with a hole of 100 px below it. Its place was a fixed share of the window
  (`sy` 0.5), so it fitted one height and one language only. Now `room()` / `poseOf()` in home3d.js measure the room between the bar and the
  text of each stage and fit the whole-model poses into it (up to 900 px wide; wider windows are drawn as before, pixel for pixel).
- Up to 900 px the pages, the language and the social links are in a menu made by i18n.js (`button.menu`, `.menu-foot`): the bar is one
  row of 57 px. A new item of the bar goes into `nav.pages` or, for an icon, into the selector of `menu()`.
- "Keep exploring" was unreadable on phones since the 3D home: `li:nth-child(-n+2) { grid-column: span 3 }` also held in the
  two-column grid of a phone, which then grew columns of a letter's width. scrollWidth did not show it: look at the whole page at 390 px, not only the top.
- Check a phone at 393x740, 375x553 (small, with Safari's bars), 360x600 in Ukrainian and sideways at 844x390 and 740x340.

## The name of the project (stage `name`, 2026-12-29)

- michi: the name comes from the road. The stage before the drive says it: the Cantonale from Magliaso through Pura in orange, the river
  Magliasina in blue. What "NG" stands for is not written there: michi has not said it, do not make it up.
- `climb` in terrain.bin does not end in the village of Pura but about 2.4 km after it, towards Novaggio: a text about the line must say
  "through Pura", not "up to Pura".

## README of the repository

- Since 2026-12-29 the README opens on Ticino (michi's ask, like the site); the Malcantone has its own half below, and the headings
  `#new-in-v36`, `#multiplayer-beammp` and `#known-limitations` stay where links reach them. Size, fps and faults of Ticino stand in the
  section "The Ticino map": check them against the notes of the release `ticino-nightly` at each Ticino update.
- Pictures of Ticino for the README: `beamng/verifica/screenshots/ticino/`, only from the game. Those of `docs/discord/img/ticino-5-*` are renders.
