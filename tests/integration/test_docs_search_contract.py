# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The documentation search of the server contract (`GET /api/docs/search`): the route, its query, its status codes and the closed shape of its answer."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FULL = json.loads((ROOT / "contracts" / "openapi" / "v1" / "server.full.openapi.json").read_text(encoding="utf-8"))
ANSWERS = json.loads((ROOT / "conformance" / "app-fixtures" / "v1" / "server-answers.json").read_text(encoding="utf-8"))
SHAPES = FULL["components"]["schemas"]
OPERATION = FULL["paths"]["/api/docs/search"]["get"]


class DocsSearchRouteTests(unittest.TestCase):
    def test_is_a_read_only_route_for_a_signed_in_account(self):
        self.assertEqual(set(FULL["paths"]["/api/docs/search"]), {"get"})
        self.assertEqual(OPERATION["x-access"], "user")
        self.assertIn("bearerAuth", json.dumps(OPERATION.get("security", FULL.get("security", []))))

    def test_declares_the_question_as_required_and_the_number_of_sections_as_optional(self):
        query = {p["name"]: p for p in OPERATION["parameters"] if p["in"] == "query"}
        self.assertEqual(sorted(query), ["q", "top_k"])
        self.assertTrue(query["q"]["required"])
        self.assertFalse(query["top_k"]["required"])

    def test_declares_exactly_the_status_codes_the_relay_answers(self):
        self.assertEqual(sorted(OPERATION["responses"]), ["200", "400", "404", "502", "503"])
        ok = OPERATION["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertEqual(ok["$ref"], "#/components/schemas/DocsAnswer")
        for status in ("400", "404", "502", "503"):
            self.assertEqual(OPERATION["responses"][status]["content"]["application/json"]["schema"]["$ref"], "#/components/schemas/Error")

    def test_the_answer_says_whether_it_is_answerable_and_never_holds_a_path_of_the_server(self):
        answer = SHAPES["DocsAnswer"]
        self.assertEqual(sorted(answer["required"]), ["answerable", "question", "results"])
        passage = SHAPES["DocsPassage"]
        self.assertEqual(sorted(passage["required"]), ["citation", "coverage", "heading", "score", "source", "text"])
        self.assertNotIn("path", passage["properties"])
        self.assertNotIn("sha256", passage["properties"], "the hash is in the citation, not a second field")
        self.assertIn("with no folder", passage["properties"]["source"]["description"])

    def test_the_corpus_is_optional_and_says_when_the_bundle_is_not_signed(self):
        self.assertNotIn("corpus", SHAPES["DocsAnswer"]["required"])
        corpus = SHAPES["DocsCorpus"]
        self.assertEqual(corpus["required"], ["signed"])
        self.assertEqual(corpus["properties"]["signed"]["type"], "boolean")
        self.assertIn("null", corpus["properties"]["release"]["type"])

    def test_the_recorded_answers_replay_the_shape_in_the_smallest_and_the_fullest_form(self):
        recorded = ANSWERS["routes"]["GET /api/docs/search"]["200"]
        self.assertEqual(recorded["minimal"], {"question": "sample", "answerable": False, "results": []})
        self.assertEqual(recorded["full"]["results"][0]["citation"], "sample")
        self.assertIn("answer", recorded["full"]["results"][0])
        self.assertIn("corpus", recorded["full"])

    def test_the_generated_clients_carry_the_route(self):
        for name in ("hydra-routes.ts", "HydraRoutes.kt", "hydra_routes.dart", "hydra-routes.json"):
            self.assertIn("/api/docs/search", (ROOT / "generated" / name).read_text(encoding="utf-8"), name)
        for name in ("hydra-server-client.ts", "HydraServerClient.kt", "hydra_server_client.dart"):
            self.assertIn("DocsAnswer", (ROOT / "generated" / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
