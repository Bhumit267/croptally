export const views = ["overview", "markets", "compare", "forecasts", "analytics", "account"] as const;
export type View = typeof views[number];
