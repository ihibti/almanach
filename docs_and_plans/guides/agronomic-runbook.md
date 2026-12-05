# Agronomic runbook

Published thresholds that map a forecast variable to an action. Every figure comes from a page opened on 2026-12-05. Terre-net, pleinchamp, reussir and fwi are trade press quoting Arvalis, Terres Inovia, ITB or BBRO. All cost figures are approximate.

The agents may cite only what is in this file. A threshold that is not here is "not found", never an estimate.

## Best supported, and easiest to check against a quantile forecast

1. FAO frost tables: minimum temperature against the 10% kill temperature.
2. Maize sowing at soil temperature ≥ 10 °C.
3. The FAO-56 depletion trigger for irrigation.
4. Beef heat-index bands 75/79/84 with their multi-day rules.
5. Trafficability as a percentage of field capacity (modelled values).

## 1. Sowing

| Variable | Threshold | Condition | Action | Source |
|---|---|---|---|---|
| Soil T, 5 cm, morning | ≥ 10 °C, with 3 dry days after | maize, France | sow | https://www.terre-net.fr/observatoire-technique-culturale/strategie-technique-culturale/article/mais-viser-la-bonne-date-de-semis-217-206971.html |
| Soil T, 2 in | ≥ 50 °F, steady or rising for 24 to 48 h | maize, soybean, US | sow | https://cropwatch.unl.edu/early-planting-using-soil-temperature-windows-corn-and-soybean/ |
| Soil T | about 10 °C | soybean, France | sow | https://www.terre-net.fr/terres-inovia/article/136814/pensez-au-soja-pour-les-semis-de-printemps |
| Soil T, 5 cm | ≥ 8 °C | sunflower, France | sow | https://www.terre-net.fr/observatoire-technique-culturale/strategie-technique-culturale/article/tournesol-reussir-l-installation-c-est-essentiel-217-146539.html |
| Soil T | > 8 °C, drained to 15–20 cm | potato, France | plant | https://www.terre-net.fr/pommes-de-terre/article/897283/pomme-de-terre-bien-preparer-les-plantations |
| Soil T | germinates from 3 °C, slow below 5 °C | sugar beet, UK | drill | https://www.fwi.co.uk/arable/sugar-beet/tips-on-establishing-high-yielding-sugar-beet-crops |
| Soil T | spring wheat 37 °F, barley 40 °F, canola 50 °F, sugar beet 50 °F, maize 55 °F, soybean 59 °F, sunflower 60 °F | US | sow | https://cropwatch.unl.edu/soil-temperature-guide-planting-agronomic-crops-nebraska |
| Seed-zone T | ≥ 5 °C, three-day average | canola | sow | https://www.canolacouncil.org/canola-encyclopedia/plant-establishment/time-of-seeding/ |
| Air T | ≤ 28 °F for 1 to 2 h is lethal; 30 °F burns leaves only | young maize | reassess after 3 to 5 days | https://www.agry.purdue.edu/ext/corn/news/timeless/FrostedCorn.html |
| Air T | −6 to −7 °C | emerged sugar beet | expect plant losses | https://www.terre-net.fr/betterave/article/177735/des-semis-sous-de-bonnes-conditions-mais-de-grosses-inquietudes-vis-a-vis-du-gel |

Not found: winter rapeseed soil temperature; a consecutive-days rule for any crop except canola.

## 2. Field access (trafficability)

| Variable | Threshold | Condition | Action | Source |
|---|---|---|---|---|
| 0–10 cm moisture, % of field capacity | above 85% clay; 89% clay loam; 92% loam and silt loam; 94–95% sandy loam and sand | modelled, California | stay off | https://escholarship.org/content/qt1590v33s/qt1590v33s.pdf |
| Rain-free days to reach it | at ET 3 mm/day: sandy loam 6, loam 12, clay 16; at ET 6 mm/day: 3, 5, 13 | after deep wetting | wait | same |
| Days after rain | 4 to 5 in early spring and autumn; 2 to 3 in late spring and early autumn | Irish grassland | wait | https://teagasc.ie/news--events/daily/finding-a-suitable-soil-moisture-range-for-safe-field-operations-in-grassland/ |

## 3. Irrigation (FAO-56)

