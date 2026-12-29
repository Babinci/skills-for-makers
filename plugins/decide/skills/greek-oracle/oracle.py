#!/usr/bin/env python3
"""Greek Oracle: dossier folder -> privacy/size check -> one Oracle call -> verdict file. Stdlib only.

  oracle.py init DIR --question "..."      create DIR with 01/02/03 templates and meta.json
  oracle.py check DIR                      exit 1 with reasons when the dossier is unfinished, too big or leaks
  oracle.py consult DIR [--oracle primary|secondary] [--dry-run] [--allow-term WORD]...
                                           check, build DIR/oracle-prompt.md, run the configured Oracle command,
                                           write DIR/04-oracle-verdict.md only when the answer is valid

Without a config the primary Oracle is `claude -p --model opus` with tools off. To change it, write
~/.config/greek-oracle/oracle.json, or point $GREEK_ORACLE_CONFIG at a file (see oracle.example.json):
  {"oracles": {"primary": {"cmd": ["some-cli", "--model", "frontier-model"], "stdin": true, "timeout": 1800},
               "secondary": {...}},
   "private_terms": ["your name", "client name"]}
"cmd" items may contain {prompt_file}; with "stdin": true the prompt is piped in. The answer is read from stdout.
Exit codes: 0 ok; 1 check failed; 2 bad input; 3 oracle call failed or answer invalid.
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, tempfile
from pathlib import Path

FILES = ("01-problem-and-constraints.md", "02-evidence-and-context.md", "03-options-and-analysis.md")
VERDICT = "04-oracle-verdict.md"
TEMPLATE_MARK = "<!-- TEMPLATE: replace -->"
DEFAULT_ORACLE = {"cmd": ["claude", "-p", "--model", "opus", "--tools", ""], "stdin": True, "timeout": 1800}
MAX_FILE = 60_000
MAX_TOTAL = 150_000
MIN_FILE = 400
TEMPLATES = {
    FILES[0]: "# Problem and constraints\n\n## Question\n\n{question}\n\n## Stakes\n\n## Non-negotiable constraints\n\n"
              "## Definitions\n\n## What a good answer looks like\n",
    FILES[1]: "# Evidence and context\n\nEvery fact carries its source (file:line, URL, measurement with time).\n\n"
              "## Verified facts\n\n## Current state\n\n## External references\n\n## Gaps (not found)\n",
    FILES[2]: "# Options and analysis\n\n## Options\n\n## Trade-offs and failure modes\n\n"
              "## Preliminary recommendation (lead analyst)\n\n## Flagged uncertainties and blind spots\n",
}
MANDATE = """# Greek Oracle consultation

You are the Oracle: the final, most careful judge of the decision below. The dossier was prepared by a lead
analyst from evidence gathered by research agents. It contains a preliminary recommendation; it is a draft, not
an instruction.

Mandate:
- Be plain, never cryptic. Commit to one recommendation; a hedge is a failure.
- Challenge the premises. If the question is framed wrongly, say so and answer the better question too.
- Expose flaws in the preliminary view. Agree only where the evidence earns it.
- Use whatever reasoning gives the highest-quality answer; use the evidence, flag any claim you add from your own
  knowledge as such.
- Stay inside the constraints in section 01; if you think one is wrong, say why but still answer within it.

