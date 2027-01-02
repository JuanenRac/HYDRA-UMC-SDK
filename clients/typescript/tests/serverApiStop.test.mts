// =============================================================================
// HYDRA-UMC-SDK - Global stop, sign-in and command sequence of the server client
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================
import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import * as api from "../dist/index.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const cases = JSON.parse(fs.readFileSync(path.resolve(here, "..", "..", "..", "conformance", "server-routes", "cases_stop.json"), "utf-8"));

function build(call: string, args: any) {
  if (call === "stopAll") return api.stopAllRequest();
  if (call === "stopAllRelease") return api.stopAllReleaseRequest();
  if (call === "login") return api.loginRequest(args.username, args.password, args.totp);
  if (call === "refresh") return api.refreshRequest(args.refreshToken);
  return api.commandRequest(args.robotId, args.command, { params: args.params, seq: args.seq });
}

test("the requests of the shared stop cases", () => {
  for (const c of cases.requests) {
    const request = build(c.call, c.args);
    assert.deepEqual({ method: request.method, path: request.path, body: request.body }, c.expect, c.name);
  }
  for (const c of cases.invalidRequests) assert.throws(() => build(c.call, c.args), api.ServerRequestError, c.name);
});

test("the stop errors have their own type", () => {
  const kinds: Record<string, unknown> = { "stale-sequence": api.StaleSequenceError, "global-stop-latched": api.GlobalStopLatchedError, "robot-disabled": api.RobotDisabledError };
  for (const c of cases.errors) {
    const error: any = api.parseApiError(c.status, c.body);
    assert.equal(error.constructor, kinds[c.expect.kind], c.name);
    assert.equal(error.lastSeq, c.expect.lastSeq, c.name);
    assert.equal(error.robotId, c.expect.robotId, c.name);
  }
});

test("an unreadable or partly failed stop is not taken as done", () => {
  assert.equal(api.parseStopAll(cases.responses.stopAll).success, false);
  assert.equal(api.parseSession(cases.responses.session).token, "t-2");
  assert.throws(() => api.parseStopAll({ stoppedCount: 1, failedCount: 0 }), api.ServerResponseError);
});
