// MagliasinaNG leaderboards: a Cloudflare Worker with a D1 database.
//
// The game's mod writes every finished time trial to settings/magliasina/tempi.json (lua/ge/extensions/magliaso/
// tempi.lua); the launcher sends them here if the player turned it on and shows the boards; the website shows them too.
//
//   GET  /api/routes                                   the routes, with the record and the number of drivers
//   GET  /api/board?route=<id>&dir=fwd|rev[&class=B][&model=<model>][&limit=100]
//                                                      best time per driver, fastest first
//   POST /api/runs     {player:{id,key,nickname}, map, runs:[...]}  send runs; answers what was kept and why not
//   POST /api/player   {player:{id,key,nickname}}      register or rename
//   Admin (Authorization: Bearer <ADMIN_TOKEN>):
//   POST /api/admin/hide {player_id, run_id} | {nickname}   hide a run, or every run of a driver (and ban him)
//   POST /api/admin/unhide {player_id, run_id} | {nickname}
//   POST /api/admin/verify {nickname}                   the driver may then take a reserved name (michi: wintrymichi)
//
// Nothing here can prove a time was really driven: the file is on the player's PC. The checks reject what cannot be
// true (splits faster than a car can go, slow motion, a teleport, the car changed during the run, a hand-edited
// file) and the admin can hide the rest by hand.

import ROUTES from "./routes.json";

const SUM_KEY = "magliasina-tempi-1";       // the same key as tempi.lua (only stops hand edits of the file)
const CLASSES = ["D", "C", "B", "A", "S", "X"];
const MIN_OF_GOLD = 0.45;                   // no time under 45 % of the gold time (gold = a quick run at 110 km/h max)
const MAX_SEG_KMH = 330;                    // no checkpoint gap driven faster than this on average
const MAX_TIME_MS = 2 * 3600 * 1000;
const MAX_RUNS_PER_POST = 50;
const PLAYER_RUNS_PER_HOUR = 120;
const IP_RUNS_PER_HOUR = 300;
const NICK_RE = /^[\p{L}\p{N}][\p{L}\p{N} _.\-]{1,18}[\p{L}\p{N}_.]$/u;
const RESERVED = ["admin", "wintrymichi", "magliasina", "moderator"];   // allowed to a verified driver only
const BAD_WORDS = [...RESERVED, "cazzo", "merda", "stronz", "puttan", "troia",
  "fuck", "shit", "nigg", "fag", "hitler", "nazi", "bitch", "cunt", "porco dio", "porcodio", "dioporco", "dio cane",
  "diocane", "negro", "frocio", "ricchion", "coglion", "vaffanculo", "fanculo"];

const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), {
  status,
  headers: {"content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*",
            "access-control-allow-headers": "content-type, authorization", ...extra},
});

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

const str = (v, max) => (typeof v === "string" ? v.slice(0, max) : "");
const isInt = (v) => Number.isInteger(v) && v >= 0;

export function checkNickname(nick, verified = false) {
  if (typeof nick !== "string") return "nickname_missing";
  const n = nick.trim().replace(/\s+/g, " ");
  if (!NICK_RE.test(n)) return "nickname_format";
  const flat = n.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "").replace(/0/g, "o").replace(/1/g, "i").replace(/3/g, "e")
    .replace(/4/g, "a").replace(/5/g, "s").replace(/7/g, "t");
  const spaced = n.toLowerCase();
  for (const w of BAD_WORDS) {
    if (verified && RESERVED.includes(w)) continue;
    if (flat.includes(w.replace(/ /g, "")) || spaced.includes(w)) return "nickname_not_allowed";
  }
  return null;
}

