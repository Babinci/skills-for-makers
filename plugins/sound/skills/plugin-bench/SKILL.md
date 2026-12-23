---
name: plugin-bench
description: "Measure what an audio plug-in really does by sending test signals through it: lookahead, release, latency, distortion, aliasing, true peak and stereo linking of a limiter, clipper or compressor. Use when the user asks how a limiter works inside, wants to compare two limiters or compressors by numbers, checks a plug-in they are building, or suspects a plug-in reports the wrong latency."
---

# Plug-in bench

A plug-in is a closed box. Send known signals in, look at what comes out, and most of its behaviour can be read from the difference.

The tool is `scripts/bbb.py`, next to this file. It needs [uv](https://docs.astral.sh/uv/).

```bash
S=<this skill's folder>/scripts/bbb.py
uv run --script $S selftest      # about 30 s: checks the bench against a limiter and a clipper with known behaviour
```

## Rules

- **Test signals only.** The bench makes its own. The user's songs do not go through it.
- **Do not use the user's open DAW session.** Render in a new, empty project.
- **Do not click through licence or sign-in windows.** Stop and tell the user.
- **Check the plug-in's licence before publishing results.** Some forbid it.

## Steps

1. **Make the signals.** 39 short tests in 76 seconds, stereo, 48 kHz.
   ```bash
   uv run --script $S signals signal.wav segments.json
   ```
2. **Set a fair starting point.** Limiting should start at -12 dBFS, with the ceiling at 0 dBFS and every other module off. Write down every setting. Give each setup a short name.
3. **Render** at 48 kHz, 32-bit float, with nothing else on the track or the master: once with no plug-in (`dry.wav`) and once per setup. Any DAW works. Note the latency the plug-in reports, in samples.
4. **Analyse.**
   ```bash
   uv run --script $S analyze --dry dry.wav --segments segments.json \
     --wet soft=soft.wav --wet fast=fast.wav --pdc soft=256 --pdc fast=256 --dest out --ref
   ```
   This writes `metrics.json`, `table.md` and `gain-envelopes.png`. `--ref` adds a plain lookahead limiter as a yardstick.
5. **Read it in this order:** how early the gain moves before a peak, how it lets go, whether a long overload changes the release, whether left and right move together, then distortion, aliasing and true peak.
6. **Report** the settings, one table, what the numbers show, and what is only a guess. "Fits a clipping stage" is a guess.

## Traps

- **An output identical to the input means the plug-in did not run.** It does not mean the plug-in is transparent. Some plug-ins stay asleep until their window has been opened once.
- **Latency is not lookahead.** A plug-in can report a fixed latency while its real lookahead changes with a knob. Read lookahead from the gain curve.
- **Many plug-ins show the host only 0 to 1 positions.** Render a threshold sweep first to learn which position means which dB.
- **Judge aliasing below 16 kHz.** The bench's own filters leave some energy between 20 and 24 kHz.
