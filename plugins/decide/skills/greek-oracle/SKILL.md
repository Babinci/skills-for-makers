---
name: greek-oracle
description: "Get one clear verdict on a hard decision. Gather the evidence, write a short dossier with your own view, then make ONE call to a strong model that has not seen the conversation, and show where it agreed and where it did not. Use when the user says 'greek oracle', 'ask the oracle' or 'oracle this', or when a choice between real options is open and a wrong call would cost days: architecture, product direction, design, tool choice."
---

# Greek Oracle

At Delphi the visitor did the work before asking: frame the question, bring what matters. This keeps that part and drops the riddles. The Oracle gets a clean dossier and must answer plainly.

## When

Run it when asked. Offer it when all three are true: the goal is open, there is a real choice, and a wrong call is expensive to undo.

Do not run it for status questions, small reversible choices, or something the user has already decided.

## Steps

`oracle.py` is next to this file and needs only Python 3.9 or newer.

1. **Frame.** The exact question, what is at stake, the hard limits, what a good answer looks like.
   ```bash
   python3 <this skill's folder>/oracle.py init dossier --question "..."
   ```
2. **Gather evidence.** Use a few subagents if you have them, one narrow question each. Facts with sources only. "Not found" beats a guess.
3. **Write the three files.** Open the most important sources again yourself first.
   - `01-problem-and-constraints.md`
   - `02-evidence-and-context.md`
   - `03-options-and-analysis.md`, with your **Preliminary recommendation** and your **Flagged uncertainties**

   Delete the TEMPLATE line in each. Write for an outsider: no names, no secrets, no local paths.
4. **Check.** `oracle.py check dossier` stops on unfinished files, passwords and keys, local paths, e-mail addresses, phone numbers, media files and your own list of private words.
5. **Ask once.** Tell the user which model the dossier goes to, then run `oracle.py consult dossier`. The answer is saved as `04-oracle-verdict.md` only when it has all the required parts. `--dry-run` builds the prompt and sends nothing.
6. **Deliver.** The verdict first. Then each point: agree, differ or refine. Never smooth over a disagreement. The user decides.

If the same dossier gives two different answers on two runs, the evidence does not settle the question. Say so, and treat it as a matter of taste.

## Choosing the Oracle

Without any setup, the Oracle is `claude -p --model opus` with its tools switched off, so it works from the dossier. A model from another company is a better second opinion. To use one, copy `oracle.example.json` to `~/.config/greek-oracle/oracle.json` and put in any command that reads a prompt and prints an answer. `private_terms` in the same file is your list of private words.
