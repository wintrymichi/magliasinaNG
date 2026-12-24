# Repository upkeep: workflows, releases, big files

Inventory of 2026-12-21 (main at e9ac2c0). Nothing here changes the map or what a build produces.

## Publishing a release: `release.yml`

One workflow for every release, replacing the `release_v*.yml` files written one per version. It does what
`release_v3.4.yml` did: download the zips from another release (normally the pre-release `nightly`), check their
sha256, rename them, create the release with the tag on the commit the zips were built from and the notes of a
markdown file. At the end it reads the release back through the REST API (the v3.4 run failed after creating the
release because it asked `gh release view` for the invalid field `isLatest`).

1. Write the notes in `docs/release/RELEASE_<version>.md`, and the Discord announcement in
   `docs/discord/<version>.md` (Italian, funny: [`docs/discord/README.md`](discord/README.md)). Without it nothing is posted.
2. Add `beamng/release/<version>.json` on a branch and push (any branch; the cloud sessions cannot create releases
   nor dispatch a workflow that is not on main):

   ```json
   {
     "version": "v3.5",
     "target": "<full 40-character sha of the code the zips were built from>",
     "notes": "docs/release/RELEASE_v3.5.md",
     "source_tag": "nightly",
     "assets": [
       {"from": "magliaso_pura_v3.5_nightly.zip",      "to": "magliaso_pura_v3.5.zip",      "sha256": "<64 hex>"},
       {"from": "magliaso_pura_v3.5_nightly_skin.zip", "to": "magliaso_pura_v3.5_skin.zip", "sha256": "<64 hex>"}
     ],
     "latest": true,
     "dry_run": true
   }
   ```

   Optional keys: `source_tag` (default `nightly`), `title` (default `BeamNG.drive map Malcantone <version>`),
   `latest` (default true), `dry_run` (default false). With `dry_run` true it downloads and checks everything and
   creates nothing; set it to false (a change of the file starts the workflow again) to publish.
3. On main it can also be started by hand with the path of the parameter file (`workflow_dispatch`).

A release that exists already is never touched, and a push that only removes a parameter file does nothing, so a
force-push that touches the file again is harmless. Tested 2026-12-21 with a dry run on the v3.4 zips (run
50754186025: both sha256 OK, 1,503,910,068 and 1,052,861,182 bytes). One run lost a 1.5 GB download to a "connection
reset by peer": the download is now tried three times.

`release_notes.yml` (by hand, input `tag`) rewrites the notes of a published release from
`docs/release/RELEASE_<tag>.md`.

## The Discord message: `discord_changelog.yml`

After every new stable version (tag `vX.Y`, never a nightly or the launcher) it posts `docs/discord/<version>.md` in the
Discord channel, with links and up to four pictures: the in-game screenshots of the release notes (under a heading with
"in the game"), or the before/after renders when there are none ("before and after" in the caption). The file is read
from main or at the commit of the release run (`beamng/release/discord_changelog.py`, tests in
`beamng/pipeline/tests/test_discord_changelog.py`).

- Setup, once: in Discord, channel settings, Integrations, Webhooks, New Webhook, Copy Webhook URL; on GitHub, Settings,
  Secrets and variables, Actions, a repository secret `DISCORD_CHANGELOG_WEBHOOK` with that address. It is a password:
  never in git or in a chat. Without it the workflow sends nothing and only warns.
- See the message first: `python3 beamng/release/discord_changelog.py --tag v3.5 --dry-run`.
- Send it for one version: start the workflow by hand with the tag and `dry_run` off (it sends again if it was sent
  before; with `edit` and the id of a message it rewrites that one).

## The workflows on main

