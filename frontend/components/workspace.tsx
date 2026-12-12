"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BarChart3, CalendarDays,
  ChartNoAxesCombined, ChevronRight, CircleHelp, Compass, Database, MapPin, Scale, Sprout, UserRound } from "lucide-react";
import { PriceChart } from "./charts";
import { ComparePanel } from "./compare";
import { ForecastPanel } from "./forecast";
import { AccountPanel } from "./account";
import { crops, dateLabel, DEMO_DATE, query, rupees, seriesId, useResource,
  type Analytics, type Crop, type Markets, type Price } from "./data";
import { Notice } from "./notice";
import type { View } from "./views";

const navigation = [
  { id: "overview", href: "/", label: "Overview", icon: Activity },
  { id: "markets", href: "/markets", label: "Market explorer", icon: Compass },
  { id: "compare", href: "/compare", label: "Compare markets", icon: Scale },
  { id: "forecasts", href: "/forecasts", label: "Price forecasts", icon: ChartNoAxesCombined },
  { id: "analytics", href: "/analytics", label: "Historical analytics", icon: BarChart3 },
  { id: "account", href: "/account", label: "Account", icon: UserRound },
] as const;

function Shell({ view, children }: { view: View; children: React.ReactNode }) {
  const active = navigation.find(item => item.id === view)!;
  return <div className="shell">
    <a className="skip" href="#main">Skip to content</a>
    <aside className="sidebar">
      <Link href="/" className="brand"><span className="brand-mark"><Sprout size={24} aria-hidden /></span><span>CropTally</span></Link>
      <div className="workspace-label">WORKSPACE</div>
      <nav aria-label="Main navigation">{navigation.map(({ id, href, label, icon: Icon }) => (
        <Link key={id} href={href} className={view === id ? "nav-link current" : "nav-link"}
          aria-current={view === id ? "page" : undefined}><Icon size={17} aria-hidden /><span>{label}</span></Link>
      ))}</nav>
      <div className="side-source"><Database size={17} aria-hidden /><div><strong>Data sources</strong>
        <a href="https://data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi">AGMARKNET via OGD India <ArrowUpRight size={12} aria-hidden /></a></div></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div><span>Workspace</span><ChevronRight size={15} aria-hidden /><strong>{active.label}</strong></div>
        <span className="location"><MapPin size={15} aria-hidden /> Rajasthan, India</span></header>
      <main id="main" className="main" tabIndex={-1}>{children}</main>
    </div>
  </div>;
}