// the reasons a run is refused (an empty list keeps it)
export async function checkRun(r) {
  const why = [];
  if (!r || typeof r !== "object") return ["format"];
  const route = ROUTES[r.route];
  if (!route) return ["route"];
  if (r.dir !== "fwd" && r.dir !== "rev") return ["dir"];
  if (r.dir === "rev" && !route.reversible) return ["dir"];
  if (typeof r.id !== "string" || !/^[0-9a-f]{8,24}$/.test(r.id)) return ["id"];
  if (!isInt(r.time_ms) || !isInt(r.recoveries) || !Array.isArray(r.splits_ms) || !r.vehicle) return ["format"];
  if (r.splits_ms.length > 64 || !r.splits_ms.every(isInt)) return ["format"];
  if (typeof r.date !== "string" || isNaN(Date.parse(r.date))) return ["format"];
  if (Date.parse(r.date) > Date.now() + 36 * 3600 * 1000) why.push("date_future");
  const v = r.vehicle;
  if (!CLASSES.includes(v.class) && v.class !== "?") why.push("class");

  // the file's checksum, as tempi.lua makes it
  const sumText = [SUM_KEY, r.id, r.route, r.dir, String(r.time_ms), String(r.recoveries), String(v.model),
    String(v.config), String(v.class), r.date, r.splits_ms.join(",")].join("|");
  if (typeof r.sum !== "string" || (await sha256(sumText)) !== r.sum.toLowerCase()) why.push("checksum");

  const penalty = (route.recover_penalty_s || 5) * 1000;
  const raceMs = isInt(r.race_ms) ? r.race_ms : r.time_ms - r.recoveries * penalty;
  if (Math.abs(raceMs + r.recoveries * penalty - r.time_ms) > 2) why.push("penalty");
  if (r.time_ms > MAX_TIME_MS) why.push("too_slow");
  if (r.time_ms < route.gold_s * 1000 * MIN_OF_GOLD) why.push("too_fast");

  // splits: increasing, none after the finish, no checkpoint gap faster than MAX_SEG_KMH
  const s = r.splits_ms;
  for (let k = 1; k < s.length; k++) if (s[k] < s[k - 1]) { why.push("splits_order"); break; }
  if (s.length && s[s.length - 1] > raceMs + 50) why.push("splits_after_finish");
  const gaps = r.dir === "fwd" ? route.gaps_m : [...route.gaps_m].reverse();
  // the pathnodes reached: with the start line (crossed a few metres after the start position) and the finish,
  // without the start line, or without both (the finish is the race time)
  let t = null;
  if (s.length === gaps.length + 1) t = [...s];
  else if (s.length === gaps.length) t = [0, ...s];
  else if (s.length === gaps.length - 1) t = [0, ...s, raceMs];
  if (t) {
    for (let k = 0; k < gaps.length; k++) {
      const dt = (t[k + 1] - t[k]) / 1000;
      if (r.recoveries === 0 && dt > 0 && gaps[k] / dt * 3.6 > MAX_SEG_KMH) { why.push("split_speed"); break; }
      if (dt <= 0 && gaps[k] > 5) { why.push("split_speed"); break; }
    }
  } else {
    why.push("splits_count");
  }

  // what the game saw during the run
  const c = r.check || {};
  if (c.car_changed) why.push("car_changed");
  if (c.editor) why.push("editor");
  if (isInt(c.jumps) && c.jumps > r.recoveries) why.push("teleport");
  if (typeof c.sim_s === "number" && typeof c.real_s === "number" && c.real_s > 10) {
    if (c.sim_s / c.real_s < 0.93) why.push("slow_motion");
    if (r.recoveries === 0 && c.sim_s < raceMs / 1000 * 0.97) why.push("clock");
  } else {
    why.push("check_missing");
  }
  if (typeof c.max_kmh === "number" && c.max_kmh > 600) why.push("max_speed");
  return why;
}

async function player(env, p, create) {
  if (!p || typeof p.id !== "string" || !/^[0-9a-f-]{16,40}$/i.test(p.id)) return {error: "player_id"};
  if (typeof p.key !== "string" || p.key.length < 24 || p.key.length > 80) return {error: "player_key"};
  const keyHash = await sha256("mng-player|" + p.key);
  const row = await env.DB.prepare("SELECT id, key_hash, nickname, banned, verified FROM players WHERE id = ?").bind(p.id).first();
  if (row) {
    if (row.key_hash !== keyHash) return {error: "player_key"};
    if (row.banned) return {error: "banned"};
    const nick = typeof p.nickname === "string" ? p.nickname.trim().replace(/\s+/g, " ") : row.nickname;
    if (nick !== row.nickname) {
      const bad = checkNickname(nick, !!row.verified);
      if (bad) return {error: bad};
      try {
        await env.DB.prepare("UPDATE players SET nickname = ? WHERE id = ?").bind(nick, p.id).run();
      } catch (e) {
        return {error: "nickname_taken"};
      }
    }
    return {id: p.id, nickname: nick};
  }
  if (!create) return {error: "player_unknown"};
  const nick = typeof p.nickname === "string" ? p.nickname.trim().replace(/\s+/g, " ") : "";
  const bad = checkNickname(nick);
  if (bad) return {error: bad};
  try {
    await env.DB.prepare("INSERT INTO players (id, key_hash, nickname, created_at) VALUES (?, ?, ?, ?)")
      .bind(p.id, keyHash, nick, new Date().toISOString()).run();
  } catch (e) {
    return {error: "nickname_taken"};
  }
  return {id: p.id, nickname: nick};
}

