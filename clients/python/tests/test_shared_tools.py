# =============================================================================
# HYDRA-UMC-SDK - tests of the shared redaction, the port registry and the validator adoption
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The canonical redaction passes its own vectors; sync_ports and the validator adoption work on a throwaway workspace."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SDK = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REDACTION = _load("shared_redaction", SDK / "tools" / "canonical" / "redaction.py")
PORTS = _load("sync_ports", SDK / "tools" / "sync_ports.py")
SYNC = _load("sync_repo_tools_b", SDK / "tools" / "sync_repo_tools.py")
VECTORS = json.loads((SDK / "contracts" / "redaction" / "vectors.json").read_text(encoding="utf-8"))


class RedactionVectorTests(unittest.TestCase):
    def test_text(self):
        for case in VECTORS["text"]:
            with self.subTest(case["name"]):
                self.assertEqual(REDACTION.redact_secrets(case["input"]), case["expected"])

    def test_json(self):
        for case in VECTORS["json"]:
            with self.subTest(case["name"]):
                self.assertEqual(REDACTION.redact_json(case["input"]), case["expected"])

    def test_lines(self):
        for case in VECTORS["lines"]:
            with self.subTest(case["name"]):
                self.assertEqual(REDACTION.redact_lines(case["input"]), case["expected"])

    def test_token_shapes_given_in_parts(self):
        for case in VECTORS["split"]:
            with self.subTest(case["name"]):
                self.assertEqual(REDACTION.redact_secrets("".join(case["parts"])), case["expected"])

    def test_long_hostile_lines_stay_fast(self):
        import time

        for hostile in ("token = a.b(" * 20000, "mosquitto_pub " * 20000, "curl " * 40000, "a_" * 100000, "password is " * 20000):
            started = time.perf_counter()
            REDACTION.redact_secrets(hostile)
            self.assertLess(time.perf_counter() - started, 5.0, hostile[:20])

    def test_many_repeated_begin_markers_are_redacted_in_linear_time(self):
        import time

        hostile = ("-----BEGIN " "PRIVATE KEY-----") * 20000
        started = time.perf_counter()
        self.assertEqual(REDACTION.redact_secrets(hostile), "[REDACTED]")
        self.assertLess(time.perf_counter() - started, 2.0)
        # with an END marker at the very end every BEGIN marker belongs to one block, and the time is linear as well
        started = time.perf_counter()
        REDACTION.redact_secrets(hostile + "-----END PRIVATE KEY-----")
        self.assertLess(time.perf_counter() - started, 2.0)
        # a BEGIN marker followed by a long run of capitals but no key name is not a quadratic search either
        started = time.perf_counter()
        REDACTION.redact_secrets(("-----BEGIN " + "A" * 200) * 2000)
        self.assertLess(time.perf_counter() - started, 2.0)

    def test_the_marker_is_the_one_the_vectors_name(self):
        self.assertEqual(REDACTION._REDACTED, VECTORS["marker"])


