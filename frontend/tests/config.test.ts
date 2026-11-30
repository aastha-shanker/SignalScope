import assert from "node:assert/strict";

import { safeExternalUrl } from "../src/components/externalUrl.ts";
import { resolveApiBaseUrl } from "../src/services/apiConfigResolver.ts";
import { startNewsPolling } from "../src/services/newsPolling.ts";

assert.equal(resolveApiBaseUrl(undefined, true), "http://localhost:8000/api");

assert.equal(resolveApiBaseUrl("https://api.example.com/api/", false), "https://api.example.com/api");
assert.throws(() => resolveApiBaseUrl(undefined, false), /VITE_API_BASE_URL/);
assert.throws(() => resolveApiBaseUrl("http://api.example.com/api", false), /HTTPS/);
assert.throws(() => resolveApiBaseUrl("https://api.example.com", false), /\/api path/);

assert.equal(safeExternalUrl("https://publisher.example/article"), "https://publisher.example/article");
assert.equal(safeExternalUrl("http://publisher.example/article"), "http://publisher.example/article");
assert.equal(safeExternalUrl("javascript:alert(1)"), null);
assert.equal(safeExternalUrl("data:text/html,unsafe"), null);

const pollingCalls: boolean[] = [];
let pollingCallback: (() => void) | undefined;
let clearedInterval: number | undefined;
Object.defineProperty(globalThis, "window", {
  value: {
    setInterval(callback: () => void) {
      pollingCallback = callback;
      return 42;
    },
    clearInterval(id: number) {
      clearedInterval = id;
    },
  },
  configurable: true,
});
const stopPolling = startNewsPolling(async (refresh) => {
  pollingCalls.push(refresh);
}, 10);
pollingCallback?.();
assert.deepEqual(pollingCalls, [false, true]);
stopPolling();
pollingCallback?.();
assert.deepEqual(pollingCalls, [false, true]);
assert.equal(clearedInterval, 42);

console.log("Frontend security configuration checks passed.");
