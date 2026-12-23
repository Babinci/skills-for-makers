#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""Black-box plug-in bench (limiters, clippers, compressors, spectral dynamics): synthetic signals in, renders out,
mechanics measured from the gain envelope. Synthetic audio only.

  signals OUT.wav OUT.json                 the 39-segment, 76 s test sequence (48 kHz stereo float) and its segment map
  analyze --dry DRY.wav --segments S.json --wet NAME=WET.wav [--wet ...] [--pdc NAME=SAMPLES] --dest DIR [--ref]
                                           per render: latency (reported vs measured), makeup, lookahead, hold, release
                                           (to -1 / -0.1 dB), program dependence, peak trains, stereo link, kick+bass
                                           distortion, static curve, aliasing (tones, sweep), SMPTE/CCIF IMD, true peak.
                                           Writes metrics.json, table.md and gain-envelopes.png. --ref adds a plain
                                           lookahead limiter (1.5 ms, 50 ms release, 4x TP side-chain) as a yardstick.
  selftest                                 renders the reference limiter and a hard clipper offline and checks the
                                           analysis recovers their known mechanics; exit 0 = pass
"""
import argparse, json, pathlib, shutil, sys, tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bench_lib as L  # noqa: E402
import bench_signals as G  # noqa: E402


def cmd_signals(a):
    st, segs = G.build()
    sf.write(a.wav, st, G.FS, subtype="FLOAT")
    pathlib.Path(a.json).write_text(json.dumps(dict(fs=G.FS, L0_dbfs=-12, segments=segs, seconds=len(st) / G.FS), indent=1))
    print(f"{len(st) / G.FS:.1f} s, {len(segs)} segments -> {a.wav}")


def table(ms):
    rows = ["| render | latency (meas.) | GR before peak +6/+12 dB, ms | release to -1 / -0.1 dB after 2 ms peak, ms | "
            "recovery after 2 s overload, ms | SMPTE IMD dB | 17 kHz +6 dB alias <16k dB | kick+bass added 200-4k dB | "
            "TP over 0 dBFS (16x) | stereo link L/R GR dB |", "|" + "---|" * 10]
    f = lambda v, n=1: "-" if v is None else f"{v:.{n}f}"
    for m in ms:
        ip = m["isolated_peaks"]
        g = lambda k, key: ip[k].get(key) if len(ip) > k else None
        rows.append(f"| {m['name']} | {m['measured_latency_samples']} | {f(g(0, 'gr_starts_before_peak_ms'), 2)} / "
                    f"{f(g(1, 'gr_starts_before_peak_ms'), 2)} | {f(g(0, 'release_to_1db_ms'))} / {f(g(0, 'release_to_0p1db_ms'))} | "
                    f"{f(m['program_2000ms']['recovery_to_1db_ms'])} | {f(m['imd_smpte_db'])} | "
                    f"{f(m['tone_aliasing']['17000Hz_+6dB']['alias_below_16k_db'])} | {f(m['kick_bass']['added_200_4k_db'])} | "
                    f"{f(m['output_true_peak_dbtp_16x'], 2)} | {f(m['stereo_link']['L_max_gr_db'])} / {f(m['stereo_link']['R_max_gr_db'])} |")
    return "\n".join(rows)


def run_analysis(dry, segs, wets, pdcs, dest, ref):
    plots, out = {}, []
    for name, wet in wets.items():
        n = min(len(wet), len(dry))
        out.append(L.analyze(name, dry[:n], wet[:n], segs, pdcs.get(name, 0), None, None, len(dry) / L.FS, plots))
    if ref:
        out.append(L.analyze("reference_lookahead", dry, L.ref_limiter(dry), segs, 0, None, None, len(dry) / L.FS, plots))
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "metrics.json").write_text(json.dumps(out, indent=1, default=float))
    (dest / "table.md").write_text(table(out) + "\n")
    try:
        L.plot(plots, dest)
    except Exception as e:  # plotting is optional
        print("plot skipped:", e, file=sys.stderr)
    return out


def cmd_analyze(a):
    dry, sr = sf.read(a.dry, dtype="float64", always_2d=True)
    if sr != L.FS:
        sys.exit(f"dry render is {sr} Hz; the bench is 48 kHz")
    segs = json.loads(pathlib.Path(a.segments).read_text())["segments"]
    wets = {}
    for w in a.wet:
        name, path = w.split("=", 1)
        x, srw = sf.read(path, dtype="float64", always_2d=True)
        if srw != sr:
            sys.exit(f"{path}: {srw} Hz")
        wets[name] = x
    pdcs = {k: int(v) for k, v in (p.split("=", 1) for p in (a.pdc or []))}
    out = run_analysis(dry, segs, wets, pdcs, pathlib.Path(a.dest), a.ref)
    print(table(out))


def cmd_selftest(a):
    st, segs = G.build()
    dry = st.astype(np.float64)
    ref = L.ref_limiter(dry)
    ceil = 10 ** (-12 / 20)
    clip = np.clip(dry * 10 ** (12 / 20), -ceil * 4, ceil * 4)  # +12 dB makeup, hard clip at the same ceiling
    # REAPER renders are already compensated by the reported latency (PDC); a plug-in that under-reports by 100
    # samples leaves a residual of 100: measured = reported 256 + residual 100
    late = np.vstack([np.zeros((100, 2)), ref[:-100]])
    dest = pathlib.Path(tempfile.mkdtemp(prefix="bbb-selftest-"))
    ms = {m["name"]: m for m in run_analysis(dry, segs, {"clipper": clip, "ref_late": late}, {"ref_late": 256}, dest, True)}
    r, c, d = ms["reference_lookahead"], ms["clipper"], ms["ref_late"]
    checks = [
        ("reference: GR starts before the peak (lookahead ~1.5 ms)", 0.8 <= (r["isolated_peaks"][0].get("gr_starts_before_peak_ms") or 0) <= 2.5),
        ("reference: true peak within +0.3 dB of its ceiling", r["output_true_peak_dbtp_16x"] <= 0.3),
        ("reference: stereo linked (R ducks with an L-only peak)", r["stereo_link"]["R_max_gr_db"] < -3),
        ("reference: slow release (> 30 ms to -0.1 dB)", (r["isolated_peaks"][0].get("release_to_0p1db_ms") or 0) > 30),
        ("clipper: aliasing far above the reference at 17 kHz",
         c["tone_aliasing"]["17000Hz_+6dB"]["alias_below_16k_db"] > r["tone_aliasing"]["17000Hz_+6dB"]["alias_below_16k_db"] + 30),
        ("clipper: SMPTE IMD worse than the reference", c["imd_smpte_db"] > r["imd_smpte_db"] + 10),
        ("clipper: channels not linked", c["stereo_link"]["R_max_gr_db"] > -0.5),
        ("misreported latency: residual 100, measured 356 vs reported 256",
         d["residual_latency_samples"] == 100 and d["measured_latency_samples"] == 356),
    ]
    bad = 0
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
        bad += not ok
    print((dest / "table.md").read_text())
    shutil.rmtree(dest)
    print(f"{len(checks) - bad}/{len(checks)} passed")
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("signals"); s.add_argument("wav"); s.add_argument("json"); s.set_defaults(fn=cmd_signals)
    z = sp.add_parser("analyze"); z.add_argument("--dry", required=True); z.add_argument("--segments", required=True)
    z.add_argument("--wet", action="append", required=True, metavar="NAME=WAV"); z.add_argument("--pdc", action="append", metavar="NAME=SAMPLES")
    z.add_argument("--dest", required=True); z.add_argument("--ref", action="store_true"); z.set_defaults(fn=cmd_analyze)
    t = sp.add_parser("selftest"); t.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
