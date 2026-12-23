"""Synthetic test sequence for black-box limiter measurement (no music, seeded).

Level convention: L0 = -12 dBFS is "at the ceiling"; the plugin is set so limiting starts there.
Every segment is preceded by 0.6 s of silence so release has finished. Writes a stereo 32-bit float WAV
and a JSON map of segments (start/end sample, description).
"""
import json
import sys

import numpy as np
import soundfile as sf

FS = 48000
L0 = 10 ** (-12 / 20)
RNG = np.random.default_rng(20261217)


def db(x):
    return 10 ** (x / 20)


def t(n):
    return np.arange(n) / FS


def sine(f, n, ph=0.0):
    return np.sin(2 * np.pi * f * t(n) + ph)


def burst(f, n_cycles, amp):
    n = int(round(n_cycles * FS / f))
    return amp * np.hanning(n) * sine(f, n)


def pink(n):
    w = RNG.standard_normal(n)
    W = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1 / FS)
    W[1:] /= np.sqrt(f[1:])
    W[0] = 0
    x = np.fft.irfft(W, n)
    return x / np.sqrt(np.mean(x ** 2))


def brown(n):
    x = np.cumsum(RNG.standard_normal(n))
    x = x - np.convolve(x, np.ones(4801) / 4801, 'same')
    return x / np.sqrt(np.mean(x ** 2))


