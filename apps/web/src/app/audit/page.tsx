import { AppShell } from "@/components/AppShell";
import { DEMO_AUDIT_LOGS } from "@/lib/demo-data";
import { DateTime } from "@/components/DateTime";

export default function AuditPage() {
  return (
    <AppShell>
      <div className="mb-4">
        <h1 className="text-lg font-bold agri-text-primary">Immutable Audit Logs</h1>
        <p className="text-xs agri-text-secondary">
          Organization-scoped trail of telemetry anomalies, agent executions, approvals, and auth
          events
        </p>
      </div>

      <div className="agri-card overflow-x-auto rounded-2xl p-4 shadow-sm">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b agri-border text-[11px] agri-text-muted">
              <th className="pb-2.5 font-medium">Timestamp</th>
              <th className="pb-2.5 font-medium">Actor</th>
              <th className="pb-2.5 font-medium">Action</th>
              <th className="pb-2.5 font-medium">Entity</th>
              <th className="pb-2.5 font-medium">Details</th>
            </tr>
          </thead>
          <tbody>
            {DEMO_AUDIT_LOGS.map((entry) => (
              <tr key={entry.id} className="border-b agri-border/60">
                <td className="py-3 font-mono text-[11px] agri-text-muted"><DateTime value={entry.timestamp} /></td>
                <td className="py-3 agri-text-primary">{entry.actor}</td>
                <td className="py-3">
                  <span className="rounded bg-emerald-600/15 px-2 py-0.5 font-mono text-[11px] text-emerald-800 dark:text-emerald-300">
                    {entry.action}
                  </span>
                </td>
                <td className="py-3 font-medium agri-text-primary">{entry.entity}</td>
                <td className="py-3 agri-text-secondary">{entry.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
