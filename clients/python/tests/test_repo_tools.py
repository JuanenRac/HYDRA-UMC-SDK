# =============================================================================
# HYDRA-UMC-SDK - tests of tools/pin_sdk.py and tools/sync_repo_tools.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Both tools run against a throwaway workspace of fake repositories."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[3] / "tools"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PIN = _load("pin_sdk")
SYNC = _load("sync_repo_tools")
VERSIONS = _load("sync_version_tools")
EXTRA = _load("extra_checks")

PYPROJECT = (
    '[project]\nname = "x"\ndependencies = ["hydra-umc-sdk @ git+https://github.com/JuanenRac/'
    'HYDRA-UMC-SDK.git@{ref}#subdirectory=clients/python"]\n'
)
WORKFLOW_INLINE = (
    "steps:\n  - uses: actions/checkout@v5\n"
    "    with: {{repository: JuanenRac/HYDRA-UMC-SDK, path: .sdk, ref: {ref}}}\n"
)
WORKFLOW_BLOCK = (
    "steps:\n  - uses: actions/checkout@v5\n    with:\n      repository: JuanenRac/HYDRA-UMC-SDK\n"
    "      path: sdk\n      ref: {ref}\n  - uses: actions/checkout@v5\n    with:\n      repository: JuanenRac/OTHER\n      ref: main\n"
)


class RepinTests(unittest.TestCase):
    def test_a_branch_a_commit_and_an_older_tag_are_all_moved_to_the_tag(self):
        for ref in ("main", "9d06c7bb535a4beb3f633e2917a03277542e3818", "v0.3.2"):
            new, replaced = PIN.repin(PYPROJECT.format(ref=ref), "v0.3.4")
            self.assertIn("HYDRA-UMC-SDK.git@v0.3.4#subdirectory=clients/python", new)
            self.assertEqual(replaced, [ref])

    def test_a_reference_already_on_the_tag_is_not_reported(self):
        text = PYPROJECT.format(ref="v0.3.4")
        new, replaced = PIN.repin(text, "v0.3.4")
        self.assertEqual(new, text)
        self.assertEqual(replaced, [])

    def test_the_inline_and_the_block_form_of_a_workflow(self):
        new, replaced = PIN.repin(WORKFLOW_INLINE.format(ref="main"), "v0.3.4")
        self.assertIn("ref: v0.3.4}", new)
        self.assertEqual(replaced, ["main"])
        new, replaced = PIN.repin(WORKFLOW_BLOCK.format(ref="main"), "v0.3.4")
        self.assertEqual(replaced, ["main"])
        self.assertIn("repository: JuanenRac/HYDRA-UMC-SDK\n      path: sdk\n      ref: v0.3.4\n", new)

    def test_another_repository_in_the_same_workflow_keeps_its_ref(self):
        new, _ = PIN.repin(WORKFLOW_BLOCK.format(ref="main"), "v0.3.4")
        self.assertIn("repository: JuanenRac/OTHER\n      ref: main\n", new)

    def test_a_hostile_workflow_text_is_scanned_in_linear_time(self):
        import time
        hostile = "repository: JuanenRac/HYDRA-UMC-SDK\n\t" + "\t\r\n\t" * 4000 + "x"
        started = time.monotonic()
        PIN.repin(hostile, "v0.3.4")
        self.assertLess(time.monotonic() - started, 2.0)

    def test_crlf_files_keep_their_line_endings(self):
        text = PYPROJECT.format(ref="main").replace("\n", "\r\n")
        new, _ = PIN.repin(text, "v0.3.4")
        self.assertNotIn("\n", new.replace("\r\n", ""))