class Workspace(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.workspace = Path(self._tmp.name)

    def repo(self, name, service=None, unit_text=None, extra=None):
        path = self.workspace / name
        path.mkdir()
        manifest = {"name": name}
        if service is not None:
            manifest["service"] = service
        (path / "hydra-umc.project.json").write_text(json.dumps(manifest), encoding="utf-8")
        if unit_text is not None and service and service.get("systemd_unit"):
            (path / "systemd").mkdir()
            (path / "systemd" / service["systemd_unit"]).write_text(unit_text, encoding="utf-8")
        for relative, content in (extra or {}).items():
            target = self.workspace / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return path


class PortRegistryTests(Workspace):
    def test_a_port_missing_in_the_manifest_comes_from_the_unit(self):
        self.repo("HYDRA-UMC-A", {"systemd_unit": "hydra-umc-a.service"}, "ExecStart=x --port 8200\n")
        services, problems = PORTS.collect(self.workspace)
        self.assertEqual(services[0]["port"], 8200)
        self.assertEqual(problems, [])

    def test_a_manifest_and_a_unit_that_disagree_are_reported(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "systemd_unit": "hydra-umc-a.service"}, "ExecStart=x --port 8200\n")
        _, problems = PORTS.collect(self.workspace)
        self.assertTrue(any("8100" in p and "8200" in p for p in problems))

    def test_two_services_on_one_port_are_reported(self):
        self.repo("HYDRA-UMC-A", {"port": 8100})
        self.repo("HYDRA-UMC-B", {"port": 8100})
        _, problems = PORTS.collect(self.workspace)
        self.assertTrue(any("8100" in p and "HYDRA-UMC-A" in p and "HYDRA-UMC-B" in p for p in problems))

    def test_a_unit_without_a_file_is_reported(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "systemd_unit": "hydra-umc-a.service"})
        _, problems = PORTS.collect(self.workspace)
        self.assertTrue(any("has no file" in p for p in problems))

    def test_an_installer_naming_an_unknown_unit_is_reported_and_a_known_one_is_not(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "systemd_unit": "hydra-umc-a.service"}, "x\n", {
            "HYDRA-UMC-OS/provisioning/install_a.sh":
                "systemctl enable --now hydra-umc-a.service\nsystemctl start hydra-umc-ghost.service\n# hydra-umc-comment.service\n",
        })
        services, _ = PORTS.collect(self.workspace)
        problems = PORTS.installer_problems(self.workspace, services)
        self.assertEqual(len(problems), 1)
        self.assertIn("hydra-umc-ghost.service", problems[0])

    def test_a_grpc_health_port_is_collected_and_written(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "grpc_port": 50100, "grpc_service": "hydra.common.v1.HealthService"})
        self.repo("HYDRA-UMC-B", {"port": 8101})
        services, problems = PORTS.collect(self.workspace)
        self.assertEqual(problems, [])
        self.assertEqual(services[0]["grpc_port"], 50100)
        self.assertEqual(services[0]["grpc_service"], "hydra.common.v1.HealthService")
        self.assertNotIn("grpc_port", services[1])
        text = PORTS.render(services)
        self.assertNotIn("grpc_port: null", text)
        self.assertEqual(PORTS.parse(text), services)

    def test_a_grpc_port_equal_to_an_http_port_is_reported(self):
        self.repo("HYDRA-UMC-A", {"port": 8100})
        self.repo("HYDRA-UMC-B", {"port": 8101, "grpc_port": 8100, "grpc_service": "x.v1.S"})
        _, problems = PORTS.collect(self.workspace)
        self.assertTrue(any("8100" in p and "HYDRA-UMC-A" in p and "HYDRA-UMC-B (gRPC)" in p for p in problems))

    def test_a_service_whose_two_ports_are_equal_is_reported(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "grpc_port": 8100, "grpc_service": "x.v1.S"})
        _, problems = PORTS.collect(self.workspace)
        self.assertTrue(any("8100" in p for p in problems))

    def test_two_services_on_one_grpc_port_are_reported_and_one_service_name_may_repeat(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "grpc_port": 50100, "grpc_service": "x.v1.S"})
        self.repo("HYDRA-UMC-B", {"port": 8101, "grpc_port": 50100, "grpc_service": "x.v1.S"})
        self.repo("HYDRA-UMC-C", {"port": 8102, "grpc_port": 50102, "grpc_service": "x.v1.S"})
        _, problems = PORTS.collect(self.workspace)
        self.assertEqual(len(problems), 1)
        self.assertIn("50100", problems[0])

    def test_grpc_port_and_grpc_service_must_go_together_and_be_valid(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "grpc_port": 50100})
        self.repo("HYDRA-UMC-B", {"port": 8101, "grpc_service": "x.v1.S"})
        self.repo("HYDRA-UMC-C", {"port": 8102, "grpc_port": 70000, "grpc_service": "x.v1.S"})
        self.repo("HYDRA-UMC-D", {"port": 8103, "grpc_port": 50103, "grpc_service": ""})
        _, problems = PORTS.collect(self.workspace)
        joined = chr(10).join(problems)
        self.assertIn("HYDRA-UMC-A: grpc_port and grpc_service go together", joined)
        self.assertIn("HYDRA-UMC-B: grpc_port and grpc_service go together", joined)
        self.assertIn("HYDRA-UMC-C: grpc_port must be an integer from 1 to 65535", joined)
        self.assertIn("HYDRA-UMC-D: grpc_service must be a non-empty string", joined)

    def test_the_registry_round_trips(self):
        services = [{"name": "HYDRA-UMC-A", "port": 8100, "health_path": "/health", "systemd_unit": None}]
        self.assertEqual(PORTS.parse(PORTS.render(services)), services)

    def test_check_passes_after_a_write_and_fails_on_drift(self):
        self.repo("HYDRA-UMC-A", {"port": 8100, "health_path": "/health"})
        registry = self.workspace / "ports.yaml"
        args = ["--workspace", str(self.workspace), "--registry", str(registry)]
        self.assertEqual(PORTS.main(["--check", *args]), 1)
        self.assertEqual(PORTS.main(args), 0)
        self.assertEqual(PORTS.main(["--check", *args]), 0)
        self.repo("HYDRA-UMC-B", {"port": 8101})
        self.assertEqual(PORTS.main(["--check", *args]), 1)


