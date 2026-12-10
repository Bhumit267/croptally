"use client";

import { useState, type FormEvent } from "react";
import { ArrowUpRight, Plus, Scale, X } from "lucide-react";
import { dateLabel, query, request, rupees, useResource, type Crop, type Options, type Series } from "./data";
import { Notice } from "./notice";

const categories = ["transport", "handling", "fees", "packaging", "other"] as const;
type Category = typeof categories[number];
type Cost = { amount: string; basis: "fixed" | "per_quintal" };
type Costs = Record<Category, Cost>;
type Ranked = { market: string; rank: number; origin: boolean; price: string; source: string;
  gross: string; net: string; cost: string; difference_vs_origin: string | null;
  costs: { category: Category; basis: Cost["basis"]; amount: string; total: string }[] };
type Result = { observed_on: string; quantity: string; ranked: Ranked[]; unavailable: {market: string; reason: string}[] };
const labels = { transport: "Transport", handling: "Handling", fees: "Fees and commission", packaging: "Packaging", other: "Other" };

function emptyCosts(): Costs {
  return { transport: { amount: "", basis: "per_quintal" }, handling: { amount: "", basis: "per_quintal" },
    fees: { amount: "", basis: "per_quintal" }, packaging: { amount: "", basis: "per_quintal" }, other: { amount: "", basis: "per_quintal" } };
}

