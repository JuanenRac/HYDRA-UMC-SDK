# =============================================================================
# HYDRA-UMC-SDK - Conformance vectors of the operator PIN order (generator)
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Builds conformance/fixtures/v1/operator-pin-order-vectors.json. HMAC is deterministic, so the file is reproducible: the test compares it with this output.
The key is a TEST key written here on purpose; it is not, and never becomes, a real one. Run `py -3 operator_pin_order_vectors.py --write` after changing a case."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from hydra_umc_sdk.operator_pin_order import OP_RESET, RESULTS, TAG, check_order, order_mac

OUT = Path(__file__).resolve().parents[3] / "conformance" / "fixtures" / "v1" / "operator-pin-order-vectors.json"
KEY = bytes(range(1, 33))


def _case(name: str, *, enabled: bool = True, key: bytes | None = KEY, last: int = 0, op: int = OP_RESET, counter: int = 1, mac: bytes | None = None) -> dict:
    if mac is None:
        mac = order_mac(KEY, op if op == OP_RESET else OP_RESET, counter if 1 <= counter <= 0xFFFFFFFF else 1)
    verdict = check_order(key, enabled, last, op, counter, mac)
    return {
        "name": name,
        "enabled": enabled,
        "has_key": key is not None,
        "last_counter": last,
        "op": op,
        "counter": counter,
        "mac": mac.hex(),
        "obey": verdict.obey,
        "result": verdict.result,
        "code": verdict.code,
    }


def render() -> str:
    flipped = bytearray(order_mac(KEY, OP_RESET, 7))
    flipped[31] ^= 0x01
    cases = [
        _case("first order is obeyed", counter=1),
        _case("a newer order is obeyed", last=6, counter=7, mac=order_mac(KEY, OP_RESET, 7)),
        _case("the largest counter is obeyed", last=0xFFFFFFFE, counter=0xFFFFFFFF, mac=order_mac(KEY, OP_RESET, 0xFFFFFFFF)),
        _case("a replay of the last order is refused", last=7, counter=7, mac=order_mac(KEY, OP_RESET, 7)),
        _case("an older order is refused", last=9, counter=7, mac=order_mac(KEY, OP_RESET, 7)),
        _case("one bit of the mac changed", last=6, counter=7, mac=bytes(flipped)),
        _case("a mac made for another counter", last=0, counter=8, mac=order_mac(KEY, OP_RESET, 7)),
        _case("a mac of another key", last=0, counter=7, mac=order_mac(bytes(32), OP_RESET, 7)),
        _case("a counter of zero", counter=0, mac=bytes(32)),
        _case("an operation nobody knows", op=2, counter=7, mac=bytes(32)),
        _case("switched off says disabled first", enabled=False, counter=7, mac=bytes(32)),
        _case("no key says disabled", key=None, counter=7, mac=bytes(32)),
    ]
    document = {
        "about": "Conformance vectors of the operator PIN order (hydra_umc_sdk.operator_pin_order). Test key only. An implementation in any language must give the same obey and result for every case.",
        "tag": TAG.decode("ascii"),
        "key": KEY.hex(),
        "op_reset": OP_RESET,
        "results": {str(code): name for code, name in RESULTS.items()},
        "macs": {str(n): order_mac(KEY, OP_RESET, n).hex() for n in (1, 7, 0xFFFFFFFF)},
        "cases": cases,
    }
    return json.dumps(document, indent=2, sort_keys=False) + "\n"


if __name__ == "__main__":
    if "--write" in sys.argv:
        OUT.write_text(render(), encoding="utf-8", newline="\n")
        print("wrote", OUT)
    else:
        print(render(), end="")