class ValidatorAdoptionTests(Workspace):
    CANONICAL = (
        "import json\nfrom _doc_policy import (\n    check_a,\n    check_b,\n)\n"
        "# a comment\ndef main():\n    check_a()\n    check_b()\n"
    )

    def setUp(self):
        super().setUp()
        self.canonical = self.workspace / "_canonical"
        self.canonical.mkdir()
        (self.canonical / "ci_validate.py").write_text(self.CANONICAL, encoding="utf-8")

    def put(self, name, text):
        repo = self.workspace / name
        (repo / "tools").mkdir(parents=True)
        (repo / "hydra-umc.project.json").write_text("{}", encoding="utf-8")
        (repo / "tools" / "ci_validate.py").write_text(text, encoding="utf-8")

    def test_comment_only_differences_are_not_drift(self):
        self.put("HYDRA-UMC-A", self.CANONICAL.replace("# a comment", "# another"))
        self.assertEqual(SYNC.unified_status(self.workspace, self.canonical), ([], []))

    def test_a_copy_that_lacks_a_shared_check_is_stale_and_gets_the_canonical_text(self):
        self.put("HYDRA-UMC-A", "import json\nfrom _doc_policy import check_a\ndef main():\n    check_a()\n")
        stale, adapted = SYNC.unified_status(self.workspace, self.canonical)
        self.assertEqual((stale, adapted), (["HYDRA-UMC-A"], []))
        self.assertEqual(SYNC.write_unified(self.workspace, self.canonical), ["HYDRA-UMC-A/tools/ci_validate.py"])
        self.assertEqual(SYNC.unified_status(self.workspace, self.canonical), ([], []))

    def test_a_copy_with_a_check_of_its_own_is_left_alone(self):
        self.put("HYDRA-UMC-A", self.CANONICAL + "    check_own()\n")
        self.assertEqual(SYNC.unified_status(self.workspace, self.canonical), ([], ["HYDRA-UMC-A"]))
        self.assertEqual(SYNC.write_unified(self.workspace, self.canonical), [])


class PreviousCanonicalTests(ValidatorAdoptionTests):
    def test_a_copy_of_the_previous_canonical_text_is_stale_not_an_adaptation(self):
        previous = self.canonical / "previous"
        previous.mkdir()
        (previous / "ci_validate.py").write_text(self.CANONICAL.replace("check_b", "check_old"), encoding="utf-8")
        # without the previous text the old lines would look like an adaptation of the repository
        self.put("HYDRA-UMC-A", self.CANONICAL.replace("check_b", "check_old"))
        stale, adapted = SYNC.unified_status(self.workspace, self.canonical)
        self.assertEqual((stale, adapted), (["HYDRA-UMC-A"], []))
        self.assertEqual(SYNC.write_unified(self.workspace, self.canonical), ["HYDRA-UMC-A/tools/ci_validate.py"])
        self.assertEqual(SYNC.unified_status(self.workspace, self.canonical), ([], []))

    def test_without_the_previous_text_old_lines_are_the_repositorys_own(self):
        self.put("HYDRA-UMC-A", self.CANONICAL.replace("check_b", "check_old"))
        self.assertEqual(SYNC.unified_status(self.workspace, self.canonical), ([], ["HYDRA-UMC-A"]))


