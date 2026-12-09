"""Append one status line to debate_experiment/PROGRESS.md (used by the unattended chain's CPU steps)."""
import os
import time

PROGRESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PROGRESS.md")


def log(msg):
    try:
        with open(PROGRESS, "a") as f:
            f.write(f"- **{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}, BFF chain (automatic):** {msg}\n")
    except OSError:
        pass
