---
name: mix-check
description: "Measure a mix, master, vocal or beat before anyone gives an opinion about it: mud, boxiness, harshness, sibilance, clicks at edits, kick against 808, mono loss, pumping, loudness and true peak, pitch in cents, and a loudness-matched A/B page. Use when the user asks what is wrong with a mix, whether a master is ready, why something sounds muddy, harsh or thin, whether version B is really better than A, or wants a second pair of ears on audio files. Runs on the local machine; the audio is not uploaded."
---

# Mix check

An agent cannot hear. It can measure, say where to listen, and leave the verdict to the person with ears.

The tool is `scripts/audio_check.py`, next to this file. It needs [uv](https://docs.astral.sh/uv/) and `ffmpeg`.

```bash
S=<this skill's folder>/scripts/audio_check.py
uv run --script $S selftest                               # plants 10 known defects and must find all 10
```

## Rules

1. **Never write over the user's files.** Read them, write results to a new folder.
2. **Never say "sounds better".** You did not hear it. Say what was measured and where to listen.
3. **Do not open the audio, or pictures of it, in the chat** unless the user agrees. The numbers are enough.
4. **A detector hit is a place to listen, not a verdict.** `clicks` also fires on hard consonants. `vocal` also fires on hi-hats leaking into the vocal.
5. **Change only what the user named.** A slide they sang on purpose is not a tuning error.

## Steps

1. **Pin down the moment.** Turn "the harsh bit in the second verse" into start and end times.
2. **Pick the measurement that fits the complaint.**

   | The user says | Run |
   |---|---|
   | muddy, boxy, thin, dull | `balance mix.wav --ref reference.wav` |
   | one note rings, harsh | `resonances vocal.wav --top 10` |
   | a click or glitch at an edit | `clicks comp.wav` |
   | weak kick, kick fights the 808 | `phase kick.wav --other 808.wav` |
   | vanishes on a phone speaker | `phase mix.wav` |
   | squashed, pumping | `dynamics master.wav` |
   | harsh esses, thumps on P and B | `vocal vocal.wav` |
   | out of tune | `cents take.wav --start 80.0 --end 80.2 --ref 440` |
   | loud enough? ready to release? | `measure master.wav` |
   | is version 2 better? | `ab v1.wav v2.wav --out ab/ --start 15 --end 37` |

   Call every command as `uv run --script $S <command>`. `--help` lists the options.
3. **Walk the glossary** in [references/listening-glossary.md](references/listening-glossary.md) when the user wants a full review. One line per term: where, number, verdict, fix.
4. **Suggest the smallest change that answers the complaint**: the tool, the band and the amount. "Bell at 320 Hz, Q 1.4, 2.5 dB down on the vocal", never "make it warmer".
5. **Check the fix on a copy before you recommend it.** Make the changed file, measure it again, and run `measure` on the new sum. A fix that adds level can clip: say how far to turn down.
6. **Compare fairly.** Louder nearly always wins. `ab` matches the loudness, and `page` builds a player that switches between A and B at the same position:
   ```bash
   uv run --script $S page --pair "Verse" ab/A.mp3 ab/B.mp3 --out compare.html
   ```

## Kick against 808

`phase kick.wav --other 808.wav` prints two numbers per octave band:

- `sum_vs_power_db`: the level of both together, compared with two unrelated sounds of the same levels. Below 0 they cancel, above 0 they add up.
- `corr`: from −1 (opposite) through 0 (unrelated) to +1 (same shape).

If the bands under 150 Hz are below 0, try these in order and measure each one: invert the polarity of the 808, move it by a few milliseconds, an all-pass filter, a short duck of the 808 under the kick. Use `--start` and `--end` to check the first 80 ms, where the hit is. The result holds for these two sounds at this distance. Another note of the 808 needs its own check.

For this comparison call `ab` with `--no-align`. Without it, `ab` slides version B in time to match A, which hides a polarity or timing change. `ab` also matches loudness, so it does not show the level you won. Say that number yourself.

In plain words for the user: "together they are quieter than the kick alone", not "sum_vs_power is −5.8".

## Report

- The answer first, with the one number that supports it.
- A table: time or band, number, what it may mean, the fix.
- What the numbers cannot tell.
- One question for the user's ears. "Is the wobble gone at 0:33?"
