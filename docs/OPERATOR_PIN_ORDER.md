# The order to reset the operator PIN

The display of the H757 keeps the operator PIN only as a salted hash. Forgetting it from afar is an order that the server signs, the Jetson relays and the display checks by itself. The reference is `hydra_umc_sdk.operator_pin_order`; the language-neutral cases are `conformance/fixtures/v1/operator-pin-order-vectors.json`: an implementation in any language (the server in TypeScript, the display in C) must give the same `obey` and `result` for every case.

## The bytes

An order is 37 bytes, little endian: `op` (1 byte, `1` = reset), `counter` (4 bytes) and `mac` (32 bytes). The MAC is `HMAC-SHA256(key, TAG || op || counter)` with `TAG = "hydra-umc/operator-pin-order/1"`; the key is exactly 32 bytes, is shared only by the server and the display, and never travels. The display answers with a result of 5 bytes: the `counter` and one of `0` applied, `1` bad_mac, `2` replay, `3` write_failed, `4` disabled, `5` bad_order.

## When the display obeys

In this order: it is switched on and holds a key (otherwise `disabled`, whatever else is wrong); `op` is known and `counter` is from 1 to 2^32 - 1 (otherwise `bad_order`); the MAC is right (otherwise `bad_mac`); and `counter` is greater than the greatest counter it ever obeyed (otherwise `replay`). A check that fails changes nothing, and the display keeps the greatest counter across restarts.

## Who may give the order

The server decides before it signs: an administrator, a code of the one-time-password app of that account, the proof of a recent sign-in and `confirm: true`, on `POST /api/admin/operator-pin/reset`. `GET /api/admin/operator-pin` says whether the feature is on, whether the server holds the key, the order that waits and the last result. Everything is off by default: while `operatorPin.enabled` is off both routes answer 404 and the display refuses every order.

Evidence: simulator. The check on a board with a real Jetson is pending.
