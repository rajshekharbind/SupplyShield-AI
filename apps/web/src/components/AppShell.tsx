"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Bot, FileCheck2, MapPin, Sprout, Warehouse } from "lucide-react";
import { DemoDataBadge } from "./DemoDataBadge";
import { OfflineBanner } from "./OfflineBanner";
import { ThemeToggle } from "./ThemeToggle";

const NAV_ITEMS = [
  { href: "/", label: "Command Center", icon: Activity },
  { href: "/rescue-planner", label: "Rescue Planner", icon: MapPin },
  { href: "/warehouses", label: "Warehouses", icon: Warehouse },
  { href: "/agents", label: "Agents", icon: Bot },
  { href: "/audit", label: "Audit Logs", icon: FileCheck2 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-emerald-700 focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>
      <header
        className="sticky top-0 z-30 border-b agri-border backdrop-blur-md"
        style={{ background: "var(--bg-header)" }}
      >
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600/15 text-emerald-700 ring-1 ring-emerald-600/30 dark:text-emerald-300">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight agri-text-primary">
                SupplyShield AI
              </div>
              <div className="text-[11px] agri-text-secondary">
                Agri Cold-Chain Rescue Network
              </div>
            </div>
          </Link>

          <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "bg-emerald-600/15 text-emerald-800 ring-1 ring-emerald-600/35 dark:text-emerald-300"
                      : "agri-text-secondary hover:bg-emerald-600/10"
                  }`}
                >
                  <Icon aria-hidden="true" className="h-3.5 w-3.5" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <DemoDataBadge />
            <ThemeToggle />
            <Link
              href="/login"
              className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-600"
            >
              Sign In
            </Link>
          </div>
        </div>
      </header>

      <OfflineBanner />

      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-5 sm:px-6">{children}</main>

      <footer
        className="border-t agri-border px-6 py-3 text-center text-[11px] agri-text-muted backdrop-blur-sm"
        style={{ background: "var(--bg-header)" }}
      >
        Open-source Apache-2.0 · Relative spoilage-risk estimates do NOT establish microbiological
        food safety. All demo capacities, prices, and commitments are synthetic placeholders.
      </footer>
    </div>
  );
}
