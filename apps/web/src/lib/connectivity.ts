"use client";

import { useSyncExternalStore } from "react";

interface NavigatorLike {
  onLine?: unknown;
}

interface EventTargetLike {
  addEventListener: (type: "online" | "offline", listener: () => void) => void;
  removeEventListener: (type: "online" | "offline", listener: () => void) => void;
}

/**
 * Return current browser connectivity state safely during SSR and client renders.
 * Defaults to `true` when `navigator.onLine` is unavailable to avoid false alarms
 * or hydration mismatches.
 */
export function getBrowserOnlineState(nav?: NavigatorLike): boolean {
  const source = nav ?? (typeof navigator !== "undefined" ? navigator : undefined);
  if (!source || typeof source.onLine !== "boolean") {
    return true;
  }
  return source.onLine;
}

/**
 * Subscribe to browser `online` / `offline` events and return an unsubscribe cleanup.
 */
export function subscribeOnlineStatus(
  onStoreChange: () => void,
  target?: EventTargetLike
): () => void {
  const source = target ?? (typeof window !== "undefined" ? window : undefined);
  if (!source) {
    return () => {};
  }

  source.addEventListener("online", onStoreChange);
  source.addEventListener("offline", onStoreChange);
  return () => {
    source.removeEventListener("online", onStoreChange);
    source.removeEventListener("offline", onStoreChange);
  };
}

/**
 * SSR-safe hook returning `false` only after the client reports being offline.
 */
export function useOnlineStatus(): boolean {
  return useSyncExternalStore(
    subscribeOnlineStatus,
    () => getBrowserOnlineState(),
    () => true
  );
}
