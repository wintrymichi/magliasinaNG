#!/usr/bin/env python3
"""Makes music/ and songs.json out of the free recordings on the branch claude/radio-candidates-s6vea7 (godot/radio_candidates).

    python3 godot/game/audio/radio/make_music.py FOLDER [song ...]  # FOLDER: that branch's godot/radio_candidates; only these songs

Every song comes out equally loud (-18 LUFS). The old records also lose clicks, hum and part of their hiss, and are one channel.
Needs ffmpeg. The songs are not imported by Godot: each has an .import that says "keep" (voices.gd reads them).
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
LUFS = -18.0
# id -> (file, title for the player, performer for the player); what is not here was left out, see audio/CREDITS.md
NEW = {
    "porta_romana": ("pracchia_porta_romana_bella", "Porta Romana bella", "Canto popolare milanese"),
    "gigogin": ("pracchia_bella_gigogin", "La bella Gigogin", "Canto popolare lombardo"),
    "tarantella_bushwick": ("macleod_bushwick_tarantella", "Bushwick Tarantella", "Kevin MacLeod"),
    "baviera": ("macleod_meanwhile_in_bavaria", "Meanwhile in Bavaria", "Kevin MacLeod"),
    "quattro_birre": ("macleod_four_beers_polka", "Four Beers' Polka", "Kevin MacLeod"),
    "no_spam": ("macleod_no_spam_polka", "No Spam Polka", "Kevin MacLeod"),
    "duet_musette": ("macleod_duet_musette", "Duet Musette", "Kevin MacLeod"),
    "cattails": ("macleod_cattails", "Cattails", "Kevin MacLeod"),
    "piuma": ("noaccordion_like_a_feather", "Like a Feather", "noaccordion"),
    "barbarie": ("regnaudin_barbarie_musette", "Barbarie musette", "Pascal Regnaudin"),
    "fiaba_alpina": ("denagua_alpine_fairytale", "Alpine Fairytale", "DeNagua"),
    "st_louis": ("gonze_st_louis_waltz", "St Louis Waltz", "Lucas Gonze"),
}
OLD = {
    "ritorno_pietro": ("pietro_deiro_pietros_return", "Pietro's Return", "Pietro Deiro, 1913"),
    "ciribiribin": ("guido_deiro_ciribiribin", "Ciribiribin", "Guido Deiro, 1911"),
    "tesoro_mio": ("guido_deiro_my_treasure", "Tesoro mio", "Guido Deiro, 1911"),
    "bersaglieri": ("guido_deiro_sharpshooters_march", "I bersaglieri", "Guido Deiro, 1911"),
    "verona": ("pietro_deiro_verona_waltz", "Verona Waltz", "Pietro Deiro, 1914"),
    "capriccio": ("frosini_valse_caprice", "Valse Caprice n. 1", "Pietro Frosini, 1920"),
    "carnevale": ("frosini_carnival_of_venice", "Il carnevale di Venezia", "Pietro Frosini, 1922"),
    "estudiantina": ("alessios_de_filippis_estudiantina", "Estudiantina", "Quartetto Alessios-De Filippis, 1915"),
    "luegit": ("zimmerman_luegit_vo_berg_und_tal", "Luegit vo Bärg und Tal", "Fritz Zimmermann, 1918"),
    "luzern": ("bohmann_von_luzern_nach_waeggis", "Vo Luzern gäge Wäggis zue", "Jakob Jost, 1917"),
}
BED = {"sottofondo": ("bodino_classical_guitar", "Valzer in la bemolle (Brahms)", "Mark Bodino")}
STATIONS = [
    {"key": "boccalino", "name": "Radio Boccalino", "slogan": "Si sente bene fino alla galleria", "bed": "sottofondo", "songs": list(NEW)},
    {"key": "grammofono", "name": "Radio Grammofono", "slogan": "Solo dischi più vecchi del Delio", "bed": "sottofondo", "songs": list(OLD)},
]
# seconds cut off the end, and faded: the needle that is lifted; a song that only stops
END = {"carnevale": (6.3, 0.4), "piuma": (0.0, 4.0)}
CLEAN = "highpass=f=90,adeclick,afftdn=nr=10:nf=-35,lowpass=f=8000"
SILENCE = "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.2,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.4,areverse"


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", *args], check=True, capture_output=True, text=True).stderr


def loudness(path, before="anull"):
    e = ffmpeg("-i", path, "-af", before + ",ebur128", "-f", "null", "-")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])


def make(job):
    id_, src, old = job
    out = os.path.join(HERE, "music", id_ + ".ogg")
    # first a gain that brings it near, so that the cleaning and the limits for silence see the same level in every song
    near = f"volume={LUFS - loudness(src):.2f}dB"
    first = ("aformat=channel_layouts=mono," if old else "") + near + "," + (CLEAN + "," if old else "") + SILENCE
    if id_ in END:
        first += ",areverse,atrim=start={},asetpts=PTS-STARTPTS,afade=d={},areverse".format(*END[id_])
    chain = f"{first},volume={LUFS - loudness(src, first):.2f}dB,alimiter=limit=0.89:level=false,aresample=44100"
    for _ in range(2):                       # the limiter takes a little away from the records with loud clicks
        ffmpeg("-i", src, "-map", "0:a", "-map_metadata", "-1", "-af", chain, "-c:a", "libvorbis", "-q:a", "3" if old else "2", out)
        off = LUFS - loudness(out)
        if abs(off) < 0.5:
            break
        chain = chain.replace(",alimiter", f",volume={off:.2f}dB,alimiter")
    with open(out + ".import", "w") as f:
        f.write('[remap]\n\nimporter="keep"\n')
    return id_, loudness(out), os.path.getsize(out)


def main():
    src = sys.argv[1]
    with open(os.path.join(src, "sources.json"), encoding="utf-8") as f:
        about = {os.path.splitext(t["file"])[0]: t for t in json.load(f)["tracks"]}
    os.makedirs(os.path.join(HERE, "music"), exist_ok=True)
    every = {**NEW, **OLD, **BED}
    with ThreadPoolExecutor(4) as pool:
        for id_, lufs, size in pool.map(make, [(i, os.path.join(src, v[0] + ".ogg"), i in OLD) for i, v in every.items()
                                          if not sys.argv[2:] or i in sys.argv[2:]]):
            print(f"{id_:22}{lufs:7.1f} LUFS {size / 1e6:5.1f} MB")
    songs = {}
    for i, (name, title, artist) in every.items():
        a = about[name]
        songs[i] = {"file": i + ".ogg", "title": title, "artist": artist, "composer": a["composer"], "licence": a["licence"].split(" (sound")[0],
                    "licence_url": a["licence_url"], "source": a["page"]}
    with open(os.path.join(HERE, "songs.json"), "w", encoding="utf-8") as f:
        json.dump({"stations": STATIONS, "songs": songs}, f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
