"use client";

import type { BuyerAllocation } from "@/lib/types";
import { formatInr } from "@/lib/format";

interface SplitBuyerTableProps {
  allocations: BuyerAllocation[];
  targetKg?: number;
}

const BAR_COLORS = ["bg-emerald-700", "bg-emerald-500", "bg-amber-500", "bg-teal-600"];

export function SplitBuyerTable({ allocations, targetKg = 1000 }: SplitBuyerTableProps) {
  const matchedKg = allocations.reduce((acc, row) => acc + row.allocatedKg, 0);
  const unmatchedKg = Math.max(0, targetKg - matchedKg);
  const coveragePct = targetKg > 0 ? Math.min(100, (matchedKg / targetKg) * 100) : 0;

  return (
    <div className="agri-card rounded-2xl p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold agri-text-primary">Alternative Buyer Split Match</h3>
          <p className="text-[11px] agri-text-secondary">
            Grounded recorded orders only — never invents buyer commitments
          </p>
        </div>
        <span className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">
          {matchedKg.toLocaleString("en-IN")} / {targetKg.toLocaleString("en-IN")} kg (
          {coveragePct.toFixed(0)}%)
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b agri-border text-[11px] agri-text-muted">
              <th className="pb-2 font-medium">Buyer</th>
              <th className="pb-2 font-medium">Type</th>
              <th className="pb-2 font-medium">Qty</th>
              <th className="pb-2 font-medium">Distance</th>
              <th className="pb-2 font-medium">Price (₹/kg)</th>
              <th className="pb-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {allocations.map((row) => (
              <tr key={row.buyerId} className="border-b agri-border/60">
                <td className="py-2.5 font-medium agri-text-primary">{row.buyerName}</td>
                <td className="py-2.5 capitalize agri-text-secondary">{row.buyerType}</td>
                <td className="py-2.5 agri-text-primary">{row.allocatedKg} kg</td>
                <td className="py-2.5 agri-text-secondary">{row.distanceKm} km</td>
                <td className="py-2.5 agri-text-primary">{formatInr(row.offeredPriceInr, 2)}</td>
                <td className="py-2.5">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      row.commitmentStatus === "confirmed"
                        ? "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                        : "bg-amber-500/15 text-amber-800 dark:text-amber-300"
                    }`}
                  >
                    {row.commitmentStatus}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-4">
        <div className="flex h-3 w-full overflow-hidden rounded-full bg-emerald-950/15 dark:bg-slate-800">
          {allocations.map((row, idx) => (
            <div
              key={row.buyerId}
              className={BAR_COLORS[idx % BAR_COLORS.length]}
              style={{ width: `${(row.allocatedKg / Math.max(1, targetKg)) * 100}%` }}
              title={`${row.buyerName}: ${row.allocatedKg} kg`}
            />
          ))}
        </div>
        {unmatchedKg > 0 ? (
          <p className="mt-2 text-[11px] text-amber-800 dark:text-amber-300">
            Unmatched shortfall: {unmatchedKg} kg requires additional buyer outreach or cold
            storage.
          </p>
        ) : null}
      </div>
    </div>
  );
}
