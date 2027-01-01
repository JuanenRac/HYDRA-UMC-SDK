#!/usr/bin/env python3
# =============================================================================
# HYDRA-UMC-SDK - tools/sync_doc_policy.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Propagates this repo's own canonical
`clients/python/src/hydra_umc_sdk/doc_policy.py` to every sibling repo's
`tools/_doc_policy.py` (a plain vendored copy, never hand-edited there),
and rewrites each sibling's own `tools/ci_validate.py` to call it instead
of carrying its own independent copy of the same logic.

Real design decision this module's own docstring already explains: no
sibling repo gains a live runtime dependency on this package (most of
them are not even Python projects, and this ecosystem's own CI already
has enough real fragility from cross-repo checkouts) - each repo's own
per-commit CI stays fully self-contained. The actual real problem found
(a future rule change needs editing ~60 byte-for-byte copies by hand) is
what this script fixes: edit the ONE canonical module above, then run
this script once to re-propagate it everywhere mechanically.

Usage: run from this repo's own root, with every sibling repo checked
out alongside it (this ecosystem's own standard local-dev layout, the
same one every other cross-repo tool here already assumes):
    python tools/sync_doc_policy.py [--check]
--check reports which repos are out of sync without writing anything -
exit code 1 if any are (for a future CI use, not run in per-repo CI
today - that would reintroduce exactly the live cross-repo dependency
this design deliberately avoids for the common per-commit path).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANONICAL = ROOT / "clients" / "python" / "src" / "hydra_umc_sdk" / "doc_policy.py"
SIBLINGS_ROOT = ROOT.parent

VENDORED_HEADER = """# =============================================================================
# {name} - tools/_doc_policy.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
# VENDORED - do not hand-edit. This is a byte-for-byte copy of
# HYDRA-UMC-SDK's own canonical
# clients/python/src/hydra_umc_sdk/doc_policy.py, kept in sync by
# that repo's own tools/sync_doc_policy.py. Edit the rule there, then
# re-run that script to update every repo that vendors it, this one
# included.
"""

# The canonical file's own header (everything up to and including its
# own closing "======" banner + docstring) is replaced by VENDORED_HEADER
# above - the sibling-facing copy needs a different, shorter notice, not
# the canonical module's own design-rationale docstring repeated ~60
# times.
_CANONICAL_BODY_MARKER = "from __future__ import annotations"

# The exact call-site snippet that replaces each repo's own previously
# duplicated inline doc-policy block inside ci_validate.py.
PREVIOUS_CALL_SITE = '''    doc_policy_error = check_public_private_boundary(ROOT)
    if doc_policy_error:
        fail(doc_policy_error)
'''
CALL_SITE = PREVIOUS_CALL_SITE + '''    build_bump_error = check_build_scripts_do_not_bump(ROOT)
    if build_bump_error:
        fail(build_bump_error)
    venv_activate_error = check_scripts_do_not_activate_venv(ROOT)
    if venv_activate_error:
        fail(venv_activate_error)
'''
PREVIOUS_IMPORT_LINE = "from _doc_policy import check_public_private_boundary\n"
IMPORT_LINE = (
    "from _doc_policy import (\n"
    "    check_build_scripts_do_not_bump,\n"
    "    check_public_private_boundary,\n"
    "    check_scripts_do_not_activate_venv,\n"
    ")\n"
)

# Matches the start of the old inline block (either "private_marker ="
# for a single-marker repo, or "private_markers =" for the 2-marker
# SEMANTIC-PLANNER variant) through the LAST line still containing this
# block's own real failure message - covers every real stylistic
# variant found across the ecosystem (some one-line `if`s, some
# multi-line).
_BLOCK_RE = re.compile(
    r"[ \t]*private_marker(?:s)? = .*could not check public/private documentation boundary\"\)\n",
    re.DOTALL,
)


def canonical_body() -> str:
    text = CANONICAL.read_text(encoding="utf-8")
    idx = text.index(_CANONICAL_BODY_MARKER)
    return text[idx:]


