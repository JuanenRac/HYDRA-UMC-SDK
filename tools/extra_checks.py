# =============================================================================
# HYDRA-UMC-SDK - tools/extra_checks.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The checks of this repository beyond the shared ones: the two pictures of the README and the file tree, and that no consumer of the SDK is behind.

`docs/architecture.json` draws `images/architecture.svg` and `docs/structure.json` draws `images/repository-structure.svg` and the text tree of the eight
READMEs; both checks fail when the picture, the JSON or the code it points to disagree (see docs/README_PICTURES.md of the A.R.M.O.R. common repository for the tools).

When the repositories of the family are checked out next to this one, every reference of theirs to the SDK must name its newest release tag
(`tools/pin_sdk.py --check`): a consumer left on an older tag, a branch or a bare commit fails the check. On a checkout with no neighbours there is
nothing to look at.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pin_sdk  # noqa: E402 - the sibling module, found next to this file

CHECKS = (
    ("make_architecture.py", ["--check"]),
    ("make_structure.py", ["--check", "--readmes"]),
)


def consumers_behind(root: Path) -> list[str]:
    """One line for each file of a neighbouring repository that does not name the newest release tag of this checkout."""
    try:
        tag = pin_sdk.newest_tag(root)
    except (SystemExit, OSError, subprocess.CalledProcessError):
        return []  # a copy without tags (a tarball, a shallow clone): there is no release to compare with
    changes = pin_sdk.process(root.parent, tag, write=False, commit=pin_sdk.tag_commit(tag, root))
    return [f"{where} names the SDK as {', '.join(refs)}, not {tag} (python tools/pin_sdk.py)" for where, refs in changes]


def check(root: Path) -> list[str]:
    problems: list[str] = consumers_behind(root)
    for script, arguments in CHECKS:
        path = root / "tools" / script
        if not path.is_file() or not (root / "docs" / ("architecture.json" if "architecture" in script else "structure.json")).is_file():
            continue
        result = subprocess.run([sys.executable, "-I", str(path), *arguments],
                                cwd=root, text=True, encoding="utf-8", errors="replace", capture_output=True, check=False)
        if result.returncode != 0:
            problems.append(f"tools/{script} {' '.join(arguments)}: " + (result.stdout + result.stderr).strip().splitlines()[-1][:300])
    return problems
