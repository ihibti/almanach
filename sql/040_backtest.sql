INSERT INTO farmanach.backtest_scores (season, lead_day, model_size, inputs, method, n, mae, quantile_loss, coverage, onset_cases, onset_events, brier_skill, value)
SELECT
    %(season)s, lead_day, %(size)s, %(inputs)s, 'timestral', n, mae, quantile_loss, coverage, onset_cases, onset_events,
    if(onset_cases = 0 OR rate = 0 OR rate = 1, NULL, 1 - squared_error / (rate * (1 - rate))),
    if(onset_cases = 0 OR rate = 0 OR rate = 1, NULL, (least(%(ratio)s, rate) - expense) / (least(%(ratio)s, rate) - %(ratio)s * rate))
FROM
(
    SELECT
        lead_day,
        count() AS n,
        avg(abs(quantiles[11] - realized)) AS mae,
        avg(arrayAvg(arrayMap((q, l) -> greatest(l * (realized - q), (l - 1) * (realized - q)), quantiles, [0.01, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.99]))) AS quantile_loss,
        avg(quantiles[3] <= realized AND realized <= quantiles[19]) AS coverage,
        countIf(onset) AS onset_cases,
        countIf(onset AND event) AS onset_events,
        avgIf(event, onset) AS rate,
        avgIf(pow(p - event, 2), onset) AS squared_error,
        avgIf(if(p > %(ratio)s, %(ratio)s, event), onset) AS expense
    FROM
    (
        SELECT latest.lead_day AS lead_day, latest.quantiles AS quantiles, latest.p AS p, observed.swi AS realized,
               at_cutoff.swi > latest.trigger_value AS onset, observed.swi <= latest.trigger_value AS event
        FROM
        (
            SELECT cell_id, cutoff, lead_day, target_date,
                   argMax(quantiles, made_at) AS quantiles, argMax(p_below_trigger, made_at) AS p, argMax(trigger_value, made_at) AS trigger_value
            FROM farmanach.forecasts
            WHERE variable = 'swi' AND model_size = %(size)s AND inputs = %(inputs)s AND anchored_by = ''
              AND cutoff BETWEEN %(first)s AND %(last)s
            GROUP BY cell_id, cutoff, lead_day, target_date
        ) AS latest
        INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last_target)s) AS observed
            ON observed.cell_id = latest.cell_id AND observed.date = latest.target_date
        INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last)s) AS at_cutoff
            ON at_cutoff.cell_id = latest.cell_id AND at_cutoff.date = latest.cutoff
    )
    GROUP BY lead_day
);

INSERT INTO farmanach.backtest_scores (season, lead_day, model_size, inputs, method, n, mae, quantile_loss, coverage, onset_cases, onset_events, brier_skill, value)
SELECT
    %(season)s, lead_day, %(size)s, %(inputs)s, 'persistence', n, mae, NULL, NULL, onset_cases, onset_events,
    if(onset_cases = 0 OR rate = 0 OR rate = 1, NULL, 1 - squared_error / (rate * (1 - rate))),
    if(onset_cases = 0 OR rate = 0 OR rate = 1, NULL, (least(%(ratio)s, rate) - expense) / (least(%(ratio)s, rate) - %(ratio)s * rate))
FROM
(
    SELECT
        lead_day,
        count() AS n,
        avg(abs(swi_now - realized)) AS mae,
        countIf(onset) AS onset_cases,
        countIf(onset AND event) AS onset_events,
        avgIf(event, onset) AS rate,
        avgIf(pow(event, 2), onset) AS squared_error,
        avgIf(event, onset) AS expense
    FROM
    (
        SELECT latest.lead_day AS lead_day, observed.swi AS realized, at_cutoff.swi AS swi_now,
               at_cutoff.swi > latest.trigger_value AS onset, observed.swi <= latest.trigger_value AS event
        FROM
        (
            SELECT cell_id, cutoff, lead_day, target_date, argMax(trigger_value, made_at) AS trigger_value
            FROM farmanach.forecasts
            WHERE variable = 'swi' AND model_size = %(size)s AND inputs = %(inputs)s AND anchored_by = ''
              AND cutoff BETWEEN %(first)s AND %(last)s
            GROUP BY cell_id, cutoff, lead_day, target_date
        ) AS latest
        INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last_target)s) AS observed
            ON observed.cell_id = latest.cell_id AND observed.date = latest.target_date
        INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last)s) AS at_cutoff
            ON at_cutoff.cell_id = latest.cell_id AND at_cutoff.date = latest.cutoff
    )
    GROUP BY lead_day
)
