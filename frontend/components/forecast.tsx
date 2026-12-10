"use client";

import { useState } from "react";
import { PriceChart, type Datum } from "./charts";
import { dateLabel, query, rupees, useResource, type Crop, type Price, type Series } from "./data";
import { Notice } from "./notice";

type Score = { mae: number; rmse: number; smape: number; n: number };
type Prediction = { horizon: number; target_date: string; model: string; model_version: string;
  latest_input: string; price: number; lower_bound: number; upper_bound: number; holdout_actual: number | null;
  metrics: { selected: Score; models: Record<string, Score>; baseline: string; interval_target: number;
    interval_coverage: number; latest_observed: number; calibration_count: number } };
type ModelResponse = { rows: Prediction[]; as_of: string; reason: string | null };

const reasons: Record<string, string> = {
  no_reports: "This market series has no observations by the selected date.",
  stale_reports: "The last price report is too old for a current forecast. Turn on Historical demo to explore a dated example.",
  insufficient_evaluation: "This market series has no published forecast for this date. Try a series with denser reporting.",
};

export function ForecastPanel({ crop, series, through, history }: { crop: Crop; series: Series; through?: string; history: Price[] }) {
  const [horizon, setHorizon] = useState(7);
  const [quantity, setQuantity] = useState("50");
  const [waiting, setWaiting] = useState("0");
  const result = useResource<ModelResponse>(query("forecasts", {
    crop, market: series.id, variety: series.variety, grade: series.grade, as_of: through,
  }));
  const rows = result.value?.rows ?? [];
  const selected = rows.find(row => row.horizon === horizon) ?? rows.at(-1);
  if (!selected) return <section className="panel"><div className="panel-head"><div><h2>Price forecast</h2>
    <p>{series.market} · {series.variety} · {series.grade}</p></div></div><Notice error={Boolean(result.error)}>
    {result.error ?? (result.loading ? "Loading forecast…" : reasons[result.value?.reason ?? "insufficient_evaluation"])}
  </Notice></section>;

  const chart: Datum[] = history.map(row => ({ day: row.observed_on, price: Number(row.modal) }));
  if (chart.length) chart[chart.length - 1].predicted = chart[chart.length - 1].price;
  chart.push(...rows.map(row => ({ day: row.target_date, predicted: Number(row.price),
    range: [Number(row.lower_bound), Number(row.upper_bound)] as [number, number] })));
  const amount = Number(quantity);
  const waitCost = Number(waiting);
  const comparison = Boolean(quantity && Number.isFinite(amount) && amount > 0 && amount <= 100000 && waitCost >= 0 && waitCost <= 100000000);
  const now = amount * selected.metrics.latest_observed;
  const wait = amount * Number(selected.price) - waitCost;
  const low = amount * Number(selected.lower_bound) - waitCost;
  const high = amount * Number(selected.upper_bound) - waitCost;
  return <>
    <section className="panel chart-panel">
      <div className="panel-head"><div><h2>Price forecast</h2><p>{series.market} · INR per quintal · issued for {dateLabel(result.value?.as_of, true)}</p></div></div>
      <div className="crop-switch forecast-switch" role="group" aria-label="Forecast horizon">{rows.map(row => <button key={row.horizon} type="button"
        aria-pressed={selected.horizon === row.horizon} className={selected.horizon === row.horizon ? "active" : ""}
        onClick={() => setHorizon(row.horizon)}>{row.horizon} {row.horizon === 1 ? "day" : "days"}</button>)}</div>
      <div className="forecast-facts"><div><small>Estimated price · {dateLabel(selected.target_date, true)}</small><strong>{rupees(selected.price, 2)}</strong></div>
        <div><small>Estimated range</small><strong>{rupees(selected.lower_bound)} – {rupees(selected.upper_bound)}</strong></div>
        <div><small>Model · holdout MAE</small><strong>{selected.model} · {rupees(selected.metrics.selected.mae)}</strong></div></div>
      <PriceChart data={chart} label="Observed modal prices with projected prices and uncertainty ranges" />
      <p className="form-note">{Math.round(selected.metrics.interval_coverage * 100)}% of {selected.metrics.selected.n} holdout prices fell within intervals calibrated to {(selected.metrics.interval_target * 100).toFixed(0)}% coverage.</p>
      {through && <p className="form-note">Observed after the demo cutoff on {dateLabel(selected.target_date, true)} · {selected.holdout_actual === null ? "No matching report" : rupees(selected.holdout_actual, 2)}</p>}
      <details className="details"><summary>Model evaluation and data cutoff</summary><p>Latest input {dateLabel(selected.latest_input, true)} · Version {selected.model_version} · Baseline {selected.metrics.baseline}</p>
        <div className="table-scroll"><table><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>sMAPE</th><th>Reports scored</th></tr></thead>
          <tbody>{Object.entries(selected.metrics.models).map(([name, score]) => <tr key={name}><td>{name}</td><td>{rupees(score.mae, 2)}</td><td>{rupees(score.rmse, 2)}</td><td>{score.smape}%</td><td>{score.n}</td></tr>)}</tbody></table></div></details>
    </section>
    <section className="panel">
      <div className="panel-head"><div><h2>Sell now or wait</h2><p>Compare the latest observed price with the selected forecast after any additional cost of waiting.</p></div></div>
      <div className="series-filters scenario-filters"><label>Quantity (quintals)<input type="number" step="0.01" min="0.01" max="100000" value={quantity} onChange={e => setQuantity(e.target.value)} /></label>
        <label>Extra cost of waiting (₹ total)<input type="number" step="0.01" min="0" max="100000000" value={waiting} onChange={e => setWaiting(e.target.value)} /></label></div>
      {comparison ? <div className="forecast-facts"><div><small>Sell at last observed price</small><strong>{rupees(now, 2)}</strong></div>
        <div><small>Wait {selected.horizon} days · expected after extra cost</small><strong>{rupees(wait, 2)}</strong></div>
        <div><small>Wait · estimated range after extra cost</small><strong>{rupees(low, 2)} – {rupees(high, 2)}</strong></div></div>
        : <Notice>Enter a positive quantity and a valid waiting cost.</Notice>}
      <p className="form-note">Costs shared by both scenarios are excluded. Use Compare markets to itemize selling costs.</p>
    </section>
  </>;
}
