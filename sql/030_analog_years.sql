-- Stream A, task A4: analog years for one cutoff, all cells. Run by farmanach.data.analogs.fill().
-- For each cell and each earlier year, the day within 15 days of the cutoff's day of year closest in
-- |swi(day) - swi_now| + |d7(day) - d7_now| (d7 = change over the previous 7 days); keep the k closest years
-- and the number of days after that day until swi first reaches the trigger (NULL if not within 30 days).
INSERT INTO farmanach.analog_years (cell_id, cutoff, analog_year, distance, days_to_trigger)
WITH
    {cutoff:Date} AS c,
    now_state AS (
        SELECT cell_id,
               anyIf(swi, date = c) AS swi_now,
               anyIf(swi, date = c) - anyIf(swi, date = c - 7) AS d7_now
        FROM farmanach.sim2_daily
        WHERE date IN (c, c - 7)
        GROUP BY cell_id
        HAVING countIf(date = c) = 1 AND countIf(date = c - 7) = 1
    ),
    history AS (
        SELECT cell_id, date, toYear(date) AS year, toDayOfYear(date) - toDayOfYear(c) AS offset, swi,
               swi - lagInFrame(swi, 7) OVER w7 AS d7,
               count() OVER w7 AS rows_back,
               arrayFirstIndex(x -> x <= {trigger:Float32}, groupArray(swi) OVER w30) AS first_hit
        FROM farmanach.sim2_daily
        WHERE toYear(date) < toYear(c)
          AND toDayOfYear(date) - toDayOfYear(c) BETWEEN -{window:UInt16} - 7 AND {window:UInt16} + 30
        WINDOW w7 AS (PARTITION BY cell_id, toYear(date) ORDER BY date ROWS BETWEEN 7 PRECEDING AND CURRENT ROW),
               w30 AS (PARTITION BY cell_id, toYear(date) ORDER BY date ROWS BETWEEN 1 FOLLOWING AND 30 FOLLOWING)
    ),
    per_year AS (
        SELECT h.cell_id AS cell_id, h.year AS year,
               argMin((abs(h.swi - n.swi_now) + abs(h.d7 - n.d7_now), h.first_hit),
                      abs(h.swi - n.swi_now) + abs(h.d7 - n.d7_now)) AS best
        FROM history AS h
        INNER JOIN now_state AS n ON h.cell_id = n.cell_id
        WHERE abs(h.offset) <= {window:UInt16} AND h.rows_back = 8
        GROUP BY cell_id, year
    )
SELECT cell_id, c, year, toFloat32(best.1), if(best.2 = 0, NULL, toUInt16(best.2))
FROM per_year
ORDER BY cell_id, best.1
LIMIT {k:UInt16} BY cell_id