def kick(n):
    tt = t(n)
    f = 45 + 75 * np.exp(-tt / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / FS
    return np.sin(ph) * np.exp(-tt / 0.18)


def build():
    segs = []
    L = []
    R = []
    pos = [0]

    def add(name, left, right=None, note=''):
        gap = np.zeros(int(0.6 * FS))
        L.append(gap); R.append(gap); pos[0] += len(gap)
        right = left if right is None else right
        segs.append(dict(name=name, start=pos[0], end=pos[0] + len(left), note=note))
        L.append(left); R.append(right); pos[0] += len(left)

    bed_amp = L0 * db(-12)
    # 1. isolated peaks on a quiet 3 kHz bed (the bed carries the gain envelope)
    n = int(1.6 * FS)
    x = bed_amp * sine(3000, n)
    for k, (over, cyc) in enumerate([(6, 2), (12, 2), (6, 0.5)]):
        b = burst(1000, cyc, L0 * db(over) * 1.0)
        i = int((0.3 + 0.45 * k) * FS)
        x[i:i + len(b)] += b
    add('isolated_peaks', x, note='1 kHz Hann bursts +6/+12 dB (2 cycles) and +6 dB half-cycle at 0.3/0.75/1.2 s on a 3 kHz bed at -12 dB re ceiling')
    # 2. peak trains, spacing 1-50 ms
    for sp in (1, 2, 5, 10, 20, 50):
        n = int(0.9 * FS)
        x = bed_amp * sine(3000, n)
        b = burst(2000, 1, L0 * db(6))
        i = int(0.2 * FS)
        for k in range(12):
            j = i + int(k * sp * FS / 1000)
            if j + len(b) < n:
                x[j:j + len(b)] += b
        add(f'train_{sp}ms', x, note=f'12 x 0.5 ms 2 kHz bursts +6 dB every {sp} ms on the bed')
    # 3. tone bursts, sharp vs slow attack
    for f in (50, 200, 1000, 5000, 10000):
        for att in (0.0, 0.02):
            n = int(0.35 * FS)
            env = np.ones(n)
            na = max(1, int(att * FS))
            env[:na] = np.linspace(0, 1, na) if att else 1
            env[-int(0.005 * FS):] = np.linspace(1, 0, int(0.005 * FS))
            x = L0 * db(6) * env * sine(f, n)
            add(f'burst_{f}Hz_{"slow" if att else "sharp"}', x, note=f'{f} Hz +6 dB, attack {att*1000:.0f} ms, 350 ms')
    # 4. level steps (onset / recovery), program dependence
    for over in (6, 12):
        n = int(3.0 * FS)
        a = np.full(n, L0 * db(-6)); a[int(0.5 * FS):int(1.5 * FS)] = L0 * db(over)
        add(f'step_{over}dB', a * sine(1000, n), note=f'1 kHz -6 dB -> +{over} dB for 1 s -> -6 dB')
    for dur in (0.05, 2.0):
        n = int((dur + 2.0) * FS)
        a = np.full(n, L0 * db(-6)); a[int(0.3 * FS):int((0.3 + dur) * FS)] = L0 * db(9)
        add(f'program_{int(dur*1000)}ms', a * sine(1000, n), note=f'+9 dB for {dur*1000:.0f} ms then -6 dB: release vs program length')
    # 5. kick + bass
    n = int(2.0 * FS)
    x = L0 * db(-3) * sine(55, n)
    for k in range(4):
        i = int((0.1 + 0.5 * k) * FS)
        kk = L0 * db(3) * kick(int(0.4 * FS))
        x[i:i + len(kk)] += kk
    add('kick_bass', x, note='55 Hz bass -3 dB + synthetic kicks +3 dB every 0.5 s')
    # 6. noise
    n = int(3.0 * FS)
    add('pink', L0 * db(-6) * pink(n), L0 * db(-6) * pink(n), note='uncorrelated pink, RMS -6 dB re ceiling (peaks over)')
    add('brown', L0 * db(-6) * brown(n), note='brown, RMS -6 dB, correlated')
    n = int(2.0 * FS)
    nb = L0 * db(-18) * pink(n)
    for k in range(4):
        i = int((0.2 + 0.45 * k) * FS)
        nb[i:i + int(0.08 * FS)] *= db(18)
    add('noise_bursts', nb, note='pink -18 dB with 80 ms bursts to 0 dB RMS')
    # 7. crest-factor sweep: same RMS, increasing crest (sum of phase-aligned harmonics)
    parts = []
    for nh in (1, 2, 4, 8, 16):
        m = int(0.4 * FS)
        y = sum(np.sin(2 * np.pi * 200 * h * t(m)) for h in range(1, nh + 1))
        parts.append(L0 * db(-3) * y / np.sqrt(np.mean(y ** 2)) / np.sqrt(2))
    add('crest_sweep', np.concatenate(parts), note='200 Hz pulse trains, 1..16 aligned harmonics, same RMS (-3 dB re ceiling sine)')
    # 8. intersample-peak bait (sample peak at ceiling, true peak higher)
    n = int(0.5 * FS)
    add('isp_fs4_45deg', L0 * np.sqrt(2) * sine(12000, n, np.pi / 4) * db(0) / np.sqrt(2) / np.max(np.abs(sine(12000, n, np.pi / 4))),
        note='12 kHz (fs/4) at 45 deg: sample peak = ceiling, true peak +3 dB')
    x = sine(11025, n, 0.3); add('isp_11025', L0 * x / np.max(np.abs(x)), note='11.025 kHz, sample peak = ceiling')
    # 9. stereo link
    n = int(1.5 * FS)
    left = L0 * db(-12) * sine(3000, n)
    right = L0 * db(-12) * sine(3000, n)
    b = burst(1000, 2, L0 * db(9)); i = int(0.5 * FS); left[i:i + len(b)] += b
    add('stereo_left_peak', left, right, note='peak only in L; R steady bed: does R duck?')
    # 10. overdrive ramp and high tones
    n = int(4.0 * FS)
    ramp = L0 * db(np.linspace(-6, 12, n))
    add('overdrive_ramp_1k', ramp * sine(1000, n), note='1 kHz from -6 to +12 dB re ceiling over 4 s (static curve, knee)')
    for f in (7000, 13000, 17000):
        for over in (6, 12):
            add(f'tone_{f}_{over}dB', L0 * db(over) * sine(f, int(0.6 * FS)), note=f'{f} Hz at +{over} dB: aliasing')
    # 11. log sweep
    n = int(4.0 * FS)
    f0, f1 = 20.0, 20000.0
    k = np.log(f1 / f0)
    ph = 2 * np.pi * f0 * 4.0 / k * (np.exp(t(n) / 4.0 * k) - 1)
    add('sweep_6dB', L0 * db(6) * np.sin(ph), note='log sweep 20 Hz-20 kHz, 4 s, +6 dB')
    # 12. IMD
    n = int(1.5 * FS)
    smpte = sine(60, n) + 0.25 * sine(7000, n); smpte /= np.max(np.abs(smpte))
    add('imd_smpte', L0 * db(6) * smpte, note='SMPTE 60 Hz + 7 kHz 4:1, peak +6 dB')
    ccif = sine(19000, n) + sine(20000, n); ccif /= np.max(np.abs(ccif))
    add('imd_ccif', L0 * db(6) * ccif, note='CCIF 19 + 20 kHz 1:1, peak +6 dB')
    gap = np.zeros(int(1.0 * FS)); L.append(gap); R.append(gap)
    st = np.stack([np.concatenate(L), np.concatenate(R)], axis=1).astype(np.float32)
    return st, segs


if __name__ == '__main__':
    st, segs = build()
    sf.write(sys.argv[1], st, FS, subtype='FLOAT')
    with open(sys.argv[2], 'w') as f:
        json.dump(dict(fs=FS, L0_dbfs=-12, segments=segs, seconds=len(st) / FS), f, indent=1)
    print(len(st) / FS, 'seconds', len(segs), 'segments')