export default function Workspace({ view }: { view: View }) {
  const [crop, setCrop] = useState<Crop>("Tomato");
  const [selected, setSelected] = useState("");
  const [historical, setHistorical] = useState(view === "forecasts");
  const [days, setDays] = useState(90);
  const [district, setDistrict] = useState("");
  const [variety, setVariety] = useState("");
  const through = historical ? DEMO_DATE : undefined;
  const marketData = useResource<Markets>(view !== "account" ? query("markets", { crop, through }) : undefined);
  const analytics = useResource<Analytics>(view === "overview" || view === "analytics"
    ? query("analytics", { crop, through }) : undefined);
  const all = useMemo(() => marketData.value?.series ?? [], [marketData.value]);
  const districts = [...new Set(all.map(item => item.district))].sort();
  const varieties = [...new Set(all.filter(item => !district || item.district === district).map(item => item.variety))].sort();
  const series = useMemo(() => [...all].filter(item => (!district || item.district === district) && (!variety || item.variety === variety))
    .sort((a, b) => (view === "forecasts" ? Number(b.has_forecast) - Number(a.has_forecast) : 0)
      || b.last_report.localeCompare(a.last_report) || b.reporting_days - a.reporting_days), [all, district, variety, view]);
  const current = series.find(item => seriesId(item) === selected) ?? series[0];
  const history = useResource<{rows: Price[]}>(current && ["overview", "markets", "forecasts"].includes(view)
    ? query("prices", { crop, through, days, market: current.id, variety: current.variety, grade: current.grade }) : undefined);
  const records = history.value?.rows ?? [];
  const last = records.at(-1);
  const previous = records.at(-2);
  const windowEnd = through ?? current?.last_report;
  const endTime = windowEnd ? Date.parse(windowEnd) : undefined;
  const windowStart = endTime === undefined ? undefined : endTime - (days - 1) * 86_400_000;
  const change = last && previous && Number(previous.modal) ? (Number(last.modal) / Number(previous.modal) - 1) * 100 : undefined;
  const selectedLabel = current ? `${current.market} · ${current.variety} · ${current.grade}` : "Selected market";

  return <Shell view={view}>
    {view === "account" ? <AccountPanel /> : <>
      <div className="page-intro">
        <div><h1>{navigation.find(item => item.id === view)?.label}</h1><p>{({
          overview: "Wholesale crop prices and selling opportunities across Rajasthan.",
          markets: "Find reported prices by crop, district, market, variety and grade.",
          compare: "See which market leaves you with more after selling costs.",
          forecasts: "Explore price scenarios and the uncertainty around them.",
          analytics: "Explore long-term price patterns and reporting coverage.",
        })[view]}</p></div>
        <span className="date-tag"><CalendarDays size={15} aria-hidden /> {historical ? `Demo · ${dateLabel(DEMO_DATE, true)}` :
          marketData.value?.latest_report
            ? `${marketData.value.latest_official ? "Data" : "Archive"} through ${dateLabel(marketData.value.latest_report, true)}`
            : "Rajasthan pilot"}</span>
      </div>
      {view === "overview" && <section className="hero">
        <div className="hero-copy"><span className="hero-caption"><Sprout size={15} aria-hidden /> RAJASTHAN CROP MARKETS</span>
          <h2>Make your next sale count.</h2><p>Compare wholesale prices and see what you could keep after transport and selling costs.</p>
          <Link className="button hero-button" href="/compare">Compare markets <ArrowRight size={16} aria-hidden /></Link></div>
      </section>}
      <div className="filter-bar">
        <div className="crop-switch" role="group" aria-label="Crop">{crops.map(item => <button type="button" key={item}
          aria-pressed={crop === item} onClick={() => { setCrop(item); setSelected(""); setDistrict(""); setVariety(""); }}
          className={crop === item ? "active" : ""}>{item}</button>)}</div>
        <label className="demo-toggle"><input type="checkbox" checked={historical} onChange={event => setHistorical(event.target.checked)} /> Historical demo</label>
      </div>
      {marketData.error && <Notice error>{marketData.error}</Notice>}
      {view === "overview" && <div className="metric-grid">
        <Metric label="Markets tracked" value={analytics.value?.summary.markets.toLocaleString("en-IN") ?? "—"} detail={`${crop} · Rajasthan`} icon={MapPin} />
        <Metric label="Latest modal price" value={last ? rupees(last.modal) : "—"} detail={last ? `${dateLabel(last.observed_on)} · per quintal` : "Selected series"} icon={BarChart3} />
        <Metric label="Change since previous report" value={change === undefined ? "—" : `${change > 0 ? "+" : ""}${change.toFixed(1)}%`}
          detail={previous ? dateLabel(previous.observed_on, true) : "Selected series"} icon={change !== undefined && change < 0 ? ArrowDownRight : ArrowUpRight} />
      </div>}
      {view !== "analytics" && <section className="panel series-panel">
        <div className="panel-head"><div><h2>{view === "compare" ? "Choose your origin market" : "Select a market series"}</h2>
          <p>Each series uses one variety and grade.</p></div></div>
        <div className="series-filters">
          <label>District<select value={district} onChange={event => { setDistrict(event.target.value); setVariety(""); }}>
            <option value="">All districts</option>{districts.map(item => <option key={item}>{item}</option>)}</select></label>
          <label>Variety<select value={variety} onChange={event => setVariety(event.target.value)}>
            <option value="">All varieties</option>{varieties.map(item => <option key={item}>{item}</option>)}</select></label>
          <label>Market series<select value={current ? seriesId(current) : ""} onChange={event => setSelected(event.target.value)}>
            {series.length === 0 && <option value="">{marketData.loading ? "Loading markets…" : "No matching markets"}</option>}
            {series.map(item => <option key={seriesId(item)} value={seriesId(item)}>{item.market} · {item.variety} · {item.grade}</option>)}
          </select></label>
        </div>
      </section>}
      {(view === "overview" || view === "markets") && <section className="panel chart-panel">
        <div className="panel-head"><div><h2>Wholesale price trend</h2><p>{selectedLabel} · INR per quintal</p></div>
          <label className="sr-only" htmlFor="window">Reporting window</label><select id="window" className="small-select" value={days} onChange={event => setDays(Number(event.target.value))}>
            <option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>1 year</option></select></div>
        {history.error ? <Notice error>{history.error}</Notice> : records.length > 1
          ? <PriceChart data={records.map(row => ({ day: row.observed_on, price: Number(row.modal) }))}
              window={windowStart !== undefined && endTime !== undefined ? [windowStart, endTime] : undefined}
              label={`${crop} modal price over time in ${current?.market}`} />
          : <Notice>{history.loading ? "Loading observations…" : "The selected window has too few reports to chart."}</Notice>}
        {windowStart !== undefined && last && <p className="form-note">
          Window {dateLabel(new Date(windowStart).toISOString(), true)} to {dateLabel(windowEnd, true)}.
          {" "}{records.length} reported {records.length === 1 ? "date" : "dates"} for this series
          {" "}from {dateLabel(records[0].observed_on, true)} to {dateLabel(last.observed_on, true)}.
        </p>}
        {records.length > 0 && <details className="details"><summary>View the latest reported prices</summary><div className="table-scroll">
          <table><thead><tr><th>Reporting date</th><th>Minimum</th><th>Modal</th><th>Maximum</th><th>Source</th></tr></thead><tbody>
            {[...records].reverse().slice(0, 12).map(row => <tr key={row.observed_on}><td>{dateLabel(row.observed_on, true)}</td>
              <td>{rupees(row.minimum)}</td><td>{rupees(row.modal)}</td><td>{rupees(row.maximum)}</td><td>{row.source === "official" ? "OGD" : "Historical archive"}</td></tr>)}
          </tbody></table></div></details>}
      </section>}
      {view === "compare" && current && <ComparePanel key={`${crop}:${seriesId(current)}:${current.last_report}`}
        crop={crop} origin={current} />}
      {view === "forecasts" && current && <ForecastPanel crop={crop} series={current} through={through} history={records} />}
      {view === "analytics" && <AnalyticsPanel result={analytics.value} loading={analytics.loading} error={analytics.error} />}
      <footer className="foot"><CircleHelp size={16} aria-hidden /> Wholesale modal prices are reference values. Actual sale proceeds depend on quality, negotiations and costs.</footer>
    </>}
  </Shell>;
}

