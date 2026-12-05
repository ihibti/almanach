# Data sources

Checked by live calls on 2026-12-05, without signing up for anything. Reading these URLs through ClickHouse `url()` has not been tried yet. Items marked UNVERIFIED were not confirmed by a call.

## What we use

| Role | Source | Series | Resolution | Range | Access |
|---|---|---|---|---|---|
| Scale tier: soil water, min temperature, rain, evapotranspiration | Météo-France SIM2 grid | 9,892 cells × 26 variables | Daily | 1958-01-01 to 2026-12-04 | `csv.gz`, no auth, Licence Ouverte 2.0 |
| Leakage-free covariates | Open-Meteo Previous Runs | Any point | Hourly | 2024-02-04 (ECMWF IFS) to today | API, no key, CC BY 4.0, free tier non-commercial |
| Real maize parcels | IGN API Carto, parcel register (RPG) | Every declared parcel in France | Yearly | 2023 checked | API, no key |
| Crop stage and hindsight check | FranceAgriMer Céré'Obs | About 1,180 series | Weekly | 2014-S36 to 2026-S45 | 2 XLSX, no auth, Licence Ouverte 2.0 |
| Measured soil temperature (stretch) | Météo-France hourly stations | 2,144 stations listed | Hourly | 1850s to today | `csv.gz` per département, no auth |
| Prices (stretch) | EU agri-food data portal | 669 beef series, cereals too | Weekly | 1992 to last week | JSON, no key |

## SIM2 (Safran-Isba-Modcou)

This is Météo-France's operational model analysis on an 8 km grid. It is model output, not probe measurements.

- **Yearly files:** `https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/QUOT_SIM2_{1958..2026}.csv.gz`, 126 to 142 MB each.
- **Rolling file:** `QUOT_SIM2_latest.csv.gz` in the same directory, last 60 days, 20.6 MB.
- **Grid mapping:** `coordonnees_grille_safran_lambert-2-etendu.csv` in the same directory maps `LAMBX`/`LAMBY` to lat/lon. It uses decimal commas.
- **Layout:** `;` delimiter, header row, key `LAMBX` + `LAMBY` + `DATE` (YYYYMMDD).
- **Columns (29):** `LAMBX;LAMBY;DATE;PRENEI;PRELIQ;T;FF;Q;DLI;SSI;HU;EVAP;ETP;PE;SWI;SSWI_10J;DRAINC;RUNC;RESR_NEIGE;RESR_NEIGE6;HTEURNEIGE;HTEURNEIGE6;HTEURNEIGEX;SNOW_FRAC;ECOULEMENT;WG_RACINE;WGI_RACINE;TINF_H;TSUP_H`.
- **The ones we need:**
  - `SWI`: soil wetness index.
  - `WG_RACINE`: root-zone water, m³/m³.
  - `TINF_H`, `TSUP_H`: lowest and highest hourly temperature of the day, °C.
  - `T`: daily mean temperature, °C.
  - `PRELIQ`, `PRENEI`: liquid and solid precipitation, mm.
  - `ETP`: potential evapotranspiration, mm.
  - `HU`: relative humidity, % (7.5 to 100 in the latest file).
- **Sample row:** `600;24010;20261006;0.0;22.7;16.4;…;0.6;21.7;0.280;…;0.213;0.000;15.2;17.2`.
- **Gotchas:**
  - Water fluxes cover 06 to 06 UTC; temperature covers 00 to 00 UTC.
  - Rows are ordered by cell then date, so a date slice means reading the whole file.
  - The last four yearly files are rewritten twice a month (the 2026 file was modified on 2026-12-02).
  - There is no depth resolution, only the root zone, and no soil temperature.

**Field definitions from the SIM2 documentation**

Sources: https://static.data.gouv.fr/resources/donnees-changement-climatique-sim-quotidienne/20260331-150448/sim-quotidienne-parametres-20260331.pdf and https://static.data.gouv.fr/resources/donnees-changement-climatique-sim-quotidienne/20261105-160056/donnees-climatologiques-presentation-spi-sswi-20261105.pdf

| Field | Definition |
|---|---|
| `SWI` | (w − w_wilt) / (w_fc − w_wilt), soil water integrated over roughly the top 2 m; daily mean 06 to 06 UTC. Documented as %, but the file holds fractions such as 0.280 |
| `WG_RACINE` | Liquid water content of the root layer at 06 UTC, m³/m³ |
| `HU` | Relative humidity, daily mean 00 to 00 UTC, % |
| `TINF_H` | Minimum of the 24 hourly temperatures from 18 to 18 UTC, °C |

**Checked on the data itself (2026-12-05, parsed locally)**

