import assert from "node:assert/strict";
import { test } from "vitest";

import { getBrowserOnlineState, subscribeOnlineStatus } from "./connectivity";

test("defaults to online when navigator.onLine is unavailable", () => {
  assert.equal(getBrowserOnlineState({}), true);
  assert.equal(getBrowserOnlineState({ onLine: "yes" }), true);
});

test("returns exact boolean from navigator-like object", () => {
  assert.equal(getBrowserOnlineState({ onLine: true }), true);
  assert.equal(getBrowserOnlineState({ onLine: false }), false);
});

test("subscribes to online and offline events and cleans up", () => {
  const listeners = new Map<string, Set<() => void>>();
  const fakeWindow = {
    addEventListener(type: "online" | "offline", fn: () => void) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type)!.add(fn);
    },
    removeEventListener(type: "online" | "offline", fn: () => void) {
      listeners.get(type)?.delete(fn);
    },
  };

  let calls = 0;
  const unsubscribe = subscribeOnlineStatus(() => {
    calls += 1;
  }, fakeWindow);

  assert.equal(listeners.get("online")?.size, 1);
  assert.equal(listeners.get("offline")?.size, 1);

  for (const fn of listeners.get("offline") ?? []) fn();
  for (const fn of listeners.get("online") ?? []) fn();
  assert.equal(calls, 2);

  unsubscribe();
  assert.equal(listeners.get("online")?.size, 0);
  assert.equal(listeners.get("offline")?.size, 0);
});
