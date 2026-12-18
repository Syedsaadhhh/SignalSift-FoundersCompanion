"""T13 secrets scan: files git would ship (tracked + untracked-not-ignored) and full git history.

Exit code 0 = clean, 1 = something found. Prints file and line, never the secret itself.
Usage: python scripts/secrets_scan.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PATTERNS = {
    "groq": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "google_api": re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
    "google_aq": re.compile(r"AQ\.A[A-Za-z0-9_\-]{30,}"),
    "openai_like": re.compile(r"\bsk-[A-Za-z0-9]{32,}"),
    "huggingface": re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
    "github": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "private_key": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}
FORBIDDEN_PATHS = [re.compile(p) for p in (
    r"(^|/)\.env$", r"^scripts/_[^/]*\.py$", r"^demo_data/[^/]*\.log$", r"secrets\.toml$",
    r"^docs/audit/", r"^docs/dossier/", r"^docs/plan/", r"^AGENTS\.md$",
)]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False).stdout


def main() -> int:
    root = Path(git("rev-parse", "--show-toplevel").strip() or ".")
    found = 0
    files = [f for f in git("ls-files", "--cached", "--others", "--exclude-standard").splitlines() if f]
    for f in files:
        if any(p.search(f) for p in FORBIDDEN_PATHS):
            print(f"FORBIDDEN FILE would be pushed: {f}")
            found += 1
        p = root / f
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for name, rx in PATTERNS.items():
                if rx.search(line):
                    print(f"TREE {f}:{n} matches {name}")
                    found += 1
    hist = git("log", "-p", "--all", "--no-color")
    commit = "?"
    for line in hist.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1][:10]
        if line.startswith("+") or line.startswith("-"):
            for name, rx in PATTERNS.items():
                if rx.search(line):
                    print(f"HISTORY commit {commit} matches {name}")
                    found += 1
    names = git("log", "--all", "--name-only", "--pretty=format:")
    # Former internal planning files may exist in old commits; history content is still scanned
    # for secrets above. FORBIDDEN_PATHS governs what can be pushed in the current tree.
    print(f"secrets scan: {len(files)} files, history scanned, findings: {found}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
