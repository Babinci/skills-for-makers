# Listening and inspection glossary (reviewer walk)

Walk it top to bottom in a full review of a mix, master, vocal or comp. Measure each term where a command exists, then write one line: **term, time or band, number, verdict, fix**. Skip a term only by writing "n/a" and the reason.

Commands are those of `scripts/audio_check.py`. The limits below are working rules of thumb, not standards. Numbers find the place; ears decide.

Fix phrasing: name the tool, the band and the amount, as an editable change ("Bell 320 Hz, Q 1.4, −2.5 dB on Vocal 1"), never "make it warmer".

## 1. Tone

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Mud / low-mid buildup** (200–500 Hz) | `balance --ref <approved master or reference>`: flag "too much mud" ≥ +3 dB | Good: within ±2 dB of the reference. Bad: kick and vocal lose outline, the mix sounds thick and quiet at the same LUFS | Wide bell −2 to −4 dB, 250–400 Hz, Q 0.8–1.2, on the source that builds it (pads, guitars, vocal low end), not on the master first |
| **Boxiness** (500–900 Hz) | `balance` zone "box"; `resonances` peaks in 500–900 Hz with persistence > 0.5 (room) | Bad: "cardboard", small-room vocal | Narrow cut −2 to −5 dB at the found frequency, Q 3–6; dynamic EQ if persistence < 0.2 |
| **Honk / nasal** (0.9–1.8 kHz) | `balance` zone "honk"; `resonances` 900–1800 Hz | Bad: telephone or nose quality on vocal or snare | Bell −2 to −3 dB, Q 2–4 |
| **Harshness** (2–5 kHz) | `balance` zone "presence/harshness"; `resonances` with high persistence; `dynamics` crest low in 4 kHz band | Bad: fatigue at moderate level, edgy hats and vocal | Dynamic EQ or spectral compressor on 2.5–4.5 kHz, 2–4 dB reduction only when it rings |
| **Sibilance** (5–10 kHz) | `vocal`: sibilance p99 > +10 dB, frame times | Good: esses audible, not spitting. Bad: "sss" louder than the vowel | De-esser 5.5–8 kHz, 3–6 dB on the peaks only; clip-gain the worst listed times |
| **Air** (10–16 kHz) | `balance` zone "air" vs reference | Bad (low): dull, behind the beat. Bad (high): hiss and esses lifted | High shelf ±1.5–3 dB at 10–12 kHz; never boost air before de-essing |
| **Resonances** (any band) | `resonances --top 10`: Hz, note, excess dB, Q, persistence | Fixed (persistence > 0.5) = room, mic, cabinet. Note-dependent (< 0.2) = singing or instrument | Static notch for fixed ones; dynamic or spectral cut for note-dependent ones. Name the note ("A4 +23 cents ringing at 446 Hz") |

## 2. Dynamics

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Crest factor** | `measure` crest; `dynamics` crest p10/p50/p90 per 400 ms | Bad: p50 < 6 dB on a full mix = squashed; > 18 dB on a master = unfinished | Raise or lower limiter/compressor drive by the number of dB named |
| **Peak-to-loudness ratio (PLR)** | `dynamics` plr_db (true peak − integrated LUFS) | Typical modern rap master 7–10 dB; < 7 dB is very dense | Back the limiter off by 1–2 dB before any EQ |
| **Over-compression** | crest low plus `ab` against the unprocessed bus: transients lower, sustain higher | Bad: vocal loses accent words, drums flat | Slower attack (10–30 ms) or lower ratio; parallel blend instead of more ratio |
| **Pumping** | `dynamics` envelope_mod_2_8Hz in a band far above the source's; listen on sustained pads under kicks | Bad when unintended: pads duck with every kick | Longer release, sidechain HPF 80–120 Hz on the bus compressor, less GR |
| **Breathing** | same command, high bands (4 kHz) rising between hits | Bad: noise floor and reverb swell in gaps | Slower release, less make-up, gate or expander on the noisy source |
| **Transient smearing** | `ab` window diffs at hits; attack energy per hit (numpy on the copy) | Bad: kick and snare lose the click; lookahead limiters over 5 ms soften attacks | Shorter lookahead, transient shaper on the source, or less limiting |

## 3. Space and stereo

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Mono compatibility** | `phase FILE`: mono_loss_db per octave; `measure` L/R correlation | Good: correlation > 0.3 overall, mono loss > −3 dB in every band below 250 Hz. Bad: bass or vocal vanishes on a phone speaker | Mono the low end below 120–150 Hz; narrow the widener; check the chorus/doubler |
| **Phase / comb filtering** | `phase` lr_corr < 0 in a band; `phase --other` for two mics or layers | Bad: hollow, phasey, level changes when summed | Flip polarity or delay one part (ms named), or all-pass rotation, verified with the same command |
| **Width** | `measure` side_minus_mid_db | Bad: side > mid (−0 dB) on a master; a lead vocal off-centre | Mid/side EQ: a small side-only boost at 0.7–1.5 kHz adds width |
| **Depth** | Listen: is the vocal in front of the beat? `ab` of wet vs dry | Bad: vocal sits behind the beat or swims | Pre-delay 20–60 ms, less send, darker reverb return (HPF 200 Hz, LPF 6–8 kHz) |
| **Reverb tails** | Listen at phrase ends; `dynamics` high-band modulation in gaps | Bad: tails smear the next line, or cut abruptly | Shorter decay, tempo-synced; duck the return under the vocal |
| **Early reflections** | Listen for a small-room "boxy" echo; `resonances` comb-like evenly spaced peaks | Bad: phone or booth room on the dry vocal | Dereverb first, then a chosen room; never stack two rooms |

