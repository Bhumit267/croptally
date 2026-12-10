CREATE TABLE IF NOT EXISTS forecasts (
    district text NOT NULL,
    market text NOT NULL,
    commodity text NOT NULL,
    variety text NOT NULL,
    grade text NOT NULL,
    as_of date NOT NULL,
    horizon smallint NOT NULL CHECK (horizon IN (1, 3, 7)),
    model text NOT NULL,
    model_version text NOT NULL,
    latest_input date NOT NULL,
    generated_at timestamptz NOT NULL DEFAULT now(),
    price numeric(13,2) NOT NULL CHECK (price >= 0),
    lower_bound numeric(13,2) NOT NULL,
    upper_bound numeric(13,2) NOT NULL,
    holdout_actual numeric(13,2),
    metrics jsonb NOT NULL,
    PRIMARY KEY (district, market, commodity, variety, grade, as_of, horizon),
    CHECK (latest_input <= as_of AND lower_bound >= 0 AND lower_bound <= price AND price <= upper_bound)
);
ALTER TABLE forecasts ENABLE ROW LEVEL SECURITY;
