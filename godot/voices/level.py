#!/usr/bin/env python3
"""Makes the cut lines equally loud and writes them for the game.

    python3 godot/voices/level.py FOLDER/wav [OUT]      # OUT: godot/game/audio/voices

The middle of each voice comes to -18 LUFS, as the songs of the radio. Of what a line differs from its voice (a shout, a whisper) half stays, at most
2.5 dB. Peaks stay under -1 dB. Mono mp3 of about 90 kbit/s, and the .import that keeps the file as it is.
"""
import json
import pathlib
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

LOUD = -18.0


def lufs(path):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "apad=pad_dur=1,ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


def main():
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parents[1] / "game/audio/voices"
    out.mkdir(parents=True, exist_ok=True)
    voices = {}
    for f in sorted(src.glob("_*.json")):
        for row in json.loads(f.read_text()):
            voices.setdefault(row["batch"].rsplit("_", 1)[0], []).append(row["id"])
    with ThreadPoolExecutor(4) as pool:
        for name, ids in voices.items():
            was = list(pool.map(lambda i: lufs(src / f"{i}.wav"), ids))
            middle = statistics.median(was)

            def write(job, middle=middle):
                id_, loud = job
                gain = LOUD + max(-2.5, min(2.5, (loud - middle) / 2)) - loud
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src / f"{id_}.wav"), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.80:level=0:attack=2:release=40",
                                "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-q:a", "5", "-map_metadata", "-1", str(out / f"{id_}.mp3")], check=True)
                (out / f"{id_}.mp3.import").write_text('[remap]\n\nimporter="keep"\n')
                return lufs(out / f"{id_}.mp3")

            now = list(pool.map(write, zip(ids, was)))
            print(f"{name:20}{len(ids):4} lines, {min(was):.1f} to {max(was):.1f} -> {min(now):.1f} to {max(now):.1f} LUFS")


if __name__ == "__main__":
    main()
