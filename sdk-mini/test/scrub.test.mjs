import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { PLACEHOLDERS } from "../src/patterns.mjs";
import { scrubProps, scrubText, scrubValue } from "../src/scrub.mjs";

const vectors = JSON.parse(
  readFileSync(new URL("../../tests/fixtures/scrub_vectors.json", import.meta.url), "utf8"),
);

test("shared vectors: four sensitive formats are replaced", () => {
  for (const item of vectors.cases) {
    const { value } = scrubText(item.input);
    assert.equal(value, item.expected, `case: ${item.name}`);
  }
});

test("scrubbed text is stable when scrubbed twice", () => {
  for (const item of vectors.cases) {
    const once = scrubText(item.input).value;
    const twice = scrubText(once).value;
    assert.equal(twice, once, `case: ${item.name}`);
    assert.ok(!/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/.test(twice));
  }
});

test("nested props are scrubbed recursively", () => {
  const { value, hits } = scrubProps({
    contact: { phone: "13800138000", email: "a@b.co" },
    ids: ["110101199003071234", { card: "6222 0212 3456 7890" }],
    amount_cent: 128800,
    remark: "call 13800138000",
  });
  assert.equal(hits, 5);
  assert.deepEqual(value.contact, { phone: "[PHONE]", email: "[EMAIL]" });
  assert.equal(value.ids[0], "[ID_CARD]");
  assert.equal(value.ids[1].card, "[BANK_CARD]");
  assert.equal(value.amount_cent, 128800);
  assert.equal(value.remark, "call [PHONE]");
});

test("numeric values matching a sensitive format are replaced", () => {
  const { value, hits } = scrubValue(13800138000);
  assert.equal(hits, 1);
  assert.equal(value, PLACEHOLDERS.phone);
});

test("placeholders are never re-matched", () => {
  for (const placeholder of Object.values(PLACEHOLDERS)) {
    const { value, hits } = scrubText(`x ${placeholder} y`);
    assert.equal(hits, 0);
    assert.equal(value, `x ${placeholder} y`);
  }
});
