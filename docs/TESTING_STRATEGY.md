# Testing strategy

The shared, ecosystem-wide levels, evidence shape, and fixture conventions
every repository's own `build-test`/`ci_validate`/CI workflow already
approximates on its own. This exists to name that convention explicitly, so
a repo can check itself against it instead of reinventing its own rules.
`compare_runs()` (see the main README's "Contracts" section, and
`clients/python/src/hydra_umc_sdk/scenario.py`) is the shared
"was it actually fixed" check this strategy's own reproducible-scenario
level (below) relies on.

## Levels

Run the smallest check that actually covers the change:

- **Every change**: syntax, formatting, metadata validation, unit tests and
  regressions of the component touched. This is what a repo's own
  `build-test`/`ci_validate` already runs on every push.
- **Contract changes**: the producer/consumer matrix for the changed
  contract (see [CONFORMANCE.md](CONFORMANCE.md) and
  `tools/verify_contract_matrix.py`).
- **Scheduled or manually-scoped runs**: cross-process/cross-package
  integration (a bridge against its own protocol emulator, a client
  against a real local server instance).
- **Before a release candidate**: clean install, migrations, restoration,
  and a long-running session (see "Reproducible campaigns" below).

Do not run every heavy build of every project on every documentation change.
Scope checks to the paths and dependencies that actually changed, and avoid a
workflow that updates metadata triggering itself recursively.

Never hide a failure to reduce noise. Distinguish a new failure, a repeated
one, an external service being unavailable, and a skipped test. A skip must
say what evidence is missing - it is never counted as a pass.

## Platform matrix

Record the real combination exercised: OS, architecture, runtime, and tool
versions. Prioritize the platforms a project actually targets. Test `.bat`
and `.sh` scripts in their own real environment - do not assume one implies
the other. In CI, never block on a confirmation prompt; in an interactive
run, keep the user-requested "press Enter to close" behavior, but always
propagate the real exit code. Do not install a duplicate toolchain when a
valid one is already present on the machine.

## Minimum evidence per result

A real test result records, at minimum:

- Project, commit (or a patch hash when there is no commit yet).
- The exact command, environment, dependencies, and fixture version.
- Expected result, actual result, and case count.
- Time and resources observed, and the run's own limits.
- The evidence level (simulated, replayed or real) and whether real hardware
  was actually connected.
- A reference to the issue this closes and the test that prevents its
  return.

For a `ScenarioOutcome` pair (`compare_runs()`), also record:
`run_id` and generation, `scenario_id`, model configuration/hash where
applicable, seed, clock mode, active observers, coverage window, and the
reason for any value that could not be measured. Missing fields are never
filled in with an assumption - document what was not measured instead.

Public logs must be sanitized. Never make a private artifact a required
input for an external user to reproduce a result.

## Reproducible campaigns

Starting targets, adjustable by cost and observed behavior - not results
already obtained, and not a universal requirement for every project:

- Ten runs of a critical path against the same data with a stable result.
- Fifty disconnect/reconnect cycles of a simulated transport.
- A restart at every persistence boundary of an update or mission.
- A four-hour isolated session before attempting a twenty-four-hour one.

Measure a baseline first, then set a resource budget. A long run does not
prove the absence of a leak by itself - watch the trend and the cause, not
just whether it finished.

## Independent fixtures

Document the provenance and expectation of each case. Include targeted
negative controls: altering an axis, a scale, a timestamp, or an attempt/
resource identity must fail the related criterion. Alterations happen only
in test fixtures/workspaces, never in production.

A conversion followed by its own inverse can hide two errors that cancel
out - pair a round-trip with an independently-computed expected result.
For geometry, use figures that can be computed by hand with explicit
frames. For protocols, combine minimal valid cases with malformed input and,
where they exist, authorized captures. For models, mark whether real
inference or a deterministic substitute was used. Never fabricate telemetry
presented as if it came from a real robot.

## Cost and storage

Set a disk quota for builds, temporary environments, logs, and fixtures.
Reuse already-installed tools and caches rather than duplicating a
toolchain (Flutter, an Android SDK, WSL, ...) without a documented reason.
Clean up only identified test output - never a user's own data,
repositories, or profile. Do not download a large model for a contract test
that a small fixture can already resolve.

## The safety chain in simulation

`tests/integration/` runs the chain that keeps a plan from reaching a robot when the cell is not safe: the zone service signs its
verdict, the planner releases a plan only on a fresh, correctly signed `READY`, the global stop of the orchestrator blocks dispatch,
the dead-man of the presence of the operator lowers the speed, and the watchdog marks a failing node and never reads an error as healthy.

    python tools/run_safety_chain_sim.py              # run what this machine can run; the rest is reported as skipped
    python tools/run_safety_chain_sim.py --require    # a skipped scenario is a failure
    python tools/run_safety_chain_sim.py -k fencing   # only the scenarios whose name matches

The other repositories are read from the folder next to this one (or `HYDRA_CHAIN_SIM_WORKSPACE`); nothing is installed in them and
nothing is written in them. Every server listens on loopback on a port that the operating system gives at that moment, and only the
processes the run started are stopped. It needs pytest, node (the dead-man runs the real TypeScript module of the server through
the `tsx` of that repository) and go (the watchdog is built with a small `go build` into a temporary folder, or `HYDRA_UMC_NODE_HEALING_BIN`).
Real parts: the zone service, the planner and its safety gate, the dead-man of the operator and the watchdog program. Stand-ins that
follow the contract of the real service: the global stop of the orchestrator (the Rust program is not built here), the cell that confirms
that the robots of a failed node are stopped, and the nodes the watchdog looks at. A pass means "passed in simulation": nothing here
ran on hardware. It is not part of the CI of this repository, which has no other repositories next to it.

## One stand-in server for every app

`conformance/fake-server/hydra_fake_server.py` is the one pretend server that the apps and clients are tested against (standard library only):

    python conformance/fake-server/hydra_fake_server.py --port 3000    # user admin, password admin

It keeps state, so a test can tell a story: the refresh token turns over, a reservation belongs to the account and the controller (`other-account`, `other-controller`, `controller-id-required`), every accepted write moves the revision of the robot and an old `If-Match` is answered with 412, the jog has to be armed first, a robot in safe mode only stops, and the global STOP stops every robot and says so robot by robot. Every other route of the server inventory answers with the `full` body of `conformance/app-fixtures/v1/server-answers.json`, the same file the apps replay against their models, so there is a single description of what the server may answer. `tests/integration/test_fake_server.py` holds its own tests. Nothing here moves hardware and nothing reads a secret.

## Code shared by the apps

The Flutter app (the touch panel) depends on the pure Dart package `clients/dart_app_common` by a pinned commit (SHA-256, the global STOP result, the PLAY rules, the second contract of the server, the HOME/RESET rules, the WebSocket client, the reading of a pairing link and the check of a downloaded release against its digest and its Ed25519 signature; `dart test` runs its tests). The Android apps (CONTROL and WATCH) compile a pinned copy of `clients/kotlin_app_common` (the stable release version, the JSON text helper and the release gate) (a lock with the SHA-256 of every file, checked by the app's validator), because a pinned copy builds without the SDK checkout. A change is made once, here, and the apps take it by moving the pin or running their sync tool.

