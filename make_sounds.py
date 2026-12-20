"""Makes the drop sounds in sounds/ from nothing but maths, so they are original and free to ship.

    python -B make_sounds.py            write the WAV files, and MP3 copies if ffmpeg is already installed
    python -B make_sounds.py --check    measure the files and print the filter lines, writing nothing
"""
import argparse
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

RATE = 44100
OUT = Path(__file__).resolve().parent / "sounds"
SEED = 2026

# Each partial: pitch ratio, strength, ring time in seconds. Ratios that are not whole numbers are what sounds like metal.
BAR = [(1, 1, .50), (4, .30, .20), (9.9, .07, .06)]                                                 # vibraphone, celesta
GLASS = [(1, 1, .60), (2.32, .35, .32), (4.25, .16, .16), (6.63, .06, .08)]
BELL = [(.5, .30, 1.3), (1, 1, 1.0), (1.2, .22, .7), (1.5, .20, .6), (2, .55, .6), (2.67, .20, .35), (4.1, .12, .2)]
THUMB = [(1, 1, .28), (2, .22, .16), (5.4, .20, .05), (6.3, .10, .04)]                              # thumb piano
HARP = [(n * math.sqrt(1 + .0004 * n * n), n ** -1.25, .75 / n ** .7) for n in range(1, 9)]

NOTE = {"C": -9, "D": -7, "E": -5, "F#": -3, "G": -2, "G#": -1, "A": 0, "B": 2, "C#": -8}


def pitch(name):
    return 440 * 2 ** (NOTE[name[:-1]] / 12 + int(name[-1]) - 4)


def strike(track, at, freq, partials, gain, pan=0.0, ring=1.0, attack=.002):
    """Add one struck note. Two copies a hair apart in pitch give a slow shimmer instead of a flat beep."""
    start, sides = int(at * RATE), (math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4))
    ramp = max(1, int(attack * RATE))
    for ratio, strength, decay in partials:
        for detune in (.9994, 1.0006):
            f = freq * ratio * detune
            if f > 16000:
                continue
            turn, fade = 2 * math.pi * f / RATE, math.exp(-1 / (decay * ring * RATE))
            a, b, last, now = 2 * fade * math.cos(turn), fade * fade, 0.0, fade * math.sin(turn)
            amp = gain * strength / 2
            for i in range(start, len(track[0])):
                k = i - start
                soft = amp * (.5 - .5 * math.cos(math.pi * k / ramp)) if k < ramp else amp
                track[0][i] += last * soft * sides[0]
                track[1][i] += last * soft * sides[1]
                last, now = now, a * now - b * last


def sparkle(track, rng, start, stop, count, gain):
    """A scatter of tiny high glass notes, all in key."""
    for _ in range(count):
        note = pitch(rng.choice(["D7", "F#7", "A7", "B6", "A6"]))
        strike(track, rng.uniform(start, stop), note, GLASS, gain * rng.uniform(.5, 1), rng.uniform(-.8, .8), .35)


def echo(track, wet, hold):
    """Light room: four feedback delays a side, with lengths that do not line up, and the highs fading first."""
    for side, delays in enumerate(((1117, 1423, 1789, 2137), (1187, 1361, 1847, 2053))):
        dry, tail = track[side], [0.0] * len(track[side])
        for delay in delays:
            line, spot, dull = [0.0] * delay, 0, 0.0
            for i, x in enumerate(dry):
                out = line[spot]
                dull += .45 * (out - dull)
                line[spot] = x + dull * hold
                spot = (spot + 1) % delay
                tail[i] += out
        track[side] = [x + wet * t / 4 for x, t in zip(dry, tail)]


def good(t, rng):
    strike(t, 0, pitch("A5"), BAR, .7, -.2, .35)
    strike(t, .075, pitch("D6"), BAR, 1, .2, .35)


def good2(t, rng):
    strike(t, 0, pitch("D6"), GLASS, 1, 0, .30)
    strike(t, .004, pitch("A6"), GLASS, .45, .3, .25)


def upgrade(t, rng):
    """Two taps and a step up, on a thumb piano: a rhythm the currency sounds never use."""
    for at, note, gain in ((0, "E5", .8), (.11, "E5", .8), (.22, "B5", 1)):
        strike(t, at, pitch(note), THUMB, gain, 0, 1)
    strike(t, .22, pitch("E6"), GLASS, .35, .3, .4)


def upgrade2(t, rng):
    """Falls where every currency sound rises."""
    for at, note, pan in ((0, "B5", .3), (.10, "G#5", 0), (.20, "E5", -.3)):
        strike(t, at, pitch(note), THUMB, 1, pan, 1)
        strike(t, at, pitch(note), GLASS, .3, pan, .35)


