# =============================================================================
# HYDRA-UMC-SDK - The MQTT transport every command/state bridge shares
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""What the CNC, laser, OpenPnP, 3D-printer and ROS 2 bridges each used to carry their own copy of, once.

A bridge listens on `hydra/bridges/<name>/cmd/#`, answers on `.../<verb>/result`, keeps a retained `.../state` and announces itself on a retained `.../availability`
topic ("online" once connected; "offline" is the Last Will the broker publishes if the link dies). The parts that are the same for all of them live here:

* `MqttPublish`: one message a bridge wants published (topic, payload, retained, QoS 0 by default).
* `connect_with_retry`: the first connect is retried on `OSError` (a systemd unit may start before the broker listens); a TLS failure is never retried.
* `MessageDispatcher`: takes the messages off the network thread. Ordinary commands run one at a time, in order, on one lane; the stop verbs run on a second lane, so a stop never
  waits behind a slow status query. A retained delivery is a replay by the broker and is never treated as a request.
* `open_bridge_client`: builds the paho client (credentials and TLS from `hydra_umc_sdk.mqtt_connection`), sets the Last Will, subscribes and announces "online" after every
  (re)connect, and connects with retry. The bridge-specific part (what each topic means) stays in the bridge.

The paho client is imported lazily and can be passed in, so every line here is testable without a broker or paho installed.
"""

from __future__ import annotations

import json
import logging
import os
import random
import ssl
import threading
import time
from collections import deque
from dataclasses import dataclass
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable, Optional, Protocol

from .bridge_contract import is_abort_phase
from .mqtt_connection import apply_connection_settings, settings_from_env

_LOG = logging.getLogger(__name__)


class MqttPublish:
    """One message a bridge wants published (QoS 0 unless the bridge asks for 1 or 2)."""

    __slots__ = ("topic", "payload", "retain", "qos")

    def __init__(self, topic: str, payload: str, retain: bool = False, qos: int = 0) -> None:
        if type(qos) is not int or qos not in (0, 1, 2):
            raise ValueError(f"qos must be 0, 1 or 2, not {qos!r}")
        self.topic = topic
        self.payload = payload
        self.retain = retain
        self.qos = qos

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, MqttPublish)
            and (self.topic, self.payload, self.retain, self.qos) == (other.topic, other.payload, other.retain, other.qos)
        )

    def __hash__(self) -> int:
        return hash((self.topic, self.payload, self.retain, self.qos))

    def __repr__(self) -> str:
        return f"MqttPublish(topic={self.topic!r}, payload={self.payload!r}, retain={self.retain!r}, qos={self.qos!r})"


_TRUE = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class BridgeHardening:
    """The opt-in limits of the transport of one bridge, read from its environment (the file the service unit loads).

    Off by default: with `enabled` false `dispatcher_kwargs()` and `connect_kwargs()` are empty and the bridge behaves exactly as it did before. With it on:

    * `max_queue`: the most commands that may wait behind the running one (the OLDEST waiting one is dropped and counted; the stop lane is never bounded);
    * `max_payload_bytes`: a payload bigger than this is refused before it is queued (None: the bridge keeps its own cap; stop verbs are exempt);
    * `connect_backoff_factor`, `connect_max_delay_seconds`, `connect_jitter`: an exponential wait with jitter between the retries of the first connect, instead of a fixed one.
    """

    enabled: bool = False
    max_queue: int = 64
    max_payload_bytes: Optional[int] = None
    connect_backoff_factor: float = 2.0
    connect_max_delay_seconds: float = 30.0
    connect_jitter: float = 0.25

    def __post_init__(self) -> None:
        if type(self.max_queue) is not int or self.max_queue < 1:
            raise ValueError("max_queue must be a whole number of 1 or more")
        if self.max_payload_bytes is not None and (type(self.max_payload_bytes) is not int or self.max_payload_bytes < 1):
            raise ValueError("max_payload_bytes must be a whole number of 1 or more, or None")
        if not isinstance(self.connect_backoff_factor, (int, float)) or isinstance(self.connect_backoff_factor, bool) or not 1.0 <= self.connect_backoff_factor <= 10.0:
            raise ValueError("connect_backoff_factor must be a number from 1 to 10")
        if not isinstance(self.connect_max_delay_seconds, (int, float)) or isinstance(self.connect_max_delay_seconds, bool) or not 0 < self.connect_max_delay_seconds <= 3600:
            raise ValueError("connect_max_delay_seconds must be a number above 0 and up to 3600")
        if not isinstance(self.connect_jitter, (int, float)) or isinstance(self.connect_jitter, bool) or not 0.0 <= self.connect_jitter <= 1.0:
            raise ValueError("connect_jitter must be a number from 0 to 1")

    def dispatcher_kwargs(self) -> dict[str, int]:
        """The keyword arguments for `MessageDispatcher(...)`: none when the switch is off."""
        if not self.enabled:
            return {}
        out = {"max_queue": self.max_queue}
        if self.max_payload_bytes is not None:
            out["max_payload_bytes"] = self.max_payload_bytes
        return out

    def connect_kwargs(self) -> dict[str, float]:
        """The keyword arguments for `open_bridge_client(...)`: none when the switch is off."""
        if not self.enabled:
            return {}
        return {
            "connect_backoff_factor": float(self.connect_backoff_factor),
            "connect_max_delay_seconds": float(self.connect_max_delay_seconds),
            "connect_jitter": float(self.connect_jitter),
        }


def hardening_from_environment(name: str, environ: Optional[dict[str, str]] = None) -> BridgeHardening:
    """`HYDRA_UMC_<name>_HARDENED` (1 switches it on) and, to tune it, `..._MAX_QUEUE`, `..._MAX_PAYLOAD_BYTES`, `..._CONNECT_BACKOFF_FACTOR`, `..._CONNECT_MAX_DELAY_SECONDS` and
    `..._CONNECT_JITTER`. A value that is not a valid number raises `ValueError` naming the variable: a misspelt limit must not be taken for no limit. With the switch off the
    other variables are not even read."""
    env = os.environ if environ is None else environ
    base = f"HYDRA_UMC_{name}_"
    if env.get(base + "HARDENED", "").strip().lower() not in _TRUE:
        return BridgeHardening()
    defaults = BridgeHardening(enabled=True)

    def number(suffix: str, default: float, kind: type) -> float:
        raw = env.get(base + suffix, "").strip()
        if raw == "":
            return default
        try:
            return kind(raw)
        except ValueError as error:
            raise ValueError(f"{base}{suffix} must be a number, not {raw!r}") from error

    payload = env.get(base + "MAX_PAYLOAD_BYTES", "").strip()
    try:
        return BridgeHardening(
            enabled=True,
            max_queue=int(number("MAX_QUEUE", defaults.max_queue, int)),
            max_payload_bytes=int(payload) if payload else None,
            connect_backoff_factor=number("CONNECT_BACKOFF_FACTOR", defaults.connect_backoff_factor, float),
            connect_max_delay_seconds=number("CONNECT_MAX_DELAY_SECONDS", defaults.connect_max_delay_seconds, float),
            connect_jitter=number("CONNECT_JITTER", defaults.connect_jitter, float),
        )
    except ValueError as error:
        raise ValueError(f"{base}...: {error}") from error


class MessageHandler(Protocol):
    """What the dispatcher needs of a bridge."""

    def handle_message(self, topic: str, payload: bytes, *, retained: bool = False) -> list[MqttPublish]: ...


def connect_with_retry(
    connect: Callable[[], None],
    *,
    max_attempts: int = 5,
    retry_delay_seconds: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
    backoff_factor: float = 1.0,
    max_delay_seconds: Optional[float] = None,
    jitter: float = 0.0,
    rng: Callable[[], float] = random.random,
) -> None:
    """Retry `connect()` on OSError (what an unreachable broker raises: refused, timeout).

    Only OSError is retried; anything else is a real bug and propagates at once. A TLS error (an invalid certificate) will not get better by waiting: it gives up at
    once as well. `sleep` is injectable so a test proves the retry and the give-up without a real wait.

    By default every wait is `retry_delay_seconds`. Opt-in: a `backoff_factor` above 1 multiplies the wait after every failed attempt (`retry_delay_seconds * factor ** n`),
    `max_delay_seconds` caps it, and `jitter` (0 to 1) spreads each wait randomly by up to that fraction either way, so a fleet of bridges does not retry in step (`rng`
    returns a float in [0, 1) and is injectable).
    """
    if backoff_factor < 1:
        raise ValueError("backoff_factor must be 1 or more")
    if not 0 <= jitter <= 1:
        raise ValueError("jitter must be between 0 and 1")
    if max_delay_seconds is not None and max_delay_seconds < 0:
        raise ValueError("max_delay_seconds must not be negative")
    last_error: Optional[OSError] = None
    for attempt in range(1, max_attempts + 1):
        try:
            connect()
            return
        except ssl.SSLError as error:
            raise RuntimeError(f"the TLS handshake with the MQTT broker failed, not retrying: {error}") from error
        except OSError as error:
            last_error = error
            if attempt < max_attempts:
                delay = retry_delay_seconds * backoff_factor ** (attempt - 1)
                if max_delay_seconds is not None:
                    delay = min(delay, max_delay_seconds)
                if jitter:
                    delay = max(0.0, delay * (1 + jitter * (2 * rng() - 1)))
                sleep(delay)
    raise RuntimeError(
        f"could not reach the MQTT broker after {max_attempts} attempts "
        f"({retry_delay_seconds}s apart): {last_error}"
    ) from last_error


def is_abort_job(suffix: str, payload: bytes) -> bool:
    """True for a `cmd/job` message whose phase is ABORT: it only ever stops things, so a full queue never drops it."""
    if suffix != "cmd/job":
        return False
    try:
        body = json.loads(payload)
    except (ValueError, RecursionError):
        return False
    phase = body.get("phase") if isinstance(body, dict) else None
    return is_abort_phase(phase)


class _Lane:
    """One worker thread plus the futures that have not started yet, so the oldest can be dropped when the lane is bounded."""

    def __init__(self, thread_name_prefix: str, max_queue: Optional[int]) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=thread_name_prefix)
        self._max_queue = max_queue
        self._futures: deque[Future[None]] = deque()
        self._kept: set[Future[None]] = set()  # waiting commands that a full queue never drops
        self._jobs: set[Future[None]] = set()
        self._lock = threading.Lock()
        self.dropped = 0
        self.cancelled = 0

    def submit(self, function: Callable[..., None], *arguments: object, keep: bool = False, job: bool = False) -> None:
        with self._lock:
            future = self._executor.submit(function, *arguments)
            self._futures.append(future)
            if job:
                self._jobs.add(future)
            self._jobs = {queued for queued in self._jobs if not queued.done()}
            if keep:
                self._kept.add(future)
            self._kept = {kept for kept in self._kept if not kept.done()}
            while self._futures and self._futures[0].done():
                self._futures.popleft()
            if self._max_queue is None:
                return
            waiting = [future for future in self._futures if not future.running() and not future.done() and future not in self._kept]
            for future in waiting[: max(0, len(waiting) - self._max_queue)]:
                if future.cancel():
                    self.dropped += 1
                    self._futures.remove(future)

    def cancel_jobs(self) -> int:
        """Cancels the jobs that have not started yet and says how many."""
        with self._lock:
            cancelled = [future for future in self._futures if future in self._jobs and future.cancel()]
            for future in cancelled:
                self._futures.remove(future)
                self._jobs.discard(future)
                self._kept.discard(future)
            self.cancelled += len(cancelled)
            return len(cancelled)

    def waiting(self) -> int:
        with self._lock:
            return sum(1 for future in self._futures if not future.running() and not future.done())

    def shutdown(self, wait: bool) -> None:
        self._executor.shutdown(wait=wait)


class MessageDispatcher:
    """Takes the messages off the network thread: a status query that waits on a serial port or a service must not hold up the MQTT keep-alive, and a stop must not wait behind anything.

    Ordinary commands run one at a time, in order, on one lane. Every command named in `stop_verbs` (the topic below the prefix, for example `cmd/soft_reset`) has a lane of
    its own, so a stop that blocks does not hold the others. A `cmd/job` of phase ABORT has its own lane too: it does not wait behind the job that is running.

    `abort_cancels_queued_jobs` (on by default): when such an ABORT arrives, the `cmd/job` messages that were still waiting are cancelled, so nothing that was queued
    before the stop starts after it. They are counted in `stats()["cancelled"]` (present once it is above zero) and logged; their idempotency keys were not claimed, so the sender may send them again.

    Two limits, both off by default (no limit, which is how it always behaved):

    * `max_queue`: how many ordinary commands may wait behind the one that is running. When a new one arrives with the queue full, the OLDEST waiting command is dropped
      (the newest state of the world wins) and counted in `stats()["dropped"]`. The stop lane is never bounded or dropped: a stop must always get through.
      A waiting command that `never_drop(suffix, payload)` accepts is neither dropped nor counted against the limit; by default that is a `cmd/job` of phase ABORT.
    * `max_payload_bytes`: a payload bigger than this is refused before it is queued, logged and counted in `stats()["oversized"]`. Stop verbs are exempt.
    """

    def __init__(
        self,
        bridge: MessageHandler,
        topic_prefix: str,
        stop_verbs: frozenset[str] = frozenset(),
        *,
        max_queue: Optional[int] = None,
        max_payload_bytes: Optional[int] = None,
        never_drop: Callable[[str, bytes], bool] = is_abort_job,
        abort_cancels_queued_jobs: bool = True,
    ) -> None:
        self._never_drop = never_drop
        if max_queue is not None and (type(max_queue) is not int or max_queue < 1):
            raise ValueError("max_queue must be a whole number of 1 or more, or None for no limit")
        if max_payload_bytes is not None and (type(max_payload_bytes) is not int or max_payload_bytes < 1):
            raise ValueError("max_payload_bytes must be a whole number of 1 or more, or None for no limit")
        self._bridge = bridge
        self._prefix = topic_prefix
        self._stop_verbs = frozenset(stop_verbs)
        self._max_payload_bytes = max_payload_bytes
        self._lane = _Lane("hydra-bridge", max_queue)
        self._stop_lanes = {verb: _Lane("hydra-bridge-stop", None) for verb in self._stop_verbs}
        self._abort_lane = _Lane("hydra-bridge-abort", None)
        self._abort_cancels_queued_jobs = abort_cancels_queued_jobs
        self._oversized = 0

    def on_message(self, client: object, userdata: object, message: object) -> None:
        if bool(getattr(message, "retain", False)):
            return  # a replay by the broker, never a request
        topic = message.topic  # type: ignore[attr-defined]
        suffix = topic[len(self._prefix) :] if topic.startswith(self._prefix) else ""
        is_stop = suffix in self._stop_verbs
        payload = bytes(message.payload)  # type: ignore[attr-defined]
        if not is_stop and self._max_payload_bytes is not None and len(payload) > self._max_payload_bytes:
            self._oversized += 1
            _LOG.warning("refused %s: payload of %d bytes is over the limit of %d", topic, len(payload), self._max_payload_bytes)
            return
        if is_stop:
            self._stop_lanes[suffix].submit(self._handle, client, topic, payload)
        elif is_abort_job(suffix, payload):
            if self._abort_cancels_queued_jobs:
                cancelled = self._lane.cancel_jobs()
                if cancelled:
                    _LOG.warning("ABORT on %s: %d queued job(s) cancelled, send them again if they are still wanted", topic, cancelled)
            self._abort_lane.submit(self._handle, client, topic, payload)
        else:
            self._lane.submit(self._handle, client, topic, payload, keep=self._never_drop(suffix, payload), job=suffix == "cmd/job")

    def stats(self) -> dict[str, int]:
        """Counters since the start: commands dropped from a full queue, queued jobs cancelled by an ABORT, payloads refused as oversized, and commands waiting now."""
        counters = {"dropped": self._lane.dropped, "oversized": self._oversized, "queued": self._lane.waiting()}
        if self._lane.cancelled:
            counters["cancelled"] = self._lane.cancelled
        return counters

    def _handle(self, client: object, topic: str, payload: bytes) -> None:
        try:
            for publish in self._bridge.handle_message(topic, payload, retained=False):
                client.publish(publish.topic, publish.payload, qos=getattr(publish, "qos", 0), retain=publish.retain)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - one bad message never ends the loop
            _LOG.exception("could not answer %s", topic)

    def close(self, wait: bool = True) -> None:
        self._lane.shutdown(wait)
        self._abort_lane.shutdown(wait)
        for lane in self._stop_lanes.values():
            lane.shutdown(wait)


def open_bridge_client(
    host: str,
    port: int,
    *,
    client_id: str,
    topic_prefix: str,
    dispatcher: MessageDispatcher,
    username: Optional[str] = None,
    password: Optional[str] = None,
    max_connect_attempts: int = 5,
    connect_retry_delay_seconds: float = 2.0,
    connect_backoff_factor: float = 1.0,
    connect_max_delay_seconds: Optional[float] = None,
    connect_jitter: float = 0.0,
    reconnect_min_delay_seconds: float = 1,
    reconnect_max_delay_seconds: float = 30,
    mqtt_module: object = None,
    on_connected: Optional[Callable[[object], None]] = None,
    health: Optional[object] = None,
) -> object:
    """Build the paho client of a bridge and connect it (the caller then runs `client.loop_forever()` or `loop_start()`).

    * the credentials and the TLS of the service's environment (`HYDRA_MQTT_*`), unless `username` is given explicitly;
    * the Last Will: the retained `availability` topic turns "offline" if the link dies;
    * after every (re)connect that the broker accepted: `on_connected(client)` first when it carries `before_commands` (the global stop does), subscribe to `<prefix>cmd/#`, publish "online" on `<prefix>availability` (retained, QoS 1), then `on_connected(client)`;
    * with `health` (a `bridge_health.BridgeHealth`; the service passes it only when it switched the health topic on): the Last Will is the retained `FAULT` report of
      `hydra/bridges/<name>/health` instead of the `availability` one, the bridge publishes `READY` there after every accepted connect, and the retained `availability` message
      that an earlier run left is cleared, since the health topic replaces it (an MQTT connection has one Last Will);
    * a refused login is left to paho, which reports it and retries on its own;
    * `reconnect_min_delay_seconds` / `reconnect_max_delay_seconds` (1 and 30) bound paho's own exponential reconnect delay after the link drops;
    * `connect_backoff_factor`, `connect_max_delay_seconds` and `connect_jitter` shape the wait between the retries of the FIRST connect (see `connect_with_retry`; by default
      it is the fixed `connect_retry_delay_seconds`).

    `mqtt_module` is `paho.mqtt.client` unless a test passes a fake.
    """
    if password is not None and username is None:
        raise ValueError("password was given without a username - MQTT credentials need both")
    if not 0 < reconnect_min_delay_seconds <= reconnect_max_delay_seconds:
        raise ValueError("the reconnect delays need 0 < min <= max")
    mqtt = mqtt_module
    if mqtt is None:
        try:
            import paho.mqtt.client as mqtt  # type: ignore[import-untyped,no-redef]
        except ImportError as error:
            raise RuntimeError(
                "paho-mqtt is not installed - install it to connect to a real HYDRA-UMC-MQTT-BROKER "
                "(the topic-dispatch and gating logic works and is tested without it)"
            ) from error
    availability = f"{topic_prefix}availability"
    stop_guard = getattr(on_connected, "guard", None)

    def on_connect(client: object, userdata: object, flags: object, reason_code: object, properties: object = None) -> None:
        if getattr(reason_code, "is_failure", False):
            return  # the broker refused us: paho reports it and retries on its own
        # The global stop is listened to before the commands, so a retained SAFE_STOP is not overtaken by a command.
        stop_first = getattr(on_connected, "before_commands", False)
        if stop_first:
            on_connected(client)  # type: ignore[misc]
        client.subscribe(f"{topic_prefix}cmd/#")  # type: ignore[attr-defined]
        if health is None:
            client.publish(availability, "online", qos=1, retain=True)  # type: ignore[attr-defined]
        else:
            client.publish(availability, b"", qos=1, retain=True)  # type: ignore[attr-defined]  # an empty retained message clears the old one
            ready = health.online()  # type: ignore[attr-defined]
            client.publish(ready.topic, ready.payload, qos=ready.qos, retain=ready.retain)  # type: ignore[attr-defined]
        if on_connected is not None and not stop_first:
            on_connected(client)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)  # type: ignore[attr-defined]
    apply_connection_settings(client, settings_from_env(), username=username, password=password)
    client.reconnect_delay_set(min_delay=reconnect_min_delay_seconds, max_delay=reconnect_max_delay_seconds)
    if health is None:
        client.will_set(availability, "offline", qos=1, retain=True)
    else:
        last_will = health.will()  # type: ignore[attr-defined]
        client.will_set(last_will.topic, last_will.payload, qos=last_will.qos, retain=last_will.retain)
    client.on_connect = on_connect
    if health is not None and stop_guard is not None:
        def report_stop() -> None:
            check = stop_guard.health_check()
            state = "SAFE_STOP" if stop_guard.state == "SAFE_STOP" else "READY" if check["state"] == "PASS" else "DEGRADED"
            report = health.report(state, {"global-stop": check})  # type: ignore[attr-defined]
            client.publish(report.topic, report.payload, qos=report.qos, retain=report.retain)  # type: ignore[attr-defined]

        stop_guard.add_listener(report_stop)
    client.on_message = dispatcher.on_message
    connect_with_retry(
        lambda: client.connect(host, port),
        max_attempts=max_connect_attempts,
        retry_delay_seconds=connect_retry_delay_seconds,
        backoff_factor=connect_backoff_factor,
        max_delay_seconds=connect_max_delay_seconds,
        jitter=connect_jitter,
    )
    return client
