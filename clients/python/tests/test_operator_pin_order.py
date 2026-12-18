# =============================================================================
# HYDRA-UMC-SDK - Operator PIN order tests
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================

from __future__ import annotations

import hashlib
import hmac
import json
import unittest

from hydra_umc_sdk.operator_pin_order import (
    COUNTER_MAX,
    OP_RESET,
    RESULT_APPLIED,
    RESULT_BAD_MAC,
    RESULT_BAD_ORDER,
    RESULT_DISABLED,
    RESULT_REPLAY,
    TAG,
    check_order,
    decode_order,
    decode_result,
    encode_order,
    encode_result,
    order_mac,
)
from operator_pin_order_vectors import KEY, OUT, render


class OrderBytesTest(unittest.TestCase):
    def test_the_mac_is_the_hmac_of_the_tag_the_op_and_the_counter(self) -> None:
        expected = hmac.new(KEY, TAG + bytes([1]) + (7).to_bytes(4, "little"), hashlib.sha256).digest()
        self.assertEqual(order_mac(KEY, OP_RESET, 7), expected)

    def test_an_order_round_trips(self) -> None:
        order = encode_order(KEY, OP_RESET, 42)
        self.assertEqual(len(order), 37)
        self.assertEqual(decode_order(order), (OP_RESET, 42, order_mac(KEY, OP_RESET, 42)))
        self.assertIsNone(decode_order(order[:-1]))
        self.assertIsNone(decode_order(order + b"\x00"))

    def test_an_order_is_not_made_with_a_wrong_key_op_or_counter(self) -> None:
        with self.assertRaises(ValueError):
            order_mac(b"short", OP_RESET, 1)
        for op, counter in ((2, 1), (OP_RESET, 0), (OP_RESET, COUNTER_MAX + 1)):
            with self.assertRaises(ValueError):
                encode_order(KEY, op, counter)

    def test_a_result_round_trips_and_an_unknown_one_is_refused(self) -> None:
        self.assertEqual(decode_result(encode_result(9, RESULT_APPLIED)), (9, RESULT_APPLIED))
        self.assertIsNone(decode_result(encode_result(9, 77)))
        self.assertIsNone(decode_result(b"\x00" * 4))


class RuleTest(unittest.TestCase):
    def test_an_order_in_time_is_obeyed_and_any_changed_byte_is_not(self) -> None:
        order = encode_order(KEY, OP_RESET, 5)
        op, counter, mac = decode_order(order)  # type: ignore[misc]
        self.assertTrue(check_order(KEY, True, 4, op, counter, mac).obey)
        for index in range(len(mac)):
            damaged = bytearray(mac)
            damaged[index] ^= 0x01
            self.assertEqual(check_order(KEY, True, 4, op, counter, bytes(damaged)).result, RESULT_BAD_MAC, index)

    def test_a_replay_and_an_older_order_are_refused(self) -> None:
        mac = order_mac(KEY, OP_RESET, 5)
        self.assertEqual(check_order(KEY, True, 5, OP_RESET, 5, mac).result, RESULT_REPLAY)
        self.assertEqual(check_order(KEY, True, 9, OP_RESET, 5, mac).result, RESULT_REPLAY)

    def test_off_or_without_a_key_says_disabled_before_anything_else(self) -> None:
        self.assertEqual(check_order(KEY, False, 0, OP_RESET, 5, bytes(32)).result, RESULT_DISABLED)
        self.assertEqual(check_order(None, True, 0, OP_RESET, 5, bytes(32)).result, RESULT_DISABLED)
        self.assertEqual(check_order(b"x" * 31, True, 0, OP_RESET, 5, bytes(32)).result, RESULT_DISABLED)

    def test_an_unknown_op_or_a_counter_out_of_range_is_a_bad_order(self) -> None:
        self.assertEqual(check_order(KEY, True, 0, 2, 5, bytes(32)).result, RESULT_BAD_ORDER)
        self.assertEqual(check_order(KEY, True, 0, OP_RESET, 0, bytes(32)).result, RESULT_BAD_ORDER)
        self.assertEqual(check_order(KEY, True, 0, OP_RESET, COUNTER_MAX + 1, bytes(32)).result, RESULT_BAD_ORDER)


class VectorsTest(unittest.TestCase):
    def test_the_vectors_file_is_what_the_generator_produces(self) -> None:
        self.assertEqual(OUT.read_text(encoding="utf-8"), render())

    def test_every_vector_gives_its_answer(self) -> None:
        document = json.loads(OUT.read_text(encoding="utf-8"))
        self.assertEqual(bytes.fromhex(document["key"]), KEY)
        for case in document["cases"]:
            key = KEY if case["has_key"] else None
            verdict = check_order(key, case["enabled"], case["last_counter"], case["op"], case["counter"], bytes.fromhex(case["mac"]))
            self.assertEqual((verdict.obey, verdict.result, verdict.code), (case["obey"], case["result"], case["code"]), case["name"])


if __name__ == "__main__":
    unittest.main()
