// Made-up sessions for the tests and for looking at the overview page: node test/sample.mjs <address> <how many>
const GPUS = [["NVIDIA GeForce RTX 4070", 12, 14, 32], ["NVIDIA GeForce RTX 3060", 12, 21, 16], ["AMD Radeon RX 6600", 8, 24, 16],
  ["NVIDIA GeForce GTX 1650", 4, 41, 16], ["Intel(R) UHD Graphics 620", 0.1, 82, 8], ["NVIDIA GeForce RTX 5080", 16, 9, 64]];
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const hex = () => Array.from({length: 32}, () => Math.floor(rnd() * 16).toString(16)).join("");

export function sample(over = {}) {
  const [gpu, vram, base, ram] = GPUS[Math.floor(rnd() * GPUS.length)];
  const ms = base * (0.85 + rnd() * 0.4), sec = 300 + rnd() * 2000, frames = Math.round(sec * 1000 / ms);
  const crash = rnd() < (ram <= 8 ? 0.5 : ram === 16 ? 0.15 : 0.03), loading = crash && rnd() < 0.6;
  const hist = Array(90).fill(0);
  hist[Math.min(88, ms <= 25 ? Math.ceil(ms * 2) - 1 : ms <= 50 ? 24 + Math.ceil(ms) : 65 + Math.ceil(ms / 5))] = frames;
  const cells = Array.from({length: 24}, (_, k) => {
    const slow = k === 9 ? 0.55 : k === 10 ? 0.7 : 0.9 + rnd() * 0.2;
    return {x: -3 + (k % 6), y: -2 + Math.floor(k / 6), seconds: Math.round(sec / 24), fps: Math.round(1000 / ms * slow * 10) / 10, over100: k === 9 ? 14 : Math.floor(rnd() * 3)};
  });
  return {
    id: hex(), v: 1, level: rnd() < 0.8 ? "magliaso_pura" : "ticino", phase: loading ? "loading" : "driving", end: crash ? "crash" : "clean",
    exit_code: crash ? 3221225477 : 0, launcher: "1.12.0", map_version: rnd() < 0.7 ? "v3.5" : "v3.4", game: "0.41.0.0",
    load_s: loading ? undefined : Math.round(60 + base * 4 + rnd() * 60), start_s: loading ? undefined : Math.round(80 + base * 5 + rnd() * 60),
    pc: {gpu, gpu_driver: "32.0.15.8180", vram_gb: vram, api: "Direct3D12", cpu: "AMD Ryzen 7 7800X3D 8-Core Processor", cores: 8, threads: 16,
         ram_gb: ram - 0.2, commit_gb: ram * 1.5, windows: "Windows 11 (26200)", laptop: ram === 8, mods: Math.floor(rnd() * 40)},
    gfx: {GraphicOverallQuality: ram > 16 ? "Ultra" : "Normal", GraphicDisplayResolutions: "1920 1080", vsync: false},
    memory: {game_ram_gb: Math.min(ram, 14 + rnd() * 6), game_vram_gb: Math.min(vram, 6.8), free_ram_gb: Math.max(0.2, ram - 18), traffic: 6},
    log: {errors: Math.floor(rnd() * 90), codes: {no_material: 1 + Math.floor(rnd() * 40)}, lua: rnd() < 0.1 ? ["magliaso/tempi.lua:120"] : []},
    drive: loading ? undefined : {seconds: Math.round(sec), frames, fps: Math.round(10000 / ms) / 10, p50_ms: Math.round(ms * 10) / 10, p99_ms: Math.round(ms * 19) / 10,
      over50: 40, over100: Math.floor(rnd() * 30), over250: 2, max_ms: 410, cpu_ms: Math.round(ms * 6) / 10, gpu_ms: Math.round(ms * 9) / 10, hist},
    cells: loading ? undefined : cells, ...over,
  };
}

if (process.argv[2] && import.meta.url.endsWith("sample.mjs") && process.argv[1].endsWith("sample.mjs")) {
  for (let k = 0; k < Number(process.argv[3] || 40); k++) {
    const r = await fetch(process.argv[2] + "/api/session", {method: "POST", body: JSON.stringify(sample()), headers: {"cf-connecting-ip": "10.0.0." + k}});
    if (!r.ok) console.log(r.status, await r.text());
  }
}
