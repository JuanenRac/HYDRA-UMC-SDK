"""A sync tool looks only at the folder it is told to, and an empty folder is not a pass."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[3] / "tools"


def load(name: str):
    sys.path.insert(0, str(TOOLS))
    try:
        spec = importlib.util.spec_from_file_location(f"{name}_ws", TOOLS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(TOOLS))


class EmptyFolderTest(unittest.TestCase):
    def test_every_check_of_an_empty_folder_fails_and_says_why(self) -> None:
        runs = (
            ("sync_doc_policy", []),
            ("sync_readme_parity", []),
            ("sync_version_tools", []),
            ("sync_script_banners", []),
            ("sync_repo_tools", []),
            ("pin_sdk", ["--tag", "v0.0.1"]),
        )
        with tempfile.TemporaryDirectory() as folder:
            for name, extra in runs:
                with self.subTest(tool=name):
                    module = load(name)
                    out = io.StringIO()
                    arguments = ["--check", "--workspace", folder, *extra]
                    with contextlib.redirect_stdout(out), mock.patch.object(sys, "argv", [name, *arguments]):
                        status = module.main(arguments)
                    self.assertEqual(status, 1, out.getvalue())
                    self.assertIn("nothing was checked", out.getvalue())


if __name__ == "__main__":
    unittest.main()
