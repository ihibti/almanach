-- Stream A: for the demo farm's four SIM2 cells, in how many years since 1970 did the soil,
-- still above the maize trigger on 18 June, fall to it within the next 14 days?
-- Reads the full SIM2 history in sim2_daily (205.7 million rows, 1970 to yesterday).
SELECT
    count() AS cell_years,
    countIf(crossed = 1) AS crossed_years,
    round(countIf(crossed = 1) / count(), 2) AS share,
    groupArrayIf(year, crossed = 1 AND cell_id = 372018810) AS years_crossed_one_cell
FROM
(
    SELECT cell_id, toYear(date) AS year,
           anyIf(swi, toMonth(date) = 6 AND toDayOfMonth(date) = 18) AS swi_on_18_june,
           minIf(swi, date > makeDate(toYear(date), 6, 18) AND date <= makeDate(toYear(date), 7, 2)) AS lowest_next_14_days,
           toUInt8(lowest_next_14_days <= 0.45) AS crossed
    FROM farmanach.sim2_daily
    WHERE cell_id IN (364018810, 372018810, 372018730, 380018810)
      AND toYear(date) < 2025
      AND toMonth(date) IN (6, 7)
    GROUP BY cell_id, year
    HAVING swi_on_18_june > 0.45
)
