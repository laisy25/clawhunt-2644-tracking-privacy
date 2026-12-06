// Sensitive-value patterns shared by scrub.mjs.
// Keep in sync with app/tracking/scrub.py: tests/fixtures/scrub_vectors.json
// is executed against both implementations.
export const PLACEHOLDERS = Object.freeze({
  phone: "[PHONE]",
  id_card: "[ID_CARD]",
  email: "[EMAIL]",
  bank_card: "[BANK_CARD]",
});

export const EMAIL = String.raw`[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}`;

// 18 characters: 6-digit region + YYYYMMDD + 3-digit sequence + check digit.
export const ID_CARD = String.raw`(?<!\d)\d{6}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)`;

// 16-19 digits, contiguous or grouped by single spaces / hyphens.
export const BANK_CARD = String.raw`(?<!\d)(?:\d{4}[ \-]){3}\d{4}(?:[ \-]?\d{1,3})?(?!\d)|(?<!\d)\d{16,19}(?!\d)`;

// Mainland mobile numbers, optionally prefixed with +86.
export const PHONE = String.raw`(?<!\d)(?:\+?86[\- ]?)?1[3-9]\d{9}(?!\d)`;

export const COMBINED = new RegExp(
  `(?<email>${EMAIL})|(?<id_card>${ID_CARD})|(?<bank_card>${BANK_CARD})|(?<phone>${PHONE})`,
  "g",
);

export const MAX_DEPTH = 6;
export const DEPTH_MARKER = "[DEPTH_LIMIT]";
