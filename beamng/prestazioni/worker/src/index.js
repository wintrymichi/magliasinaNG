// MagliasinaNG anonymous performance data: a Cloudflare Worker with a D1 database.
//
// The launcher sends one session per time the map was loaded, only if the player said yes. What is kept is built here
// field by field (clean()): anything else in the request is dropped, so nothing unexpected can end up in the database.
// Not kept: the sender's address (Cloudflare's rate limiter counts it for a minute, outside the database), the time of
// day, any id of the player or of the PC.
//
//   POST /api/session                       a session; {ok: true} also when it was there already
//   GET  /                                  the overview page (it asks for the password)
//   With the password (Authorization: Bearer <ADMIN_TOKEN>):
//   GET  /api/sessions?after=<rowid>        500 sessions a page, oldest first: {sessions: [...], next}

import PAGE from "./page.html";

const MAX_BODY = 32 * 1024;
const MAX_PER_DAY = 3000;          // rows a day, whoever sends them: keeps the free database from being filled
const PAGE_ROWS = 500;
const HIST = 90;                   // counts of magliasinaPerf.lua (its EDGES + 1)
const LEVEL_RE = /^(magliaso_pura|ticino|magliasina_[a-z_]{1,40})$/;
const PHASES = ["starting", "loading", "driving"];
const ENDS = ["clean", "crash", "unknown"];
const GFX = ["GraphicOverallQuality", "GraphicMeshQuality", "GraphicTerrainQuality", "GraphicTextureQuality",
  "GraphicLightingQuality", "GraphicShadowsQuality", "GraphicClusteredQuality", "GraphicGrassDensity",
  "GraphicMaxDecalCount", "GraphicAnisotropic", "GraphicAntialias", "GraphicAntialiasType", "GraphicDynReflectionQuality",
  "GraphicDynMirrorsQuality", "GraphicCloudsQuality", "GraphicDisplayModes", "GraphicDisplayResolutions",
  "PostFXSSAOGeneralQuality", "PostFXSSREnabled", "vsync", "fpsLimitEnabled", "fpsLimit", "trafficAmount",
  "trafficParkingAmount", "trafficSimpleVehicles"];
const LOG_CODES = ["no_material", "no_texture", "no_shape", "lua_error", "out_of_memory", "gpu_lost", "shader_error"];

const json = (obj, status = 200) => new Response(JSON.stringify(obj), {
  status, headers: {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"},
});

const num = (v, min, max) => (typeof v === "number" && Number.isFinite(v) && v >= min && v <= max ? v : undefined);
const int = (v, min, max) => (Number.isInteger(v) ? num(v, min, max) : undefined);
const bool = (v) => (typeof v === "boolean" ? v : undefined);
const one = (v, list) => (list.includes(v) ? v : undefined);
// a short plain name; no backslash, so never a Windows path
const text = (v, max) => (typeof v === "string" && v.length > 0 && v.length <= max && /^[\p{L}\p{N} .,_+\-()@®™/:]+$/u.test(v)
  ? v.trim() : undefined);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});

export function clean(b) {
  b = obj(b);
  if (typeof b.id !== "string" || !/^[0-9a-f]{32}$/.test(b.id)) return {error: "id"};
  if (typeof b.level !== "string" || !LEVEL_RE.test(b.level)) return {error: "level"};
  if (!one(b.phase, PHASES) || !one(b.end, ENDS)) return {error: "format"};
  const p = obj(b.pc), d = obj(b.drive), m = obj(b.memory), g = obj(b.gfx), l = obj(b.log);
  const s = {
    level: b.level, phase: b.phase, end: b.end,
    exit_code: int(b.exit_code, -2147483648, 4294967295),
    launcher: text(b.launcher, 20), map_version: text(b.map_version, 60), game: text(b.game, 30),
    limited: one(b.limited, ["vr", "limiter", "vsync"]),
    load_s: num(b.load_s, 0, 7200), start_s: num(b.start_s, 0, 7200),
    pc: {
      gpu: text(p.gpu, 80), gpu_driver: text(p.gpu_driver, 40), vram_gb: num(p.vram_gb, 0, 512), api: text(p.api, 20),
      cpu: text(p.cpu, 80), cores: int(p.cores, 1, 512), threads: int(p.threads, 1, 1024),
      ram_gb: num(p.ram_gb, 0, 4096), commit_gb: num(p.commit_gb, 0, 16384), windows: text(p.windows, 40),
      laptop: bool(p.laptop), mods: int(p.mods, 0, 100000),
    },
    gfx: {},
    memory: {
      game_ram_gb: num(m.game_ram_gb, 0, 4096), game_commit_gb: num(m.game_commit_gb, 0, 16384),
      free_ram_gb: num(m.free_ram_gb, 0, 4096), game_vram_gb: num(m.game_vram_gb, 0, 512),
      free_vram_gb: num(m.free_vram_gb, 0, 512), traffic: int(m.traffic, 0, 1000), vehicles: int(m.vehicles, 0, 1000),
    },
    log: {errors: int(l.errors, 0, 10000000), codes: {}, lua: []},
  };
  for (const k of GFX) {
    const v = g[k];
    s.gfx[k] = typeof v === "string" ? text(v, 40) : typeof v === "number" ? num(v, -100000, 100000) : bool(v);
  }
  for (const c of LOG_CODES) s.log.codes[c] = int(obj(l.codes)[c], 1, 10000000);
  // our own Lua files only: magliaso/tempi.lua:120
  if (Array.isArray(l.lua)) s.log.lua = l.lua.filter((x) => typeof x === "string" && /^(magliaso|ticino|magliasina)[A-Za-z_/]{0,40}\.lua:\d{1,6}$/.test(x)).slice(0, 10);
  if (int(d.frames, 1, 1e9) && num(d.seconds, 0, 1e7) !== undefined) {
    s.drive = {
      seconds: d.seconds, frames: d.frames, fps: num(d.fps, 0, 10000), p50_ms: num(d.p50_ms, 0, 1e5), p99_ms: num(d.p99_ms, 0, 1e5),
      over50: int(d.over50, 0, 1e9), over100: int(d.over100, 0, 1e9), over250: int(d.over250, 0, 1e9), max_ms: num(d.max_ms, 0, 1e7),
      cpu_ms: num(d.cpu_ms, 0, 1e5), gpu_ms: num(d.gpu_ms, 0, 1e5),
      hist: Array.isArray(d.hist) && d.hist.length === HIST && d.hist.every((x) => int(x, 0, 1e9) !== undefined) ? d.hist : undefined,
    };
    s.cells = (Array.isArray(b.cells) ? b.cells : []).slice(0, 60).map((c) => {
      c = obj(c);
      return {x: int(c.x, -2000, 2000), y: int(c.y, -2000, 2000), seconds: num(c.seconds, 0, 1e7), fps: num(c.fps, 0, 10000), over100: int(c.over100, 0, 1e9)};
    }).filter((c) => Object.values(c).every((v) => v !== undefined));
  }
  return {id: b.id, session: s};
}

