#!/usr/bin/env python3
"""Cuts a generated text (batches.py) into one wav a line and hears each of them again.

    pip install sherpa-onnx scipy
    python3 godot/voices/cut.py FOLDER MODEL [key ...]      # FOLDER: batches.json and raw_<key>.mp3; writes FOLDER/wav/<id>.wav and wav/_<key>.json

MODEL: folder of a speech recogniser that runs here and costs nothing, sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8 from
https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models (Italian with times of the words, 2 minutes of speech in some seconds).
Lines worth a look are printed: other words than written, a short gap to the next line, an odd speed.
"""
import difflib
import itertools
import json
import pathlib
import re
import subprocess
import sys
import unicodedata
import wave

import numpy as np
import sherpa_onnx
from scipy.signal import resample_poly

RATE = 44100
STEP = 441                               # samples of one loudness value: 10 ms


def recogniser(model):
    m = pathlib.Path(model)
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(m / "encoder.int8.onnx"), decoder=str(m / "decoder.int8.onnx"), joiner=str(m / "joiner.int8.onnx"),
        tokens=str(m / "tokens.txt"), num_threads=2, model_type="nemo_transducer")


def hear(rec, sound):
    """text, its pieces and their times"""
    edge = np.zeros(RATE // 4)
    s = rec.create_stream()
    s.accept_waveform(16000, resample_poly(np.concatenate([edge, sound, edge]), 160, 441).astype(np.float32))
    rec.decode_stream(s)
    return s.result.text, list(s.result.tokens), [t - 0.25 for t in s.result.timestamps]


def in_words(n):
    """1913 -> millenovecentotredici, without the accent of tre; the recogniser writes numbers in digits"""
    small = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove"]
    tens = ["venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta"]
    if n < 20:
        return small[n]
    if n < 100:
        ten, one = tens[n // 10 - 2], n % 10
        return (ten[:-1] if one in (1, 8) else ten) + (small[one] if one else "")
    if n < 1000:
        return ("" if n < 200 else small[n // 100]) + "cento" + (in_words(n % 100) if n % 100 else "")
    return ("mille" if n < 2000 else in_words(n // 1000) + "mila") + (in_words(n % 1000) if n % 1000 else "")


def bare(text):
    text = re.sub(r"\d+", lambda m: in_words(int(m[0])), text)
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode())


def spoken(text):
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", text)).strip()


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16) / 32768


def longest_gap(quiet, lo, hi):
    """(middle, length) of the longest silence between two places"""
    best, run = ((lo + hi) // 2, 0), 0
    for j in range(lo, hi + 1):
        if j < hi and quiet[j]:
            run += 1
        else:
            if run > best[1]:
                best = (j - run // 2, run)
            run = 0
    return best


def cut(rec, folder, key, rows):
    sound = load(folder / f"raw_{key}.mp3")
    _, pieces, times = hear(rec, sound)
    heard, when = "", []
    for digits, group in itertools.groupby(zip(pieces, times), lambda x: x[0].strip().isdigit()):
        group = list(group)
        if digits:                       # one number may come in several pieces
            group = [("".join(p.strip() for p, _ in group), group[0][1])]
        for p, t in group:
            heard += bare(p)
            when += [t] * len(bare(p))
    wanted, whose = "", []
    for i, row in enumerate(rows):
        wanted += bare(spoken(row[2]))
        whose += [i] * len(bare(spoken(row[2])))
    first, last = {}, {}
    for a, b, n in difflib.SequenceMatcher(None, wanted, heard, autojunk=False).get_matching_blocks():
        for j in range(n if n > 2 else 0):
            first.setdefault(whose[a + j], when[b + j])
            last[whose[a + j]] = when[b + j]
    n = len(sound) // STEP
    db = 10 * np.log10((sound[:n * STEP].reshape(n, STEP) ** 2).mean(1) + 1e-12)
    quiet = db < max(np.percentile(db, 5) + 8, -55)
    cuts, gaps = [0], []
    for i in range(len(rows) - 1):
        lo = int(last.get(i, cuts[-1] / 100) * 100)
        at, gap = longest_gap(quiet, lo, min(n, int(first.get(i + 1, lo / 100 + 3) * 100) + 10))
        cuts.append(at)
        gaps.append(gap * 10)
    cuts.append(n)
    gaps.append(999)
    report = []
    for i, (id_, _, text) in enumerate(rows):
        loud = np.where(~quiet[cuts[i]:cuts[i + 1]])[0]
        part = sound[(cuts[i] + max(loud[0] - 6, 0)) * STEP:min((cuts[i] + loud[-1] + 18) * STEP, cuts[i + 1] * STEP)].copy()
        fade = min(len(part), 882)
        part[-fade:] *= np.linspace(1, 0, fade)
        with wave.open(str(folder / "wav" / f"{id_}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((part * 32767).astype(np.int16).tobytes())
        again = hear(rec, part)[0]
        same = difflib.SequenceMatcher(None, bare(spoken(text)), bare(again), autojunk=False).ratio()
        speed = len(spoken(text)) / (len(part) / RATE)
        report.append({"id": id_, "batch": key, "seconds": round(len(part) / RATE, 2), "speed": round(speed, 1), "gap": gaps[i], "same": round(same, 2),
                       "text": text, "heard": again})
        if same < 0.85 or gaps[i] < 200 or not 7 < speed < 24:
            print(f"  {id_}: same {same:.2f}, gap {gaps[i]} ms, {speed:.1f} letters a second\n    {text}\n    {again}")
    return report


def main():
    folder = pathlib.Path(sys.argv[1])
    rec = recogniser(sys.argv[2])
    batches = json.loads((folder / "batches.json").read_text())
    (folder / "wav").mkdir(exist_ok=True)
    for key in sys.argv[3:] or batches:
        print(key)
        report = cut(rec, folder, key, batches[key])
        (folder / "wav" / f"_{key}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
