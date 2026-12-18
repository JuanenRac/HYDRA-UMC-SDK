# =============================================================================
# HYDRA-UMC-SDK - Authenticated order to reset the operator PIN of the display
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The order that tells the display of the H757 to forget the operator PIN, and the rule that decides whether the display obeys it.

The order travels from the server to the display over the link of the Jetson (the display asks, the Jetson answers with the order). Nothing on the way is trusted: the display
checks the order itself with a key it shares only with the server. An order is `op` (1 byte), `counter` (4 bytes, little endian) and `mac` (32 bytes).

What is authenticated: `HMAC-SHA256(key, TAG || op || counter)`, `TAG` being the bytes `hydra-umc/operator-pin-order/1`. The key is exactly 32 bytes and never travels.

When the display obeys (`check_order`): it is switched on (`enabled`), it holds a key, `op` is known (`OP_RESET`), `counter` is between 1 and 2**32 - 1, the MAC is right and
`counter` is greater than the greatest counter it ever obeyed (`last_counter`, kept by the display across restarts), so an order cannot be replayed. A check that fails changes
nothing. The display answers the order with a result (`RESULT_*`) in a frame of 5 bytes: `counter` and `result`.

Who may give the order is decided before it is signed, by the server, and not here: an administrator, a code of the one-time-password app and the proof of a recent sign-in
(`POST /api/admin/operator-pin/reset`), all off while `operatorPin.enabled` is off. This module is the reference of the bytes; `conformance/fixtures/v1/operator-pin-order-vectors.json`
holds the cases every implementation (the server in TypeScript, the display in C) must give the same answer to. Evidence: simulator; nothing here ran on a board.
"""

from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass

TAG = b"hydra-umc/operator-pin-order/1"
KEY_BYTES = 32
MAC_BYTES = 32
OP_RESET = 1
OPS = (OP_RESET,)
COUNTER_MAX = 0xFFFFFFFF
ORDER_FORMAT = "<BI32s"
RESULT_FORMAT = "<IB"

RESULT_APPLIED = 0
RESULT_BAD_MAC = 1
RESULT_REPLAY = 2
RESULT_WRITE_FAILED = 3
RESULT_DISABLED = 4
RESULT_BAD_ORDER = 5
RESULTS = {
    RESULT_APPLIED: "applied",
    RESULT_BAD_MAC: "bad_mac",
    RESULT_REPLAY: "replay",
    RESULT_WRITE_FAILED: "write_failed",
    RESULT_DISABLED: "disabled",
    RESULT_BAD_ORDER: "bad_order",
}


def order_message(op: int, counter: int) -> bytes:
    """The bytes the MAC covers."""
    return TAG + struct.pack("<BI", op, counter)


def order_mac(key: bytes, op: int, counter: int) -> bytes:
    if len(key) != KEY_BYTES:
        raise ValueError("the key of the order is %d bytes" % KEY_BYTES)
    return hmac.new(key, order_message(op, counter), hashlib.sha256).digest()


def encode_order(key: bytes, op: int, counter: int) -> bytes:
    """The 37 bytes of an order, signed."""
    if op not in OPS or not 1 <= counter <= COUNTER_MAX:
        raise ValueError("an order has a known op and a counter from 1 to 2**32 - 1")
    return struct.pack(ORDER_FORMAT, op, counter, order_mac(key, op, counter))


def decode_order(payload: bytes) -> tuple[int, int, bytes] | None:
    """(op, counter, mac) of a payload of the right length, else None. Nothing is believed yet: `check_order` decides."""
    if len(payload) != struct.calcsize(ORDER_FORMAT):
        return None
    return struct.unpack(ORDER_FORMAT, payload)


def encode_result(counter: int, result: int) -> bytes:
    return struct.pack(RESULT_FORMAT, counter, result)


def decode_result(payload: bytes) -> tuple[int, int] | None:
    if len(payload) != struct.calcsize(RESULT_FORMAT):
        return None
    counter, result = struct.unpack(RESULT_FORMAT, payload)
    return (counter, result) if result in RESULTS else None


@dataclass(frozen=True)
class OrderVerdict:
    obey: bool
    result: int  # RESULT_APPLIED when obey, else the reason

    @property
    def code(self) -> str:
        return RESULTS[self.result]


def check_order(key: bytes | None, enabled: bool, last_counter: int, op: int, counter: int, mac: bytes) -> OrderVerdict:
    """Whether the display obeys. The order of the checks is part of the rule: a display that is off or holds no key says `disabled` before it looks at anything else."""
    if not enabled or key is None or len(key) != KEY_BYTES:
        return OrderVerdict(False, RESULT_DISABLED)
    if op not in OPS or not 1 <= counter <= COUNTER_MAX:
        return OrderVerdict(False, RESULT_BAD_ORDER)
    if not hmac.compare_digest(order_mac(key, op, counter), mac):
        return OrderVerdict(False, RESULT_BAD_MAC)
    if counter <= last_counter:
        return OrderVerdict(False, RESULT_REPLAY)
    return OrderVerdict(True, RESULT_APPLIED)