async function post(req, env) {
  const ip = req.headers.get("cf-connecting-ip") || "local";
  if (env.LIMIT && !(await env.LIMIT.limit({key: ip})).success) return json({error: "rate_limit"}, 429);
  if (Number(req.headers.get("content-length") || 0) > MAX_BODY) return json({error: "too_big"}, 413);
  const body = await req.text();
  if (body.length > MAX_BODY) return json({error: "too_big"}, 413);
  let b;
  try { b = JSON.parse(body); } catch (e) { return json({error: "format"}, 400); }
  const c = clean(b);
  if (c.error) return json({error: c.error}, 400);
  const day = new Date().toISOString().slice(0, 10);
  const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM sessions WHERE day = ?").bind(day).first();
  if (n.n >= MAX_PER_DAY) return json({error: "full_today"}, 429);
  await env.DB.prepare("INSERT OR IGNORE INTO sessions (id, day, level, data) VALUES (?, ?, ?, ?)")
    .bind(c.id, day, c.session.level, JSON.stringify(c.session)).run();
  return json({ok: true});
}

async function sameToken(a, b) {
  const h = async (t) => new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)));
  const [x, y] = [await h(a), await h(b)];
  let diff = 0;
  for (let k = 0; k < x.length; k++) diff |= x[k] ^ y[k];
  return diff === 0;
}

async function list(req, url, env) {
  const ip = req.headers.get("cf-connecting-ip") || "local";
  const given = (req.headers.get("authorization") || "").replace(/^Bearer /, "");
  if (!env.ADMIN_TOKEN || !(await sameToken(given, env.ADMIN_TOKEN))) {
    // a wrong password counts against the address: no guessing at speed
    if (env.LIMIT && !(await env.LIMIT.limit({key: "login " + ip})).success) return json({error: "rate_limit"}, 429);
    return json({error: "forbidden"}, 403);
  }
  const after = Math.max(0, parseInt(url.searchParams.get("after") || "0", 10) || 0);
  const rows = (await env.DB.prepare("SELECT rowid AS n, day, data FROM sessions WHERE rowid > ? ORDER BY rowid LIMIT ?")
    .bind(after, PAGE_ROWS).all()).results;
  // the stored JSON is passed on as it is: parsing thousands of them would take the worker's CPU time
  const text = rows.map((r) => `{"n":${r.n},"day":"${r.day}",${r.data.slice(1)}`).join(",\n");
  const next = rows.length === PAGE_ROWS ? rows[rows.length - 1].n : null;
  return new Response(`{"sessions":[${text}],"next":${next}}`,
    {headers: {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"}});
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (req.method === "POST" && url.pathname === "/api/session") return await post(req, env);
      if (req.method === "GET" && url.pathname === "/api/sessions") return await list(req, url, env);
      if (req.method === "GET" && url.pathname === "/") {
        return new Response(PAGE, {headers: {
          "content-type": "text/html; charset=utf-8", "x-robots-tag": "noindex", "referrer-policy": "no-referrer",
          "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }});
      }
      return json({error: "not_found"}, 404);
    } catch (e) {
      console.error(e && e.message);
      return json({error: "server"}, 500);
    }
  },
  async scheduled(event, env) {
    await env.DB.prepare("DELETE FROM sessions WHERE day < date('now', '-1 year')").run();
  },
};
