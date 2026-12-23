// The worker against wrangler dev: BASE=http://127.0.0.1:8788 ADMIN_TOKEN=test-admin node test/run.mjs
import {sample} from "./sample.mjs";

const BASE = process.env.BASE, TOKEN = process.env.ADMIN_TOKEN;
let bad = 0, ip = 0;
const check = (ok, what) => { if (!ok) { bad++; console.log("FAIL:", what); } };
const send = (b, addr) => fetch(BASE + "/api/session", {method: "POST", body: typeof b === "string" ? b : JSON.stringify(b),
  headers: {"content-type": "application/json", "cf-connecting-ip": addr || "192.0.2." + (++ip % 250)}});
const list = async (after = 0, token = TOKEN) => fetch(BASE + "/api/sessions?after=" + after, {headers: {authorization: "Bearer " + token}});

const before = (await (await list()).json()).sessions.length;
const good = sample({end: "clean", phase: "driving"});
check((await send(good)).status === 200, "a good session refused");
check((await send(good)).status === 200, "the same session again: not ok");
let rows = (await (await list()).json()).sessions;
check(rows.length === before + 1, "the same session twice counts twice");
const r = rows[rows.length - 1];
check(r.pc.gpu === good.pc.gpu && r.drive.fps === good.drive.fps && r.cells.length === 24 && /^\d{4}-\d\d-\d\d$/.test(r.day), "stored session differs");
check(!JSON.stringify(rows).includes(good.id), "the random id is given out");

// what must never be kept: unknown fields, paths, names in places for other things
const nasty = sample({phase: "driving", end: "crash", user: "Mario Rossi", at: 1790000000,
  map_version: "C:\\Users\\mario\\x", log: {errors: 3, codes: {no_material: 2, "C:\\Users\\mario": 4}, lua: ["C:\\Users\\mario\\a.lua:3", "magliaso/tempi.lua:120"]}});
nasty.pc.host = "PC-DI-MARIO";
nasty.pc.gpu = "C:\\Users\\mario";
nasty.gfx.UserName = "mario";
nasty.memory.path = "mario";
check((await send(nasty)).status === 200, "session with extra fields refused");
rows = (await (await list()).json()).sessions;
check(!/mario/i.test(JSON.stringify(rows)), "a name or a path was kept: " + JSON.stringify(rows[rows.length - 1]));
check(!JSON.stringify(rows).includes("1790000000") && !JSON.stringify(rows).includes("192.0.2."), "a time or an address was kept");
check(rows[rows.length - 1].log.lua.join() === "magliaso/tempi.lua:120", "our Lua error lost");

for (const [b, what] of [["{", "broken JSON"], [{}, "empty"], [sample({id: "x"}), "id"], [sample({level: "italy"}), "another map"], [sample({end: "?"}), "end"],
  [[1], "an array"]]) check((await send(b)).status === 400, "accepted: " + what);
check((await send(JSON.stringify(sample({extra: "x".repeat(40000)})))).status === 413, "a huge body accepted");

check((await list(0, "wrong")).status === 403, "sessions without the password");
check((await fetch(BASE + "/api/sessions")).status === 403, "sessions without any password");
const page = await fetch(BASE + "/");
check(page.status === 200 && (await page.text()).includes("api/sessions") && page.headers.get("content-security-policy"), "the page");
check((await fetch(BASE + "/x")).status === 404, "unknown address");

// the same address many times in a minute is stopped
const codes = [];
for (let k = 0; k < 30; k++) codes.push((await send("{", "198.51.100.7")).status);
check(codes.includes(429) && codes[0] === 400, "no rate limit: " + codes.join());

console.log("prestazioni worker test:", bad ? "FAILED" : "ok");
process.exit(bad ? 1 : 0);
