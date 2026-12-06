// Value scrubbing: four sensitive formats become fixed placeholders before the
// payload ever leaves the mini program.
import {
  COMBINED,
  DEPTH_MARKER,
  MAX_DEPTH,
  PLACEHOLDERS,
} from "./patterns.mjs";

function matchedKey(groups) {
  if (!groups) return "phone";
  for (const key of Object.keys(groups)) {
    if (groups[key] !== undefined) return key;
  }
  return "phone";
}

export function scrubText(text) {
  let hits = 0;
  const value = String(text).replace(COMBINED, (...args) => {
    const groups = args[args.length - 1];
    hits += 1;
    return PLACEHOLDERS[matchedKey(groups)];
  });
  return { value, hits };
}

export function scrubValue(input, depth = 0) {
  if (depth > MAX_DEPTH) return { value: DEPTH_MARKER, hits: 0 };
  if (input === null || input === undefined) return { value: input, hits: 0 };
  const type = typeof input;
  if (type === "boolean") return { value: input, hits: 0 };
  if (type === "number") {
    const { value, hits } = scrubText(String(input));
    return hits ? { value, hits } : { value: input, hits: 0 };
  }
  if (type === "string") return scrubText(input);
  if (input instanceof Date) return scrubText(input.toISOString());
  if (Array.isArray(input)) {
    let hits = 0;
    const value = input.map((item) => {
      const out = scrubValue(item, depth + 1);
      hits += out.hits;
      return out.value;
    });
    return { value, hits };
  }
  if (type === "object") {
    let hits = 0;
    const value = {};
    for (const [key, item] of Object.entries(input)) {
      const out = scrubValue(item, depth + 1);
      value[key] = out.value;
      hits += out.hits;
    }
    return { value, hits };
  }
  return scrubText(String(input));
}

export function scrubProps(props) {
  if (!props || typeof props !== "object" || Array.isArray(props)) {
    return { value: {}, hits: 0 };
  }
  return scrubValue(props);
}
