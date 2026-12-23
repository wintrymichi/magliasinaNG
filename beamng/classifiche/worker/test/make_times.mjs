// Writes a times file as the game's mod does (settings/magliasina/tempi.json): three valid runs and one that the
// server must refuse (too fast). For launcher.yml's test of the launcher's sending.
//   node test/make_times.mjs <user folder> [seconds of the first run]
import {mkdirSync, writeFileSync} from "node:fs";
import {join} from "node:path";
import {makeRun} from "./runs.mjs";

const user = process.argv[2];
const runs = [makeRun("001-Magliaso_Pura", "fwd", Number(process.argv[3] || 192.4)), makeRun("001-Magliaso_Pura", "rev", 175.1),
  makeRun("003-Astano_Banco", "fwd", 131.7), makeRun("002-Penudria", "fwd", 40)];
mkdirSync(join(user, "settings", "magliasina"), {recursive: true});
writeFileSync(join(user, "settings", "magliasina", "tempi.json"), JSON.stringify({version: 1, runs}, null, 1));
console.log("4 runs written");
