#!/usr/bin/env python3
"""Entry point: copy the keyframes sheet to the output directory.

Stdlib only. The output directory comes from MAKEFUN_OUTPUT_DIR and
falls back to /output. We never chmod/mkdir/remove that directory
itself (in the grader it is a mount owned by another user); we only
write the entry.png file inside it.
"""
import os
import shutil
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    source = here / "keyframes.jpg"
    if not source.is_file():
        raise SystemExit(f"missing keyframes sheet: {source}")
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    destination = out_dir / "entry.png"
    shutil.copyfile(source, destination)
    print(destination)


if __name__ == "__main__":
    main()
