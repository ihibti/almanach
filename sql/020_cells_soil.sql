-- Per-cell soil constants: SWI = (w - w_wilt) / (w_fc - w_wilt) is linear in wg_racine,
-- so fitting swi = k * wg_racine + b gives w_wilt = -b / k and w_fc = (1 - b) / k.
SELECT
  cell_id,
  simpleLinearRegression(wg_racine, swi) AS kb,
  toFloat32(-kb.2 / kb.1) AS wilting_point,
  toFloat32((1 - kb.2) / kb.1) AS field_capacity
FROM farmanach.sim2_daily
WHERE date >= today() - 365
GROUP BY cell_id
HAVING kb.1 > 0