async function postRuns(req, env) {
  const body = await req.json().catch(() => null);
  if (!body || !Array.isArray(body.runs)) return json({error: "format"}, 400);
  if (body.runs.length > MAX_RUNS_PER_POST) return json({error: "too_many"}, 400);
  const pl = await player(env, body.player, true);
  if (pl.error) return json({error: pl.error}, pl.error === "banned" ? 403 : 400);
  const ip = req.headers.get("cf-connecting-ip") || "";
  const ipHash = await sha256("mng-ip|" + (env.IP_SALT || env.ADMIN_TOKEN || "") + "|" + ip);
  const hourAgo = new Date(Date.now() - 3600 * 1000).toISOString();
  const byPlayer = await env.DB.prepare("SELECT COUNT(*) AS n FROM runs WHERE player_id = ? AND received_at > ?")
    .bind(pl.id, hourAgo).first();
  const byIp = await env.DB.prepare("SELECT COUNT(*) AS n FROM runs WHERE ip_hash = ? AND received_at > ?")
    .bind(ipHash, hourAgo).first();
  let room = Math.min(PLAYER_RUNS_PER_HOUR - byPlayer.n, IP_RUNS_PER_HOUR - byIp.n);
  const map = str(body.map, 40);
  const now = new Date().toISOString();
  const results = [];
  for (const r of body.runs) {
    const id = r && typeof r.id === "string" ? r.id.slice(0, 24) : "";
    if (room <= 0) { results.push({id, ok: false, why: ["rate_limit"]}); continue; }
    const why = await checkRun(r);
    if (why.length) { results.push({id, ok: false, why}); continue; }
    const v = r.vehicle;
    const res = await env.DB.prepare(
      "INSERT OR IGNORE INTO runs (player_id, id, route, dir, time_ms, recoveries, splits, model, config, " +
      "vehicle_name, class, pi, game, map, driven_at, received_at, ip_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
      .bind(pl.id, r.id, r.route, r.dir, r.time_ms, r.recoveries, JSON.stringify(r.splits_ms), str(v.model, 60),
        str(v.config, 80), str(v.name, 80) || str(v.model, 60), v.class, typeof v.pi === "number" ? v.pi : null,
        str(r.game, 30), map, r.date, now, ipHash).run();
    room -= 1;
    results.push({id: r.id, ok: true, duplicate: res.meta && res.meta.changes === 0 ? true : undefined});
  }
  return json({player: pl, results});
}

async function board(url, env) {
  const route = url.searchParams.get("route");
  const dir = url.searchParams.get("dir") || "fwd";
  const cls = url.searchParams.get("class");
  const model = url.searchParams.get("model");
  const limit = Math.max(1, Math.min(200, parseInt(url.searchParams.get("limit") || "100", 10) || 100));
  if (!ROUTES[route] || (dir !== "fwd" && dir !== "rev")) return json({error: "route"}, 400);
  if (cls && !CLASSES.includes(cls)) return json({error: "class"}, 400);
  let where = "r.route = ? AND r.dir = ? AND r.hidden = 0 AND p.banned = 0";
  const args = [route, dir];
  if (cls) { where += " AND r.class = ?"; args.push(cls); }
  if (model) { where += " AND r.model = ?"; args.push(model.slice(0, 60)); }
  const sql = "SELECT nickname, time_ms, recoveries, vehicle_name, model, class, driven_at, map FROM (" +
    "SELECT p.nickname, r.time_ms, r.recoveries, r.vehicle_name, r.model, r.class, r.driven_at, r.map, " +
    "ROW_NUMBER() OVER (PARTITION BY r.player_id ORDER BY r.time_ms, r.received_at) AS rn " +
    "FROM runs r JOIN players p ON p.id = r.player_id WHERE " + where + ") WHERE rn = 1 ORDER BY time_ms LIMIT ?";
  const rows = (await env.DB.prepare(sql).bind(...args, limit).all()).results;
  rows.forEach((x, i) => { x.rank = i + 1; });
  return json({route, dir, class: cls || null, model: model || null, name: ROUTES[route].name, rows},
    200, {"cache-control": "public, max-age=30"});
}

async function routes(env) {
  const stats = (await env.DB.prepare(
    "SELECT r.route, r.dir, MIN(r.time_ms) AS record_ms, COUNT(DISTINCT r.player_id) AS drivers FROM runs r " +
    "JOIN players p ON p.id = r.player_id WHERE r.hidden = 0 AND p.banned = 0 GROUP BY r.route, r.dir").all()).results;
  const out = [];
  for (const [id, r] of Object.entries(ROUTES)) {
    for (const dir of r.reversible ? ["fwd", "rev"] : ["fwd"]) {
      const s = stats.find((x) => x.route === id && x.dir === dir) || {};
      out.push({route: id, dir, name: r.name, gold_s: r.gold_s, record_ms: s.record_ms || null, drivers: s.drivers || 0});
    }
  }
  return json({routes: out, classes: CLASSES}, 200, {"cache-control": "public, max-age=60"});
}

async function admin(req, env, action) {
  const auth = req.headers.get("authorization") || "";
  if (!env.ADMIN_TOKEN || auth !== "Bearer " + env.ADMIN_TOKEN) return json({error: "forbidden"}, 403);
  const b = await req.json().catch(() => ({}));
  const hide = action === "hide" ? 1 : 0;
  if (b.nickname && action !== "verify") {
    const p = await env.DB.prepare("SELECT id FROM players WHERE nickname = ?").bind(b.nickname).first();
    if (!p) return json({error: "not_found"}, 404);
    await env.DB.batch([
      env.DB.prepare("UPDATE players SET banned = ? WHERE id = ?").bind(hide, p.id),
      env.DB.prepare("UPDATE runs SET hidden = ? WHERE player_id = ?").bind(hide, p.id),
    ]);
    return json({ok: true, player_id: p.id});
  }
  if (b.player_id && b.run_id) {
    const res = await env.DB.prepare("UPDATE runs SET hidden = ? WHERE player_id = ? AND id = ?")
      .bind(hide, b.player_id, b.run_id).run();
    return json({ok: res.meta.changes > 0});
  }
  if (action === "verify") {
    if (!b.nickname) return json({error: "format"}, 400);
    const res = await env.DB.prepare("UPDATE players SET verified = 1 WHERE nickname = ?").bind(b.nickname).run();
    return json({ok: res.meta.changes > 0});
  }
  if (b.list) {
    const rows = (await env.DB.prepare("SELECT r.player_id, r.id, p.nickname, r.route, r.dir, r.time_ms, r.model, " +
      "r.class, r.hidden, r.received_at FROM runs r JOIN players p ON p.id = r.player_id ORDER BY r.received_at DESC " +
      "LIMIT 200").all()).results;
    return json({rows});
  }
  return json({error: "format"}, 400);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return json({}, 204);
    try {
      if (req.method === "GET" && url.pathname === "/api/routes") return await routes(env);
      if (req.method === "GET" && url.pathname === "/api/board") return await board(url, env);
      if (req.method === "POST" && url.pathname === "/api/runs") return await postRuns(req, env);
      if (req.method === "POST" && url.pathname === "/api/player") {
        const b = await req.json().catch(() => null);
        const pl = await player(env, b && b.player, true);
        return json(pl.error ? {error: pl.error} : {player: pl}, pl.error ? 400 : 200);
      }
      if (req.method === "POST" && url.pathname === "/api/admin/hide") return await admin(req, env, "hide");
      if (req.method === "POST" && url.pathname === "/api/admin/unhide") return await admin(req, env, "unhide");
      if (req.method === "POST" && url.pathname === "/api/admin/verify") return await admin(req, env, "verify");
      if (req.method === "GET" && url.pathname === "/") return json({service: "MagliasinaNG leaderboards"});
      return json({error: "not_found"}, 404);
    } catch (e) {
      return json({error: "server", detail: String(e && e.message || e).slice(0, 200)}, 500);
    }
  },
};
