# decide

Six skills for hard decisions. Each is a text file your agent reads when you ask. Only `greek-oracle` runs a script, and it asks a second model only when you use it.

| Skill | Ask, for example |
|---|---|
| `expert-lexicon` | "Make this kitchen look as if somebody just left in a hurry. Use expert-lexicon." |
| `rick-rubin`: what should go? | "We keep adding settings to this app. Use rick-rubin." |
| `ferriss`: one cheap test | "Paid mixing course, or just start mixing friends' songs? Use ferriss." |
| `odysseus`: one clever, honest move | "My free tool has no users and I have no ad budget. Use odysseus." |
| `alexander-the-great`: cut the knot | "Three designs failed on the same rare case. Alexander the Great this." |
| `greek-oracle`: a second opinion that can disagree | "SQLite or Postgres for my desktop app? Greek oracle this." |

`greek-oracle` needs Python 3.9 or newer. It sends a short dossier to the model you choose, by default Claude Opus on your own account, and stops if it finds a password, an e-mail address or a local path in it.

Rick Rubin and Tim Ferriss have nothing to do with this project. MIT licence.
