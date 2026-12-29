"""Checks greek-oracle without calling any model. Run: python3 tests/test_oracle.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ORACLE = Path(__file__).resolve().parent.parent / "plugins" / "decide" / "skills" / "greek-oracle" / "oracle.py"
FILES = ("01-problem-and-constraints.md", "02-evidence-and-context.md", "03-options-and-analysis.md")
GOOD = "# Title\n\n" + "A plain sentence about the choice between two parsers. " * 12
OPTIONS = GOOD + "\n\n## Preliminary recommendation\n\nTake the first.\n\n## Flagged uncertainties\n\nSpeed on large files.\n"
ANSWER = ("## Verdict\nTake the first.\n## Why\n" + "Because. " * 120
          + "\n## Where I agree or diverge\n- AGREE\n## Next actions\n1. Do it.\n")


def run(env, *args):
    return subprocess.run([sys.executable, str(ORACLE), *args], capture_output=True, text=True, env=env)


def main():
    tmp = Path(tempfile.mkdtemp())
    answer = tmp / "answer.md"
    fake = tmp / "fake.py"
    fake.write_text(f"import sys; sys.stdin.read(); print(open({str(answer)!r}).read())")
    cfg = tmp / "oracle.json"
    cfg.write_text(json.dumps({"oracles": {"primary": {"cmd": [sys.executable, str(fake)]}}, "private_terms": ["Acme"]}))
    env = {**os.environ, "GREEK_ORACLE_CONFIG": str(cfg)}
    d = tmp / "dossier"
    results = []

    def expect(name, ok):
        results.append(ok)
        print("PASS" if ok else "FAIL", name)

    expect("init makes the three files", run(env, "init", str(d), "--question", "Which parser?").returncode == 0
           and all((d / f).is_file() for f in FILES))
    expect("an unfinished dossier is stopped", run(env, "check", str(d)).returncode == 1)
    for f in FILES[:2]:
        (d / f).write_text(GOOD)
    (d / FILES[2]).write_text(OPTIONS)
    expect("a finished dossier passes", run(env, "check", str(d)).returncode == 0)
    # The planted values are split so that a scan of this repository stays clean.
    for label, leak in (("password", "pass" + "word: hunter2hunter2"), ("e-mail", "someone" + "@" + "example.com"),
                        ("local path", "/ho" + "me/someone/project"),
                        ("windows path", "D:" + chr(92) + "secret" + chr(92) + "project"),
                        ("bearer token", "Authorization: Bea" + "rer abcdef1234567890"),
                        ("private word", "Acme wants this")):
        (d / FILES[1]).write_text(GOOD + "\n" + leak + "\n")
        r = run(env, "consult", str(d))
        expect(f"{label} is stopped and nothing is sent",
               r.returncode == 1 and not (d / "oracle-raw-answer.txt").exists())
    (d / FILES[1]).write_text(GOOD)
    answer.write_text("Yes.")
    expect("a one-word answer is not saved as a verdict",
           run(env, "consult", str(d)).returncode == 3 and not (d / "04-oracle-verdict.md").exists())
    answer.write_text(ANSWER)
    expect("a full answer is saved", run(env, "consult", str(d)).returncode == 0
           and (d / "04-oracle-verdict.md").is_file())
    env.pop("GREEK_ORACLE_CONFIG")
    r = run({**env, "HOME": str(tmp)}, "consult", str(d), "--dry-run")
    expect("without a config the default Oracle is used",
           r.returncode == 0 and "claude -p --model opus" in r.stdout)
    print(f"{sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
