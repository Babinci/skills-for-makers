# Skills for sound and for hard decisions

Nine skills I use with [Claude Code](https://claude.com/claude-code). I make music, record vocals and build plug-ins, so three are about audio. The other six help me decide what to do next.

Each skill is a plain text file, and three of them come with a small tool. Nothing runs in the background.

## Install

In a terminal, with Claude Code 2.1.275 or newer:

```bash
claude plugin install sound --marketplace Babinci/skills-for-makers
claude plugin install decide --marketplace Babinci/skills-for-makers
```

Take one or both. Start a new session and ask in your own words, or type the name: `/sound:mix-check`, `/decide:rick-rubin`. To remove one: `claude plugin uninstall sound`.

`mix-check` and `plugin-bench` need [uv](https://docs.astral.sh/uv/), and `mix-check` also needs `ffmpeg`. `greek-oracle` needs Python 3.9 or newer.

## Sound

### [mix-check](plugins/sound/skills/mix-check/SKILL.md): numbers before opinions

An agent cannot hear your mix. It can measure it and tell you where to listen: mud, harshness, clicks at edits, kick against 808, mono, loudness, pitch. It also builds a page that switches between two versions at the same loudness. The audio stays on your computer. The numbers and file names go into your Claude chat, like anything else it reads.

> "My kick disappears when the 808 plays."

On a synthetic kick and 808, both at 55 Hz:

| | Loudness | Level around 63 Hz |
|---|---|---|
| Kick alone | −18.1 LUFS | −14.2 dB |
| Kick + 808 | −19.1 LUFS | −15.3 dB |
| Kick + 808, polarity of the 808 inverted | −11.0 LUFS | −7.1 dB |

The two together were quieter than the kick alone, because they cancelled. Inverting the 808 brought back 8 dB. It also pushed the sum over full scale, so both had to come down by about 3 dB. A real kick and 808 will give you other numbers and maybe another fix.

### [plugin-bench](plugins/sound/skills/plugin-bench/SKILL.md): what does this limiter really do?

It makes 39 test signals. You render them through a limiter, clipper or compressor, and it reads the result: lookahead, release, latency, distortion, aliasing, true peak.

> "What does the attack knob on this limiter change?"

I tried it on the limiter inside FFmpeg 6.1, with the ceiling at 0 dBFS:

| Attack setting | Gain starts moving before the peak | True peak over the ceiling |
|---|---|---|
| 1 ms | 1.4 ms | 3.1 dB |
| 5 ms | 4.9 ms | 3.1 dB |
| 20 ms | 18.6 ms | 3.1 dB |

So "attack" there is really lookahead, and it does not catch peaks between samples.

### [reaper](plugins/sound/skills/reaper/SKILL.md): safe work with REAPER projects

REAPER projects are text, so an agent can edit them. It can also ruin a session in one save. This is the order of work that keeps your project safe, plus notes on scripts, ReaPack and rendering.

> "Rename the tracks in song.rpp." While REAPER has it open, it works on a copy.

## Decide

### [expert-lexicon](plugins/decide/skills/expert-lexicon/SKILL.md)

> "Make a kitchen look as if somebody just left in a hurry."

A tipped jug gives me the accident. I still need to show when it happened and where the person went. Here’s the small lexicon I’d give the illustrator.

- **Backlighting** catches steam over a mug against a dark cupboard. The drink is still hot.
- **Leading lines** take the eye along the floorboards, past a crooked chair to the open door.

At postcard size, can you see the steam and follow the way out? The same words guide the prompt and the review.

### [rick-rubin](plugins/decide/skills/rick-rubin/SKILL.md): what should go?

Less, but better. It looks at a plan, a product or a document as if for the first time and names what stays, what goes and the hardest cut.

> "We keep adding settings to this app. Use rick-rubin."

### [ferriss](plugins/decide/skills/ferriss/SKILL.md): one cheap test

For a decision you keep turning over. It ends with one bet, the worst case with its price, and a small test with a sign to go on and a sign to stop.

> "Paid mixing course, or just start mixing friends' songs? 4 hours a week, 200 euros."

One answer I got began: *"You need repetitions with honest feedback, and a certificate doesn't supply either."* The bet was one friend's song a week. The sign to stop: no visible improvement after three mixes, then spend the money on the course.

### [odysseus](plugins/decide/skills/odysseus/SKILL.md): one clever, honest move

It looks for one move that changes the problem, instead of more work on the same problem. It rejects tricks that need a lie, and it says so when no clever move exists.

> "My free audio tool has no users and I have no ad budget."

The answer: reply to questions people already ask in forums, with a real measurement, and link the tool only where it helps.

### [alexander-the-great](plugins/decide/skills/alexander-the-great/SKILL.md): cut the knot

For the moment when you are stuck and each repair breaks something else. Hard work is often hard because of one condition nobody questions. This skill finds it, asks who gains from it, and cuts it instead of solving it. You get the price, the best reason against, and the one test that would prove the cut wrong. It comes with a list of [knots engineers keep untying](plugins/decide/skills/alexander-the-great/references/knots.md) and of cuts that only look clever.

> "Three designs for merging offline shopping carts failed. Alexander the Great this."

I tried it on made-up cases. For the carts, where 3 users a year met the problem, it said: stop merging, show a "restore these items?" list. For an infusion pump, where a manager wanted to drop the second sensor, it said: do not cut.

### [greek-oracle](plugins/decide/skills/greek-oracle/SKILL.md): a second opinion that can disagree

For a decision that is expensive to undo. Your agent collects the facts and writes its own view into three short files. A script stops passwords, e-mail addresses and local paths. Then a fresh model session, which has not seen your chat, gives one verdict. You see where the two disagree.

> "One repository or two for these skills? Greek oracle this."

The first plan was one package with all seven skills. The Oracle said: one repository, but two packages, because install names are hard to change once people use them. That is why there are two install lines above.

The dossier goes to the model you choose. By default that is Claude Opus on your own account.

## Check the tools

From a copy of this repository:

```bash
python3 tests/test_oracle.py                                                     # 10 checks, no model is called
uv run --script plugins/sound/skills/mix-check/scripts/audio_check.py selftest   # finds 10 planted defects
uv run --script plugins/sound/skills/plugin-bench/scripts/bbb.py selftest        # 8 checks, about 30 s
```

Tested on Linux. Reports from macOS and Windows are welcome.

## Good to know

- Rick Rubin and Tim Ferriss have nothing to do with this project. The skills are my reading of ideas they talk about in public.
- `explain-simply`, `preflight`, `retrospective` and `scout` were here before 1.0. They are still in the [older version](https://github.com/Babinci/skills-for-makers/tree/28d99f8/skills).
- Found a mistake, or a skill gave you a poor answer? Open an issue and paste what you asked.

## Licence

[MIT](LICENSE). Use them, change them, share them.