## 4. Timing and pitch

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Flams** | onset times of layered hits (numpy on the copy, ms apart) | Bad: 5–30 ms between layers of one hit | Nudge the late layer by the measured ms; keep offsets that are part of the groove |
| **Drift (timing)** | vocal onsets vs grid per bar | Bad when it walks away from the grid over a phrase | Re-record or stretch markers per word, never a global quantize |
| **Pitch drift / intonation** | `uv run --with praat-parselmouth --script scripts/audio_check.py cents` start/middle/end per note vs the beat's reference | Good: centre within ±10 cents of the target, slides kept. Bad: flat tails, ±20 cents on held vowels | Note-by-note pitch edit: centre and drift per note |
| **Tuning artefacts** | `cents` largest 10 ms jump; listen for warble on held vowels | Bad: robotic steps where natural was wanted | Less correction on the approach, keep modulation, retune speed slower |
| **Formant shift** | Listen: chipmunk or dull vowels after a large move; `balance` of the note before and after | Bad: voice character changes after > 1–2 semitones | Formant preserve on; smaller move or a re-take |
| **Glitches / clicks** | `clicks` (time to 0.1 ms, size vs local) | Every event checked by ear and against the edit list | Longer crossfade (5–20 ms), cut at a zero crossing, move the join into a consonant |
| **Edit crossfades / comping seams** | `clicks` near each edit point; `ab` 160 ms windows on both sides of a cut | Bad: level jump > 1 dB or a tone change across the seam | Equal-power crossfade, match clip gain, choose the take by vowel continuity |

## 5. Low end

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Kick/808 relationship** | `phase kick.wav --other 808.wav`: sum_vs_power_db per band; per hit below 150 Hz | Bad: sum < 0 dB below 150 Hz = they cancel; kick tail and 808 fight | Per-hit nudge, polarity, all-pass rotation, or a short duck of the 808 under the kick |
| **Sub masking** | `balance` 30–60 Hz vs reference; band RMS of each part | Bad: two parts own the same sub octave | Choose one owner per octave; HPF the other |
| **Phase alignment after FX** | the same measurement on post-FX taps in one simultaneous render | Raw stems can disagree with the processed path | Decide on the post-FX measurement only |

## 6. Loudness and release

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Integrated LUFS / LRA** | `measure` | −14 LUFS for streaming is common practice, not a law; ask the user | Limiter input gain ± the dB named |
| **True peak / inter-sample peaks** | `measure` true_peak_dbtp on the WAV **and** on the decoded MP3/AAC | Good: ≤ −1 dBTP after encoding | True-peak limiting on (4x detector), ceiling −1.0 dBTP |
| **Limiter distortion** | `ab` limited vs unlimited bus; IMD and aliasing per the plugin-bench skill; `dynamics` crest | Bad: kick+bass gains 200 Hz–4 kHz energy | Longer release, fewer dB of gain reduction, clip before the limiter only with oversampling |
| **Clipping** | `measure` clipped_samples; `clicks` on the master | Bad: any clipped sample in a delivery file | Lower the output 0.5–1 dB, never a hidden clipper on the vocal |

## 7. Vocal craft

| Term | Measure | Good / bad | Fix phrasing |
|---|---|---|---|
| **Plosives** | `vocal` plosive_times_s | Bad: thumps under 150 Hz on p/b | HPF 80–100 Hz plus clip-gain or a dynamic low cut on the listed times |
| **De-essing balance** | `vocal` sibilance p50/p99 before and after | Bad: lisp (over-de-essed, p99 < +3 dB with dull esses) or spitting (> +10 dB) | Threshold set so only the listed frames get 3–6 dB |
| **Comping seams** | see Edit crossfades; check each seam's take, breath and room tone | Bad: room tone or distance changes at a seam | Pick takes from the same session; match level and EQ per take |
| **Breath handling** | `vocal` breath_like_times_s; level vs the lines around | Bad: breaths louder than the words, or cut to silence (unnatural) | Clip-gain breaths −6 to −10 dB; keep them, do not delete |
| **Doubles and ad-libs** | `ab` and `phase --other`: timing and tone vs the lead | Bad: flams with the lead, or two leads at once | Tighten or remove; one lead per section |

## 8. Report line format

`[area] term — where (time or band) — number (command) — verdict (good / check by ear / fix) — fix (move, band, amount)`

Example: `[tone] mud — 315 Hz third-octave — +4.1 dB vs approved master (balance) — fix — bell 315 Hz Q 1.2 −3 dB on the pad bus.`