WORKFLOW_OWNER_FROM_CONTEXT = (
    "steps:\n  - uses: actions/checkout@v5\n    with:\n"
    "      repository: ${{{{ github.repository_owner }}}}/HYDRA-UMC-SDK\n      ref: {ref}\n      path: repos/HYDRA-UMC-SDK\n"
)
TARBALL = 'dependencies = ["hydra-umc-sdk @ https://github.com/JuanenRac/HYDRA-UMC-SDK/archive/refs/tags/{ref}.tar.gz#subdirectory=clients/python"]\n'
PUBSPEC = (
    "dependencies:\n  hydra_umc_app_common:\n    git:\n      url: https://github.com/JuanenRac/HYDRA-UMC-SDK.git\n"
    "      ref: {ref}\n      path: clients/dart_app_common\n  other:\n    git:\n      url: https://github.com/x/y.git\n      ref: main\n"
)
LOCK = (
    "  hydra_umc_app_common:\n    dependency: \"direct main\"\n    description:\n      path: \"clients/dart_app_common\"\n"
    "      ref: {ref}\n      resolved-ref: {resolved}\n      url: \"https://github.com/JuanenRac/HYDRA-UMC-SDK.git\"\n"
    "    source: git\n  other:\n    description:\n      ref: main\n      resolved-ref: abc\n      url: \"https://github.com/x/y.git\"\n"
)
SHA_OLD = "d27ec150a0cdc1a185348406962bbd9bfe4622f0"
SHA_NEW = "1" * 40


class MoreReferenceTests(unittest.TestCase):
    def test_owner_taken_from_the_workflow_context(self):
        new, replaced = PIN.repin(WORKFLOW_OWNER_FROM_CONTEXT.format(ref="v0.3.2"), "v0.3.4")
        self.assertEqual(replaced, ["v0.3.2"])
        self.assertIn("      ref: v0.3.4\n      path: repos/HYDRA-UMC-SDK\n", new)

    def test_tarball_of_a_commit_becomes_the_tarball_of_the_tag(self):
        sha = "08dc4b350abaaaa3d3b88ea0b439e9cc0bd8dde8"
        text = f"curl -fsSL https://github.com/JuanenRac/HYDRA-UMC-SDK/archive/{sha}.tar.gz | tar -xz\n"
        new, replaced = PIN.repin(text, "v0.6.4")
        self.assertIn("archive/refs/tags/v0.6.4.tar.gz | tar -xz", new)
        self.assertEqual(replaced, [sha])
        again, none = PIN.repin(new, "v0.6.4")
        self.assertEqual(again, new)
        self.assertEqual(none, [])

    def test_release_tarball_url(self):
        new, replaced = PIN.repin(TARBALL.format(ref="v0.3.2"), "v0.3.4")
        self.assertEqual(replaced, ["v0.3.2"])
        self.assertIn("archive/refs/tags/v0.3.4.tar.gz#subdirectory=clients/python", new)

    def test_pubspec_ref_moves_and_other_git_dependencies_stay(self):
        new, replaced = PIN.repin(PUBSPEC.format(ref=SHA_OLD), "v0.3.4")
        self.assertEqual(replaced, [SHA_OLD])
        self.assertIn("SDK.git\n      ref: v0.3.4\n      path: clients/dart_app_common\n", new)
        self.assertIn("y.git\n      ref: main\n", new)

    def test_lock_records_the_tag_and_the_commit_of_the_tag(self):
        new, replaced = PIN.repin(LOCK.format(ref=SHA_OLD, resolved=SHA_OLD), "v0.3.4", SHA_NEW)
        self.assertEqual(replaced, [SHA_OLD])
        self.assertIn(f"ref: v0.3.4\n      resolved-ref: {SHA_NEW}\n      url: \"https://github.com/JuanenRac/HYDRA-UMC-SDK.git\"", new)
        self.assertIn("ref: main\n      resolved-ref: abc\n", new)
        again, replaced = PIN.repin(new, "v0.3.4", SHA_NEW)
        self.assertEqual((again, replaced), (new, []))

    def test_lock_is_left_alone_without_the_commit_of_the_tag(self):
        text = LOCK.format(ref=SHA_OLD, resolved=SHA_OLD)
        self.assertEqual(PIN.repin(text, "v0.3.4"), (text, []))


class WorkspaceFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.workspace = Path(self._tmp.name)

    def repo(self, name: str, files: dict[str, str] | None = None) -> Path:
        path = self.workspace / name
        path.mkdir()
        (path / "hydra-umc.project.json").write_text(json.dumps({"name": name}), encoding="utf-8")
        for relative, content in (files or {}).items():
            target = path / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content.encode("utf-8"))
        return path


class PinWorkspaceTests(WorkspaceFixture):
    def test_check_lists_unpinned_files_and_writes_nothing(self):
        self.repo("HYDRA-UMC-BRIDGE-X", {"pyproject.toml": PYPROJECT.format(ref="main")})
        self.repo("HYDRA-UMC-SDK", {"pyproject.toml": PYPROJECT.format(ref="main")})
        changes = PIN.process(self.workspace, "v0.3.4", write=False)
        self.assertEqual([where for where, _ in changes], ["HYDRA-UMC-BRIDGE-X/pyproject.toml"])
        self.assertIn("@main#", (self.workspace / "HYDRA-UMC-BRIDGE-X" / "pyproject.toml").read_text())

    def test_write_pins_and_a_second_run_finds_nothing(self):
        self.repo("HYDRA-UMC-BRIDGE-X", {
            "pyproject.toml": PYPROJECT.format(ref="main"),
            ".github/workflows/ci.yml": WORKFLOW_INLINE.format(ref="main"),
        })
        self.assertEqual(len(PIN.process(self.workspace, "v0.3.4", write=True)), 2)
        self.assertEqual(PIN.process(self.workspace, "v0.3.4", write=False), [])

    def test_every_workflow_and_the_flutter_files_are_scanned(self):
        self.repo("HYDRA-UMC-BRIDGE-X", {
            ".github/workflows/sitl.yml": WORKFLOW_INLINE.format(ref="main"),
            ".github/workflows/install-smoke.yml": WORKFLOW_OWNER_FROM_CONTEXT.format(ref="main"),
            "pubspec.yaml": PUBSPEC.format(ref=SHA_OLD),
            "pubspec.lock": LOCK.format(ref=SHA_OLD, resolved=SHA_OLD),
        })
        found = sorted(where for where, _ in PIN.process(self.workspace, "v0.3.4", write=True, commit=SHA_NEW))
        self.assertEqual(found, [
            "HYDRA-UMC-BRIDGE-X/.github/workflows/install-smoke.yml",
            "HYDRA-UMC-BRIDGE-X/.github/workflows/sitl.yml",
            "HYDRA-UMC-BRIDGE-X/pubspec.lock",
            "HYDRA-UMC-BRIDGE-X/pubspec.yaml",
        ])
        self.assertEqual(PIN.process(self.workspace, "v0.3.4", write=False, commit=SHA_NEW), [])

    def test_main_exit_codes(self):
        self.repo("HYDRA-UMC-BRIDGE-X", {"pyproject.toml": PYPROJECT.format(ref="main")})
        args = ["--workspace", str(self.workspace), "--tag", "v0.3.4"]
        self.assertEqual(PIN.main(["--check", *args]), 1)
        self.assertEqual(PIN.main(args), 0)
        self.assertEqual(PIN.main(["--check", *args]), 0)

    def test_a_tag_that_is_not_a_release_tag_is_refused(self):
        self.assertEqual(PIN.main(["--workspace", str(self.workspace), "--tag", "main"]), 2)


