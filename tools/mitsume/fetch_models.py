# Copyright 2026 Mozkey contributors
# SPDX-License-Identifier: BSD-3-Clause

"""Fetch a Mitsume model pinned by the upstream worker builder."""

import argparse
from pathlib import Path
import subprocess
import tempfile

import build_worker as mw
from stage_macos import digest, require


def model_inputs(directory, model, *, curl="curl"):
    revision, hashes = {"nano": (mw.NANO, mw.NANO_FILES),
                        "medium": (mw.MEDIUM, mw.MEDIUM_FILES)}[model]
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in hashes.items():
        path = directory / name
        if not path.exists():
            url = f"https://huggingface.co/sizumita/mitsume-v1-{model}/resolve/{revision}/{name}"
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                download = Path(tmp) / name
                subprocess.run([curl, "-q", "-fsSL", "--proto", "=https",
                                "--proto-redir", "=https", "--retry", "3",
                                "--connect-timeout", "20", "--max-time", "600",
                                "-o", str(download), url], check=True)
                require(digest(download) == expected, f"Unexpected download: {model}/{name}")
                download.replace(path)
        require(not path.is_symlink() and path.is_file() and digest(path) == expected,
                f"Unexpected model input: {model}/{name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("nano", "medium"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    model_inputs(args.directory, args.model)