def great(t, rng):
    for i, note in enumerate(("D5", "F#5", "A5", "D6")):
        strike(t, i * .075, pitch(note), HARP, .75, -.4 + i * .25, .8)
    strike(t, .30, pitch("F#6"), BELL, .75, 0, .40)
    strike(t, .30, pitch("A5"), BAR, .6, .2, .8)


def great2(t, rng):
    for at, note, gain, pan in ((0, "F#5", .8, -.3), (.16, "D5", .8, .3), (.32, "A5", 1, 0)):
        strike(t, at, pitch(note), BELL, gain, pan, .45)
        strike(t, at, pitch(note) * 2, GLASS, .25, pan, .4)


def jackpot(t, rng):
    """A harp run up two octaves that lands on a big bell chord, with glass falling around it."""
    for i, note in enumerate(("D4", "F#4", "A4", "B4", "D5", "E5", "F#5", "A5", "B5")):
        strike(t, i * .042, pitch(note), HARP, .42 + i * .03, -.6 + i * .15, .6)
    for note, gain, pan in (("D4", .45, 0), ("D5", .7, -.3), ("A5", .6, .3), ("D6", .75, 0), ("F#6", .4, .2)):
        strike(t, .40, pitch(note), BELL, gain, pan, .62)
    sparkle(t, rng, .5, 1.35, 14, .13)


def jackpot2(t, rng):
    """Bell fanfare: short, short, long, then a wide chord."""
    for at, note, gain, ring in ((0, "A4", .7, .3), (.12, "A4", .7, .3), (.24, "D5", .85, .4), (.42, "F#5", .9, .4)):
        strike(t, at, pitch(note), BELL, gain, 0, ring)
        strike(t, at, pitch(note), HARP, gain * .6, 0, .6)
    for note, gain, pan in (("D5", .7, -.4), ("F#5", .6, .4), ("A5", .9, 0), ("D6", .5, .2)):
        strike(t, .62, pitch(note), BELL, gain, pan, .60)
    sparkle(t, rng, .7, 1.4, 10, .12)


# Seconds, loudness of the loudest tenth of a second in dBFS, echo amount, echo hold. Better drops are louder and longer.
SOUNDS = {
    "good": (good, .55, -16, .10, .55), "good2": (good2, .50, -16, .10, .55),
    "upgrade": (upgrade, .85, -14.6, .16, .65), "upgrade2": (upgrade2, .85, -14.6, .16, .65),
    "great": (great, 1.35, -13.3, .22, .75), "great2": (great2, 1.35, -13.3, .22, .75),
    "jackpot": (jackpot, 2.4, -10.8, .28, .82), "jackpot2": (jackpot2, 2.4, -11.2, .28, .82),
}
CEILING = 10 ** (-3 / 20)


def limit(track):
    """Turn the few samples above -3 dBFS down smoothly, both sides together, so nothing distorts."""
    level = [max(abs(x), abs(y)) for x, y in zip(*track)]
    for order, fade in ((range(len(level)), .060), (range(len(level) - 1, -1, -1), .004)):
        keep, held = math.exp(-1 / (fade * RATE)), 0.0
        for i in order:
            level[i] = held = max(level[i], held * keep)
    return [[x * min(1, CEILING / v) if v else x for x, v in zip(side, level)] for side in track]


def render(name):
    make, seconds, loud_db, wet, hold = SOUNDS[name]
    track = [[0.0] * int(seconds * RATE) for _ in range(2)]
    make(track, random.Random(f"{SEED}{name}"))
    echo(track, wet, hold)
    size, fade, quiet = len(track[0]), int(seconds * .3 * RATE), int(.008 * RATE)
    for side in track:
        slow = warm = 0.0
        for i, x in enumerate(side):  # take out rumble and any offset, lift the highs over combat, fade to true silence
            slow += .008 * (x - slow)
            warm += .22 * (x - warm)
            x += .9 * (x - warm)
            left = max(0, size - quiet - i)
            side[i] = (x - slow) * (.5 - .5 * math.cos(math.pi * left / fade) if left < fade else 1)
    both = [x for pair in zip(*track) for x in pair]
    scale = 10 ** (loud_db / 20) / loudest(both, RATE, 2)
    return limit([[x * scale for x in side] for side in track])


def write(name, folder=OUT):
    folder.mkdir(exist_ok=True)
    path = folder / f"roe_{name}.wav"
    left, right = render(name)
    samples = [round(x * 32767) for pair in zip(left, right) for x in pair]
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


def to_mp3(path, ffmpeg):
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(path), "-map_metadata", "-1", "-codec:a", "libmp3lame",
                    "-b:a", "192k", str(path.with_suffix(".mp3"))], check=True)


def filter_line(name, volume=300):
    """The line for the filter. Optional, because a missing file then costs one sound, not the whole filter."""
    SOUNDS[name]  # an unknown name should fail here, not in the game
    if not 0 <= volume <= 300:
        raise ValueError("Volume goes from 0 to 300.")
    return f'CustomAlertSoundOptional "roe_{name}.mp3" {volume}'