| Variable | Threshold | Condition | Action | Source |
|---|---|---|---|---|
| Root-zone depletion | ≥ p × 1000 × (θFC − θWP) × root depth; depletion = yesterday − rain − irrigation + Kc × ET0 (simplified) | add 0.04 to p per mm/day of ETc below 5 | irrigate | https://www.fao.org/4/x0490e/x0490e0e.htm |
| p (root depth, m) | potato 0.35 (0.4–0.6); sunflower 0.45 (0.8–1.5); soybean 0.50 (0.6–1.3); maize 0.55 (1.0–1.7); winter wheat 0.55 (1.5–1.8); sugar beet 0.55 (0.7–1.2); rapeseed 0.60 (1.0–1.5) | | | same |
| θFC / θWP, m³/m³ | sand 0.07–0.17 / 0.02–0.07; sandy loam 0.18–0.28 / 0.06–0.16; loam 0.20–0.30 / 0.07–0.17; silt loam 0.22–0.36 / 0.09–0.21; clay 0.32–0.40 / 0.20–0.24 | | | https://www.fao.org/4/x0490e/x0490e0c.htm |
| Grain moisture | 50% on deep soils, 45% on shallow soils | maize, France | stop irrigating | https://www.pleinchamp.com/actualite/mais-grain-quand-arreter-l-irrigation |

## 4. Frost

Kill temperatures are chamber values; field values run slightly higher.

| Variable | Threshold (10% kill / 90% kill, °C) | Condition | Action | Source |
|---|---|---|---|---|
| Tmin | apple: tight cluster −3.9 / −7.9, full bloom −2.9 / −4.7, post bloom −1.9 / −3.0; peach first bloom −3.3 / −5.9; apricot full bloom −2.9 / −6.4 | | protect | https://www.fao.org/4/y7223e/y7223e0a.htm |
| Tmin | bud burst −3.9 / −8.9; first leaf −2.8 / −6.1; fourth leaf −2.2 / −2.8 | grapevine (Concord) | protect | same |
| Tmin range | potato −2 to −3 at germination, −1 to −2 at flowering; maize −2 to −3; tomato 0 to −1 | | cover | same |
| Gain | fleece 2 °F light, 4–6 °F medium, up to 8 °F heavy | vegetables | cover | https://extension.umd.edu/resource/row-covers/ |
| Gain | wind machine: one third of the inversion strength; candles 1.7–2.2 °C; sprinklers protect to about −7 °C | | | https://www.fao.org/4/y7223e/y7223e0d.htm |
| Gain | candles 2.5 °C; wind tower 1–1.5 °C with a limit of −3 °C; sprinklers to −8 °C | France, 2025 | | https://interreg-sudoe.eu/wp-content/uploads/2024/05/ETUDE-SOCIOECONOMIQUE-FR.pdf |

## 5. Harvest

| Variable | Threshold | Condition | Action | Source |
|---|---|---|---|---|
| Growing degree days, °F units | black layer near 2,650, kernel moisture about 30% | maize, US; base not stated | | https://ohioline.osu.edu/sites/ohioline/files/imce/Horticulture_and_Crop_Science/AGF-0101-Table1.pdf |
| Grain moisture | ≤ 25% | maize, US | harvest | https://www.agry.purdue.edu/ext/corn/News/timeless/HybridMaturity.html |
| Grain moisture | wheat traded at 15%, dry at once from 18%; rapeseed stored at 7.5–8% | UK | combine or dry | https://ahdb.org.uk/knowledge-library/grain-storage-moisture-targets-for-cereals-and-oilseed-rape |
| Grain moisture | 9–11% | sunflower, France | harvest | https://www.terre-net.fr/tournesol/article/902220/recolte-du-tournesol-quels-reperes-pour-decider-du-bon-moment |
| Grain moisture | 13% | soybean, US | harvest | https://cropwatch.unl.edu/harvest-soybeans-13-moisture |
| Dry days | about 3; bale at 15–18% | hay, US | mow | https://extension.unh.edu/resource/haymaking |
| Dry days | 2 to 3, with a 24 to 36 h wilt | baled silage, Ireland | mow | https://teagasc.ie/news--events/daily/top-tips-for-making-good-quality-baled-silage/ |

