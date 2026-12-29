#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile"]
# ///
"""Measurement-only audio checks for mix, vocal and beat work. Everything runs locally; no audio leaves the host.

  measure FILE... [--start S --end S] [--json]       loudness (EBU R128 via ffmpeg), true/sample peak, 9 octave bands,
                                                    crest, stereo correlation, DC, clipped samples
  ab A B --out DIR [--start --end] [--target LUFS]  align by cross-correlation, loudness-match, null test, band and
                                                    time-window differences, matched WAV + 320k MP3 clips re-measured
  cents FILE --start S --end S [--ref 440]          pitch in cents from the nearest equal-tempered note (two estimators
                                                    when praat-parselmouth is installed), start/middle/end, largest 10 ms jump
  page --pair LABEL A.mp3 B.mp3 [--pair ...] --out index.html [--title T] [--note TEXT]
                                                    self-contained A/B player (clips embedded as data URIs)
  balance FILE [--ref REF] [--start --end]          1/3-octave long-term balance (loudness-normalised) vs a reference
                                                    file, or the spectral tilt alone; names the glossary zone of each
                                                    band off by more than 3 dB (sub, mud, box, honk, harsh, sibilance, air)
  resonances FILE [--top 10] [--min-db 6]           narrow peaks that stand above the smoothed spectrum: frequency,
                                                    note, excess dB, -3 dB width/Q, persistence (share of frames)
  clicks FILE [--k 8]                               sample-level discontinuities (second difference vs local MAD):
                                                    time to the ms, size vs local level; for comp joins and edits
  phase FILE [--other FILE2]                        per-octave L/R correlation and mono fold-down loss; with --other
                                                    (kick vs 808, two mics) per-band correlation and sum-vs-power dB
  dynamics FILE                                     crest per 400 ms window (p10/p50/p90), peak-to-loudness ratio,
                                                    2-8 Hz envelope modulation per band (pumping/breathing proxy)
  vocal FILE                                        sibilance frames (5-10 kHz vs 1-4 kHz), plosive bursts (<150 Hz
                                                    onsets), breath-level frames; times to the 10 ms
  selftest                                          plants a known defect for every detector in synthetic audio and
                                                    checks each is found; exit 0 = all pass

Run with:  uv run --script audio_check.py <command> ...   (ffmpeg/ffprobe must be on PATH)
"""
import argparse, base64, html, json, math, os, re, subprocess, sys, tempfile

import numpy as np
import soundfile as sf
from scipy import signal

BANDS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000]  # octave centres


def db(x, floor=-200.0):
    return float(max(floor, 20 * math.log10(x))) if x > 0 else floor


def load(path, start=None, end=None):
    info = sf.info(path)
    sr = info.samplerate
    a = int(round((start or 0) * sr))
    b = int(round(end * sr)) if end is not None else None
    x, _ = sf.read(path, start=a, stop=b, dtype="float64", always_2d=True)
    return x, sr


