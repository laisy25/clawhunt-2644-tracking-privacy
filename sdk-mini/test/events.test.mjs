import assert from "node:assert/strict";
import { test } from "node:test";

import { EVENT_KEYS, EVENT_SPECS, IDENTITY_LINKED } from "../src/events.mjs";

test("the SDK knows exactly 13 unique events", () => {
  assert.equal(EVENT_KEYS.length, 13);
  assert.equal(new Set(EVENT_KEYS).size, 13);
  for (const key of EVENT_KEYS) {
    assert.match(key, /^[a-z][a-z0-9_]*$/);
  }
});

test("identity linkage flags are explicit", () => {
  assert.equal(IDENTITY_LINKED.size, 11);
  assert.equal(IDENTITY_LINKED.has("app_launch"), false);
  assert.equal(IDENTITY_LINKED.has("member_login"), true);
  for (const spec of EVENT_SPECS) {
    assert.equal(typeof spec.title, "string");
    assert.ok(spec.title.length > 0);
  }
});
