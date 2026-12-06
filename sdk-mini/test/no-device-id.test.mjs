import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const SRC = fileURLToPath(new URL("../src/", import.meta.url));
const DENY = [
  /\bdeviceId\b/,
  /\bdevice_id\b/,
  /\bidfa\b/i,
  /\bidfv\b/i,
  /\boaoid\b/i,
  /\bimei\b/i,
  /\bmeid\b/i,
  /\bandroidId\b/,
  /\bmacAddress\b/i,
  /\bgetMacAddress\b/,
  /\bopenudid\b/i,
  /\budid\b/i,
  /\breportAnalytics\b/,
  /\breportMonitor\b/,
  /\bgetSystemInfoSync\b/,
];

test("SDK source never touches device identifiers or built-in analytics", () => {
  const files = readdirSync(SRC).filter((name) => /\.(mjs|ts|js)$/.test(name));
  assert.ok(files.length >= 4, "expected SDK sources");
  for (const name of files) {
    const text = readFileSync(join(SRC, name), "utf8");
    for (const pattern of DENY) {
      const hit = pattern.exec(text);
      assert.equal(hit, null, `${name} matched ${pattern}: ${hit && hit[0]}`);
    }
  }
});