# ---------------------------------------------------------------- measuring

def read(path):
    with wave.open(str(path), "rb") as f:
        raw = f.readframes(f.getnframes())
        return struct.unpack(f"<{len(raw) // 2}h", raw), f.getframerate(), f.getnchannels(), f.getsampwidth() * 8


def decibels(x):
    return 20 * math.log10(max(x, 1e-9))


def rms(values):
    return math.sqrt(sum(x * x for x in values) / max(1, len(values)))


def loudest(samples, rate, channels):
    """RMS of the loudest tenth of a second."""
    step = int(.1 * rate) * channels
    return max(rms(samples[i:i + step]) for i in range(0, len(samples) - step + 1, step // 4))


def spectrum(values):
    """Strength of each frequency, by a plain radix-2 FFT. The length must be a power of two."""
    def fft(x):
        if len(x) == 1:
            return x
        even, odd, half = fft(x[::2]), fft(x[1::2]), len(x) // 2
        turned = [complex(math.cos(a), math.sin(a)) * o for o, a in ((odd[k], -math.pi * k / half) for k in range(half))]
        return [e + o for e, o in zip(even, turned)] + [e - o for e, o in zip(even, turned)]
    size = len(values)
    windowed = [complex(x * (.5 - .5 * math.cos(2 * math.pi * i / size))) for i, x in enumerate(values)]
    return [abs(x) for x in fft(windowed)[:size // 2]]


def mono(path):
    samples, rate, channels, _ = read(path)
    return [sum(samples[i:i + channels]) / channels / 32768 for i in range(0, len(samples), channels)], rate


def frames(path, size=4096):
    """Spectrum of each slice of the sound, as (rate, slices)."""
    values, rate = mono(path)
    values += [0.0] * (-len(values) % size)
    return rate, [spectrum(values[i:i + size]) for i in range(0, len(values), size)]


def measure(path):
    samples, rate, channels, bits = read(path)
    flat = [x / 32768 for x in samples]
    peak = max(abs(x) for x in flat)
    _, slices = frames(path)
    power = [sum(s[k] ** 2 for s in slices) for k in range(len(slices[0]))]
    return {
        "rate": rate, "channels": channels, "bits": bits, "seconds": len(flat) / channels / rate,
        "peak_db": decibels(peak), "rms_db": decibels(rms(flat)), "loud_db": decibels(loudest(flat, rate, channels)),
        "dc": max((sum(flat[c::channels]) / (len(flat) / channels) for c in range(channels)), key=abs),
        "clipped": sum(abs(x) >= 32767 for x in samples),
        "onset": next(i for i, x in enumerate(flat) if abs(x) > peak / 10) / channels / rate,
        "end_db": decibels(rms(flat[-int(.01 * rate) * channels:])),
        "centroid": sum(p * k for k, p in enumerate(power)) / sum(power) * rate / 2 / len(power),
    }


def likeness(one, two, bands=36, slices=12):
    """1 means the same notes at the same times. Compares the first second in quarter octave bands."""
    def shape(path):
        rate, parts = frames(path)
        grid = []
        for part in (parts + [[0.0] * 2048] * slices)[:slices]:
            row = [0.0] * bands
            for k, x in enumerate(part[1:], 1):
                band = int(4 * math.log2(k * rate / 4096 / 60)) if k * rate / 4096 > 60 else -1
                if 0 <= band < bands:
                    row[band] += x * x
            grid += [math.sqrt(x) for x in row]
        return grid
    a, b = shape(one), shape(two)
    return sum(x * y for x, y in zip(a, b)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


def main():
    ask = argparse.ArgumentParser(description="Make or measure the drop sounds.")
    ask.add_argument("--check", action="store_true", help="measure the files that are there, write nothing")
    if not ask.parse_args().check:
        ffmpeg = shutil.which("ffmpeg")
        for name in SOUNDS:
            path = write(name, OUT)
            if ffmpeg:
                to_mp3(path, ffmpeg)
        if not ffmpeg:
            print("ffmpeg is not installed, so only the WAV files were written. The MP3 files were left as they were.")
    missing = [name for name in SOUNDS if not (OUT / f"roe_{name}.wav").exists()]
    if missing:
        raise SystemExit(f"Not made yet: {', '.join(missing)}. Run make_sounds.py without --check first.")
    print("sound      secs   peak    rms   loud  pitch centre  end")
    for name in SOUNDS:
        f = measure(OUT / f"roe_{name}.wav")
        print(f"{name:9} {f['seconds']:5.2f} {f['peak_db']:6.1f} {f['rms_db']:6.1f} {f['loud_db']:6.1f} "
              f"{f['centroid']:8.0f} Hz {f['end_db']:6.0f}")
    for name in SOUNDS:
        print(filter_line(name))


if __name__ == "__main__":
    main()
