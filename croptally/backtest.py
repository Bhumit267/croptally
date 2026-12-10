from decimal import Decimal

from croptally.db import connect


def compare_strategies():
    """Score choices using prior-day reports and illustrative transport costs."""
    with connect() as conn:
        result = conn.execute(
            """WITH markets(market, cost) AS (VALUES
                    ('Alwar (F&V)', 40), ('Jodhpur (F&V)(Paota)', 300), ('Udaipur (F&V)', 80)
               ), matched AS (
                   SELECT q.observed_on, q.market, q.modal AS actual, p.modal AS prior, m.cost
                   FROM curated_prices q
                   JOIN markets m USING (market)
                   JOIN curated_prices p
                     ON (p.district,p.market,p.commodity,p.variety,p.grade)
                     = (q.district,q.market,q.commodity,q.variety,q.grade)
                     AND p.observed_on = q.observed_on - 1
                   WHERE q.commodity='Tomato' AND q.variety='Other' AND q.grade='FAQ'
                   AND q.observed_on BETWEEN '2024-01-01' AND '2025-10-31'
               ), ranked AS (
                   SELECT *, count(*) OVER (PARTITION BY observed_on) AS candidates,
                          row_number() OVER (PARTITION BY observed_on ORDER BY prior DESC, market) AS top_price,
                          row_number() OVER (PARTITION BY observed_on ORDER BY prior-cost DESC, market) AS top_net
                   FROM matched
               ), outcomes AS (
                   SELECT observed_on,
                       max(50*(actual-cost)) FILTER (WHERE market='Alwar (F&V)') AS origin,
                       max(50*(actual-cost)) FILTER (WHERE top_price=1) AS price,
                       max(50*(actual-cost)) FILTER (WHERE top_net=1) AS net
                   FROM ranked WHERE candidates=3 GROUP BY observed_on
               ) SELECT count(*) AS days, min(observed_on) AS first_day, max(observed_on) AS last_day,
                         round(avg(origin), 2) AS origin_average,
                         round(avg(price), 2) AS highest_price_average,
                         round(avg(net), 2) AS highest_net_average,
                         count(*) FILTER (WHERE net>price) AS net_beats_price,
                         count(*) FILTER (WHERE net<price) AS net_loses_to_price,
                         count(*) FILTER (WHERE net=price) AS strategies_tie
                  FROM outcomes"""
        ).fetchone()
    return {key: float(value) if isinstance(value, Decimal) else value for key, value in result.items()}