- **Latest file:** 593,520 rows, 9,892 cells, 60 dates from 2026-10-06 to 2026-12-04; it downloads in about 5 s.
- **`SWI` against `WG_RACINE`:** linear per cell over those 60 days, median R² 0.995 (78% of cells above 0.99). The implied wilting point has a median of 0.18 m³/m³ and the implied field capacity 0.33 m³/m³. A volumetric probe reading can therefore be converted to `SWI` with per-cell coefficients fitted in SQL.
- **Field access on 2026-12-04:** median `SWI` 0.67; 25% of cells above 0.85 and 10% above 0.95.
- **Irrigation trigger in 2025 (`SWI` < 0.45, maize):**
  - The median cell is below the trigger on 89% of June to August days, and 38% of cells are below it all summer. A daily "below the trigger" rule would fire almost constantly.
  - The first crossing of the season falls in May for 4,397 cells and in June for 4,074. Season onset is the decision the data supports.
  - Only 4.9% of dry summer cell-days are back above the trigger within 7 days, so "skip the pass, rain will refill" is rare on this index.
  - The side of the trigger changes within 7 days on 10% of days in May and 13% in June, against 4% in July.
- **Frost nights in spring 2025 (cells with `TINF_H` below −2.8 °C, all of France, mountains included):** 1,344 on 17 March, 323 on 1 April, 300 on 17 April.

**Validated on a local ClickHouse 26.12 binary (2026-12-05)**

- `sql/001_schema.sql` applies cleanly: 13 tables.
- The statement below loaded the 60-day file through `url()` in 13 s: 593,520 rows, 9,892 cells, 2026-10-06 to 2026-12-04, no NULL. Swap the file name for a year to load history.

```sql
INSERT INTO farmanach.sim2_daily
SELECT toUInt32(LAMBX) * 100000 + toUInt32(LAMBY), toDate(parseDateTime(toString(DATE), '%Y%m%d')),
       PRENEI, PRELIQ, T, FF, Q, DLI, SSI, HU, EVAP, ETP, PE, SWI, SSWI_10J, DRAINC, RUNC,
       RESR_NEIGE, RESR_NEIGE6, HTEURNEIGE, HTEURNEIGE6, HTEURNEIGEX, SNOW_FRAC, ECOULEMENT,
       WG_RACINE, WGI_RACINE, TINF_H, TSUP_H
FROM url('https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/QUOT_SIM2_latest.csv.gz', 'CSVWithNames')
SETTINGS format_csv_delimiter = ';'
```

- The soil constants come out of one query (median wilting point 0.177, median field capacity 0.329):

```sql
SELECT cell_id, simpleLinearRegression(wg_racine, swi) AS kb, -kb.2 / kb.1 AS wilting_point, (1 - kb.2) / kb.1 AS field_capacity
FROM farmanach.sim2_daily GROUP BY cell_id HAVING kb.1 > 0
```

- If the Cloud service is late, a local server is a workable fallback: the binary is one 158 MB file from `https://builds.clickhouse.com/master/macos-aarch64/clickhouse`. Do not run the `curl https://clickhouse.com/ | sh` installer if you want to avoid changes to your home directory: it also installs a second tool under `~/.local/bin` and may edit your shell profile.

## Open-Meteo Previous Runs (archived forecasts)

An honest backtest must feed Timestral the weather forecast that existed on the cutoff date, not the weather that happened. This is the only source we found that stores forecasts by lead time.

- **Working call:** `https://previous-runs-api.open-meteo.com/v1/forecast?latitude=43.61&longitude=3.88&start_date=2024-03-01&end_date=2024-03-01&hourly=temperature_2m,temperature_2m_previous_day1,temperature_2m_previous_day3,temperature_2m_previous_day7&models=ecmwf_ifs025&timezone=GMT&format=csv`
- **Result:** `2024-03-01T12:00,13.8,13.7,12.9,15.3` (latest, then 1, 3 and 7 days of lead).
- **Columns:** `time`, `<var>`, `<var>_previous_dayN` for N from 1 to 7.
- **Depth:** ECMWF IFS from 2024-02-04 (lead 7 from 2024-02-10); GFS and ICON from 2024-01-19.
- **Quota:** 600 per minute, 5,000 per hour, 10,000 per day per IP, weighted as days/14 × variables/10 per location. One location with 20 columns over the full range cost 147 units, so about 65 locations per day per IP at that width.
- **Gotchas:**
  - Three preamble lines precede the CSV header.
  - Units sit inside the header names.
  - The response snaps to the model grid (43.61, 3.88 came back as 43.5, 3.75), so join on our own location id.
  - Leads are whole-day offsets from the valid time, not exact issue times.
  - IFS soil variables are all NaN.
  - The venue Wi-Fi is one public IP, so the quota is shared with everyone in the room.
- **Not usable for this:** the Historical Forecast API has no lead dimension (using it would leak), and the single-runs API only reaches back to 2026-09-01.

