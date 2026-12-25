"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { DemoDataBadge } from "@/components/DemoDataBadge";
import { DEMO_WAREHOUSES } from "@/lib/demo-data";
import type { TempZone } from "@/lib/types";
import { DateTime } from "@/components/DateTime";
import { formatInr } from "@/lib/format";

const FILTERS: Array<TempZone | "all"> = ["all", "cool", "chilled", "frozen", "ambient"];

export default function WarehousesPage() {
  const [zone, setZone] = useState<TempZone | "all">("all");
  const filtered =
    zone === "all" ? DEMO_WAREHOUSES : DEMO_WAREHOUSES.filter((w) => w.tempZone === zone);

  return (
    <AppShell>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold agri-text-primary">Cold-Storage Capacity Explorer</h1>
          <p className="text-xs agri-text-secondary">
            PostGIS radius & temperature-zone compatibility search (`GET /api/v1/warehouses/nearby`)
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setZone(item)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium capitalize transition ${
                zone === item
                  ? "border-emerald-600 bg-emerald-600/15 text-emerald-800 dark:text-emerald-300"
                  : "agri-border agri-card agri-text-secondary hover:border-emerald-600/40"
              }`}
            >
              {item}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {filtered.map((wh) => {
          const pctFree = Math.round((wh.availableCapacityKg / wh.totalCapacityKg) * 100);
          return (
            <div key={wh.id} className="agri-card rounded-2xl p-4 shadow-sm">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold agri-text-primary">{wh.name}</h2>
                  <p className="text-xs agri-text-secondary">
                    {wh.city} · {wh.distanceKm} km away
                  </p>
                </div>
                <span className="rounded-md bg-emerald-600/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-emerald-800 dark:text-emerald-300">
                  {wh.tempZone}
                </span>
              </div>

              <div className="mt-4">
                <div className="mb-1 flex justify-between text-xs">
                  <span className="agri-text-secondary">Available Capacity</span>
                  <span className="font-semibold agri-text-primary">
                    {wh.availableCapacityKg.toLocaleString("en-IN")} /{" "}
                    {wh.totalCapacityKg.toLocaleString("en-IN")} kg
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-emerald-950/15 dark:bg-slate-800">
                  <div className="h-full bg-emerald-600" style={{ width: `${pctFree}%` }} />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between text-[11px] agri-text-secondary">
                <span>{formatInr(wh.costPerKgDayInr, 2)} / kg / day</span>
                <DemoDataBadge label={wh.dataSource.toUpperCase()} />
              </div>
              <p className="mt-2 text-[10px] agri-text-muted">Verified at: <DateTime value={wh.verifiedAt} /></p>
            </div>
          );
        })}
      </div>

      {filtered.length === 0 ? (
        <div className="agri-card rounded-2xl p-8 text-center text-xs agri-text-secondary">
          No demo warehouses registered for temperature zone &ldquo;{zone}&rdquo;.
        </div>
      ) : null}
    </AppShell>
  );
}
