export interface TrackOptions {
  anonId: string;
  contactId?: string | null;
  occurredAt?: string | null;
}

export interface TrackingClientOptions {
  transport: (payload: { events: TrackEvent[] }) => Promise<unknown> | unknown;
  maxBatch?: number;
  maxQueue?: number;
  now?: () => string;
}

export interface TrackEvent {
  event_key: string;
  anon_id: string;
  contact_id: string | null;
  occurred_at: string;
  props: Record<string, unknown>;
}

export class TrackingClient {
  constructor(options: TrackingClientOptions);
  track(eventKey: string, props?: Record<string, unknown>, options?: TrackOptions): {
    queued: boolean;
    scrubbed: number;
    queueDepth: number;
  };
  flush(): Promise<{ ok: boolean; sent: number; remaining?: number; error?: string }>;
  flushWithRetry(options?: { retries?: number; delayMs?: number }): Promise<{ ok: boolean; sent: number }>;
  readonly queueDepth: number;
  readonly stats: { sent: number; dropped: number; queued: number; lastError: string | null };
}

export const EVENT_KEYS: readonly string[];
export const EVENT_SPECS: ReadonlyArray<{ key: string; title: string; identityLinked: boolean }>;
export const IDENTITY_LINKED: ReadonlySet<string>;
export const PLACEHOLDERS: Readonly<Record<"phone" | "id_card" | "email" | "bank_card", string>>;
export function scrubProps(props: Record<string, unknown>): {
  value: Record<string, unknown>;
  hits: number;
};
export function scrubText(text: string): { value: string; hits: number };
export function scrubValue(value: unknown): { value: unknown; hits: number };
