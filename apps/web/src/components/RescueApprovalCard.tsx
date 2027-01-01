"use client";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, Eye, WifiOff, XCircle } from "lucide-react";
import type { RescueOption } from "@/lib/types";
import { useOnlineStatus } from "@/lib/connectivity";
import { RiskScorePill } from "./RiskScorePill";
import { formatInr } from "@/lib/format";

interface RescueApprovalCardProps {
  options: RescueOption[];
  caseCode?: string;
}

export function RescueApprovalCard({
  options,
  caseCode = "RC-1042",
}: RescueApprovalCardProps) {
  const isOnline = useOnlineStatus();
  const [selectedId, setSelectedId] = useState(options[0]?.id ?? "");
  const [decision, setDecision] = useState<"pending" | "approved" | "review" | "rejected">(
    "pending"
  );

  return (
    <div className="agri-card flex flex-col gap-3 rounded-2xl p-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold agri-text-primary">AI Rescue Recommendation</h2>
          <p className="text-[11px] agri-text-secondary">
            Case {caseCode} · Approval required before dispatch
          </p>
        </div>
        <span className="inline-flex items-center gap-1 rounded-md border border-amber-600/35 bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold text-amber-800 dark:text-amber-300">
          <AlertTriangle className="h-3 w-3" />
          HITL Gate
        </span>
      </div>

      <div className="flex flex-col gap-2">
        {options.map((opt) => {
          const active = selectedId === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => setSelectedId(opt.id)}
              className={`rounded-xl border p-3 text-left transition ${
                active
                  ? "border-emerald-600 bg-emerald-600/12 ring-1 ring-emerald-600/30"
                  : "agri-border agri-card-muted hover:border-emerald-600/40"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold agri-text-primary">{opt.title}</span>
                {opt.recommended ? (
                  <span className="rounded bg-emerald-600/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 dark:text-emerald-300">
                    Recommended
                  </span>
                ) : null}
              </div>
              <p className="mt-1 text-[11px] agri-text-secondary">{opt.summary}</p>
              <div className="mt-2 flex items-center justify-between text-[11px]">
                <span className="font-semibold agri-text-primary">
                  Est. {formatInr(opt.estimatedCostInr)}
                </span>
                <RiskScorePill level={opt.relativeRisk} />
              </div>
            </button>
          );
        })}
      </div>

      {decision !== "pending" ? (
        <div
          className={`rounded-lg border px-3 py-2 text-xs ${
            decision === "approved"
              ? "border-emerald-600/40 bg-emerald-500/15 text-emerald-900 dark:text-emerald-300"
              : decision === "rejected"
                ? "border-red-600/40 bg-red-500/15 text-red-900 dark:text-red-300"
                : "border-amber-600/40 bg-amber-500/15 text-amber-900 dark:text-amber-300"
          }`}
        >
          Demo preview recorded: <strong className="uppercase">{decision}</strong> (sign in to
          persist decisions to FastAPI + LangGraph).
        </div>
      ) : null}

      {!isOnline ? (
        <div
          role="status"
          aria-live="polite"
          className="flex items-start gap-2 rounded-lg border border-amber-600/40 bg-amber-500/15 px-3 py-2 text-[11px] text-amber-950 dark:border-amber-500/40 dark:bg-amber-950/60 dark:text-amber-100"
        >
          <WifiOff
            aria-hidden="true"
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700 dark:text-amber-300"
          />
          <span>
            Live connection required. Approve and Reject are paused while offline — reconnect and
            retry to record a verified decision.
          </span>
        </div>
      ) : null}

      <div className="grid grid-cols-3 gap-2 pt-1">
        <button
          type="button"
          disabled={!isOnline}
          title={
            isOnline ? "Approve selected rescue option" : "Reconnect to backend before approving"
          }
          onClick={() => setDecision("approved")}
          className="inline-flex items-center justify-center gap-1 rounded-lg bg-emerald-700 px-3 py-2 text-xs font-semibold text-white transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          Approve
        </button>
        <button
          type="button"
          onClick={() => setDecision("review")}
          className="agri-card-muted inline-flex items-center justify-center gap-1 rounded-lg px-3 py-2 text-xs font-medium agri-text-primary transition hover:opacity-85"
        >
          <Eye className="h-3.5 w-3.5" />
          Review
        </button>
        <button
          type="button"
          disabled={!isOnline}
          title={
            isOnline ? "Reject selected rescue option" : "Reconnect to backend before rejecting"
          }
          onClick={() => setDecision("rejected")}
          className="inline-flex items-center justify-center gap-1 rounded-lg border border-red-600/40 bg-red-500/10 px-3 py-2 text-xs font-medium text-red-700 transition hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-50 dark:text-red-300"
        >
          <XCircle className="h-3.5 w-3.5" />
          Reject
        </button>
      </div>

      <p className="border-t agri-border pt-2 text-[10px] agri-text-muted">
        Agent trace: Supervisor → IoT Monitor → Spoilage ML → Warehouse → Buyer → Route → Grounding
        Check
      </p>
    </div>
  );
}
