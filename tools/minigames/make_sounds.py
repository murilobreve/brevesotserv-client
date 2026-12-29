"""The sounds of the Bomb Arena and of football, made here by formula: data/sounds/mythos/<name>.ogg (needs numpy and ffmpeg).

    python3 -B tools/minigames/make_sounds.py
"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

RATE = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'sounds', 'mythos')
rng = np.random.RandomState(11)


def time(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def band(low, high, seconds):
    """noise between two pitches"""
    n = int(RATE * seconds)
    f = np.fft.rfft(rng.randn(n))
    at = np.fft.rfftfreq(n, 1 / RATE)
    f *= 1 / (1 + (at / high) ** 6) * (1 - 1 / (1 + (at / max(low, 1)) ** 6))
    out = np.fft.irfft(f, n)
    return out / np.abs(out).max()


def sweep(start, end, t, speed):
    """a tone that slides from one pitch to another"""
    f = end + (start - end) * np.exp(-t * speed)
    return np.sin(2 * np.pi * np.cumsum(f) / RATE)


def tone(pitch, t, decay, bright=.35):
    return sum(np.sin(2 * np.pi * pitch * k * t) * bright ** (k - 1) for k in (1, 2, 3)) * np.exp(-t * decay)


def attack(t, ms=4):
    return np.clip(t * 1000 / ms, 0, 1)


def add(*parts):
    """(delay, samples) together"""
    out = np.zeros(max(int(d * RATE) + len(x) for d, x in parts))
    for d, x in parts:
        out[int(d * RATE):int(d * RATE) + len(x)] += x
    return out


def notes(pitches, step, decay, length=.35):
    t = time(length)
    return add(*[(n * step, tone(p, t, decay) * attack(t, 3)) for n, p in enumerate(pitches)])


def sounds():
    t = time(.95)
    yield 'boom', .85, np.tanh(1.8 * (sweep(150, 38, t, 14) * np.exp(-t * 5.5) + .75 * band(30, 900, .95) * np.exp(-t * 7) + .30 * band(900, 5200, .95) * np.exp(-t * 22))) * attack(t, 2)
    t = time(.22)
    yield 'drop', .40, sweep(240, 110, t, 30) * np.exp(-t * 26) * attack(t, 2) + .16 * band(2500, 8000, .22) * np.exp(-t * 14) * attack(t, 30)
    yield 'power', .42, notes((659, 880, 1318), .065, 11)
    yield 'curse', .45, notes((392, 370, 311, 233), .10, 8, .5)
    t = time(.6)
    yield 'out', .50, add((0, sweep(520, 90, t, 5) * np.exp(-t * 5) * attack(t)), (.02, .5 * band(200, 2200, .5) * np.exp(-time(.5) * 9)))
    t = time(.5)
    yield 'go', .45, add((0, tone(587, time(.16), 9) * attack(time(.16))), (.17, tone(880, t, 6) * attack(t)))
    beep = lambda p: tone(p, time(.24), 3, .5) * attack(time(.24), 8) * attack(time(.24)[::-1], 20)
    yield 'alarm', .42, add(*[(n * .27, beep(p)) for n, p in enumerate((740, 554, 740, 554))])
    t = time(.16)
    yield 'pass', .42, sweep(210, 95, t, 45) * np.exp(-t * 34) * attack(t, 1) + .22 * band(700, 3000, .16) * np.exp(-t * 60)
    t = time(.28)
    yield 'shot', .72, np.tanh(1.6 * (sweep(260, 62, t, 32) * np.exp(-t * 17) + .5 * band(500, 4000, .28) * np.exp(-t * 48))) * attack(t, 1)
    t = time(.34)
    yield 'tackle', .42, band(700, 3600, .34) * np.exp(-((t - .10) / .09) ** 2) + .8 * np.concatenate([np.zeros(int(.12 * RATE)), sweep(180, 80, time(.34)[:len(t) - int(.12 * RATE)], 30) * np.exp(-time(.34)[:len(t) - int(.12 * RATE)] * 26)])
    t = time(.7)
    yield 'post', .5, sum(np.sin(2 * np.pi * p * t) * g for p, g in ((523, 1), (1370, .6), (2210, .35))) * np.exp(-t * 7) * attack(t, 1)

    def whistle(seconds):
        t = time(seconds)
        trill = 2350 + 130 * np.sign(np.sin(2 * np.pi * 34 * t)) * np.clip(t * 20, 0, 1)
        return (np.sin(2 * np.pi * np.cumsum(trill) / RATE) + .12 * band(1500, 6000, seconds)) * attack(t, 12) * attack(t[::-1], 40)
    yield 'whistle', .34, whistle(.5)
    yield 'whistle-end', .34, add((0, whistle(.22)), (.30, whistle(.22)), (.60, whistle(.8)))
    # a stand that jumps up: many voices, a swell and a long fall
    t = time(2.6)
    crowd = band(280, 1500, 2.6) * (.7 + .3 * np.sin(2 * np.pi * 5.3 * t)) + .6 * band(500, 2600, 2.6)
    roar = sum(np.sin(2 * np.pi * np.cumsum(p * (1 + .03 * np.sin(2 * np.pi * (4 + n * .37) * t + n))) / RATE) for n, p in enumerate((233, 294, 311, 370, 392, 440, 466))) / 7
    yield 'goal', .62, (crowd + .55 * roar) * np.clip(t / .16, 0, 1) * np.exp(-np.clip(t - .7, 0, 9) * 1.7)


def main():
    for name, level, x in sounds():
        x = np.concatenate([x, np.zeros(200)])
        x = x / np.abs(x).max() * level
        with tempfile.NamedTemporaryFile(suffix='.wav') as f:
            with wave.open(f, 'wb') as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes((x * 32000).astype('<i2').tobytes())
            f.flush()
            out = os.path.normpath(os.path.join(OUT, name + '.ogg'))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f.name, '-c:a', 'libvorbis', '-q:a', '3', '-map_metadata', '-1', '-fflags', '+bitexact', out], check=True)
        print(name, os.path.getsize(out))


if __name__ == '__main__':
    sys.exit(main())
