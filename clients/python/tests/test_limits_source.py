import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "clients" / "python" / "src"))

from hydra_umc_sdk.validation import ContractValidationError, validate  # noqa: E402

DOCUMENT = json.loads((ROOT / "contracts" / "kinematics.json").read_text(encoding="utf-8"))


class LimitsSourceTests(unittest.TestCase):
    def test_the_generic_range_is_always_marked_placeholder(self):
        for name, model in DOCUMENT["models"].items():
            with self.subTest(name):
                generic = all(list(limit) == [-180, 180] for limit in model["limits"].values())
                self.assertEqual(model["limitsSource"] == "placeholder", generic)

    def test_an_unknown_source_is_refused(self):
        name, model = next(iter(DOCUMENT["models"].items()))
        with self.assertRaises(ContractValidationError):
            validate("Kinematics", {"schema_version": "1.0", "models": {name: {**model, "limitsSource": "guessed"}}})


if __name__ == "__main__":
    unittest.main()
