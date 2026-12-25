import { AppShell } from "@/components/AppShell";
import { DemoDataBadge } from "@/components/DemoDataBadge";
import { RiskScorePill } from "@/components/RiskScorePill";
import { SplitBuyerTable } from "@/components/SplitBuyerTable";
import { DEMO_BUYER_SPLIT, DEMO_ROUTES } from "@/lib/demo-data";
import { formatInr } from "@/lib/format";

export default function RescuePlannerPage() {
  return (
    <AppShell>
      <div className="agri-card mb-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl px-4 py-3 shadow-sm">
        <div>
          <h1 className="text-base font-bold agri-text-primary">
            Rescue Case #RC-209 · 1,000 kg Fresh Produce Redistribution
          </h1>
          <p className="text-xs agri-text-secondary">
            Order cancelled · Compare split-buyer allocations and alternative routes before approval
          </p>
        </div>
        <DemoDataBadge label="ILLUSTRATIVE MOCKUP · SYNTHETIC DATA" />
      </div>

      {/* Visual sorting banner to keep redistribution clear and intuitive */}
      <div className="agri-card mb-4 grid items-center gap-4 overflow-hidden rounded-2xl p-4 shadow-sm md:grid-cols-[220px_1fr]">
        <img
          src="/images/stage-quality-sorting.jpg"
          alt="Fresh tomato crate grading and redistribution"
          className="h-32 w-full rounded-xl object-cover"
        />
        <div>
          <h2 className="text-sm font-semibold agri-text-primary">
            Why Split-Buyer Redistribution Prevents Food Waste
          </h2>
          <p className="mt-1 text-xs leading-relaxed agri-text-secondary">
            When a wholesale buyer cancels a 1,000 kg order, SupplyShield AI checks nearby recorded
            demand across retailers, restaurants, wholesalers, and food processors. Any unverified
            or pending order requires partner confirmation and human approval before dispatch.
          </p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        <SplitBuyerTable allocations={DEMO_BUYER_SPLIT} targetKg={1000} />

        <div className="agri-card flex flex-col gap-3 rounded-2xl p-4 shadow-sm">
          <div>
            <h2 className="text-sm font-semibold agri-text-primary">Route Comparison</h2>
            <p className="text-[11px] agri-text-secondary">
              Powered by self-hosted OSRM or deterministic offline fallback
            </p>
          </div>
          {DEMO_ROUTES.map((route) => (
            <div
              key={route.routeId}
              className={`rounded-xl border p-3.5 ${
                route.recommended
                  ? "border-emerald-600/60 bg-emerald-600/12"
                  : "agri-border agri-card-muted"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold agri-text-primary">{route.label}</span>
                {route.recommended ? (
                  <span className="rounded bg-emerald-600/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 dark:text-emerald-300">
                    Fastest
                  </span>
                ) : null}
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
                <div>
                  <span className="block agri-text-muted">Distance</span>
                  <span className="font-semibold agri-text-primary">{route.distanceKm} km</span>
                </div>
                <div>
                  <span className="block agri-text-muted">ETA</span>
                  <span className="font-semibold agri-text-primary">
                    {route.estimatedMinutes} min
                  </span>
                </div>
                <div>
                  <span className="block agri-text-muted">Est. Fuel</span>
                  <span className="font-semibold agri-text-primary">
                    {formatInr(route.estimatedFuelCostInr)}
                  </span>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between text-[11px]">
                <span className="font-medium text-emerald-700 dark:text-emerald-300">
                  {route.timeSavedMinutes > 0
                    ? `Saves ~${route.timeSavedMinutes} min vs delayed route`
                    : "Baseline congested corridor"}
                </span>
                <RiskScorePill level={route.relativeRisk} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
