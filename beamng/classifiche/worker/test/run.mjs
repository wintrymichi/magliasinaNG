// End-to-end test of the leaderboard worker against a running instance:
//   npx wrangler d1 migrations apply magliasina-classifiche --local && npx wrangler dev --local   (one terminal)
//   BASE=http://127.0.0.1:8787 ADMIN_TOKEN=<from .dev.vars> node test/run.mjs                    (another)
// Runs are made the way tempi.lua writes them (same checksum), then sent as the launcher sends them.
import {randomBytes, randomUUID} from "node:crypto";
import {makeRun, sha} from "./runs.mjs";

const BASE = process.env.BASE || "http://127.0.0.1:8787";
const ADMIN = process.env.ADMIN_TOKEN || "test-admin";
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? "ok   " : "FAIL ") + msg); if (!cond) fails++; };

async function post(path, body, headers = {}) {
  const r = await fetch(BASE + path, {method: "POST", headers: {"content-type": "application/json", ...headers},
    body: JSON.stringify(body)});
  return {status: r.status, body: await r.json()};
}
const get = async (path) => (await fetch(BASE + path)).json();

const p1 = {id: randomUUID(), key: randomBytes(24).toString("hex"), nickname: "Michi_" + randomBytes(2).toString("hex")};
const p2 = {id: randomUUID(), key: randomBytes(24).toString("hex"), nickname: "Elia " + randomBytes(2).toString("hex")};

let r = await post("/api/runs", {player: p1, map: "v3.5", runs: [makeRun("001-Magliaso_Pura", "fwd", 190.5),
  makeRun("001-Magliaso_Pura", "fwd", 185.25), makeRun("001-Magliaso_Pura", "rev", 170)]});
ok(r.status === 200 && r.body.results.every((x) => x.ok), "three valid runs kept " + JSON.stringify(r.body.results));

r = await post("/api/runs", {player: p2, map: "v3.5", runs: [makeRun("001-Magliaso_Pura", "fwd", 200,
  {vehicle: {model: "pessima", config: "base", name: "Ibishu Pessima", class: "C"}})]});
ok(r.status === 200 && r.body.results[0].ok, "second driver kept");

// the start line as the first split (crossed 15 m after the start position), and without the finish
{
  const base = makeRun("003-Astano_Banco", "fwd", 150);
  const withStart = makeRun("003-Astano_Banco", "fwd", 150, {splits_ms: [2100, ...base.splits_ms]});
  const noFinish = makeRun("003-Astano_Banco", "fwd", 151, {splits_ms: base.splits_ms.slice(0, -1)});
  const r2 = await post("/api/runs", {player: p1, runs: [withStart, noFinish]});
  ok(r2.body.results.every((x) => x.ok), "splits with the start line / without the finish kept " + JSON.stringify(r2.body.results));
}

const bad = [
  ["checksum", makeRun("001-Magliaso_Pura", "fwd", 180, {sum: "00"})],
  ["too_fast", makeRun("001-Magliaso_Pura", "fwd", 60)],
  ["slow_motion", makeRun("001-Magliaso_Pura", "fwd", 180, {check: {sim_s: 181, real_s: 400, jumps: 0, max_kmh: 120}})],
  ["teleport", makeRun("001-Magliaso_Pura", "fwd", 180, {check: {sim_s: 181, real_s: 181, jumps: 2, max_kmh: 120}})],
  ["car_changed", makeRun("001-Magliaso_Pura", "fwd", 180, {check: {sim_s: 181, real_s: 181, jumps: 0, car_changed: true}})],
  ["route", makeRun("001-Magliaso_Pura", "fwd", 180, {route: "999-Nowhere"})],
];
r = await post("/api/runs", {player: p1, runs: bad.map((b) => b[1])});
bad.forEach(([why], i) => ok(!r.body.results[i].ok && r.body.results[i].why.includes(why) || (why === "route" &&
  !r.body.results[i].ok), "refused: " + why + " -> " + JSON.stringify(r.body.results[i].why)));