def workspace_of(arguments: list[str], default: Path) -> Path:
    """The folder of `--workspace DIR`, or `default`."""
    if "--workspace" not in arguments:
        return default
    index = arguments.index("--workspace") + 1
    if index >= len(arguments):
        raise SystemExit("--workspace needs a folder")
    return Path(arguments[index]).resolve()


def iter_sibling_repos():
    for entry in sorted(SIBLINGS_ROOT.iterdir()):
        if not entry.is_dir():
            continue
        # The firmware repository is called exactly "HYDRA-UMC" (no trailing dash).
        if not (entry.name == "HYDRA-UMC" or entry.name.startswith("HYDRA-UMC-") or entry.name.startswith("URTC")):
            continue
        if not (entry / "tools" / "ci_validate.py").is_file():
            continue
        yield entry


def vendored_text(repo_name: str) -> str:
    return VENDORED_HEADER.format(name=repo_name) + "\n" + canonical_body()


# The two lines that read the output of git as UTF-8. The copies of the URTC repositories carry them; the HYDRA-UMC copies are given them as they are
# synchronised. Until every copy has them, `--check` accepts a copy without them too (the text this canonical file had before), so that a family that is
# one step ahead does not turn the check red; writing always brings a copy to the current text.
_ENCODING_LINES = '            encoding="utf-8",\n            errors="replace",\n'


def legacy_vendored_text(repo_name: str) -> str:
    return VENDORED_HEADER.format(name=repo_name) + "\n" + canonical_body().replace(_ENCODING_LINES, "", 1)


def sync_one(repo: Path, check_only: bool) -> str:
    vendored_path = repo / "tools" / "_doc_policy.py"
    ci_validate_path = repo / "tools" / "ci_validate.py"

    new_vendored = vendored_text(repo.name)
    held = vendored_path.read_text(encoding="utf-8") if vendored_path.is_file() else None
    accepted = {new_vendored, legacy_vendored_text(repo.name)} if check_only else {new_vendored}
    vendored_changed = held not in accepted

    ci_text = ci_validate_path.read_text(encoding="utf-8")
    if IMPORT_LINE in ci_text:
        ci_changed = False
        new_ci_text = ci_text
    elif PREVIOUS_IMPORT_LINE in ci_text and PREVIOUS_CALL_SITE in ci_text:
        # Already on the shared module: add the build-script guard next to the boundary check.
        new_ci_text = ci_text.replace(PREVIOUS_IMPORT_LINE, IMPORT_LINE, 1).replace(PREVIOUS_CALL_SITE, CALL_SITE, 1)
        ci_changed = True
    else:
        match = _BLOCK_RE.search(ci_text)
        if match is None:
            return "no-block-found"
        new_ci_text = ci_text[: match.start()] + CALL_SITE + ci_text[match.end() :]
        if IMPORT_LINE not in new_ci_text:
            # Insert the import right after the existing stdlib imports,
            # immediately before the module-level ROOT assignment.
            root_decl = "\nROOT = Path(__file__)"
            insert_at = new_ci_text.index(root_decl)
            new_ci_text = new_ci_text[:insert_at] + "\n" + IMPORT_LINE + new_ci_text[insert_at:]
        ci_changed = True

    if not vendored_changed and not ci_changed:
        return "already-in-sync"
    if check_only:
        return "out-of-sync"

    vendored_path.write_text(new_vendored, encoding="utf-8")
    ci_validate_path.write_text(new_ci_text, encoding="utf-8")
    return "synced"


def main(argv: list[str] | None = None) -> int:
    global SIBLINGS_ROOT
    arguments = sys.argv[1:] if argv is None else argv
    SIBLINGS_ROOT = workspace_of(arguments, SIBLINGS_ROOT)
    check_only = "--check" in arguments
    results: dict[str, list[str]] = {}
    for repo in iter_sibling_repos():
        status = sync_one(repo, check_only)
        results.setdefault(status, []).append(repo.name)

    if not results:
        print(f"no repository found in {SIBLINGS_ROOT}: nothing was checked")
        return 1

    for status, repos in sorted(results.items()):
        print(f"{status} ({len(repos)}): {', '.join(repos)}")

    if check_only and results.get("out-of-sync"):
        return 1
    if results.get("no-block-found"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
