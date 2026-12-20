// Runs made the way tempi.lua writes them (the same fields and checksum), for the tests.
import {createHash, randomBytes} from "node:crypto";
import {readFileSync} from "node:fs";

export const ROUTES = JSON.parse(readFileSync(new URL("../src/routes.json", import.meta.url)));
export const sha = (t) => createHash("sha256").update(t).digest("hex");

export function makeRun(route, dir, timeS, opts = {}) {
  const r = ROUTES[route];
  const gaps = dir === "fwd" ? r.gaps_m : [...r.gaps_m].reverse();
  const total = gaps.reduce((a, b) => a + b, 0);
  let acc = 0;
  const splits = gaps.map((g) => { acc += g; return Math.round(acc / total * timeS * 1000); });
  const run = {
    id: randomBytes(8).toString("hex"), route, dir, time_ms: Math.round(timeS * 1000), race_ms: Math.round(timeS * 1000),
    recoveries: 0, splits_ms: splits,
    vehicle: {model: "etk800", config: "856_A", name: "ETK 800 Series 856", class: "B", pi: 55.1, custom: false},
    date: new Date().toISOString().replace(/\.\d+Z$/, "Z"), game: "0.41.0.0",
    check: {sim_s: timeS + 1, real_s: timeS + 1.02, paused_s: 0, jumps: 0, max_kmh: 140},
    ...opts,
  };
  const v = run.vehicle;
  run.sum = sha(["magliasina-tempi-1", run.id, run.route, run.dir, String(run.time_ms), String(run.recoveries), v.model,
    v.config, v.class, run.date, run.splits_ms.join(",")].join("|"));
  if (opts.sum) run.sum = opts.sum;
  return run;
}