// a run with a split faster than 330 km/h over one checkpoint gap
const fast = makeRun("001-Magliaso_Pura", "fwd", 180);
fast.splits_ms[3] = fast.splits_ms[2] + 1000;
const v = fast.vehicle;
fast.sum = sha(["magliasina-tempi-1", fast.id, fast.route, fast.dir, String(fast.time_ms), String(fast.recoveries), v.model,
  v.config, v.class, fast.date, fast.splits_ms.join(",")].join("|"));
r = await post("/api/runs", {player: p1, runs: [fast]});
ok(!r.body.results[0].ok && r.body.results[0].why.includes("split_speed"), "refused: split_speed");

r = await post("/api/runs", {player: {...p1, key: randomBytes(24).toString("hex")}, runs: []});
ok(r.status === 400 && r.body.error === "player_key", "wrong key refused");
r = await post("/api/runs", {player: {...p2, id: randomUUID(), nickname: p1.nickname.toUpperCase()}, runs: []});
ok(r.status === 400 && r.body.error === "nickname_taken", "nickname taken (any case)");
r = await post("/api/player", {player: {id: randomUUID(), key: randomBytes(24).toString("hex"), nickname: "Porco_Dio"}});
ok(r.status === 400 && r.body.error === "nickname_not_allowed", "bad nickname refused");

let b = await get("/api/board?route=001-Magliaso_Pura&dir=fwd");
const mine = b.rows.filter((x) => x.nickname === p1.nickname);
ok(mine.length === 1 && mine[0].time_ms === 185250, "board: one row per driver, the best " + JSON.stringify(mine));
ok(b.rows.findIndex((x) => x.nickname === p1.nickname) < b.rows.findIndex((x) => x.nickname === p2.nickname),
  "board: fastest first");
b = await get("/api/board?route=001-Magliaso_Pura&dir=fwd&class=C");
ok(b.rows.every((x) => x.class === "C") && b.rows.some((x) => x.nickname === p2.nickname), "board: class filter");
const routes = await get("/api/routes");
ok(routes.routes.length === 8 && routes.routes.find((x) => x.route === "001-Magliaso_Pura" && x.dir === "fwd").drivers >= 2,
  "routes: 4 routes x 2 directions with counts");

r = await post("/api/admin/hide", {nickname: p2.nickname}, {authorization: "Bearer wrong"});
ok(r.status === 403, "admin: wrong token refused");
r = await post("/api/admin/hide", {nickname: p2.nickname}, {authorization: "Bearer " + ADMIN});
b = await get("/api/board?route=001-Magliaso_Pura&dir=fwd");
ok(r.body.ok && !b.rows.some((x) => x.nickname === p2.nickname), "admin: hidden driver gone from the board");
r = await post("/api/runs", {player: p2, runs: [makeRun("002-Penudria", "fwd", 250)]});
ok(r.status === 403 && r.body.error === "banned", "admin: banned driver cannot send");

r = await post("/api/runs", {player: {...p1, nickname: p1.nickname + "x"}, runs: []});
ok(r.status === 200 && r.body.player.nickname === p1.nickname + "x", "rename with the key");

r = await post("/api/runs", {player: {...p1, nickname: "wintrymichi"}, runs: []});
ok(r.status === 400 && r.body.error === "nickname_not_allowed", "reserved name refused " + JSON.stringify(r.body));
r = await post("/api/admin/verify", {nickname: p1.nickname + "x"}, {authorization: "Bearer " + ADMIN});
ok(r.body.ok, "admin: verify");
r = await post("/api/runs", {player: {...p1, nickname: "wintrymichi"}, runs: []});
ok(r.status === 200 && r.body.player.nickname === "wintrymichi", "verified driver takes a reserved name " + JSON.stringify(r.body));
r = await post("/api/runs", {player: {...p1, nickname: "cazzone"}, runs: []});
ok(r.status === 400, "verified driver still has no swear words");

console.log(fails ? `${fails} FAILED` : "all passed");
process.exit(fails ? 1 : 0);
