"use client";

import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { dateLabel, rupees } from "./data";

export type Datum = { day: string; price?: number; predicted?: number; range?: [number, number] };

export function PriceChart({ data, label, window }: {
  data: Datum[]; label: string; window?: [number, number];
}) {
  const points = window ? data.map(point => ({ ...point, time: Date.parse(point.day) })) : data;
  const ticks = window ? Array.from({ length: 5 }, (_, index) =>
    window[0] + (window[1] - window[0]) * index / 4) : undefined;
  const axisDate = (value: string | number) =>
    typeof value === "number" ? new Date(value).toISOString() : value;
  return <div className="chart" role="img" aria-label={label}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <ComposedChart data={points} margin={{ top: 8, right: 14, bottom: 0, left: 2 }}>
        <defs><linearGradient id="price-shade" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#2d8064" stopOpacity={0.23}/><stop offset="100%" stopColor="#2d8064" stopOpacity={0.02}/>
        </linearGradient></defs>
        <CartesianGrid vertical={false} stroke="#e4ebe4" strokeDasharray="4 5" />
        <XAxis dataKey={window ? "time" : "day"} type={window ? "number" : "category"}
          domain={window} scale={window ? "linear" : "auto"} ticks={ticks}
          interval="preserveStartEnd" allowDataOverflow={Boolean(window)}
          minTickGap={34} tickFormatter={(day) => dateLabel(axisDate(day))} tickLine={false}
          axisLine={false} tickMargin={10} tick={{ fontSize: 11, fill: "#566760" }} />
        <YAxis width={66} domain={[0, "auto"]} tickFormatter={(value) => rupees(value)} tickLine={false}
          axisLine={false} tick={{ fontSize: 11, fill: "#566760" }} />
        <Tooltip labelFormatter={(value) => dateLabel(typeof value === "string" || typeof value === "number" ? axisDate(value) : null, true)} formatter={(value) => (
          Array.isArray(value) ? value.map(item => rupees(Number(item))).join(" – ") : rupees(Number(value))
        )} contentStyle={{ borderRadius: 12, borderColor: "#dce8df", fontSize: 13 }} />
        <Area type="linear" dataKey="range" name="Estimated range" stroke="none" fill="#a1c7af" fillOpacity={0.44} />
        <Area type="monotone" dataKey="price" name="Observed price" stroke="#287055" strokeWidth={2.5}
          fill="url(#price-shade)" dot={false} activeDot={{ r: 5 }} isAnimationActive={false} />
        <Line type="linear" dataKey="predicted" name="Forecast" stroke="#987431" strokeWidth={2}
          strokeDasharray="5 4" dot={{ r: 3 }} isAnimationActive={false} />
      </ComposedChart>
    </ResponsiveContainer>
  </div>;
}
