# Discord announcements

One file per stable version, `vX.Y.md`: the text that `discord_changelog.yml` posts in the channel after the release.
Without the file nothing is posted (the run goes red and says so).

- First line `# title`, then a line or two, then 3 to 6 bullets. Under 1,500 characters. Links, version date and pictures
  (the in-game screenshots of the release notes, or the before/after renders) are added by the bot.
- Style (michi, 2026-12-24): in Italian, ironic, funny, **with swear words**. They go to things (tyres, walls, bugs, our own
  mess), never to people or groups; no blasphemy. Only here: release notes, site and launcher stay clean and in English.
- The jokes are free, the facts are not: every number and fix comes from the release notes, and what is not solved is not
  announced as solved. Shop and company names stay parodies.
- Commit it with the release (the branch that pushes `beamng/release/vX.Y.json` is enough) and look at it first:
  `python3 beamng/release/discord_changelog.py --tag vX.Y --dry-run` (after the release exists).

News that is no release of the map (the Ticino, for example): `<name>.md` with its pictures at the end as `![...](...)`
(files in `img/`), sent by hand: start `discord_changelog.yml` with `news` = the name. From a branch that is not merged yet
it works too, started on that branch.