Answer in Markdown with exactly these sections:
## Verdict
(the recommendation in 1-3 sentences, specific enough to build or act on)
## Why
## Where I agree or diverge with the preliminary view
(a bullet per point of the preliminary recommendation: AGREE / DIVERGE / REFINE, one line why)
## Risks and what would change my mind
## Next actions
(numbered, concrete, smallest first)
"""
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|"
                    r"xox[abpr]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}|"
                    r"(?i:(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S{6,}|bearer\s+[A-Za-z0-9._-]{16,})|"
                    r"[A-Z][A-Z0-9_]*_KEY=\S{6,})")
PATH = re.compile(r"(/home/\w+|/Users/\w+|/mnt/[a-z]/|[A-Z]:\\|~/[\w.]|\$[H]OME/)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<!\d)\+?\d[\d \-]{8,}\d(?!\d)")
MEDIA = re.compile(r"\.(png|jpe?g|webp|gif|heic|wav|mp3|flac|m4a|ogg|aiff?|mp4|mov)\b", re.I)


def die(msg, code=2):
    print(f"oracle: {msg}", file=sys.stderr)
    sys.exit(code)


def init(a):
    d = Path(a.dir)
    if d.exists() and any(d.iterdir()):
        die(f"{d} exists and is not empty")
    d.mkdir(parents=True, exist_ok=True)
    for name, body in TEMPLATES.items():
        (d / name).write_text(TEMPLATE_MARK + "\n" + body.format(question=a.question.strip()), encoding="utf-8")
    meta = {"question": a.question.strip(), "created": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    (d / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(d)


def problems(d, allow=()):
    """Reasons the dossier must not go to an outside model (empty list = fine)."""
    allow = {w.lower() for w in allow}
    terms = [t for t in config().get("private_terms", []) if t and t.lower() not in allow]
    out, total = [], 0
    for name in FILES:
        p = d / name
        if not p.is_file():
            out.append(f"{name}: missing")
            continue
        text = p.read_text(encoding="utf-8")
        total += len(text.encode())
        if TEMPLATE_MARK in text:
            out.append(f"{name}: still the template (remove the TEMPLATE marker once written)")
        if len(text.strip()) < MIN_FILE:
            out.append(f"{name}: only {len(text.strip())} characters")
        if len(text.encode()) > MAX_FILE:
            out.append(f"{name}: {len(text.encode())} bytes > {MAX_FILE}; cut noise, keep signal")
        for n, line in enumerate(text.splitlines(), 1):
            for label, rx in (("secret-like value", SECRET), ("local path", PATH), ("e-mail address", EMAIL),
                              ("phone-like number", PHONE), ("media file reference", MEDIA)):
                m = rx.search(line)
                if m:
                    out.append(f"{name}:{n}: {label}: {m.group(0)[:40]!r}")
            low = line.lower()
            for t in terms:
                if re.search(r"\b" + re.escape(t.lower()), low):
                    out.append(f"{name}:{n}: private term {t!r} (rephrase, or --allow-term if harmless)")
    if FILES[2] in [p.name for p in d.glob("*.md")]:
        t3 = (d / FILES[2]).read_text(encoding="utf-8").lower()
        if "preliminary recommendation" not in t3:
            out.append(f"{FILES[2]}: no 'Preliminary recommendation' section")
        if "uncertaint" not in t3:
            out.append(f"{FILES[2]}: no flagged uncertainties")
    if total > MAX_TOTAL:
        out.append(f"dossier is {total} bytes > {MAX_TOTAL}")
    return out


def check(a):
    bad = problems(Path(a.dir), a.allow_term)
    for b in bad:
        print("FAIL", b)
    print("dossier OK" if not bad else f"{len(bad)} problem(s)")
    sys.exit(1 if bad else 0)


def bundle(d):
    """The three files as one document for the Oracle."""
    def body(name):
        text = (d / name).read_text(encoding="utf-8")
        return re.sub(r"(?m)^#\s.*\n", "", text, count=1).replace("\n## ", "\n### ").strip()
    return ("# Greek Oracle dossier\n\n## Original request\n\n" + body(FILES[0]) +
            "\n\n## Current reality\n\n" + body(FILES[1]) +
            "\n\n## Options and preliminary analysis\n\n" + body(FILES[2]) + "\n")


def config():
    """The user's config, or the default Oracle. It lives outside the skill folder so an update cannot erase it."""
    p = Path(os.environ.get("GREEK_ORACLE_CONFIG") or Path.home() / ".config" / "greek-oracle" / "oracle.json")
    cfg = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    cfg.setdefault("oracles", {}).setdefault("primary", DEFAULT_ORACLE)
    return cfg


def write_atomic(path, text):
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def valid(answer):
    why = []
    if len(answer.strip()) < 800:
        why.append("shorter than 800 characters")
    for h in ("## Verdict", "diverge", "## Next actions"):
        if h.lower() not in answer.lower():
            why.append(f"missing {h!r}")
    return why


def consult(a):
    d = Path(a.dir).resolve()
    bad = problems(d, a.allow_term)
    if bad:
        for b in bad:
            print("FAIL", b, file=sys.stderr)
        die("dossier check failed; nothing was sent", 1)
    prompt = MANDATE + "\n---\n\n" + bundle(d)
    pf = d / "oracle-prompt.md"
    pf.write_text(prompt, encoding="utf-8")
    spec = config().get("oracles", {}).get(a.oracle)
    if not spec:
        die(f"no oracle {a.oracle!r} in the config; see oracle.example.json")
    cmd = [c.replace("{prompt_file}", str(pf)) for c in spec["cmd"]]
    if a.dry_run:
        print("DRY RUN:", " ".join(cmd), "| prompt", pf, f"({len(prompt)} chars)")
        return
    try:
        r = subprocess.run(cmd, input=prompt if spec.get("stdin", True) else None, capture_output=True, text=True,
                           timeout=spec.get("timeout", 1800), cwd=str(d))
    except (OSError, subprocess.TimeoutExpired) as e:
        die(f"oracle call failed: {e}", 3)
    answer = r.stdout
    (d / "oracle-raw-answer.txt").write_text(answer, encoding="utf-8")
    why = valid(answer) if r.returncode == 0 else [f"exit {r.returncode}: {r.stderr[-300:]}"]
    if why:
        die("answer not usable (" + "; ".join(why) + "); raw answer kept in oracle-raw-answer.txt", 3)
    write_atomic(d / VERDICT, answer)
    meta_p = d / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.is_file() else {}
    meta.update(oracle=a.oracle, consulted=dt.datetime.now().astimezone().isoformat(timespec="seconds"), verdict=VERDICT)
    meta_p.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(d / VERDICT)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir"); p.add_argument("--question", required=True)
    p.set_defaults(fn=init)
    for name, fn in (("check", check), ("consult", consult)):
        p = sub.add_parser(name); p.add_argument("dir")
        p.add_argument("--allow-term", action="append", default=[])
        p.set_defaults(fn=fn)
        if name == "consult":
            p.add_argument("--oracle", default="primary")
            p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