## Parcel register (RPG) through IGN API Carto

Real declared parcels with their crop, so plots do not have to be invented.

- **Working call:** `https://apicarto.ign.fr/api/rpg/v2?annee=2023&code_cultu=MIS&geom=<GeoJSON polygon, URL-encoded>`
- **Result for a 10 by 8 km box around Mont-de-Marsan:** 20 maize parcels, 141.4 ha, in 0.3 s.
- **Properties:** `id_parcel`, `surf_parc` (hectares), `code_cultu` (`MIS` is maize), `code_group`, `culture_d1`, `culture_d2` (cover crops). The geometry is the parcel outline.
- **Gotchas:**
  - A point query returns only the parcel under that point, often nothing; query with a polygon.
  - Whether 20 is the true count or a default page size is UNVERIFIED.
  - The register does not say which parcels belong to one farm, nor whether a parcel is irrigated. The grower declares both.

## Céré'Obs (FranceAgriMer)

Weekly percentage of area at each growth stage and in each of five condition classes, for soft wheat, durum wheat, barleys and maize. It covers France, 12 regions and 15 agronomic zones.

- **Maize file:** `https://visionet.franceagrimer.fr/Pages/OpenDocument.aspx?fileurl=SeriesChronologiques%2fproductions%20vegetales%2fgrandes%20cultures%2fetats%20des%20cultures%2fSCR-GRC-CEREOBS_M_depuis_2015-A26.xlsx&telechargersanscomptage=oui`
- **Straw cereals file:** the same URL with `_M_` replaced by `_CP_`.
- **Columns:** Culture, Région, Semaine, then cumulative % for Semis, Levée, Début tallage, Épi 1 cm, 2 noeuds, Épiaison, Récolte, then % per condition class. The header is on row 6.
- **Sample row:** `Maïs grain, Grand-Est, 2021-S39, 100, 100, 100, 100, 89.87, 0.24, …`.
- **Gotchas:**
  - XLSX needs converting before loading.
  - About 50 weeks are missing (winter pause).
  - Condition values freeze after harvest.
  - Regions are names, not codes.

## Météo-France hourly stations

- **Current file:** `https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/HOR/H_<dept>_latest-2025-2026.csv.gz` (the Paris file is 3.5 MB, 101,227 rows, 206 columns).
- **History:** `H_<dept>_previous-2020-2024.csv.gz`.
- **Key:** `NUM_POSTE` + `AAAAMMJJHH` (UTC); `LAT`, `LON`, `ALTI` are inline.
- **Columns of interest:** `RR1` (rain), `T`, `U` (humidity), `FF` (wind, m/s), `GLO` (radiation, J/cm²), `T10`, `T20`, `T50`, `T100` (soil temperature at depth).
- **Gotchas:**
  - Separator `;`, missing values are empty strings, and every value has a `Q…` quality column.
  - Soil temperature coverage is uneven: of six Paris stations, one reports it. The national count is UNVERIFIED.

## Other sources that respond

| Source | What | Why it is not in the first build |
|---|---|---|
| NOAA USCRN `hourly02` | Measured soil moisture and soil temperature at 5 depths, 120 stations, hourly, current | United States; kept as a measured check on forecast skill if someone has time |
| USDA SCAN via Iowa Environmental Mesonet | Measured soil moisture, 200 stations, hourly | United States |
| Hub'Eau piezometry | Groundwater level, 2,383 active French piezometers, daily | No decision rule uses it yet |
| PhenoCam | Daily canopy greenness, 257 agricultural camera views | Mostly outside France; median record 2.8 years |
| DWD phenology | Stage onset dates, 10 crops, 272 wheat stations | Germany |
| ORNL MODIS API | NDVI/EVI for any point | 20 to 25 s per call, 10 dates per call |
| Open-Meteo Historical Weather | ERA5 and ERA5-Land, any point | Quota: about 120 locations per day for 3 years hourly |
| NASA POWER | Daily agroclimatology, any point | Coarser than SIM2 over France |
| EU agri-food data portal | `https://api.tech.ec.europa.eu/agrifood/api/beef/prices?memberStateCodes=FR&years=2025,2026` and `…/cereal/prices?memberStateCodes=FR&beginDate=01/11/2026&endDate=05/12/2026` | Prices are a different decision; price is a string with "€", dates are dd/mm/yyyy |

## Looked for and not found

- An open network of measured soil moisture in France. Only soil temperature and groundwater are measured and open.
- A bulk download of forecasts by lead time (Open-Meteo's S3 bucket has none before 2026-09).
- Per-cow or per-herd series at scale: the open ones are 86 cows from one farm and 209 short segments from another.
- Weekly French grass growth and the FranceAgriMer weekly milk collection as files.
- USDA crop progress for 2026 without an API key.
- ISMN, PEP725 and NEON data without registration or a token.