class ConsumerGuardTests(WorkspaceFixture):
    """The validator of the SDK fails while a neighbour is behind its newest tag."""

    def sdk_with_tag(self, tag: str) -> Path:
        sdk = self.repo("HYDRA-UMC-SDK", {"file.txt": "x"})
        for command in (["init", "--quiet"], ["add", "file.txt"], ["-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "x"], ["-c", "tag.gpgsign=false", "tag", "-a", tag, "-m", tag]):
            subprocess.run(["git", *command], cwd=sdk, check=True, capture_output=True, env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})
        return sdk

    def test_a_consumer_on_an_older_tag_or_a_commit_is_named_and_a_current_one_is_not(self):
        sdk = self.sdk_with_tag("v0.3.4")
        self.repo("HYDRA-UMC-BRIDGE-OLD", {"pyproject.toml": PYPROJECT.format(ref="v0.3.3")})
        self.repo("HYDRA-UMC-BRIDGE-SHA", {".github/workflows/ci.yml": WORKFLOW_INLINE.format(ref="a" * 40)})
        self.repo("HYDRA-UMC-BRIDGE-NEW", {"pyproject.toml": PYPROJECT.format(ref="v0.3.4")})
        problems = EXTRA.consumers_behind(sdk)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("HYDRA-UMC-BRIDGE-OLD/pyproject.toml", problems[0])
        self.assertIn("HYDRA-UMC-BRIDGE-SHA/.github/workflows/ci.yml", problems[1])

    def test_a_checkout_without_tags_has_nothing_to_compare(self):
        sdk = self.repo("HYDRA-UMC-SDK")
        self.repo("HYDRA-UMC-BRIDGE-OLD", {"pyproject.toml": PYPROJECT.format(ref="main")})
        self.assertEqual(EXTRA.consumers_behind(sdk), [])


class SyncCanonicalTests(WorkspaceFixture):
    def setUp(self):
        super().setUp()
        self.canonical = self.workspace / "_canonical"
        self.canonical.mkdir()
        (self.canonical / "bump_manifest_version.py").write_text("print('bump')\n", encoding="utf-8")
        (self.canonical / "dashboard-dispatch.yml").write_text("name: notify\n", encoding="utf-8")
        (self.canonical / "hydra_project_tool.py").write_text("x = 1\n", encoding="utf-8")
        (self.canonical / "universal_readme_check.py").write_text("y = 2\n", encoding="utf-8")
        (self.canonical / "pretty_run.py").write_text("z = 3\n", encoding="utf-8")
        (self.canonical / "status_lights.py").write_text("w = 4\n", encoding="utf-8")
        (self.canonical / "workflow_hygiene.py").write_text("v = 5\n", encoding="utf-8")
        (self.canonical / "lessons_lint.py").write_text("u = 6\n", encoding="utf-8")

    def test_matching_copies_pass_whatever_their_line_endings(self):
        files = {
            "bump_manifest_version.py": "print('bump')\r\n",
            ".github/workflows/dashboard-dispatch.yml": "name: notify\n",
            "tools/hydra_project_tool.py": "x = 1\n",
            "tools/universal_readme_check.py": "y = 2\n",
            "tools/pretty_run.py": "z = 3\n",
            "tools/status_lights.py": "w = 4\n",
            "tools/workflow_hygiene.py": "v = 5\n",
            "tools/lessons_lint.py": "u = 6\n",
        }
        self.repo("HYDRA-UMC-A", files)
        self.assertEqual(SYNC.check_canonical(self.workspace, self.canonical), [])

    def test_a_stale_and_a_missing_copy_are_reported(self):
        self.repo("HYDRA-UMC-A", {"bump_manifest_version.py": "print('old')\n"})
        drift = SYNC.check_canonical(self.workspace, self.canonical)
        self.assertEqual(drift, [
            "HYDRA-UMC-A/bump_manifest_version.py",
            "HYDRA-UMC-A/.github/workflows/dashboard-dispatch.yml (missing)",
            "HYDRA-UMC-A/tools/hydra_project_tool.py (missing)",
            "HYDRA-UMC-A/tools/universal_readme_check.py (missing)",
            "HYDRA-UMC-A/tools/pretty_run.py (missing)",
            "HYDRA-UMC-A/tools/status_lights.py (missing)",
            "HYDRA-UMC-A/tools/workflow_hygiene.py (missing)",
            "HYDRA-UMC-A/tools/lessons_lint.py (missing)",
        ])

    def test_write_fixes_them_keeps_crlf_and_is_idempotent(self):
        repo = self.repo("HYDRA-UMC-A", {"bump_manifest_version.py": "print('old')\r\nx\r\n"})
        changed = SYNC.write_canonical(self.workspace, self.canonical)
        self.assertEqual(len(changed), 8)
        self.assertEqual((repo / "bump_manifest_version.py").read_bytes(), b"print('bump')\r\n")
        self.assertEqual((repo / ".github/workflows/dashboard-dispatch.yml").read_bytes(), b"name: notify\n")
        self.assertEqual(SYNC.write_canonical(self.workspace, self.canonical), [])
        self.assertEqual(SYNC.check_canonical(self.workspace, self.canonical), [])

    def test_the_bump_utility_is_not_forced_onto_a_repository_that_does_not_use_it(self):
        repo = self.repo("HYDRA-UMC-BRIDGE-A", {
            "tools/bump_version.py": "pass\n",
            ".github/workflows/dashboard-dispatch.yml": "name: notify\n",
            "tools/hydra_project_tool.py": "x = 1\n",
            "tools/universal_readme_check.py": "y = 2\n",
            "tools/pretty_run.py": "z = 3\n",
            "tools/status_lights.py": "w = 4\n",
            "tools/workflow_hygiene.py": "v = 5\n",
            "tools/lessons_lint.py": "u = 6\n",
        })
        self.assertEqual(SYNC.check_canonical(self.workspace, self.canonical), [])
        SYNC.write_canonical(self.workspace, self.canonical)
        self.assertFalse((repo / "bump_manifest_version.py").exists())
        # a bump script that already hands over to the shared utility is not patched again; a plain three-part one gets the delegation exactly once
        own = 'spec = importlib.util.spec_from_file_location("_x", ROOT / "bump_manifest_version.py")' + chr(10) + 'if __name__ == "__main__":' + chr(10) + '    pass' + chr(10)
        plain = 'print("bump")' + chr(10) + 'if __name__ == "__main__":' + chr(10) + '    pass' + chr(10)
        self.assertTrue(VERSIONS.delegates_already(own))
        self.assertFalse(VERSIONS.delegates_already(plain))
        script = repo / "tools" / "bump_version.py"
        script.write_text(own, encoding="utf-8")
        self.assertFalse(VERSIONS.patch_bump_version(script))
        script.write_text(plain, encoding="utf-8")
        self.assertTrue(VERSIONS.patch_bump_version(script))
        self.assertFalse(VERSIONS.patch_bump_version(script))

    def test_a_community_form_is_kept_identical_when_its_canonical_copy_exists(self):
        (self.canonical / "community").mkdir()
        (self.canonical / "community" / "config.yml").write_text("# GPL-3.0-or-later\nblank: false\n", encoding="utf-8")
        files = {
            "bump_manifest_version.py": "print('bump')\n",
            ".github/workflows/dashboard-dispatch.yml": "name: notify\n",
            "tools/hydra_project_tool.py": "x = 1\n",
            "tools/universal_readme_check.py": "y = 2\n",
            "tools/pretty_run.py": "z = 3\n",
            "tools/status_lights.py": "w = 4\n",
            "tools/workflow_hygiene.py": "v = 5\n",
            "tools/lessons_lint.py": "u = 6\n",
            ".github/ISSUE_TEMPLATE/config.yml": "# GPL-3.0\nblank: false\n",
        }
        repo = self.repo("HYDRA-UMC-A", files)
        self.assertEqual(
            SYNC.check_canonical(self.workspace, self.canonical), ["HYDRA-UMC-A/.github/ISSUE_TEMPLATE/config.yml"]
        )
        SYNC.write_canonical(self.workspace, self.canonical)
        self.assertEqual(
            (repo / ".github/ISSUE_TEMPLATE/config.yml").read_text(encoding="utf-8"), "# GPL-3.0-or-later\nblank: false\n"
        )
        self.assertEqual(SYNC.check_canonical(self.workspace, self.canonical), [])

    def test_folders_that_are_not_family_repositories_are_ignored(self):
        (self.workspace / "HYDRA-UMC-NOT-A-REPO").mkdir()
        (self.workspace / "URTC").mkdir()
        self.repo("HYDRA-UMC-A")
        self.assertEqual([r.name for r in SYNC.repos(self.workspace)], ["HYDRA-UMC-A"])


class FingerprintTests(WorkspaceFixture):
    def test_licence_line_banner_name_and_line_endings_do_not_matter(self):
        a = "# HYDRA-UMC-FOO - ci_validate.py\n# GPL-3.0 - see LICENSE\nx = 1\n"
        b = "# HYDRA-UMC-BAR - ci_validate.py\r\n# GPL-3.0-or-later - see LICENSE\r\nx = 1\r\n"
        self.assertEqual(SYNC.fingerprint(a), SYNC.fingerprint(b))

    def test_a_real_difference_changes_the_fingerprint(self):
        self.assertNotEqual(SYNC.fingerprint("x = 1\n"), SYNC.fingerprint("x = 2\n"))

    def test_families_group_repositories_and_name_the_absent_ones(self):
        self.repo("HYDRA-UMC-A", {"tools/ci_validate.py": "x = 1\n"})
        self.repo("HYDRA-UMC-B", {"tools/ci_validate.py": "x = 1\r\n"})
        self.repo("HYDRA-UMC-C", {"tools/ci_validate.py": "x = 2\n"})
        self.repo("HYDRA-UMC-D")
        groups = SYNC.families(self.workspace, "tools/ci_validate.py")
        sizes = sorted(len(names) for key, names in groups.items() if key)
        self.assertEqual(sizes, [1, 2])
        self.assertEqual(groups[""], ["HYDRA-UMC-D"])


if __name__ == "__main__":
    unittest.main()


class SharedToolLockTests(unittest.TestCase):
    def test_a_lock_names_a_copy_changed_by_hand_and_a_missing_one_and_ignores_unlocked_repositories(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            for name in ("HYDRA-UMC-A", "HYDRA-UMC-B"):
                (workspace / name / "tools").mkdir(parents=True)
                (workspace / name / "hydra-umc.project.json").write_text("{}", encoding="utf-8")
                (workspace / name / "tools" / "ci_validate.py").write_bytes(b"one\n")
                (workspace / name / "tools" / "_doc_policy.py").write_bytes(b"two\n")
            self.assertEqual(SYNC.lock_drift(workspace), ([], 0))
            self.assertEqual(len(SYNC.write_locks(workspace)), 2)
            self.assertEqual(SYNC.write_locks(workspace), [])
            self.assertEqual(SYNC.lock_drift(workspace), ([], 2))
            # other line endings are the same text
            (workspace / "HYDRA-UMC-A" / "tools" / "ci_validate.py").write_bytes(b"one\r\n")
            self.assertEqual(SYNC.lock_drift(workspace), ([], 2))
            (workspace / "HYDRA-UMC-A" / "tools" / "ci_validate.py").write_bytes(b"edited\n")
            (workspace / "HYDRA-UMC-B" / "tools" / "_doc_policy.py").unlink()
            drift, locked = SYNC.lock_drift(workspace)
            self.assertEqual(locked, 2)
            self.assertEqual(drift, ["HYDRA-UMC-A/tools/ci_validate.py (changed since the lock)", "HYDRA-UMC-B/tools/_doc_policy.py (in the lock and missing)"])