class BuildTestUnificationTests(Workspace):
    """The build test follows the same rule as the validator, in the same run."""

    def test_both_files_are_handled_in_one_run(self):
        self.assertEqual([relative for relative, _ in SYNC.UNIFIED_FILES], ["tools/ci_validate.py", "tools/build_test.py"])
        canonical = self.workspace / "_canonical"
        canonical.mkdir()
        (canonical / "build_test.py").write_text("import sys\ndef main():\n    run()\n    extra()\n", encoding="utf-8")
        repo = self.workspace / "HYDRA-UMC-A"
        (repo / "tools").mkdir(parents=True)
        (repo / "hydra-umc.project.json").write_text("{}", encoding="utf-8")
        (repo / "tools" / "build_test.py").write_text("import sys\ndef main():\n    run()\n", encoding="utf-8")
        relative, name = SYNC.UNIFIED_FILES[1]
        self.assertEqual(SYNC.unified_status(self.workspace, canonical, relative, name), (["HYDRA-UMC-A"], []))
        self.assertEqual(SYNC.write_unified(self.workspace, canonical, relative, name), ["HYDRA-UMC-A/tools/build_test.py"])
        self.assertEqual(SYNC.unified_status(self.workspace, canonical, relative, name), ([], []))


class ExtraHooksTests(unittest.TestCase):
    """The canonical validator and build test run the steps a repository keeps in tools/extra_*.py."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "tools").mkdir()
        # the canonical validator imports _doc_policy and _readme_parity from the tools folder next to it
        sys.path.insert(0, str(SDK / "tools"))
        self.addCleanup(sys.path.remove, str(SDK / "tools"))
        self.validate = _load("canonical_ci_validate", SDK / "tools" / "canonical" / "ci_validate.py")
        self.validate.ROOT = self.root

    def extra(self, text):
        (self.root / "tools" / "extra_checks.py").write_text(text, encoding="utf-8")

    def test_no_extra_file_is_no_extra_check(self):
        self.validate.run_extra_checks()

    def test_a_clean_extra_check_passes(self):
        self.extra("def check(root):\n    return []\n")
        self.validate.run_extra_checks()

    def test_a_problem_of_the_extra_check_fails_the_validation_with_its_words(self):
        self.extra("def check(root):\n    return ['the catalogue is out of date', 'a second problem']\n")
        import contextlib
        import io

        captured = io.StringIO()
        with contextlib.redirect_stderr(captured), self.assertRaises(SystemExit):
            self.validate.run_extra_checks()
        self.assertIn("the catalogue is out of date; a second problem", captured.getvalue())
        self.assertIn("CI_VALIDATION=FAIL", captured.getvalue())

    def test_an_extra_file_without_check_is_refused(self):
        self.extra("x = 1\n")
        with self.assertRaises(SystemExit):
            self.validate.run_extra_checks()

    def test_the_extra_check_receives_the_repository_root(self):
        self.extra("def check(root):\n    return [] if (root / 'tools').is_dir() else ['no tools folder']\n")
        self.validate.run_extra_checks()

    def test_the_canonical_build_test_names_the_extra_steps_hook(self):
        text = (SDK / "tools" / "canonical" / "build_test.py").read_text(encoding="utf-8")
        self.assertIn('ROOT / "tools" / "extra_build_steps.py"', text)
        self.assertLess(text.index("extra_build_steps.py"), text.index("BUILD_TEST=PASS"))


class VersionProseLabelTests(unittest.TestCase):
    """A README line that names the status in French or Japanese is held to the real version like the others."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        sys.path.insert(0, str(SDK / "tools"))
        self.addCleanup(sys.path.remove, str(SDK / "tools"))
        self.validate = _load("canonical_ci_validate_labels", SDK / "tools" / "canonical" / "ci_validate.py")
        self.validate.ROOT = self.root

    def readme_says(self, line):
        for name in self.validate.REQUIRED_DOCUMENTS:
            if name.startswith("README"):
                (self.root / name).write_text("# Demo\n\n" + line + "\n", encoding="utf-8")
        import contextlib
        import io

        captured = io.StringIO()
        with contextlib.redirect_stderr(captured):
            try:
                self.validate.validate_readme_version_prose({"name": "HYDRA-UMC-DEMO", "version": "0.1.8"})
            except SystemExit:
                return captured.getvalue()
        return ""

    def test_the_labels_of_every_language_are_there(self):
        for label in ("Statut :", "Statut:", "状態:", "状態：", "État :", "ステータス", "Estado:", "Stato:", "状态："):
            self.assertIn(label, self.validate.VERSION_PROSE_LABELS)

    def test_a_stale_french_or_japanese_status_line_fails(self):
        self.assertIn("0.1.1", self.readme_says("Statut : v0.1.1 (fonctionnel)"))
        self.assertIn("0.1.1", self.readme_says("状態: v0.1.1(機能的)"))
        self.assertIn("0.1.1", self.readme_says("状態：v0.1.1"))

    def test_the_current_version_passes(self):
        self.assertEqual(self.readme_says("Statut : v0.1.8"), "")
        self.assertEqual(self.readme_says("状態: v0.1.8"), "")


