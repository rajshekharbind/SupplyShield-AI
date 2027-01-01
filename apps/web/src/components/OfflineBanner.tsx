"use client";

import { useEffect, useRef, useState } from "react";
import { RefreshCw, Wifi, WifiOff, X } from "lucide-react";
import { getBrowserOnlineState, useOnlineStatus } from "@/lib/connectivity";

export function OfflineBanner() {
  const isOnline = useOnlineStatus();
  const wasOfflineRef = useRef(false);
  const [showReconnected, setShowReconnected] = useState(false);
  const [retryHint, setRetryHint] = useState<string | null>(null);

  useEffect(() => {
    if (!isOnline) {
      wasOfflineRef.current = true;
      setShowReconnected(false);
      return;
    }

    setRetryHint(null);
    if (!wasOfflineRef.current) {
      return;
    }

    wasOfflineRef.current = false;
    setShowReconnected(true);
    const timer = window.setTimeout(() => setShowReconnected(false), 5000);
    return () => window.clearTimeout(timer);
  }, [isOnline]);

  function handleRetry() {
    if (getBrowserOnlineState()) {
      setRetryHint(null);
      window.location.reload();
      return;
    }
    setRetryHint("Still offline — move to better mobile signal and retry.");
  }

  if (!isOnline) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="border-b border-amber-600/40 bg-amber-500/15 backdrop-blur-sm dark:border-amber-500/40 dark:bg-amber-950/75"
      >
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs text-amber-950 sm:px-6 dark:text-amber-100">
          <div className="flex items-start gap-2">
            <WifiOff
              aria-hidden="true"
              className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300"
            />
            <div>
              <p className="font-semibold">
                You are offline — showing last loaded view.
              </p>
              <p className="text-[11px] text-amber-900/90 dark:text-amber-200/90">
                Live telemetry, Approve, and Reject actions require live backend connectivity.
                {retryHint ? ` ${retryHint}` : " Reconnect and retry before confirming dispatches."}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleRetry}
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-700/40 bg-amber-600/15 px-2.5 py-1 text-[11px] font-semibold text-amber-950 transition hover:bg-amber-600/25 dark:border-amber-400/40 dark:bg-amber-500/20 dark:text-amber-100"
          >
            <RefreshCw aria-hidden="true" className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!showReconnected) {
    return null;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="border-b border-emerald-600/35 bg-emerald-500/15 backdrop-blur-sm dark:border-emerald-500/40 dark:bg-emerald-950/75"
    >
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-2 px-4 py-2 text-xs text-emerald-950 sm:px-6 dark:text-emerald-100">
        <div className="flex items-center gap-2">
          <Wifi
            aria-hidden="true"
            className="h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-300"
          />
          <span>
            Connection restored — live backend actions and telemetry are available again.
          </span>
        </div>
        <button
          type="button"
          onClick={() => setShowReconnected(false)}
          aria-label="Dismiss reconnection notice"
          className="rounded p-1 transition hover:bg-emerald-600/15"
        >
          <X aria-hidden="true" className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
