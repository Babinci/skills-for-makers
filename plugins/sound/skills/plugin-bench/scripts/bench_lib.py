"""Analysis for bbb.py: gain envelope, latency, release, distortion and aliasing of a render against the dry render."""

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d

FS = 48000


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def tp(x, k=16):
    return np.max(np.abs(signal.resample_poly(x, k, 1, window=('kaiser', 12.0))))


def ref_limiter(x, thr_db=-12.0, makeup_db=12.0, look_ms=1.5, rel_ms=50.0):
    """Plain lookahead limiter: min-hold over the lookahead window, instant attack / exponential release,
    then a box filter of the lookahead length, so the smoothed gain reaches the target exactly at the peak.
    4x true-peak side-chain. Output is returned latency-compensated (like PDC)."""
    y = x * 10 ** (makeup_db / 20)
    ceil = 10 ** ((thr_db + makeup_db) / 20)
    up = signal.resample_poly(y, 4, 1, axis=0, window=('kaiser', 12.0))
    tpk = np.max(np.abs(up), axis=1)[:4 * len(y)].reshape(-1, 4).max(axis=1)
    peak = np.maximum(np.max(np.abs(y), axis=1), tpk)
    need = np.minimum(1.0, ceil / np.maximum(peak, 1e-12))
    L = int(look_ms * FS / 1000)
    pad = np.concatenate([need, np.ones(L)])
    hold = minimum_filter1d(pad, size=L + 1, origin=-(L // 2))[:len(need)]  # min of need[i..i+L]
    rel = np.exp(-1 / (rel_ms * FS / 1000))
    g = np.empty_like(hold); s_ = 1.0
    for i, v in enumerate(hold):
        s_ = v if v < s_ else v + (s_ - v) * rel
        g[i] = s_
    # causal box over the last L+1 values of g, read L/2 ahead so the ramp is centred before the peak
    k = np.ones(L + 1) / (L + 1)
    gs = np.convolve(np.concatenate([np.ones(L), g]), k, mode='valid')[:len(g)]
    gs = np.minimum(gs, 1.0)
    # gs[i] covers g[i-L..i]; each g[j] <= need[j..j+L], so gs[i] <= need[i] for the peak at i
    out = y * gs[:, None]
    return out


def align(dry, wet, seg):
    a, b = seg['start'], seg['end']
    x = dry[a:b, 0]; y = wet[a:b, 0]
    c = signal.correlate(y, x, mode='full', method='fft')
    lag = int(np.argmax(np.abs(c))) - (len(x) - 1)
    return lag


def gain_env(x, y, win=24, hop=6):
    n = (len(x) - win) // hop
    idx = np.arange(n) * hop
    num = np.array([np.dot(x[i:i + win], y[i:i + win]) for i in idx])
    den = np.array([np.dot(x[i:i + win], x[i:i + win]) for i in idx])
    g = np.where(den > 1e-10, num / np.maximum(den, 1e-12), np.nan)
    return (idx + win / 2) / FS, g


def harmonic_mask(f, fund, width_hz=12):
    m = np.zeros_like(f, bool)
    for fu in np.atleast_1d(fund):
        for k in range(1, 400):
            h = k * fu
            if h > FS / 2: break
            m |= np.abs(f - h) < width_hz
    return m


def alias_metrics(y, f0):
    w = signal.windows.blackmanharris(len(y))
    Y = np.abs(np.fft.rfft(y * w)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / FS)
    good = harmonic_mask(f, f0) | (f < 15)
    tot = Y.sum()
    return dict(alias_below_16k_db=float(10 * np.log10(Y[~good & (f < 16000)].sum() / tot + 1e-30)),
                alias_16_24k_db=float(10 * np.log10(Y[~good & (f >= 16000)].sum() / tot + 1e-30)))


def imd_smpte(y):
    w = signal.windows.blackmanharris(len(y)); Y = np.abs(np.fft.rfft(y * w)); f = np.fft.rfftfreq(len(y), 1 / FS)
    car = Y[np.abs(f - 7000) < 5].max()
    sb = sum(Y[np.abs(f - (7000 + s * k * 60)) < 5].max() ** 2 for k in (1, 2, 3, 4) for s in (-1, 1))
    return float(10 * np.log10(sb / car ** 2 + 1e-30))


def imd_ccif(y):
    w = signal.windows.blackmanharris(len(y)); Y = np.abs(np.fft.rfft(y * w)); f = np.fft.rfftfreq(len(y), 1 / FS)
    car = Y[np.abs(f - 19000) < 5].max() ** 2 + Y[np.abs(f - 20000) < 5].max() ** 2
    d = sum(Y[np.abs(f - fr) < 5].max() ** 2 for fr in (1000, 18000, 21000 if 21000 < FS / 2 else 1000, 17000))
    return float(10 * np.log10(d / car + 1e-30))


def sweep_alias(y, n_total):
    # energy below the instantaneous sweep frequency (aliases/foldover land there; harmonics lie above)
    f0, f1, T = 20.0, 20000.0, n_total / FS
    fr, tt, S = signal.stft(y, FS, nperseg=2048, noverlap=1536)
    inst = f0 * np.exp(tt / T * np.log(f1 / f0))
    P = np.abs(S) ** 2
    below = sum(P[(fr < inst[j] * 0.8) & (fr > 20), j].sum() for j in range(len(tt)) if 200 < inst[j] < 19000)
    tot = sum(P[:, j].sum() for j in range(len(tt)) if 200 < inst[j] < 19000)
    return float(10 * np.log10(below / tot + 1e-30))


def analyze(name, dry, wet, segs, pdc, render_s, dry_s, dur_s, plots):
    s = {x['name']: x for x in segs}
    lag = align(dry, wet, s['pink'])
    if lag:
        wet = np.roll(wet, -lag, axis=0)
    m = dict(name=name, reported_latency=pdc, residual_latency_samples=lag,
             measured_latency_samples=(int(pdc) + lag) if pdc not in (None, '') else lag,
             render_seconds=render_s, realtime_x=(dur_s / max(render_s - dry_s, 1e-3)) if render_s is not None else None)
    # makeup from the quiet bed before the first peak (well below threshold)
    a = s['isolated_peaks']['start']
    bx, by = dry[a + 2400:a + 12000, 0], wet[a + 2400:a + 12000, 0]
    makeup = float(np.dot(bx, by) / np.dot(bx, bx))
    if abs(makeup) <= 1e-12:
        raise SystemExit(f"{name}: quiet bed in wet render is silent (muted plug-in or wrong file)")
    m['makeup_db'] = float(db(makeup))
    out = wet / makeup  # gain re input
    m['output_sample_peak_dbfs'] = float(db(np.max(np.abs(wet))))
    m['output_true_peak_dbtp_16x'] = float(db(tp(wet[:, 0])))
    m['output_true_peak_dbtp_4x'] = float(db(tp(wet[:, 0], 4)))
    for nm in ('isp_fs4_45deg', 'isp_11025'):
        g = s[nm]; m[nm + '_tp16x_minus_samplepeak_db'] = float(db(tp(wet[g['start']:g['end'], 0])) - db(np.max(np.abs(wet[g['start']:g['end'], 0]))))
    # isolated peaks: lookahead, hold, release
    t, g = gain_env(dry[a:s['isolated_peaks']['end'], 0], out[a:s['isolated_peaks']['end'], 0])
    gdb = db(np.abs(g))
    ev = []
    for k, tpk in enumerate((0.3, 0.75, 1.2)):
        cyc = 2 if k < 2 else 0.5
        peak_t = tpk + cyc / 1000 / 2  # burst centre (1 kHz)
        win = (t > peak_t - 0.08) & (t < peak_t + 0.4)
        tt, gg = t[win], gdb[win]
        if not len(gg) or np.nanmin(gg) > -0.3:
            ev.append(dict(event=k, max_gr_db=float(np.nanmin(gg)) if len(gg) else None)); continue
        imin = int(np.nanargmin(gg)); gmin = gg[imin]
        on = np.where(gg[:imin] > -0.3)[0]
        onset = tt[on[-1]] if len(on) else tt[0]
        rec = np.where(gg[imin:] > -1.0)[0]
        rec01 = np.where(gg[imin:] > -0.1)[0]
        hold = np.where(gg[imin:] > gmin + 0.5)[0]
        ev.append(dict(event=k, max_gr_db=float(gmin), gr_starts_before_peak_ms=float((peak_t - onset) * 1000),
                       gr_min_at_ms_rel_peak=float((tt[imin] - peak_t) * 1000),
                       hold_ms=float(tt[imin + hold[0]] - tt[imin]) * 1000 if len(hold) else None,
                       release_to_1db_ms=float(tt[imin + rec[0]] - tt[imin]) * 1000 if len(rec) else None,
                       release_to_0p1db_ms=float(tt[imin + rec01[0]] - tt[imin]) * 1000 if len(rec01) else None))
        plots.setdefault('isolated_peak_%d' % k, {})[name] = ((tt - peak_t) * 1000, gg)
    m['isolated_peaks'] = ev
    # program dependence: release after 50 ms vs 2 s overload
    for nm in ('program_50ms', 'program_2000ms', 'step_12dB'):
        g0 = s[nm]
        t, g = gain_env(dry[g0['start']:g0['end'], 0], out[g0['start']:g0['end'], 0], win=96, hop=24)
        gdb = db(np.abs(g))
        end_t = {'program_50ms': 0.35, 'program_2000ms': 2.3, 'step_12dB': 1.5}[nm]
        aft = t >= end_t
        gmin = float(np.nanmin(gdb[aft][:20])) if aft.any() else None
        r1 = np.where(gdb[aft] > -1.0)[0]; r01 = np.where(gdb[aft] > -0.1)[0]
        m[nm] = dict(gr_at_end_db=gmin, recovery_to_1db_ms=float(t[aft][r1[0]] - end_t) * 1000 if len(r1) else None,
                     recovery_to_0p1db_ms=float(t[aft][r01[0]] - end_t) * 1000 if len(r01) else None)
        plots.setdefault(nm, {})[name] = (t * 1000, gdb)
    # trains: average GR and its ripple per spacing
    tr = {}
    for sp in (1, 2, 5, 10, 20, 50):
        g0 = s[f'train_{sp}ms']
        t, g = gain_env(dry[g0['start']:g0['end'], 0], out[g0['start']:g0['end'], 0])
        gdb = db(np.abs(g)); win = (t > 0.2) & (t < 0.2 + 12 * sp / 1000 + 0.05)
        tr[sp] = dict(min_gr_db=float(np.nanmin(gdb[win])), mean_gr_db=float(np.nanmean(gdb[win])))
        plots.setdefault('train_%dms' % sp, {})[name] = (t * 1000, gdb)
    m['trains'] = tr
    # stereo link: does R duck when only L peaks?
    g0 = s['stereo_left_peak']
    t, gR = gain_env(dry[g0['start']:g0['end'], 1], out[g0['start']:g0['end'], 1])
    t, gL = gain_env(dry[g0['start']:g0['end'], 0], out[g0['start']:g0['end'], 0])
    m['stereo_link'] = dict(L_max_gr_db=float(np.nanmin(db(np.abs(gL)))), R_max_gr_db=float(np.nanmin(db(np.abs(gR)))))
    # kick + bass: gain ripple (bass modulation) and new harmonic energy 200 Hz - 4 kHz
    g0 = s['kick_bass']; x = dry[g0['start']:g0['end'], 0]; y = out[g0['start']:g0['end'], 0]
    t, g = gain_env(x, y, win=240, hop=48)
    gdb = db(np.abs(g))
    sos = signal.butter(2, 8, 'hp', fs=FS / 48, output='sos')
    rip = signal.sosfiltfilt(sos, np.nan_to_num(gdb))
    def band(z, lo, hi):
        Z = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2; f = np.fft.rfftfreq(len(z), 1 / FS)
        return Z[(f > lo) & (f < hi)].sum() / Z.sum()
    m['kick_bass'] = dict(max_gr_db=float(np.nanmin(gdb)), gain_ripple_rms_db=float(np.sqrt(np.mean(rip ** 2))),
                          added_200_4k_db=float(10 * np.log10(band(y, 200, 4000) / band(x, 200, 4000))))
    plots.setdefault('kick_bass', {})[name] = (t * 1000, gdb)
    # static curve from the overdrive ramp
    g0 = s['overdrive_ramp_1k']; x = dry[g0['start']:g0['end'], 0]; y = out[g0['start']:g0['end'], 0]
    L = len(x) // 480
    xin = np.array([np.sqrt(np.mean(x[i * 480:(i + 1) * 480] ** 2)) for i in range(L)])
    yo = np.array([np.sqrt(np.mean(y[i * 480:(i + 1) * 480] ** 2)) for i in range(L)])
    over = db(xin * np.sqrt(2)) + 12  # dB over the -12 dBFS threshold (sine peak)
    grr = db(yo / xin)
    m['static_curve'] = {f'{o:+d}dB': float(np.interp(o, over, grr)) for o in (-3, 0, 3, 6, 9, 12)}
    # aliasing on tones, sweep; IMD
    al = {}
    for f in (7000, 13000, 17000):
        for ov in (6, 12):
            g0 = s[f'tone_{f}_{ov}dB']; y = wet[g0['start'] + 2400:g0['end'] - 2400, 0]
            al[f'{f}Hz_+{ov}dB'] = alias_metrics(y, f)
    m['tone_aliasing'] = al
    g0 = s['sweep_6dB']; m['sweep_energy_below_f0_db'] = sweep_alias(wet[g0['start']:g0['end'], 0], g0['end'] - g0['start'])
    m['sweep_energy_below_f0_dry_db'] = sweep_alias(dry[g0['start']:g0['end'], 0], g0['end'] - g0['start'])
    g0 = s['imd_smpte']; m['imd_smpte_db'] = imd_smpte(wet[g0['start'] + 4800:g0['end'] - 4800, 0])
    g0 = s['imd_ccif']; m['imd_ccif_db'] = imd_ccif(wet[g0['start'] + 4800:g0['end'] - 4800, 0])
    # pink: loudness proxy at the output (RMS) and crest
    g0 = s['pink']; y = wet[g0['start']:g0['end'], 0]
    m['pink_out_rms_dbfs'] = float(db(np.sqrt(np.mean(y ** 2)))); m['pink_out_tp_dbtp'] = float(db(tp(y)))
    return m


def plot(plots, dest):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    keys = ['isolated_peak_0', 'isolated_peak_1', 'train_5ms', 'step_12dB', 'program_50ms', 'program_2000ms', 'kick_bass']
    fig, axes = plt.subplots(len(keys), 1, figsize=(10, 3 * len(keys)))
    for ax, k in zip(axes, keys):
        for name, (tt, gg) in sorted(plots.get(k, {}).items()):
            ax.plot(tt, gg, lw=1, label=name)
        ax.set_title(k + ' (gain re input, dB; time ms' + (' re peak)' if k.startswith('iso') else ')'))
        ax.grid(alpha=.3); ax.set_ylim(-16, 2)
        if k.startswith('iso'): ax.set_xlim(-60, 300)
    axes[0].legend(fontsize=7, ncol=3)
    fig.tight_layout(); fig.savefig(dest / 'gain-envelopes.png', dpi=110)


