// Batched tracking client. The transport is injected by the host page
// (wx.request wrapper) so the SDK never touches platform APIs itself.
import { EVENT_KEYS, IDENTITY_LINKED } from "./events.mjs";
import { scrubProps } from "./scrub.mjs";

const DEFAULT_MAX_BATCH = 20;
const DEFAULT_MAX_QUEUE = 200;

export class TrackingClient {
  #queue = [];
  #transport;
  #maxBatch;
  #maxQueue;
  #now;
  #dropped = 0;
  #sent = 0;
  #lastError = null;

  constructor({ transport, maxBatch = DEFAULT_MAX_BATCH, maxQueue = DEFAULT_MAX_QUEUE, now } = {}) {
    if (typeof transport !== "function") {
      throw new TypeError("transport must be a function receiving { events }");
    }
    if (maxBatch < 1 || maxBatch > 20) {
      throw new RangeError("maxBatch must be between 1 and 20 (server limit)");
    }
    this.#transport = transport;
    this.#maxBatch = maxBatch;
    this.#maxQueue = Math.max(1, maxQueue);
    this.#now = typeof now === "function" ? now : () => new Date().toISOString();
  }

  track(eventKey, props = {}, { anonId, contactId = null, occurredAt = null } = {}) {
    if (!EVENT_KEYS.includes(eventKey)) {
      throw new Error(`unknown event_key: ${eventKey}`);
    }
    if (!anonId || String(anonId).length < 8) {
      throw new Error("anonId is required and must be at least 8 characters");
    }
    const { value, hits } = scrubProps(props);
    const event = {
      event_key: eventKey,
      anon_id: String(anonId),
      contact_id: IDENTITY_LINKED.has(eventKey) && contactId ? String(contactId) : null,
      occurred_at: occurredAt || this.#now(),
      props: value,
    };
    this.#queue.push(event);
    while (this.#queue.length > this.#maxQueue) {
      this.#queue.shift();
      this.#dropped += 1;
    }
    return { queued: true, scrubbed: hits, queueDepth: this.#queue.length };
  }

  get queueDepth() {
    return this.#queue.length;
  }

  get stats() {
    return { sent: this.#sent, dropped: this.#dropped, queued: this.#queue.length, lastError: this.#lastError };
  }

  async flush() {
    if (this.#queue.length === 0) return { ok: true, sent: 0 };
    const batch = this.#queue.slice(0, this.#maxBatch);
    try {
      await this.#transport({ events: batch });
      this.#queue.splice(0, batch.length);
      this.#sent += batch.length;
      this.#lastError = null;
      return { ok: true, sent: batch.length, remaining: this.#queue.length };
    } catch (error) {
      this.#lastError = String(error && error.message ? error.message : error);
      return { ok: false, sent: 0, remaining: this.#queue.length, error: this.#lastError };
    }
  }

  async flushWithRetry({ retries = 2, delayMs = 0 } = {}) {
    let result = await this.flush();
    for (let attempt = 0; attempt < retries && !result.ok; attempt += 1) {
      if (delayMs > 0) await new Promise((resolve) => setTimeout(resolve, delayMs));
      result = await this.flush();
    }
    return result;
  }
}