function Metric({ label, value, detail, icon: Icon }: { label: string; value: string; detail: string; icon: typeof MapPin }) {
  return <article className="metric"><div className="metric-label"><span>{label}</span><span className="metric-icon"><Icon size={17} aria-hidden /></span></div>
    <strong>{value}</strong><small>{detail}</small></article>;
}

function AnalyticsPanel({ result, loading, error }: { result?: Analytics; loading: boolean; error?: string }) {
  if (error || !result) return <Notice error={Boolean(error)}>{error ?? (loading ? "Loading analytics…" : "No analytics available.")}</Notice>;
  return <section className="panel chart-panel">
    <div className="panel-head"><div><h2>Monthly price and reporting trends</h2><p>Median modal price across reported varieties and grades · INR per quintal</p></div></div>
    {result.monthly.length > 1 && <PriceChart data={result.monthly.map(row => ({ day: row.month, price: Number(row.median) }))} label="Monthly median modal price" />}
    <div className="table-scroll"><table><thead><tr><th>Month</th><th>Median</th><th>Volatility (SD)</th><th>Observations</th><th>Reporting days</th></tr></thead>
      <tbody>{[...result.monthly].reverse().map(row => <tr key={row.month}><td>{new Intl.DateTimeFormat("en-IN", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(row.month))}</td>
        <td>{rupees(row.median)}</td><td>{row.volatility === null ? "—" : rupees(row.volatility)}</td><td>{row.observations}</td><td>{row.reporting_days}</td></tr>)}</tbody></table></div>
  </section>;
}
