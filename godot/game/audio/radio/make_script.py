#!/usr/bin/env python3
"""Writes what the radio says as sheets to paste into ElevenLabs, one for each voice, out of programme.json.

    python3 godot/game/audio/radio/make_script.py [OUT.md]        # docs/radio_script.md if no file is named

Each line stands alone under the name its file must have. Checks too: ids, voices, songs, and no digits (a voice reads them as it likes).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
KINDS = {"ident": "Saluti e sigle", "song": "Presentazioni delle canzoni", "talk": "Chiacchiere e telefonate", "news": "Notizie e meteo",
         "traffic": "Viabilità", "ad": "Pubblicità"}
HOW = {"delio": "Il conduttore. Uomo sui sessanta, voce calda e un po' roca, calmo, ironico, parla come al tavolo di un grotto. Italiano con accento ticinese.",
       "mirta": "Notizie e viabilità. Donna sui cinquanta, chiara e serissima: fa ridere perché non ride mai.",
       "spot": "Pubblicità. Voce da spot, veloce e troppo entusiasta. Uomo o donna, va bene anche diversa da uno spot all'altro.",
       "gino": "Ascoltatore al telefono. Uomo anziano, dialettale, gentile e furbo."}


def lines(prog):
    for key, p in prog["pieces"].items():
        for i, (voice, text) in enumerate(p["lines"], 1):
            yield f"radio_{key}_{i}", p, voice, text


def faults(prog, songs):
    out = []
    for id_, p, voice, text in lines(prog):
        if not re.fullmatch(r"[a-z0-9_]+", id_):
            out.append(f"{id_}: id")
        if voice not in prog["voices"] or voice not in HOW:
            out.append(f"{id_}: voice {voice}")
        if re.search(r"\d", text):
            out.append(f"{id_}: write numbers as words")
        if text.count("[") != text.count("]"):
            out.append(f"{id_}: brackets")
        if p["kind"] not in KINDS or p["kind"] == "song" and p.get("song") not in songs["songs"]:
            out.append(f"{id_}: kind or song")
    return out


def sheet(prog):
    rows = list(lines(prog))
    out = ["# Radio Boccalino: testi per ElevenLabs", "",
           f"{len(rows)} battute. Ogni file si chiama come il nome in grassetto, per esempio `{rows[0][0]}.mp3`, e va nella cartella `voci` accanto a "
           "`TicinoDrive.exe`: il gioco lo usa da solo, senza una versione nuova. Finché un file manca, resta il sottotitolo.", "",
           "Le parole tra parentesi quadre sono istruzioni per la voce (Eleven v3 o v4) e non vengono lette.", ""]
    for voice, name in prog["voices"].items():
        mine = [r for r in rows if r[2] == voice]
        out += [f"## {name} ({len(mine)} battute)", "", HOW[voice], ""]
        for kind, title in KINDS.items():
            some = [r for r in mine if r[1]["kind"] == kind]
            if some:
                out += [f"### {title}", ""]
                for id_, _, _, text in some:
                    out += [f"**{id_}**", "", text.replace("[", "\\["), ""]
    return "\n".join(out)


if __name__ == "__main__":
    with open(os.path.join(HERE, "programme.json"), encoding="utf-8") as f:
        programme = json.load(f)
    with open(os.path.join(HERE, "songs.json"), encoding="utf-8") as f:
        bad = faults(programme, json.load(f))
    print("\n".join(bad) or "no faults")
    if bad:
        sys.exit(1)
    with open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "docs", "radio_script.md"), "w", encoding="utf-8") as f:
        f.write(sheet(programme))
