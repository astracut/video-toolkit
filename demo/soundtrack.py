"""Procedural stereo sound design for the 30 fps edit. No sample files."""

import wave
from pathlib import Path

import numpy as np


def write_mix(path: Path, frames: int):
    sr, fps = 48000, 30
    rng = np.random.default_rng(1334)
    mix = np.zeros((frames * sr // fps, 2), dtype=np.float64)
    tau = 2 * np.pi

    def times(seconds):
        return np.arange(round(seconds * sr)) / sr

    def noise(t, low, high):
        white = rng.standard_normal(len(t))
        freqs = np.fft.rfftfreq(len(t), 1 / sr)
        band = (1 - np.exp(-(freqs / low) ** 2)) * np.exp(-(freqs / high) ** 2)
        signal = np.fft.irfft(np.fft.rfft(white) * band, n=len(t))
        return signal / max(np.sqrt(np.mean(signal ** 2)), 1e-7)

    def add(frame, value, gain, pan=0):
        offset = round(frame * sr / fps)
        count = min(len(value), len(mix) - offset)
        value = value[:count].copy()
        edge = min(count // 2, 170)
        value[:edge] *= np.linspace(0, 1, edge)
        value[-edge:] *= np.linspace(1, 0, edge)
        position = (pan + 1) * np.pi / 4
        mix[offset:offset + count] += value[:, None] * gain * [np.cos(position), np.sin(position)]

    def motor(start, end, rpm, gain):
        t = times((end - start) / fps)
        phase = tau * (rpm * t + .36 * np.sin(2.1 * t) + .09 * np.sin(5.3 * t))
        vibration = np.sin(phase) + .46 * np.sin(2 * phase + .4) + .22 * np.sin(3 * phase)
        vibration += .12 * noise(t, 120, 930) * (.5 + .5 * np.sin(phase * .5)) ** 2
        envelope = np.minimum(1, t * 10) * np.minimum(1, (t[-1] - t) * 9)
        add(start, vibration * envelope, gain)

    def impact(frame, root, gain, pan, duration=.25, metal=0.):
        t = times(duration)
        body = np.sin(tau * (root * t + 1.9 * (1 - np.exp(-28 * t)))) * np.exp(-19 * t)
        surface = noise(t, 460, 3300) * np.exp(-51 * t)
        ring = np.sin(tau * 2.36 * root * t) * np.exp(-11 * t)
        add(frame, body + .29 * surface + metal * ring, gain, pan)

    def growl(frame, duration, gain, pan):
        t = times(duration)
        envelope = np.sin(np.pi * t / duration) ** .85
        phase = tau * (55 * t + 2.9 * np.sin(4.5 * t) + .38 * np.sin(32 * t))
        rough = np.tanh(2.2 * np.sin(phase)) + .34 * noise(t, 210, 1140)
        add(frame, rough * envelope, gain, pan)

    # Close cabin, outdoor footfalls, latch and steering-column click.
    motor(0, 53, 42, .085)
    growl(2, 1.03, .155, -.52)
    t = times(5.56)
    air = noise(t, 120, 2300) * (.8 + .16 * np.sin(2.8 * t))
    add(54, air, .031, .12)
    for i, frame in enumerate((55, 65, 75, 84, 93, 102, 111)):
        impact(frame, 72 + 7 * (i % 3), .21 - i * .011, (-1) ** i * .20)
    impact(121, 95, .28, .34, .32, .45)
    impact(129, 53, .35, -.18, .34)
    impact(143, 390, .11, .28, .15, .8)
    motor(137, 219, 48, .12)
    growl(174, 1.22, .25, -.56)
    # The exterior perspective opens the stereo field. Two dry notes locate the pair.
    t = times((315 - 219) / fps)
    for pan in (-.75, .65):
        wind = noise(t, 130, 1620) * np.sin(np.pi * t / t[-1]) ** .65
        add(219, wind, .035, pan)
    for frame, freq, pan in ((256, 370, -.45), (264, 493.88, -.17)):
        t = times(.22)
        tone = (.8 * np.sin(tau * freq * t) + .13 * np.sin(tau * freq * 2.01 * t))
        add(frame, tone * np.exp(-23 * t), .20, pan)
    motor(302, 313, 44, .075)
    # One onset across the cockpit and both free-camera angles.
    t = times(2.58)
    transient = noise(t, 320, 6200) * np.exp(-10.8 * t)
    rumble = noise(t, 48, 730) * np.exp(-2.2 * t)
    body = np.sin(tau * (38 * t + 2.5 * (1 - np.exp(-12 * t)))) * np.exp(-3.2 * t)
    add(315, .83 * transient + .72 * rumble + body, .64)
    add(318.4, rumble, .13, -.67)
    add(321.7, rumble, .095, .67)
    for frame, freq, pan in ((340, 760, -.64), (346, 480, .52), (357, 1070, .32),
                              (376, 73, -.14), (390, 570, .39)):
        impact(frame, freq, .11 if freq > 400 else .32, pan, .35, .5)
    # Quiet fire settling and a two-note fall to the in-game loss screen.
    t = times(2.90)
    add(326, noise(t, 350, 4100) * np.sin(np.pi * t / t[-1]) ** .7, .024, .37)
    for frame, freq in ((411, 740), (418, 493.88)):
        t = times(.36)
        envelope = (1 - np.exp(-65 * t)) * np.exp(-9 * t)
        add(frame, (np.sin(tau * freq * t) + .18 * np.sin(tau * 3 * freq * t)) * envelope, .19)
    t = times(1.38)
    add(411, noise(t, 190, 1600) * np.exp(-3 * t), .026)

    mix = np.tanh(mix * 1.43)
    mix *= .87 / np.max(np.abs(mix))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sr)
        wav.writeframes(np.rint(mix * 32767).astype("<i2").tobytes())