export function ComparePanel({ crop, origin }: {crop: Crop; origin: Series}) {
  const [day, setDay] = useState(origin.last_report);
  const [quantity, setQuantity] = useState("50");
  const [selected, setSelected] = useState<string[]>([]);
  const [candidate, setCandidate] = useState("");
  const [costs, setCosts] = useState<Record<string, Costs>>({});
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const available = useResource<{rows: Options}>(query("compare/options", {
    crop, variety: origin.variety, grade: origin.grade, observed_on: day,
  }));
  const options = available.value?.rows ?? [];
  const remaining = options.filter(option => option.id !== origin.id && !selected.includes(option.id));
  const marketName = (id: string) => options.find(option => option.id === id)?.market ?? id.split("/").slice(1).join("/");

  function updateCost(id: string, category: Category, change: Partial<Cost>) {
    const current = costs[id] ?? emptyCosts();
    setCosts({ ...costs, [id]: { ...current, [category]: { ...current[category], ...change } } });
    setResult(undefined);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    setResult(undefined);
    try {
      setResult(await request<Result>("compare", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ crop, variety: origin.variety, grade: origin.grade, observed_on: day,
          quantity, origin: origin.id, destinations: [origin.id, ...selected].map(market => ({ market,
            costs: categories.flatMap(category => {
              const cost = costs[market]?.[category];
              return cost?.amount ? [{ category, ...cost }] : [];
            }),
          })),
        }),
      }));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not compare markets.");
    } finally { setPending(false); }
  }

  return <>
    <section className="panel compare-panel">
      <div className="panel-head"><div><h2>Selling scenario</h2><p>{crop} · {origin.variety} · {origin.grade}</p></div><span className="metric-icon"><Scale size={18} aria-hidden /></span></div>
      <form onSubmit={submit}>
        <fieldset disabled={pending}>
          <div className="series-filters scenario-filters">
            <label>Quantity (quintals)<input type="number" step="0.01" min="0.01" max="100000" value={quantity} required
              onChange={event => { setQuantity(event.target.value); setResult(undefined); }} /></label>
            <label>Reporting date<input type="date" required min={origin.first_report} max={origin.last_report} value={day}
              onChange={event => { if (event.target.value) { setDay(event.target.value); setSelected([]); setCandidate(""); setResult(undefined); } }} /></label>
          </div>
          {available.error && <Notice error>{available.error}</Notice>}
          {available.value && !options.some(option => option.id === origin.id) && <Notice>The origin has no report on this date. Choose another date.</Notice>}
          <p className="form-note">Enter your cost estimates in INR. Empty fields contribute ₹0 to the calculation.</p>
          <div className="cost-grid">{[origin.id, ...selected].map(id => <article key={id} className="cost-card">
            <div className="cost-title"><strong>{marketName(id)}</strong>{id === origin.id ? <small>Origin</small> :
              <button className="icon-button" type="button" aria-label={`Remove ${marketName(id)}`} onClick={() => { setSelected(selected.filter(item => item !== id)); setResult(undefined); }}><X size={17} aria-hidden /></button>}</div>
            {categories.map(category => <div className="cost-row" key={category}>
              <label>{labels[category]}<input type="number" min="0" max="100000000" step="0.01" placeholder="0"
                value={costs[id]?.[category].amount ?? ""} onChange={event => updateCost(id, category, { amount: event.target.value })} /></label>
              <label><span className="sr-only">{labels[category]} basis</span><select value={costs[id]?.[category].basis ?? "per_quintal"}
                onChange={event => updateCost(id, category, { basis: event.target.value as Cost["basis"] })}>
                <option value="per_quintal">Per quintal</option><option value="fixed">Total cost</option></select></label>
            </div>)}
          </article>)}</div>
          <div className="scenario-actions">
            <label><span className="sr-only">Destination market</span><select value={candidate} onChange={event => setCandidate(event.target.value)}>
              <option value="">{available.loading ? "Loading markets…" : remaining.length ? "Choose a destination" : "No additional matching markets"}</option>
              {remaining.map(item => <option key={item.id} value={item.id}>{item.market} · {item.district}</option>)}
            </select></label>
            <button className="button secondary" type="button" disabled={!candidate || selected.length >= 7} onClick={() => {
              setSelected([...selected, candidate]); setCandidate(""); setResult(undefined);
            }}><Plus size={16} aria-hidden /> Add market</button>
            <button className="button primary" type="submit" disabled={!options.some(option => option.id === origin.id)}>
              {pending ? "Calculating…" : "Calculate net proceeds"} <ArrowUpRight size={16} aria-hidden />
            </button>
          </div>
        </fieldset>
      </form>
      {error && <Notice error>{error}</Notice>}
    </section>
    {result && <section className="panel" aria-live="polite">
      <div className="panel-head"><div><h2>Selling comparison</h2><p>{result.quantity} quintals · {dateLabel(result.observed_on, true)}</p></div></div>
      {result.ranked[0] && <div className="result-summary"><strong>{marketName(result.ranked[0].market)}{result.ranked.filter(item => item.rank === 1).length > 1 ? " shared first place" : " had the highest estimate"}.</strong>
        <span>{rupees(result.ranked[0].net, 2)} estimated net proceeds</span></div>}
      <div className="table-scroll"><table><thead><tr><th>Rank and market</th><th>Price/qtl</th><th>Gross</th><th>Costs</th><th>Net proceeds</th><th>Difference vs origin</th><th>Source</th></tr></thead>
        <tbody>{result.ranked.map(row => <tr key={row.market}><td>{row.rank}. {marketName(row.market)}{row.origin && " (origin)"}</td>
          <td>{rupees(row.price, 2)}</td><td>{rupees(row.gross, 2)}</td><td>{rupees(row.cost, 2)}</td><td><strong>{rupees(row.net, 2)}</strong></td>
          <td>{row.difference_vs_origin === null ? "—" : rupees(row.difference_vs_origin, 2)}</td><td>{row.source === "official" ? "OGD" : "Historical archive"}</td></tr>)}</tbody></table></div>
      {result.unavailable.map(item => <Notice key={item.market}>{marketName(item.market)} · {item.reason}</Notice>)}
      {result.ranked.some(row => row.costs.length > 0) && <details className="details"><summary>Itemized estimated costs</summary><ul>
        {result.ranked.flatMap(row => row.costs.map(cost => <li key={`${row.market}-${cost.category}`}>{marketName(row.market)} · {labels[cost.category]} · {rupees(cost.total, 2)}</li>))}
      </ul></details>}
      <p className="form-note">A destination’s gain over your origin is the extra selling cost it could absorb before the two estimates are equal.</p>
    </section>}
  </>;
}
