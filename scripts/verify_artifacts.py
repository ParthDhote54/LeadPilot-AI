"""Check tracked source/history and compiled assets without printing secret values."""
import os
from pathlib import Path
import re
import subprocess

KEY_PATTERNS = re.compile(
    rb"AIza[0-9A-Za-z_-]{35}|"
    rb"sk-(?:proj-)?[A-Za-z0-9_-]{30,}|"
    rb"gh[pousr]_[A-Za-z0-9]{30,}|"
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
ENV_NAMES = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "LANGSMITH_API_KEY", "LEADPILOT_OPERATOR_KEY", "LEADPILOT_INGRESS_KEY")


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    secret_values = tuple(value.encode() for key in ENV_NAMES if len(value := os.getenv(key, "")) >= 16)
    tracked = [Path(os.fsdecode(item)) for item in git("ls-files", "-z").split(b"\0") if item]
    bundles = [path for path in Path("frontend/dist").rglob("*") if path.is_file()]
    flagged = []

    def scan(label, data):
        if KEY_PATTERNS.search(data) or any(value in data for value in secret_values):
            flagged.append(label)

    for path in [*tracked, *bundles]:
        if path.is_file():
            scan(str(path), path.read_bytes())
    scan("Git history", git("log", "--all", "--format=", "-p", "--no-ext-diff"))
    if flagged:
        raise SystemExit("Review potential credential material in: " + ", ".join(flagged))
    print(f"No matching credential material in {len(tracked)} indexed paths, {len(bundles)} compiled files or Git history.")


if __name__ == "__main__":
    main()