class SharedChecksOfTheValidatorTests(unittest.TestCase):
    """Test counts in the notes, the note under the CHANGELOG heading of the version, the glance check."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.workspace = Path(self._tmp.name)
        sys.path.insert(0, str(SDK / "tools"))
        self.addCleanup(sys.path.remove, str(SDK / "tools"))
        self.validate = _load("canonical_ci_validate_shared", SDK / "tools" / "canonical" / "ci_validate.py")

    def test_a_hand_written_test_count_in_the_notes_is_refused(self):
        for notes in ("Done. 70 Vitest and 11 unittest tests.", "adds 32 direct unit tests", "tests: 142", "142 passing", "1,204 tests"):
            self.assertTrue(self.validate.check_notes_have_no_test_counts({"notes": notes}), notes)

    def test_notes_without_a_count_pass(self):
        for notes in ("The tests use net/http/httptest.", "Exit 1. The tests cover it.", "v0.6.9: POST adds 2 routes", "", "test harness"):
            self.assertEqual(self.validate.check_notes_have_no_test_counts({"notes": notes}), [], notes)
        self.assertEqual(self.validate.check_notes_have_no_test_counts({}), [])

    CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n- later\n\n## [0.2.0] - x\n\n### Added\n\n- a thing\n\n## [0.1.0]\n\n- first\n"

    def test_the_section_of_a_version_is_found(self):
        section = self.validate.changelog_version_section(self.CHANGELOG, "0.2.0")
        self.assertIn("a thing", section)
        self.assertNotIn("first", section)
        self.assertIsNone(self.validate.changelog_version_section(self.CHANGELOG, "9.9.9"))

    def test_a_heading_with_a_note_passes(self):
        self.assertEqual(self.validate.check_changelog_note(self.CHANGELOG, "0.2.0", {}), [])

    def test_a_heading_without_a_note_is_refused(self):
        empty = "# Changelog\n\n## [0.2.0] - x\n\n### Added\n\n## [0.1.0]\n\n- first\n"
        self.assertIn("no note", self.validate.check_changelog_note(empty, "0.2.0", {})[0])

    def test_a_missing_heading_is_refused(self):
        self.assertIn("no heading", self.validate.check_changelog_note(self.CHANGELOG, "0.3.0", {})[0])

    def test_a_tag_build_needs_the_tag_to_name_the_version(self):
        ok = {"GITHUB_REF_TYPE": "tag", "GITHUB_REF": "refs/tags/v0.2.0"}
        self.assertEqual(self.validate.check_changelog_note(self.CHANGELOG, "0.2.0", ok), [])
        bad = {"GITHUB_REF_TYPE": "tag", "GITHUB_REF": "refs/tags/v0.1.0"}
        self.assertIn("does not name", self.validate.check_changelog_note(self.CHANGELOG, "0.2.0", bad)[0])
        branch = {"GITHUB_REF_TYPE": "branch", "GITHUB_REF": "refs/heads/main"}
        self.assertEqual(self.validate.check_changelog_note(self.CHANGELOG, "0.2.0", branch), [])

    def fake_docs(self, script_body: str, listed: tuple[str, ...]) -> Path:
        docs = self.workspace / "HYDRA-UMC-DOCS"
        (docs / "tools").mkdir(parents=True)
        (docs / "data").mkdir()
        (docs / "tools" / "make_glance.py").write_text(script_body, encoding="utf-8")
        (docs / "data" / "glance.json").write_text(json.dumps({"repos": {name: {} for name in listed}}), encoding="utf-8")
        return docs

    def test_no_documentation_checkout_means_no_glance_check(self):
        repo = self.workspace / "HYDRA-UMC-A"
        repo.mkdir()
        self.assertEqual(self.validate.check_glance(repo, {}), [])

    def test_a_repository_that_the_glance_data_does_not_list_is_skipped(self):
        self.fake_docs("import sys\nsys.exit(1)\n", ("HYDRA-UMC-B",))
        repo = self.workspace / "HYDRA-UMC-A"
        repo.mkdir()
        self.assertEqual(self.validate.check_glance(repo, {}), [])

    def test_a_failing_glance_check_is_reported_and_a_passing_one_is_not(self):
        self.fake_docs("import sys\nprint('x/README.md: the section is stale', file=sys.stderr)\nsys.exit(1)\n", ("HYDRA-UMC-A",))
        repo = self.workspace / "HYDRA-UMC-A"
        repo.mkdir()
        problems = self.validate.check_glance(repo, {})
        self.assertEqual(len(problems), 1)
        self.assertIn("stale", problems[0])
        (self.workspace / "HYDRA-UMC-DOCS" / "tools" / "make_glance.py").write_text(
            "import sys\nassert '--repo' in sys.argv and 'HYDRA-UMC-A' in sys.argv\n", encoding="utf-8")
        self.assertEqual(self.validate.check_glance(repo, {}), [])

    def test_the_documentation_folder_can_be_named_by_the_environment(self):
        elsewhere = self.workspace / "elsewhere"
        elsewhere.mkdir()
        docs = self.fake_docs("import sys\nsys.exit(1)\n", ("HYDRA-UMC-A",))
        docs.rename(elsewhere / "docs")
        repo = self.workspace / "HYDRA-UMC-A"
        repo.mkdir()
        self.assertEqual(len(self.validate.check_glance(repo, {"HYDRA_UMC_DOCS_DIR": str(elsewhere / "docs")})), 1)

    def test_the_canonical_validator_runs_every_shared_check(self):
        text = (SDK / "tools" / "canonical" / "ci_validate.py").read_text(encoding="utf-8")
        for call in ("check_notes_have_no_test_counts(manifest)", "check_changelog_note(changelog", "check_glance(ROOT)", "run_extra_checks()", "_universal_readme_ci(ROOT)"):
            self.assertIn(call, text)
        self.assertLess(text.index("check_glance(ROOT)"), text.rindex("run_extra_checks()"))


class PerRepositoryCopyTests(Workspace):
    def test_the_redaction_copies_are_checked_and_written(self):
        name = "HYDRA-UMC-OPS-AGENT"
        self.repo(name)
        self.assertEqual(len(SYNC.check_per_repository(self.workspace)), 2)
        self.assertEqual(len(SYNC.write_per_repository(self.workspace)), 2)
        self.assertEqual(SYNC.check_per_repository(self.workspace), [])
        self.assertEqual(SYNC.write_per_repository(self.workspace), [])


class LocalBuildLockTests(unittest.TestCase):
    """The canonical build test is locked for the stacks that compile: skipped with exit 2 on a plain PC, never a pass, and nothing is started."""

    def run_build_test(self, stack, **extra_env):
        import os
        import shutil
        import subprocess

        environment = {k: v for k, v in os.environ.items() if k not in ("CI", "GITHUB_ACTIONS", "ALLOW_LOCAL_BUILD")}
        environment.update(extra_env)
        environment["PATH"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "tools").mkdir()
            shutil.copy(SDK / "tools" / "canonical" / "build_test.py", repo / "tools" / "build_test.py")
            (repo / "hydra-umc.project.json").write_text(json.dumps({"name": "HYDRA-UMC-EXAMPLE", "stack": stack}), encoding="utf-8")
            (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
            return subprocess.run([sys.executable, str(repo / "tools" / "build_test.py")], capture_output=True, text=True, cwd=repo, env=environment)

    def test_every_stack_that_compiles_is_skipped_without_permission(self):
        for stack in ("rust", "go", "android", "flutter", "firmware-c"):
            result = self.run_build_test(stack)
            self.assertEqual(result.returncode, 2, stack + result.stderr)
            self.assertIn("BUILD_TEST=SKIPPED", result.stdout)
            self.assertNotIn("BUILD_TEST=PASS", result.stdout)

    def test_the_permission_lets_the_build_start(self):
        for extra in ({"CI": "true"}, {"GITHUB_ACTIONS": "true"}, {"ALLOW_LOCAL_BUILD": "1"}):
            result = self.run_build_test("rust", **extra)
            self.assertNotEqual(result.returncode, 2)   # cargo is not on the empty PATH: a failure, not a skip
            self.assertNotIn("BUILD_TEST=SKIPPED", result.stdout)

    def test_a_python_stack_is_not_locked(self):
        result = self.run_build_test("python")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("BUILD_TEST=PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
