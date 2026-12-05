SELECT
    if(cells.region = '', 'outside the region outlines', cells.region) AS region,
    count() AS n,
    avg(abs(latest.median - observed.swi)) AS mae,
    avg(abs(at_cutoff.swi - observed.swi)) AS persistence_mae,
    avg(latest.q10 <= observed.swi AND observed.swi <= latest.q90) AS coverage
FROM
(
    SELECT cell_id, cutoff, target_date,
           argMax(quantiles[11], made_at) AS median, argMax(quantiles[3], made_at) AS q10, argMax(quantiles[19], made_at) AS q90
    FROM farmanach.forecasts
    WHERE variable = 'swi' AND model_size = %(size)s AND inputs = %(inputs)s AND anchored_by = ''
      AND lead_day = %(lead)s AND cutoff BETWEEN %(first)s AND %(last)s
    GROUP BY cell_id, cutoff, target_date
) AS latest
INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last_target)s) AS observed
    ON observed.cell_id = latest.cell_id AND observed.date = latest.target_date
INNER JOIN (SELECT cell_id, date, swi FROM farmanach.sim2_daily WHERE date BETWEEN %(first)s AND %(last)s) AS at_cutoff
    ON at_cutoff.cell_id = latest.cell_id AND at_cutoff.date = latest.cutoff
INNER JOIN (SELECT cell_id, region FROM farmanach.cells FINAL) AS cells ON cells.cell_id = latest.cell_id
GROUP BY region
ORDER BY mae DESC