Not found: wheat degree days to maturity; French maize degree-day totals (base 6–30 °C); dry days needed for combining.

## 6. Cattle heat stress

- **Index, °F form:** THI = T − 0.55 × (1 − RH) × (T − 58), T in °F, RH as a fraction (https://animalscience.tamu.edu/?p=23005).
- **Index, °C form (dairy):** THI = (1.8·T + 32) − (0.55 − 0.0055·RH) × (1.8·T − 26), T in °C, RH in % (https://pmc.ncbi.nlm.nih.gov/articles/PMC6722315).
- **Loss rate:** about 0.2 kg of milk per index unit at or above 72 (https://doi.org/10.3168/jds.S0022-0302(00)75094-6).

| Variable | Threshold | Condition | Action | Source |
|---|---|---|---|---|
| THI | 68–72 mild; 72–79 moderate; 80–89 severe | dairy | shade and water, then fans and sprinklers | https://fieldreport.caes.uga.edu/publications/B1426/management-strategies-to-reduce-heat-stress-prevent-mastitis-and-improve-milk-quality-in-dairy-cows-and-heifers/ |
| THI | ≥ 72 | dairy | postpone handling | https://dairy.extension.wisc.edu/?p=191 |
| Heat index | 75–78 alert; 79–83 danger; above 83 emergency | beef | | https://extension.arizona.edu/sites/extension.arizona.edu/files/mblock/heat-stress-in-your-beef-herd.pdf |
| Heat index | ≥ 75 for 72 h; ≥ 79 by day and ≥ 75 by night for 48 h; ≥ 84 two days running | beef, death risk | shade, water, wet the ground before peak heat, handle in the early morning only | https://extension.sdstate.edu/sites/default/files/2021-05/S-0013-07.pdf |

## 7. Costs for the cost-loss ratio

| Item | Figure | Year | Source |
|---|---|---|---|
| Frost candles | 3,900 €/ha per night | 2025 | Interreg study above |
| Frost sprinklers | 8,000–14,000 €/ha, plus 350 €/ha per year | 2025 | same |
| Wind tower | 23,000 € (3 ha) to 45,000 € (5 ha) | 2025 | same |
| Irrigation pass | 40 €/ha for 30 mm | 2024 | https://www.reussir.fr/grandes-cultures/irrigation-du-mais-bien-positionner-le-dernier-tour-deau-en-fonction-de-lhumidite-du-grain |
| Late sunflower harvest | −55 to −140 €/ha | 2026 | sunflower page above |
| Grain drying | £2.22/t per moisture point | 2022 | https://www.daera-ni.gov.uk/news/planning-grain-storage |
| Wheat value | 73.7 q/ha × 239 €/t ≈ 1,760 €/ha (derived) | 2025–2026 | https://www.terre-net.fr/revenus-agricoles/article/887397/bilan-des-recoltes-2025-un-manque-a-gagner-de-plus-de-60-ha |

Not found: orchard value per hectare; the cost of a delayed cereal harvest. Vineyard value is in section 8.

## 8. Losses for the cost-loss ratio

| Item | Figure | Condition | Source |
|---|---|---|---|
| Wine production value | 10.9 bn € on 766,674 ha, about 14,200 €/ha (derived national average) | France 2024, provisional | https://www.franceagrimer.fr/sites/default/files/2025-12/20251121_CC%20VITI%20VINICOLE%20%202025.pdf |
| Vineyard net value added, €/ha | Champagne-Ardenne 60,030; Bourgogne 25,312; Alsace 8,048; Pays de la Loire 5,710; Aquitaine 2,489; Languedoc-Roussillon 1,091 | FADN 2024; value added, not revenue | https://www.vinetur.com/en/amp/20260811105497/the-top-10-most-profitable-wine-regions-in-france.html |
| Harvest lost to frost | 28–32% nationally, 1.5–2 bn € shortfall; about 50% in Bourgogne-Beaujolais-Jura, 40% in Languedoc-Roussillon, 30% in Nouvelle-Aquitaine and Rhône-Provence, 10% in Champagne and Alsace | April 2021, FranceAgriMer estimate of 22 April 2021 | https://www.reussir.fr/gel-28-32-de-pertes-de-recolte-pour-la-viticulture-francaise-en-2021-dapres-les-premieres |
| Maize yield per irrigation pass | more than 10 q/ha per 30 mm pass | 2025, a drought and heatwave year | https://www.arvalis.fr/infos-techniques/mais-grain-une-campagne-2025-entre-secheresse-et-canicules |
| Maize yield per 10 mm | 3–7 q/ha | sponsored content, 2019 | https://www.terre-net.fr/partenaire/guide-technique-abc-du-mais/article/piloter-l-irrigation-des-champs-de-mais-2902-147847.html |
| Maize price | 248.50 €/t | rendu Bordeaux, 5 November 2026 | https://www.reussir.fr/articles/marche-des-oleagineux-du-5-novembre-2026-les-cours-des-cereales-toujours-la-baisse |
| Maize critical window | 15 leaves to 10–15 days after female flowering | where to concentrate limited water | https://www.arvalis.fr/infos-techniques/mais-comment-adapter-lirrigation-en-cas-de-ressources-en-eau-limitees |
| Compaction yield loss | maize 5–30%; wheat 5–25%; potato 5–30% | compacted zones; about half the wheat sites showed no loss | https://www.terre-net.fr/materiels-agricoles/article/862905/quels-sont-les-effets-du-tassement-sur-les-rendements-des-cultures |
| Compaction cost, potato | 800–1,800 €/ha | marketable yield down 7–15% | same |

Derived: a skipped 30 mm pass on maize loses at least 1.0 t/ha × 248.50 € ≈ 250 €/ha, so cost over loss is about 40 / 250 = 0.16. With the sponsored range it is 225 to 520 €/ha.

Not found: revenue per hectare by appellation; a Champagne grape price; an Arvalis yield loss per day or per mm of stress at flowering.

## 9. Wetting dry soil ahead of a frost night

Source: FAO frost protection guide, chapter 6, https://www.fao.org/4/y7223e/y7223e0c.htm

| Figure | Condition |
|---|---|
| Wet 1 to 2 days ahead | lets gravitational water drain |
| Top 0.3 m near field capacity | no advantage in going deeper |
| 25 mm (sandy) to 50 mm (clay) | typical amount |

Not found: a temperature benefit in degrees. Do not claim one.

## 10. Vine bud burst normals

| Region | Date | Condition | Source |
|---|---|---|---|
| Champagne | 13 April | ten-year mean, all varieties | https://www.fredon.fr/grand-est/sites/default/files/BSV%20Viti%20CA/BSV01_VITI_CHA_S14_2020.pdf |
| Champagne | 14 April | ten-year mean | https://draaf.grand-est.agriculture.gouv.fr/IMG/pdf/alsace_viticulture_no1_du_13-04-23.pdf |
| Bordeaux | 6 April | ten-year normal on reference plots | https://ugcb.net/wp-content/uploads/2025/04/Note-du-millesime-2024-VF-ISVV.pdf |

Not found: Alsace, Bourgogne, Val de Loire and Languedoc; first-leaf dates for any region.

## 11. Crop coefficients (FAO-56, table 12)

Source: https://www.fao.org/4/x0490e/x0490e0b.htm

| Crop | Kc ini / mid / end | Condition |
|---|---|---|
| Maize, grain | 0.3 / 1.20 / 0.60–0.35 | Kc ini is the cereals group value; 0.35 if dried in the field |
| Potato | 0.5 / 1.15 / 0.75 | Kc ini is the roots and tubers group value; end 0.40 with vine kill |

## Weak or contradictory

- **Minimum soil temperatures:** Nebraska's table runs 3 to 8 °C above the European sources for maize, soybean, sunflower and sugar beet. Use the French figures for France.
- **Sprinkler limit:** −7 °C (FAO) against −8 °C (Interreg).
- **Dairy THI onset:** 68 (UGA), 70 (USDA, https://www.climatehubs.usda.gov/sites/default/files/SERCH%20Cattle%20Heat%20Stress%20Alert%20Factsheet.pdf) or 72 (Texas A&M).
- **Beef bands:** Arizona prints °F and SDSU says "Heat Index"; only USDA's 75 is explicitly THI.
- **Drying, hay and silage day counts** each rest on a single source.