def ffmpeg_loudness(path, start=None, end=None):
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if end is not None:
        cmd += ["-to", str(end)]
    cmd += ["-i", path, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    summ = out[out.rfind("Summary:"):] if "Summary:" in out else out
    g = lambda pat: (float(m.group(1)) if (m := re.search(pat, summ, re.S)) else float("nan"))
    return {"lufs_i": g(r"I:\s+(-?[\d.]+|-inf) LUFS"), "lra_lu": g(r"LRA:\s+(-?[\d.]+) LU"),
            "true_peak_dbtp": g(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS")}


def bands(x, sr):
    mono = x.mean(axis=1)
    out = {}
    for fc in BANDS:
        lo, hi = fc / math.sqrt(2), min(fc * math.sqrt(2), sr / 2 * 0.98)
        if lo >= hi:
            continue
        sos = signal.butter(4, [lo, hi], btype="band", fs=sr, output="sos")
        y = signal.sosfiltfilt(sos, mono)
        out[f"{fc:g}"] = round(db(np.sqrt(np.mean(y ** 2))), 2)
    return out


def measure_array(x, sr):
    rms = np.sqrt(np.mean(x ** 2))
    pk = np.max(np.abs(x))
    r = {"seconds": round(len(x) / sr, 3), "sr": sr, "channels": x.shape[1],
         "sample_peak_dbfs": round(db(pk), 2), "rms_dbfs": round(db(rms), 2),
         "crest_db": round(db(pk) - db(rms), 2),
         "dc": [round(float(v), 6) for v in x.mean(axis=0)],
         "clipped_samples": int(np.sum(np.abs(x) >= 0.999)),
         "band_rms_dbfs": bands(x, sr)}
    if x.shape[1] == 2:
        l, rr = x[:, 0], x[:, 1]
        den = np.sqrt(np.sum(l ** 2) * np.sum(rr ** 2))
        r["lr_correlation"] = round(float(np.sum(l * rr) / den), 4) if den > 0 else None
        m, s = (l + rr) / 2, (l - rr) / 2
        r["side_minus_mid_db"] = round(db(np.sqrt(np.mean(s ** 2))) - db(np.sqrt(np.mean(m ** 2))), 2)
    return r


def cmd_measure(a):
    rows = []
    for f in a.files:
        x, sr = load(f, a.start, a.end)
        r = {"file": f, **ffmpeg_loudness(f, a.start, a.end), **measure_array(x, sr)}
        rows.append(r)
    if a.json:
        print(json.dumps(rows, indent=1))
        return
    for r in rows:
        print(f"\n{r['file']}  ({r['seconds']} s, {r['sr']} Hz, {r['channels']} ch)")
        print(f"  integrated {r['lufs_i']} LUFS | LRA {r['lra_lu']} LU | true peak {r['true_peak_dbtp']} dBTP | "
              f"sample peak {r['sample_peak_dbfs']} dBFS | crest {r['crest_db']} dB | clipped {r['clipped_samples']}")
        if "lr_correlation" in r:
            print(f"  L/R correlation {r['lr_correlation']} | side-mid {r['side_minus_mid_db']} dB | DC {r['dc']}")
        print("  octave band RMS dBFS: " + "  ".join(f"{k}:{v}" for k, v in r["band_rms_dbfs"].items()))


def best_lag(a, b, sr, max_ms=50):
    """Lag (samples) to apply to b so it lines up with a; positive = b is late."""
    n = min(len(a), len(b), sr * 20)
    am, bm = a[:n].mean(axis=1), b[:n].mean(axis=1)
    c = signal.correlate(am, bm, mode="full", method="fft")
    lags = signal.correlation_lags(n, n, mode="full")
    lim = int(sr * max_ms / 1000)
    sel = np.abs(lags) <= lim
    return int(-lags[sel][np.argmax(c[sel])])


def shift(x, lag):
    if lag > 0:
        return np.vstack([x[lag:], np.zeros((lag, x.shape[1]))])
    if lag < 0:
        return np.vstack([np.zeros((-lag, x.shape[1])), x[:lag]])
    return x


def write_clip(x, sr, wav, mp3):
    sf.write(wav, x.astype(np.float32), sr, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-c:a", "libmp3lame",
                    "-b:a", "320k", mp3], check=True)


def cmd_ab(a):
    os.makedirs(a.out, exist_ok=True)
    xa, sr = load(a.a, a.start, a.end)
    xb, srb = load(a.b, a.start, a.end)
    if sr != srb or xa.shape[1] != xb.shape[1]:
        sys.exit(f"format mismatch: {sr}/{xa.shape[1]} vs {srb}/{xb.shape[1]}; convert first")
    n = min(len(xa), len(xb))
    xa, xb = xa[:n], xb[:n]
    lag = best_lag(xa, xb, sr) if not a.no_align else 0
    xb = shift(xb, lag)
    la, lb = ffmpeg_loudness(a.a, a.start, a.end), ffmpeg_loudness(a.b, a.start, a.end)
    resid_raw = db(np.sqrt(np.mean((xa - xb) ** 2)))
    tgt = a.target if a.target is not None else la["lufs_i"]
    ga, gb = 10 ** ((tgt - la["lufs_i"]) / 20), 10 ** ((tgt - lb["lufs_i"]) / 20)
    ya, yb = xa * ga, xb * gb
    # keep 1 dB true-peak headroom on both clips with one shared trim
    tmp = tempfile.mkdtemp()
    tp = []
    for y, nm in ((ya, "a"), (yb, "b")):
        p = os.path.join(tmp, nm + ".wav")
        sf.write(p, y.astype(np.float32), sr, subtype="FLOAT")
        tp.append(ffmpeg_loudness(p)["true_peak_dbtp"])
    trim = min(0.0, -1.0 - max(tp))
    ya, yb = ya * 10 ** (trim / 20), yb * 10 ** (trim / 20)
    resid_matched = db(np.sqrt(np.mean((ya - yb) ** 2)))
    ref = db(np.sqrt(np.mean(ya ** 2)))
    edge = abs(lag) + 1
    ca, cb = xa[edge:n - edge], xb[edge:n - edge]
    g_ls = float(np.sum(ca * cb) / max(np.sum(cb * cb), 1e-30))  # least-squares gain: the deepest possible null
    resid_best = db(np.sqrt(np.mean((ca - g_ls * cb) ** 2))) - db(np.sqrt(np.mean(ca ** 2)))
    ba, bb = bands(ya, sr), bands(yb, sr)
    win = int(sr * 0.4)
    diffs = []
    for i in range(0, n - win, win):
        da = db(np.sqrt(np.mean(ya[i:i + win] ** 2)))
        dd = db(np.sqrt(np.mean((ya[i:i + win] - yb[i:i + win]) ** 2)))
        diffs.append((dd - da, i / sr + (a.start or 0)))
    diffs.sort(reverse=True)
    clips = {}
    for y, nm in ((ya, "A"), (yb, "B")):
        wav, mp3 = os.path.join(a.out, f"{nm}.wav"), os.path.join(a.out, f"{nm}.mp3")
        write_clip(y, sr, wav, mp3)
        clips[nm] = {"mp3": mp3, **ffmpeg_loudness(mp3)}
    rep = {"a": a.a, "b": a.b, "window_s": [a.start, a.end], "sr": sr, "lag_samples_applied_to_b": lag,
           "source_lufs": [la["lufs_i"], lb["lufs_i"]], "source_true_peak": [la["true_peak_dbtp"], lb["true_peak_dbtp"]],
           "target_lufs": tgt, "headroom_trim_db": round(trim, 2),
           "null_residual_dbfs_raw": round(resid_raw, 2), "null_residual_dbfs_matched": round(resid_matched, 2),
           "residual_vs_signal_db_matched": round(resid_matched - ref, 2),
           "null_best_gain_db_on_b": round(db(abs(g_ls)), 3),
           "null_residual_vs_signal_db_best_gain": round(resid_best, 2),
           "band_rms_b_minus_a_db": {k: round(bb[k] - ba[k], 2) for k in ba},
           "largest_difference_windows_s": [{"t": round(t, 2), "residual_vs_signal_db": round(d, 1)} for d, t in diffs[:5]],
           "clips": clips,
           "mp3_mismatch_lu": round(abs(clips["A"]["lufs_i"] - clips["B"]["lufs_i"]), 2)}
    json.dump(rep, open(os.path.join(a.out, "ab.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))
    if rep["mp3_mismatch_lu"] > 0.1:
        print("WARNING: decoded MP3 loudness differs by more than 0.1 LU; re-check before you listen", file=sys.stderr)


def f0_autocorr(y, sr, fmin, fmax, hop, win):
    out = []
    lo, hi = int(sr / fmax), int(sr / fmin)
    w = np.hanning(win)
    wac = np.correlate(w, w, "full")[win - 1:]
    wac = wac / wac[0]
    for i in range(0, len(y) - win, hop):
        fr = y[i:i + win] * w
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            out.append(np.nan); continue
        ac = ac / ac[0] / np.maximum(wac, 1e-3)  # undo the window's own taper so the peak is unbiased
        seg = ac[lo:hi]
        top = float(seg.max())
        if top < 0.6:
            out.append(np.nan); continue
        # first local maximum within 10 % of the best: the taper correction makes lag multiples (sub-octaves) look
        # as strong as the true period, and argmax then picks F2 for a 446 Hz tone
        pk = [i for i in range(1, len(seg) - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] >= 0.9 * top]
        k = pk[0] if pk else int(np.argmax(seg))
        j = lo + k
        if 0 < j < len(ac) - 1:  # parabolic interpolation
            a_, b_, c_ = ac[j - 1], ac[j], ac[j + 1]
            j = j + 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_)
        out.append(sr / j)
    return np.array(out)


def cents_of(f, ref):
    midi = 69 + 12 * np.log2(f / ref)
    return (midi - np.round(midi)) * 100, np.round(midi)


def cmd_cents(a):
    x, sr = load(a.file, a.start, a.end)
    y = x.mean(axis=1)
    hop, win = int(sr * 0.001 * a.hop_ms), int(sr * 0.04)
    est = {"autocorr": f0_autocorr(y, sr, a.fmin, a.fmax, hop, win)}
    try:
        import parselmouth  # optional second estimator
        snd = parselmouth.Sound(y, sampling_frequency=sr)
        p = snd.to_pitch_ac(time_step=a.hop_ms / 1000, pitch_floor=a.fmin, pitch_ceiling=a.fmax, voicing_threshold=0.6)
        v = p.selected_array["frequency"]
        est["praat"] = np.where(v > 0, v, np.nan)
    except ImportError:
        pass
    names = "C C# D D# E F F# G G# A A# B".split()
    res = {"file": a.file, "window_s": [a.start, a.end], "ref_hz": a.ref}
    for k, f in est.items():
        ok = ~np.isnan(f)
        if ok.sum() < 5:
            res[k] = "too few voiced frames"; continue
        c, m = cents_of(f[ok], a.ref)
        note = int(np.median(m))
        cc = 1200 * np.log2(f[ok] / (a.ref * 2 ** ((note - 69) / 12)))  # cents vs the median note, no wrap
        thirds = np.array_split(cc, 3)
        step = max(1, int(10 / a.hop_ms))
        jumps = np.abs(cc[step:] - cc[:-step]) if len(cc) > step else np.array([0])
        res[k] = {"note": f"{names[note % 12]}{note // 12 - 1}", "voiced_frames": int(ok.sum()),
                  "median_cents": round(float(np.median(cc)), 1),
                  "start_mid_end_cents": [round(float(np.median(t)), 1) for t in thirds],
                  "largest_10ms_jump_cents": round(float(jumps.max()), 1),
                  "spread_p10_p90_cents": [round(float(np.percentile(cc, 10)), 1), round(float(np.percentile(cc, 90)), 1)]}
    if "praat" not in est:
        res["note"] = "second estimator unavailable: add --with praat-parselmouth to uv run for a cross-check"
    print(json.dumps(res, indent=1))


PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{font:16px/1.45 system-ui,sans-serif;margin:0 auto;max-width:640px;padding:16px;color:#111;background:#fafafa}}
h1{{font-size:20px}} .pair{{background:#fff;border:1px solid #ddd;border-radius:12px;padding:14px;margin:14px 0}}
.row{{display:flex;gap:10px;flex-wrap:wrap;align-items:center}} button{{min-height:48px;min-width:72px;font-size:17px;border-radius:10px;border:1px solid #888;background:#fff}}
button.on{{background:#111;color:#fff}} .note{{color:#444;font-size:14px}} input[type=range]{{width:100%;height:40px}}
</style></head><body><h1>{title}</h1><p class="note">{note}</p>{pairs}
<script>
document.querySelectorAll('.pair').forEach(p=>{{
 const au={{A:p.querySelector('audio[data-k=A]'),B:p.querySelector('audio[data-k=B]')}};let cur='A';
 const seek=p.querySelector('input'),play=p.querySelector('.play'),loop=p.querySelector('.loop');
 const btn=k=>p.querySelector('button[data-k='+k+']');
 function sel(k){{const t=au[cur].currentTime,was=!au[cur].paused;au[cur].pause();cur=k;au[k].currentTime=t;if(was)au[k].play();
  ['A','B'].forEach(x=>btn(x).classList.toggle('on',x===k));}}
 ['A','B'].forEach(k=>btn(k).onclick=()=>sel(k));
 play.onclick=()=>{{document.querySelectorAll('audio').forEach(a=>{{if(a!==au[cur])a.pause()}});au[cur].paused?au[cur].play():au[cur].pause()}};
 loop.onclick=()=>{{const v=!au.A.loop;au.A.loop=au.B.loop=v;loop.classList.toggle('on',v)}};
 Object.values(au).forEach(a=>a.ontimeupdate=()=>{{if(a===au[cur])seek.value=a.currentTime/(a.duration||1)*1000}});
 seek.oninput=()=>{{au[cur].currentTime=seek.value/1000*(au[cur].duration||0)}};sel('A');
}});
</script></body></html>"""


def cmd_page(a):
    parts = []
    for label, fa, fb in a.pair:
        def uri(f):
            return "data:audio/mpeg;base64," + base64.b64encode(open(f, "rb").read()).decode()
        parts.append(f"""<div class="pair"><b>{html.escape(label)}</b><div class="row">
<button data-k="A">A</button><button data-k="B">B</button><button class="play">Play / pause</button><button class="loop">Loop</button></div>
<input type="range" min="0" max="1000" value="0"><audio data-k="A" preload="auto" src="{uri(fa)}"></audio><audio data-k="B" preload="auto" src="{uri(fb)}"></audio></div>""")
    doc = PAGE.format(title=html.escape(a.title), note=html.escape(a.note), pairs="\n".join(parts))
    open(a.out, "w").write(doc)
    print(f"{a.out}: {len(doc) / 1e6:.2f} MB, {len(parts)} pairs")


# ---------------------------------------------------------------- inspection commands (glossary checks)
ZONES = [(0, 60, "sub"), (60, 120, "low end / kick-808"), (120, 200, "low-mid warmth"), (200, 500, "mud / low-mid buildup"),
         (500, 900, "box"), (900, 1800, "honk / nasal"), (1800, 5000, "presence / harshness"),
         (5000, 10000, "sibilance / bite"), (10000, 24000, "air")]


def zone(f):
    return next(n for lo, hi, n in ZONES if lo <= f < hi) if f < 24000 else "air"


def third_octaves(sr):
    fc = [1000 * 2 ** (k / 3) for k in range(-17, 14)]  # 20 Hz .. 20 kHz
    return [f for f in fc if f * 2 ** (1 / 6) < sr / 2]


def ltas(x, sr, nfft=8192):
    """Long-term average power spectrum of the mono sum (Welch, Hann, 50 % overlap)."""
    f, p = signal.welch(x.mean(axis=1), fs=sr, nperseg=min(nfft, len(x)), noverlap=min(nfft, len(x)) // 2)
    return f, p


def band_levels(f, p, centres):
    out = []
    for fc in centres:
        sel = (f >= fc * 2 ** (-1 / 6)) & (f < fc * 2 ** (1 / 6))
        out.append(10 * math.log10(max(p[sel].sum(), 1e-30)) if sel.any() else float("nan"))
    return np.array(out)


def cmd_balance(a):
    x, sr = load(a.file, a.start, a.end)
    cs = third_octaves(sr)
    lv = band_levels(*ltas(x, sr), cs)
    lv -= np.nanmean(lv)
    res = {"file": a.file, "window_s": [a.start, a.end]}
    logf = np.log2(np.array(cs))
    ok = ~np.isnan(lv) & (np.array(cs) >= 50) & (np.array(cs) <= 16000)
    res["tilt_db_per_octave_50Hz_16kHz"] = round(float(np.polyfit(logf[ok], lv[ok], 1)[0]), 2)
    if a.ref:
        y, sry = load(a.ref, a.start, a.end)
        if sry != sr:
            sys.exit("reference sample rate differs; convert first")
        rv = band_levels(*ltas(y, sr), cs)
        rv -= np.nanmean(rv)
        d = lv - rv
        d -= np.nanmedian(d)  # ignore an overall tilt-free offset
        res["ref"] = a.ref
        res["diff_vs_ref_db"] = {f"{c:.0f}": round(float(v), 1) for c, v in zip(cs, d)}
        res["flags"] = [{"hz": round(c), "zone": zone(c), "diff_db": round(float(v), 1),
                         "reads_as": ("too much " if v > 0 else "too little ") + zone(c)}
                        for c, v in zip(cs, d) if abs(v) >= 3 and 30 <= c <= 18000]
    else:
        res["band_db_rel_mean"] = {f"{c:.0f}": round(float(v), 1) for c, v in zip(cs, lv)}
        res["note"] = "no --ref: compare against an approved master or a reference track for flags"
    print(json.dumps(res, indent=1))


def find_resonances(x, sr, top=10, min_db=6.0):
    f, p = ltas(x, sr, 16384)
    pdb = 10 * np.log10(np.maximum(p, 1e-30))
    df = f[1] - f[0]
    smooth = np.empty_like(pdb)
    for i, fi in enumerate(f):  # 1/3-octave running median as the "normal" curve
        lo, hi = fi * 2 ** (-1 / 6), fi * 2 ** (1 / 6)
        a_, b_ = int(lo / df), max(int(hi / df) + 1, int(lo / df) + 3)
        smooth[i] = np.median(pdb[a_:b_])
    exc = pdb - smooth
    pk, _ = signal.find_peaks(exc, height=min_db, distance=max(1, int(20 / df)))
    pk = [k for k in pk if 40 <= f[k] <= 16000]
    pk.sort(key=lambda k: -exc[k])
    # persistence: share of 93 ms frames where the bin stands min_db/2 above its neighbourhood
    fr, tt, S = signal.stft(x.mean(axis=1), fs=sr, nperseg=4096)
    Sdb = 20 * np.log10(np.abs(S) + 1e-12)
    out = []
    for k in pk[:top]:
        j = int(np.argmin(np.abs(fr - f[k])))
        nb = Sdb[max(0, j - 12):j + 13]
        pers = float(np.mean(Sdb[j] - np.median(nb, axis=0) >= min_db / 2))
        half = pdb[k] - 3
        lo = k
        while lo > 0 and pdb[lo] > half: lo -= 1
        hi = k
        while hi < len(pdb) - 1 and pdb[hi] > half: hi += 1
        bw = max((hi - lo) * df, df)
        midi = 69 + 12 * math.log2(f[k] / 440)
        names = "C C# D D# E F F# G G# A A# B".split()
        out.append({"hz": round(float(f[k]), 1), "note": f"{names[round(midi) % 12]}{round(midi) // 12 - 1}",
                    "excess_db": round(float(exc[k]), 1), "q_estimate": round(float(f[k] / bw), 1),
                    "persistence": round(pers, 2), "zone": zone(f[k])})
    return out


def cmd_resonances(a):
    x, sr = load(a.file, a.start, a.end)
    print(json.dumps({"file": a.file, "resonances": find_resonances(x, sr, a.top, a.min_db),
                      "read": "persistence > 0.5 = a fixed resonance (room, mic, box): static narrow cut; "
                              "< 0.2 = note-dependent: dynamic/spectral cut only when it rings"}, indent=1))


def find_clicks(x, sr, k=8.0):
    ev = []
    hop = int(sr * 0.005)
    for ch in range(x.shape[1]):
        y = x[:, ch]
        d2 = np.abs(np.diff(y, 2))
        n = len(d2) // hop
        if n < 3:
            continue
        mad = np.median(d2[:n * hop].reshape(n, hop), axis=1)
        base = np.maximum(np.repeat(signal.medfilt(mad, 21), hop), 1e-7)
        base = np.concatenate([base, np.full(len(d2) - len(base), base[-1])])
        hit = np.where(d2 > k * 6 * base)[0]
        last = -sr
        for i in hit:
            if i - last > sr * 0.02:
                ev.append({"t_s": round((i + 1) / sr, 4), "channel": ch,
                           "size_vs_local_db": round(db(d2[i] / base[i]), 1)})
            last = i
    ev.sort(key=lambda e: e["t_s"])
    return ev


def cmd_clicks(a):
    x, sr = load(a.file, a.start, a.end)
    ev = find_clicks(x, sr, a.k)
    off = a.start or 0
    for e in ev:
        e["t_s"] = round(e["t_s"] + off, 4)
    print(json.dumps({"file": a.file, "events": ev[:50], "count": len(ev),
                      "read": "a click at a comp join = crossfade too short or not at a zero crossing; check each by ear"},
                     indent=1))


def octave_filter(y, sr, fc):
    lo, hi = fc / math.sqrt(2), min(fc * math.sqrt(2), sr / 2 * 0.98)
    return signal.sosfiltfilt(signal.butter(4, [lo, hi], btype="band", fs=sr, output="sos"), y, axis=0)


def corr(a_, b_):
    den = math.sqrt(float(np.sum(a_ ** 2) * np.sum(b_ ** 2)))
    return float(np.sum(a_ * b_) / den) if den > 0 else float("nan")


def phase_report(x, sr, other=None):
    rows = {}
    for fc in BANDS:
        if fc * math.sqrt(2) >= sr / 2:
            continue
        y = octave_filter(x, sr, fc)
        if other is None:
            l, r = y[:, 0], y[:, 1]
            p_sum = np.mean(((l + r) / 2) ** 2); p_pow = (np.mean(l ** 2) + np.mean(r ** 2)) / 2
            rows[f"{fc:g}"] = {"lr_corr": round(corr(l, r), 3), "mono_loss_db": round(db(math.sqrt(p_sum / max(p_pow, 1e-30))), 2)}
        else:
            z = octave_filter(other, sr, fc)
            a_, b_ = y.mean(axis=1), z.mean(axis=1)
            p_sum = np.mean((a_ + b_) ** 2); p_pow = np.mean(a_ ** 2) + np.mean(b_ ** 2)
            rows[f"{fc:g}"] = {"corr": round(corr(a_, b_), 3), "sum_vs_power_db": round(db(math.sqrt(p_sum / max(p_pow, 1e-30))), 2)}
    return rows


def cmd_phase(a):
    x, sr = load(a.file, a.start, a.end)
    if a.other:
        y, sry = load(a.other, a.start, a.end)
        if sry != sr:
            sys.exit(f"sample rate mismatch: {sr} vs {sry}; convert first")
        n = min(len(x), len(y))
        rep = {"file": a.file, "other": a.other, "bands": phase_report(x[:n], sr, y[:n]),
               "read": "sum_vs_power < 0 dB in a band = the two parts cancel there (kick/808 phase); > 0 = they add"}
    elif x.shape[1] == 2:
        rep = {"file": a.file, "bands": phase_report(x, sr),
               "read": "lr_corr < 0 or mono_loss < -3 dB in a band = comb filtering / mono collapse there"}
    else:
        rep = {"file": a.file, "note": "mono file: give --other for a two-part phase check"}
    print(json.dumps(rep, indent=1))


def dynamics_report(x, sr):
    win = int(sr * 0.4)
    m = x.mean(axis=1)
    crest = []
    for i in range(0, len(m) - win, win):
        s = m[i:i + win]; r = np.sqrt(np.mean(s ** 2))
        if r > 1e-4:
            crest.append(db(np.max(np.abs(s))) - db(r))
    env_rate = 100
    mods = {}
    for fc in (63, 250, 1000, 4000):
        if fc * math.sqrt(2) >= sr / 2:
            continue
        y = octave_filter(m[:, None], sr, fc)[:, 0]
        env = np.sqrt(signal.resample_poly(y ** 2, 1, sr // env_rate) .clip(0))
        env = env[env > 1e-5]
        if len(env) < env_rate * 4:
            continue
        e = 20 * np.log10(env + 1e-9)
        f, pxx = signal.welch(e - e.mean(), fs=env_rate, nperseg=min(len(e), 512))
        sel = (f >= 2) & (f <= 8)
        mods[f"{fc:g}"] = round(float(np.sqrt(np.trapezoid(pxx[sel], f[sel]) if hasattr(np, "trapezoid") else np.trapz(pxx[sel], f[sel]))), 2)
    return {"crest_db_p10_p50_p90": [round(float(np.percentile(crest, q)), 1) for q in (10, 50, 90)] if crest else None,
            "envelope_mod_2_8Hz_db_rms": mods}


def cmd_dynamics(a):
    x, sr = load(a.file, a.start, a.end)
    lo = ffmpeg_loudness(a.file, a.start, a.end)
    rep = {"file": a.file, **dynamics_report(x, sr), "plr_db": round(lo["true_peak_dbtp"] - lo["lufs_i"], 1), **lo,
           "read": "crest p50 < 6 dB or PLR < 8 dB = squashed; a band whose 2-8 Hz modulation is far above the others "
                   "= pumping/breathing in that band (compare with the unprocessed source, not with an absolute)"}
    print(json.dumps(rep, indent=1))


def vocal_report(x, sr):
    m = x.mean(axis=1)
    hop = int(sr * 0.01); nper = int(sr * 0.02)
    f, t, S = signal.stft(m, fs=sr, nperseg=nper, noverlap=nper - hop)
    P = np.abs(S) ** 2
    e = lambda lo, hi: P[(f >= lo) & (f < hi)].sum(axis=0) + 1e-20
    sib = 10 * np.log10(e(5000, 10000) / e(1000, 4000))
    tot = 10 * np.log10(P.sum(axis=0) + 1e-20)
    active = tot > np.percentile(tot, 90) - 30
    low = 10 * np.log10(e(20, 150)); mid = 10 * np.log10(e(150, 1000))
    plos = np.where((low - mid > 6) & (np.diff(low, prepend=low[0]) > 12) & active)[0]
    sib_hits = np.where((sib > 6) & active)[0]
    breath = np.where((tot < np.percentile(tot[active], 30)) & (tot > np.percentile(tot, 10) + 6) &
                      (10 * np.log10(e(1000, 8000) / (P.sum(axis=0) + 1e-20)) > -3))[0] if active.any() else []
    group = lambda idx: [round(float(t[i]), 2) for j, i in enumerate(idx) if j == 0 or i - idx[j - 1] > 5]
    return {"sibilance_frames_over_+6dB": int(len(sib_hits)), "sibilance_times_s": group(sib_hits)[:30],
            "sibilance_ratio_db_p50_p99": [round(float(np.percentile(sib[active], q)), 1) for q in (50, 99)] if active.any() else None,
            "plosive_times_s": group(plos)[:30], "breath_like_times_s": group(np.array(breath))[:30] if len(breath) else []}


def cmd_vocal(a):
    x, sr = load(a.file, a.start, a.end)
    rep = {"file": a.file, **vocal_report(x, sr),
           "read": "sibilance p99 > +10 dB = harsh esses (de-ess 5-9 kHz); plosive times = high-pass/clip-gain the "
                   "bursts; breath times: check level against the lines around them"}
    print(json.dumps(rep, indent=1))


def cmd_selftest(a):
    sr = 48000
    rng = np.random.default_rng(1217)
    n = sr * 6
    pink = np.cumsum(rng.standard_normal(n)); pink = signal.lfilter([1, -0.97], [1], pink)  # roughly pink-ish
    white = rng.standard_normal(n) * 0.05
    base = signal.lfilter(*signal.butter(1, 4000, fs=sr), white) + 0.3 * white
    base = base / np.max(np.abs(base)) * 0.3
    checks = []
    def check(name, ok, detail):
        checks.append((name, bool(ok), detail))
    # resonance at 2500 Hz, +12 dB narrow
    b, a_ = signal.iirpeak(2500, 30, fs=sr)
    res = base + 3 * signal.lfilter(b, a_, base)
    r = find_resonances(res[:, None], sr, 5, 6)
    check("resonance 2500 Hz found", r and abs(r[0]["hz"] - 2500) < 40, r[:2])
    # click at 2.3456 s
    tone = 0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / sr)
    clk = tone.copy(); clk[int(2.3456 * sr)] += 0.2
    ev = find_clicks(clk[:, None], sr)
    check("click at 2.3456 s found, no false alarms", len(ev) == 1 and abs(ev[0]["t_s"] - 2.3456) < 0.001, ev[:3])
    check("clean tone gives no click", len(find_clicks(tone[:, None], sr)) == 0, "")
    # phase: R = L inverted in the 250 Hz band only
    l = base.copy()
    lowband = octave_filter(base[:, None], sr, 250)[:, 0]
    r_ = base - 2 * lowband
    ph = phase_report(np.stack([l, r_], 1), sr)
    check("anti-phase 250 Hz band", ph["250"]["lr_corr"] < -0.5 and ph["2000"]["lr_corr"] > 0.9,
          {k: ph[k] for k in ("250", "2000")})
    # balance: +6 dB at 300 Hz vs reference
    b2, a2 = signal.iirpeak(315, 2, fs=sr)
    muddy = base + 1.0 * signal.lfilter(b2, a2, base)
    tmp = tempfile.mkdtemp()
    pa, pb = os.path.join(tmp, "ref.wav"), os.path.join(tmp, "mud.wav")
    sf.write(pa, base, sr); sf.write(pb, muddy, sr)
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cmd_balance(argparse.Namespace(file=pb, ref=pa, start=None, end=None))
    bal = json.loads(buf.getvalue())
    flagged = [f_["hz"] for f_ in bal.get("flags", []) if f_["diff_db"] > 0]
    check("balance flags 250-400 Hz as mud", any(200 <= h <= 400 for h in flagged), bal.get("flags", [])[:4])
    # dynamics: 4 Hz amplitude modulation on noise = pumping
    pump = base * (1 + 0.8 * np.sin(2 * np.pi * 4 * np.arange(n) / sr))
    d0, d1 = dynamics_report(base[:, None], sr), dynamics_report(pump[:, None], sr)
    check("pumping raises 2-8 Hz modulation", d1["envelope_mod_2_8Hz_db_rms"]["1000"] > 3 * d0["envelope_mod_2_8Hz_db_rms"]["1000"],
          (d0["envelope_mod_2_8Hz_db_rms"], d1["envelope_mod_2_8Hz_db_rms"]))
    # vocal: harmonic "voice" with a sibilant noise burst at 1.0 s and a low thump at 3.0 s
    t = np.arange(n) / sr
    voice = sum(0.2 / k * np.sin(2 * np.pi * 180 * k * t) for k in range(1, 12)) * (1 + 0.3 * np.sin(2 * np.pi * 3 * t))
    hp = signal.butter(4, 5500, "high", fs=sr, output="sos")
    burst = np.zeros(n); seg = slice(int(1.0 * sr), int(1.12 * sr))
    burst[seg] = signal.sosfilt(hp, rng.standard_normal(n))[seg] * 0.8
    thump = np.zeros(n); k0 = int(3.0 * sr)
    thump[k0:k0 + int(0.04 * sr)] = 2.0 * np.sin(2 * np.pi * 60 * np.arange(int(0.04 * sr)) / sr)
    v = vocal_report((voice + burst + thump)[:, None], sr)
    check("sibilance burst near 1.0 s", any(0.97 <= s <= 1.13 for s in v["sibilance_times_s"]), v["sibilance_times_s"][:5])
    check("plosive near 3.0 s", any(2.97 <= s <= 3.05 for s in v["plosive_times_s"]), v["plosive_times_s"][:5])
    # cents and alignment (existing commands)
    t446 = 0.4 * np.sin(2 * np.pi * 446 * np.arange(sr) / sr)
    fa = f0_autocorr(t446, sr, 70, 1000, 48, 1920)
    c, _ = cents_of(fa[~np.isnan(fa)], 440)
    check("446 Hz reads A4 +23.4 cents (no octave error)", abs(float(np.median(c)) - 23.45) < 0.5 and
          abs(float(np.median(fa[~np.isnan(fa)])) - 446) < 1, (round(float(np.median(c)), 2), round(float(np.nanmedian(fa)), 1)))
    xa = np.stack([base, base], 1); xb = shift(xa, -144) * 1.26  # b delayed by 144 samples
    check("alignment finds 144 samples", best_lag(xa, xb, sr) == 144, best_lag(xa, xb, sr))
    bad = 0
    for name, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))
        bad += not ok
    print(f"{len(checks) - bad}/{len(checks)} passed")
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("measure"); m.add_argument("files", nargs="+"); m.add_argument("--start", type=float)
    m.add_argument("--end", type=float); m.add_argument("--json", action="store_true"); m.set_defaults(fn=cmd_measure)
    b = sp.add_parser("ab"); b.add_argument("a"); b.add_argument("b"); b.add_argument("--out", required=True)
    b.add_argument("--start", type=float); b.add_argument("--end", type=float); b.add_argument("--target", type=float)
    b.add_argument("--no-align", action="store_true"); b.set_defaults(fn=cmd_ab)
    c = sp.add_parser("cents"); c.add_argument("file"); c.add_argument("--start", type=float, required=True)
    c.add_argument("--end", type=float, required=True); c.add_argument("--ref", type=float, default=440.0)
    c.add_argument("--fmin", type=float, default=70); c.add_argument("--fmax", type=float, default=1000)
    c.add_argument("--hop-ms", type=float, default=1.0); c.set_defaults(fn=cmd_cents)
    p = sp.add_parser("page"); p.add_argument("--pair", nargs=3, action="append", required=True, metavar=("LABEL", "A", "B"))
    p.add_argument("--out", required=True); p.add_argument("--title", default="A/B")
    p.add_argument("--note", default="A and B are loudness-matched. Switching keeps the position."); p.set_defaults(fn=cmd_page)
    for name, fn in (("balance", cmd_balance), ("resonances", cmd_resonances), ("clicks", cmd_clicks),
                     ("phase", cmd_phase), ("dynamics", cmd_dynamics), ("vocal", cmd_vocal)):
        q = sp.add_parser(name); q.add_argument("file"); q.add_argument("--start", type=float)
        q.add_argument("--end", type=float); q.set_defaults(fn=fn)
        if name == "balance": q.add_argument("--ref")
        if name == "resonances":
            q.add_argument("--top", type=int, default=10); q.add_argument("--min-db", type=float, default=6.0)
        if name == "clicks": q.add_argument("--k", type=float, default=8.0)
        if name == "phase": q.add_argument("--other")
    t = sp.add_parser("selftest"); t.set_defaults(fn=cmd_selftest)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
