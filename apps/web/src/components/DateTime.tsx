"use client";

import { createContext, useContext } from "react";
import { DEFAULT_TIME_ZONE, formatDateTimeIST } from "@/lib/format";

/** Wrap the app in this provider to apply an org or user time zone. */
export const TimeZoneContext = createContext<string>(DEFAULT_TIME_ZONE);

export function DateTime({ value }: { value: string }) {
  const timeZone = useContext(TimeZoneContext);
  return <>{formatDateTimeIST(value, { timeZone })}</>;
}
