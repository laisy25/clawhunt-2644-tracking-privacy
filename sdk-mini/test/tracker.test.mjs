import assert from "node:assert/strict";
import { test } from "node:test";

import { EVENT_KEYS } from "../src/events.mjs";
import { TrackingClient } from "../src/tracker.mjs";

function capture() {
  const calls = [];
  const transport = async (payload) => {
    calls.push(payload);
    return { accepted: payload.events.length };
  };
  return { calls, transport };
}

test("track() scrubs before the transport sees the payload", async () => {
  const { calls, transport } = capture();
  const client = new TrackingClient({ transport, now: () => "2026-12-01T00:00:00.000Z" });
  const result = client.track(
    "business_card_scan",
    {
      scan_source: "camera",
      remark: "手机 13800138000，邮箱 member@example.com",
      card_no: "6222 0212 3456 7890",
      id_no: "110101199003071234",
      has_phone: true,
    },
    { anonId: "anon-00000001", contactId: "contact-77" },
  );
  assert.equal(result.scrubbed, 4);
  assert.equal(client.queueDepth, 1);

  await client.flush();
  assert.equal(calls.length, 1);
  const serialized = JSON.stringify(calls[0]);
  for (const raw of ["13800138000", "member@example.com", "6222 0212 3456 7890", "110101199003071234"]) {
    assert.ok(!serialized.includes(raw), `raw value leaked: ${raw}`);
  }
  const event = calls[0].events[0];
  assert.equal(event.event_key, "business_card_scan");
  assert.equal(event.contact_id, "contact-77");
  assert.equal(event.props.remark, "手机 [PHONE]，邮箱 [EMAIL]");
  assert.equal(event.props.card_no, "[BANK_CARD]");
  assert.equal(event.props.id_no, "[ID_CARD]");
  assert.equal(event.props.has_phone, true);
});

test("non-linked event strips contact_id in queue", async () => {
  const { calls, transport } = capture();
  const client = new TrackingClient({ transport });
  client.track("page_view", { route: "pages/home" }, { anonId: "anon-00000001", contactId: "contact-77" });
  await client.flush();
  assert.equal(calls[0].events[0].contact_id, null);
});

test("unknown events and missing anonId are rejected locally", () => {
  const { transport } = capture();
  const client = new TrackingClient({ transport });
  assert.throws(() => client.track("purchase", {}, { anonId: "anon-00000001" }), /unknown event_key/);
  assert.throws(() => client.track("page_view", {}, {}), /anonId is required/);
});

test("failed flush keeps the queue and retry sends it exactly once", async () => {
  let attempts = 0;
  const sent = [];
  const client = new TrackingClient({
    maxBatch: 2,
    transport: async (payload) => {
      attempts += 1;
      if (attempts === 1) throw new Error("network down");
      sent.push(...payload.events.map((event) => event.event_key));
    },
  });
  for (const key of EVENT_KEYS.slice(0, 3)) {
    client.track(key, { note: "13800138000" }, { anonId: "anon-00000001" });
  }
  const first = await client.flush();
  assert.equal(first.ok, false);
  assert.equal(client.queueDepth, 3);
  const retried = await client.flushWithRetry({ retries: 1, delayMs: 0 });
  assert.equal(retried.ok, true);
  assert.equal(retried.sent, 2);
  assert.equal(client.queueDepth, 1);
  assert.deepEqual(sent, EVENT_KEYS.slice(0, 2));
});

test("queue is bounded and counts dropped events", () => {
  const { transport } = capture();
  const client = new TrackingClient({ transport, maxQueue: 3 });
  for (let i = 0; i < 5; i += 1) {
    client.track("app_launch", { seq: i }, { anonId: "anon-00000001" });
  }
  assert.equal(client.queueDepth, 3);
  assert.equal(client.stats.dropped, 2);
});

test("maxBatch above the server limit is refused", () => {
  const { transport } = capture();
  assert.throws(() => new TrackingClient({ transport, maxBatch: 21 }), /maxBatch/);
});
