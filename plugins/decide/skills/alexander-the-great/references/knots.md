# Knots engineers keep untying

Open this file at step 2 or 4 of the skill. Find the row that looks like your problem, then check it against your own facts. A row is a suspicion, not a verdict.

## Software

| What you see | The condition behind it | A cut to try | When the knot is real |
|---|---|---|---|
| Two implementations must always give the same result | "Both must live forever" | One source; the other is generated from it, frozen, or gone | Users depend on both today and one cannot run where the other does |
| One rare input makes everything slow or complex | "The rare case deserves the same quality" | Convert it at the door and use the normal path; or make it correct and slow | The rare case is the paying customer or the safety case |
| A cache whose invalidation keeps failing | "This must be fast" | Measure without the cache. Often the query was the problem | The measured time breaks a real limit |
| Real-time sync with conflicts | "Everyone edits at once" | One writer at a time, or last save wins with history | People really do edit the same thing together |
| A migration that must run with no pause | "We can never stop" | A planned pause of ten minutes at night | A pause breaks a contract or hurts somebody |
| Support for old versions, browsers, systems | "Somebody may still use it" | Count them. Freeze the last version that works for them | The count is not small, or they cannot upgrade |
| A framework for features nobody has ordered | "We will need it later" | Write the one case in front of you | The second and third case are already in use |
| Many services that must agree | "They must scale separately" | One program, one database, clear modules | Different teams or loads that were measured |
| Settings that multiply the test cases | "Users want choice" | One good default; remove settings nobody changed | People change it, and for different reasons |
| An algorithm that must be exact | "Approximate is wrong" | A bound that the user cannot notice, stated openly | Money, safety, law, or errors that add up |

## Data and machine learning

| What you see | The condition behind it | A cut to try | When the knot is real |
|---|---|---|---|
| A bigger model still misses the target | "One model does every case" | Rules for the simple cases, a person for the odd ones | The odd cases are the product |
| Streaming pipeline that breaks weekly | "The data must be live" | Ask when anybody looks at it. An hourly job | Somebody acts within seconds |
| Endless cleaning of old data | "All history must be right" | Clean from a date on; mark the rest as uncertain | The old records are what people are paid or judged by |

## Hardware, sound, mechanics

| What you see | The condition behind it | A cut to try | When the knot is real |
|---|---|---|---|
| Work at a rate or precision far above what the user can perceive | "Higher is better" | Compute at the needed rate, keep the interface at the user's rate | A step in between, such as distortion or a control loop, needs the margin. Measure it |
| Tight tolerance that ruins the yield | "The drawing says so" | Ask what the part must do; make the joint adjustable | The function fails at the looser value |
| One device for every environment | "One product for all" | Two variants, or a cover | Users move it between the environments |

## Process

| What you see | The condition behind it | A cut to try | When the knot is real |
|---|---|---|---|
| A test suite too slow to run | "Every test guards something" | Keep those that ever caught a fault or guard a promise | It checks a rare fault that would be a disaster |
| A release that waits for one last feature | "It must be complete" | Release what stands, name what is missing | The missing part breaks what users have now |
| Third try on the same design | "We are close" | Stop. Write down what each try proved, then question the goal | A try showed measured progress and the end is in sight |

## False cuts

These look like Alexander and are not:

- **Hiding it.** The hard case fails silently now. A cut is told to the user, or at least written where the next engineer finds it.
- **Moving it.** The work went to the user, to support or to next month's you. Count it there too.
- **Cutting the check instead of the fault.** A check that finds real damage is a strand that holds.
- **The rewrite.** Throwing it all away is a second knot unless one named condition disappears with it.
- **Cutting because it is boring.** Difficulty is not proof that something is useless.
- **Reasoning from "nobody needs it"** without counting. The count takes an hour. A wrong cut takes a month.