The 23 marked "removed" were taken off main on 2026-12-21 (michi's choice: the workflows only, the big files stay).
The last commit that has them is e9ac2c0: `git show e9ac2c0:.github/workflows/<name>.yml`.

Last run read from the Actions API on 2026-12-21. A workflow with a push trigger on another branch runs that
branch's own copy: removing it from main changes nothing for that branch, and git history keeps every file.

| Workflow | Trigger | Runs, last | Status | Proposal |
|---|---|---|---|---|
| pages.yml | push main (web/) | 36, 2026-12-20 | active: deploys the site | keep |
| launcher.yml | push main + launcher branches | 32, 2026-12-20 | active: builds the launcher | keep |
| classifiche_deploy.yml | push main + 6spru8 | 7, 2026-12-20 | active: leaderboard worker | keep |
| release.yml | push `beamng/release/*.json`, by hand | new | active | keep |
| discord_changelog.yml | after release.yml, a release published by hand, by hand | new 2026-12-24 | active | keep |
| tests.yml | push/PR on main (pipeline files) | new (PR #159) | active: pytest + ruff | keep |
| release_notes.yml | by hand | 2, 2026-10-11 | still useful (the cloud cannot edit releases) | keep |
| nightly_patch.yml | push stamp on l0wmg8 | 17, 2026-12-13 | template of the nightly patches | keep |
| nightly_build.yml | push stamp on l0wmg8 | 4, 2026-12-12 | template of a build from scratch (still names v3.1.1) | keep; later one parameterised nightly |
| nightly_v36_ground.yml | push stamp on nckf4z | 8, 2026-12-24 | how v3.6 was made from v3.5: a chain of finish steps on a released zip, then `normalise` and `publish` | keep as the template of the next patch chain |
| cronoscalata.yml | push stamp on a claude/ branch | new 2026-12-24 (older copy on lohfft) | active: cuts the five hill climb levels out of a stable release | keep |
| v3_build_test.yml | push itself on z0snz2 | 7, 2026-10-16 | CLAUDE.md points to it for local builds | keep; later fold into nightly_build |
| street_reference.yml | by hand | 10, 2026-10-20 | refreshes the street photo data (MAPILLARY_TOKEN) | keep |
| release_v1.1 … v2.7 (7 files) | by hand | 1 each, 2026-09/10 | obsolete, one-shot | removed (replaced by release.yml) |
| release_v2.8.yml | by hand | never run | obsolete | removed |
| release_v2.8_tested.yml | by hand | 1, 2026-10-10 | obsolete | removed |
| release_v3.0.40.yml | push on eci3wc | 1, 2026-10-21 | obsolete | removed |
| release_v3.1.2.yml | push on meauyk | 1, 2026-12-14 | obsolete | removed |
| release_v3.4.yml | push on w8disp | 1, 2026-12-20 | obsolete | removed |
| asphalt_survey.yml | push on encc19 | 2, 2026-10-23 | one-shot, result in beamng/dati | removed |
| final_build_test.yml | push on v2.8 branch | 3, 2026-10-10 | v2.8 test build | removed |
| v28_build_test.yml | push on v2.8 branch | 17, 2026-10-10 | v2.8 test build | removed |
| landmarks.yml | push on monumenti branch | 4, 2026-10-20 | one-shot pack | removed |
| paesi_interi.yml | push on zqrmkf | 5, 2026-10-20 | one-shot, result in beamng/dati | removed |
| ponte_ref.yml | by hand | 2, 2026-10-21 | one-shot reference window | removed |
| ponte_test.yml | by hand | 9, 2026-10-23 | one-shot bridge test build | removed |
| strade_extra.yml | push on v2.8 branch | 2, 2026-10-10 | one-shot, result in beamng/dati | removed |
| traffic_build.yml | by hand | 1, 2026-10-20 (cancelled) | one-shot | removed |
| traffic_probe.yml | push on 1sfjw9 | 6, 2026-10-20 | one-shot | removed |
| v3_preview.yml | push on z0snz2 | 6, 2026-10-14 | one-shot previews | removed |

No workflow of another branch depends on the removed ones (checked 2026-12-21 on optimization, ticino and the
nightly/release branches of v3.4: no `workflow_run`, reusable workflow or dispatch call; each branch runs its own
copies). The repository has 119 registered workflows in all: the other 88 (foto_*, nightly_v32/v34, *_overlay, ticino_*,
builder_*...) live only on their thread branches and are not on main.

## Big files

The repository is about 650 MB on GitHub; main's tree is 451 MB, its history 605 MB of blobs. Without rewriting
history (not done), removing a file from main makes checkouts smaller and the tree clearer, but not a clone.

| Path | Size | Read by | Proposal |
|---|---|---|---|
| trailer/Malcantone_drone.mp4 | 70.2 MB | nothing | proposed: out of main's tree (not done, michi 2026-12-21: workflows only) |
| trailer/Malcantone_trailer.mp4 | 25.0 MB | the site (`web/showcase.html`, raw.githubusercontent.com) and its 9 translations | keep (later: release asset, after a playback test) |
| beamng/immagini_per_v3/ (51 PNG of 2026-10-14) | 135.3 MB | nothing (screenshots for the v3 issues) | proposed: out of main's tree (not done, michi 2026-12-21: workflows only) |
| beamng/dati/ (80 files, asphalt_ortho.npz 11.2 MB, far_imposters 18 DDS) | 46.7 MB | the build | keep |
| beamng/verifica/ | 151.5 MB, 749 files | see below | part out |
| web/img/ | 16.4 MB | the site | keep |

`.gitignore` now keeps `*.zip`, `*.mp4`, `*.mov`, `*.mkv`, `*.7z`, `*.rar` and the raw packs of the one-off
reference workflows out (files already tracked stay tracked; `beamng/verifica/*/nightly_reports.zip` is allowed, as
the build notes ask). Big binaries go to release assets: map zips on their release, test zips on a draft or the
`nightly` pre-release, videos and archives on a pre-release of their own. Git LFS is not proposed: its free storage and
transfer quota is small next to 2.5 GB of zips per version downloaded by every player, while release assets are free.

## beamng/verifica

| Part | Size | Read by | Proposal |
|---|---|---|---|
| screenshots/ | 67.6 MB, 216 | release notes (raw links to main), README, site gallery, in-game screenshot scripts | keep |
| v2.8/, v3.0/, v3.0.40/, v3.1/, v3.1.1/, v3.1.2/ | 15.6 MB | README, release notes, problemi_noti | keep |
| check_level.json, drive_test.json | 5.8 MB | build workflows, check_level.py, drive_test.py | keep |
| REGISTRO/REVISIONE/STRADE/VERIFICA/ZONE.md, signs_v2.7.json | small | README, beamng/README, zone_report.py, signs_more.py | keep |
| monumenti/pack, edifici, street, ponti | 15.5 MB | landmarks.json, edifici_veri, street scripts, bridge_report | keep |
| mappa/ | 15.8 MB, 51 | output of review_map.py (v2.x contact sheets) | proposed: out of main's tree (not done, michi 2026-12-21: workflows only) |
| v2.7/ | 13.6 MB, 43 | only the v2.7 tour scripts | proposed: out of main's tree (not done, michi 2026-12-21: workflows only) |
| canopy_v2.0.json, concordanza_percorso.png, drive_test_v2.1.json, metrics_final.json, metrics_full1.json, revisione.json, signs_v2.7.png, zone_report.json, tetti_dettaglio/, tetti_volanti/, v2.1/, v2.3/, v2.4/, preview/, traffico/, paesi_interi/, ponte_magliaso/ | 17.3 MB, 76 | nothing, or only the one-shot workflows above | proposed: out of main's tree (not done, michi 2026-12-21: workflows only) |

Removed parts stay in git history: the last commit that has them will be named here, so
`git checkout <sha> -- <path>` brings any of them back.

## beamng/pipeline/*.ps1

16 PowerShell scripts, 62 KB: the in-game screenshot tours of v2.7/v2.8, `run_validation.ps1` and `test_load.ps1`.
README and the tour scripts name them; they are small. Keep them where they are. They hold personal Windows paths
(`C:\Users\...`), which is the subject of the configuration work, not of this one.

## Release notes

`beamng/RELEASE_v*.md` moved to `docs/release/` (2026-12-21). Only `release_notes.yml` and the release workflows
read them by path; README, CHANGELOG and the site (index, news, 9 languages) link them and were updated. The release
notes on GitHub carry their own copy and link images by absolute URL, so they do not change. Old links from outside
to `blob/main/beamng/RELEASE_vX.md` stop working once this is on main.
