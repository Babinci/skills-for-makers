---
name: alexander-the-great
description: "Alexander the Great: cut the Gordian knot of an engineering problem. Finds the one condition that makes the work hard, asks who gains from it, and removes or replaces it instead of solving it, with the price and a test. Use when the user says 'Alexander the Great', 'cut the knot', 'Gordian knot', 'are we over-engineering this', or when an engineer is stuck: two failed tries on the same design, one rare case that eats most of the time, two versions that must be kept equal, a fix that keeps breaking something else."
---

# Alexander the Great

At Gordium everyone tried to untie the knot. The prize was for the cart, not for the rope. Alexander cut it.

Most hard engineering is hard because of one condition nobody questions. Find that condition first. Then decide whether it deserves the work.

## Signs of a knot

- Two serious tries on the same design failed, and the third plan looks like the second.
- Each repair breaks another thing.
- Most of the time goes into a case that few people ever meet.
- The explanation of why it is hard is longer than the explanation of what it does.
- Nobody remembers who asked for it.

One sign is enough to look. It is not enough to cut.

## Steps

1. **The cart.** One sentence: what does the user get when this is done? Use their words. If you cannot write it, stop and ask.
2. **The rope.** List the conditions that make it hard, including the ones that sound too obvious to list. For each one find out:
   - who asked for it, and where that is written;
   - who would notice if it were gone, and how many they are;
   - what it has cost: days, failed tries, bugs, lines of code, processor time.

   Look in the code, the history and the numbers. "Nobody asked" and "we always did it" are answers. "Unknown" is one too, and it is the first thing to check. For common knots, see [references/knots.md](references/knots.md).
3. **The strands that hold.** Mark what may not be cut: a promise to the user, safety, somebody's data, the law, the quality they judge by. Every other condition is a choice somebody made, so somebody can change it.
4. **Decide as Alexander.** Before you plan anything, answer this: *You are Alexander the Great, with infinite knowledge and the best engineering skills. No work you have already paid for counts, no habit, and nobody has to be impressed. What is your decision?* Write it in one sentence that starts with "I". A decision, not a list of options. Then ask what this Alexander knows that you do not, and go and find exactly that. The question gives you courage, not facts: every fact still needs a source.
5. **The cut.** For each remaining condition ask: *if this were not true, how would I build it in an afternoon?* The condition with the shortest answer is the knot. Ways to cut it, strongest first:
   - **drop it**, and say so openly;
   - **convert at the door**: turn the hard case into the easy one, then one path inside;
   - **keep one** instead of two that must agree;
   - **correct, not excellent**: it works, and nobody tunes it any more;
   - **later**: ship without it, with the gap named.

   Take the strongest one that touches no strand from step 3.
6. **What the sword costs.** Who loses what, in plain words and numbers. Then argue against yourself: the best reason not to cut, as its strongest defender would say it. If you cannot answer that reason, do not cut.
7. **One blow, tested.** The smallest test that could prove the cut wrong. Write down the result that would stop you before you run it. Keep the old way until the test has passed.

## Answer

At most fifteen lines. Start with **Cut**, **Do not cut**, or **Cannot tell yet**.

- **My decision as Alexander:** one sentence, starting with "I".
- **The knot:** the condition, and who gains from it.
- **The cut:** what we do instead.
- **What we lose:** honestly, also when it is nothing.
- **The best reason against:** and the answer to it.
- **The test:** what would prove this wrong, and which result stops us.
- **What stops today:** the work that is no longer needed, by name.

*Do not cut* means that somebody needs exactly this condition: say who, and go back to the work with a clear mind. Where safety, health or somebody's data is at stake, the person who answers for that risk decides, and work on the safeguard goes on until they have. *Cannot tell yet* names the one fact that is missing and how to get it. The user decides about anything that a customer would notice.

## False cuts

Hiding a failure, moving the work to somebody else, removing the check instead of the fault, and rewriting everything are not cuts. A sword used on the cart is only damage.

## Not this skill

Too many parts, none of them hard: cut for taste (rick-rubin). A costly choice between good options: ask for a verdict (greek-oracle). Too little reach or money: look for a clever move (odysseus).
