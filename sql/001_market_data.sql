CREATE TABLE IF NOT EXISTS ingestion_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'succeeded', 'failed')),
    counts jsonb NOT NULL DEFAULT '{}'::jsonb,
    error text
);

CREATE TABLE IF NOT EXISTS observations (
    district text NOT NULL,
    market text NOT NULL,
    commodity text NOT NULL CHECK (commodity IN ('Tomato', 'Onion', 'Potato')),
    variety text NOT NULL,
    grade text NOT NULL,
    observed_on date NOT NULL,
    source text NOT NULL CHECK (source IN ('archive', 'official')),
    minimum numeric(13,2) NOT NULL CHECK (minimum > 0),
    modal numeric(13,2) NOT NULL,
    maximum numeric(13,2) NOT NULL,
    run_id bigint NOT NULL REFERENCES ingestion_runs(id),
    PRIMARY KEY (district, market, commodity, variety, grade, observed_on, source),
    CHECK (minimum <= modal AND modal <= maximum)
);

CREATE INDEX IF NOT EXISTS observations_commodity_date ON observations (commodity, observed_on DESC);

CREATE TABLE IF NOT EXISTS ingestion_rejections (
    run_id bigint NOT NULL REFERENCES ingestion_runs(id),
    reason text NOT NULL,
    raw_record jsonb NOT NULL
);

CREATE OR REPLACE VIEW curated_prices WITH (security_invoker = true) AS
SELECT DISTINCT ON (district, market, commodity, variety, grade, observed_on)
    district, market, commodity, variety, grade, observed_on, source, minimum, modal, maximum
FROM observations
ORDER BY district, market, commodity, variety, grade, observed_on, (source = 'official') DESC;

CREATE OR REPLACE VIEW monthly_prices WITH (security_invoker = true) AS
SELECT district, market, commodity, variety, grade,
       date_trunc('month', observed_on)::date AS month,
       count(*) AS reporting_days,
       round(avg(modal), 2) AS average_modal,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY modal)::numeric, 2) AS median_modal,
       round(stddev_samp(modal), 2) AS volatility,
       min(minimum) AS lowest_price,
       max(maximum) AS highest_price
FROM curated_prices
GROUP BY district, market, commodity, variety, grade, date_trunc('month', observed_on)::date;

ALTER TABLE observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ingestion_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE ingestion_rejections ENABLE ROW LEVEL SECURITY;
