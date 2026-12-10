"use client";

import { useEffect, useState } from "react";

export const crops = ["Tomato", "Onion", "Potato"] as const;
export type Crop = typeof crops[number];
export type Series = { id: string; district: string; market: string; variety: string; grade: string;
  first_report: string; last_report: string; reporting_days: number; has_forecast: boolean };
export type Markets = { crop: Crop; series: Series[]; latest_report: string | null; latest_official: string | null };
export type Price = { observed_on: string; minimum: number; modal: number; maximum: number; source: string };
export type Options = { id: string; district: string; market: string; modal: number; source: string }[];
export type Analytics = { summary: { markets: number; observations: number; latest_report: string | null };
  monthly: { month: string; median: number; volatility: number | null; observations: number; reporting_days: number }[] };

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1/${path}`, init);
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Check the entered values and try again.");
  }
  return body;
}

export function useResource<T>(path: string | undefined) {
  const [state, set] = useState<{path?: string; value?: T; error?: string}>({});
  useEffect(() => {
    if (!path) return;
    const abort = new AbortController();
    request<T>(path, { signal: abort.signal }).then(value => set({ path, value })).catch(error => {
      if (!abort.signal.aborted) set({ path, error: error.message });
    });
    return () => abort.abort();
  }, [path]);
  return { value: path && state.path === path ? state.value : undefined,
    error: path && state.path === path ? state.error : undefined,
    loading: Boolean(path && state.path !== path) };
}

export function query(route: string, data: Record<string, string | number | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(data)) if (value !== undefined && value !== "") search.set(key, String(value));
  return `${route}?${search}`;
}

export function rupees(value: number | string, decimals = 0) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: decimals,
    minimumFractionDigits: 0 }).format(Number(value));
}

export function dateLabel(value: string | null | undefined, year = false) {
  return value ? new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: year ? "numeric" : undefined,
    timeZone: "UTC" }).format(new Date(value)) : "—";
}

export function seriesId(series: Series) { return JSON.stringify([series.id, series.variety, series.grade]); }
export const DEMO_DATE = "2025-10-15";
